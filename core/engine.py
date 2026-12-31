"""Application orchestration for the grounded academic-regulation assistant."""
from __future__ import annotations

import logging
import re
import statistics
import time
import threading
from datetime import date
from pathlib import Path

from .classifier import Classifier, Intent
from .cards import best_suggestions, build_card, build_follow_ups, build_qa_index, build_suggestion_topics
from .corpus import build_corpus, build_qa
from .official_corpus import OFFICIAL_STARTER_TOPICS, build_official_corpus
from .documents import DocumentRepository
from .document_overview import answer_overview, overview_card, overview_request
from .generator import DECLINE_MSG, Generator
from .gpa_calculator import try_calculate_gpa, try_gpa_guide
from .index_version import index_fingerprint
from .knowledge_library import KnowledgeLibrary, _parse_iso_date, is_mock_regulation
from .llm import GroundedLLM, LLMError, normalize_llm_mode
from .models import Reference, Regulation, Response
from .nlp import NORMALIZED_VI_STOPWORDS, content_tokens, fold_vi, has_diacritics, normalize, strip_accents
from .question_focus import question_focus
from .regulation_queries import answer_metadata
from .searcher import HybridSearcher, StaleIndexError
from .scenarios import comparison_subjects, comparison_topic, expand_retrieval_query, is_advisory_clause, is_attendance_training_scenario, is_comparison_query, is_conditional_follow_up, is_context_dependent, is_contextual_follow_up, is_historical_query, is_version_comparison_query, split_compound_questions, strip_illustrative_parentheticals
from .storage_backend import document_repository, session_store, writing, storage_backend
from .persistent_documents import rollback_index
from .settings import DOCS, INDEX_JSON, SESSION_DB, AppConfig
from .splitter import split_regulation

# Transcript restore is independent of the (much smaller) context window.
HISTORY_DISPLAY_LIMIT = 200
FOLLOW_UP_COMPLETE_NOTE = "Đây là toàn bộ nội dung liên quan trong quy định hiện hành."
logger = logging.getLogger("hocvu.engine")


def _reference_keys(items) -> set[tuple[str, str, tuple[str, ...]]]:
    keys = set()
    for item in items or ():
        if isinstance(item, dict):
            rid = item.get("rid") or ""
            aid = item.get("aid") or ""
            clauses = tuple(str(c) for c in (item.get("clause_ids") or ()))
        else:
            rid = getattr(item, "rid", "") or ""
            aid = getattr(item, "aid", "") or ""
            clauses = tuple(str(c) for c in (getattr(item, "clause_ids", None) or ()))
        if rid and aid:
            keys.add((rid, aid, clauses))
    return keys


def build_index(
    config: AppConfig, *, return_searcher: bool = False, index_path: Path = INDEX_JSON,
    uploaded_regulations: list[Regulation] | None = None,
    document_entries: list[dict] | None = None,
):
    if uploaded_regulations is None:
        repository = DocumentRepository(DOCS)
        entries = repository.list()
        uploaded_regulations = repository.regulations(entries=entries)
    else:
        if document_entries is None:
            raise ValueError("An explicit uploaded corpus requires its manifest snapshot.")
        entries = DocumentRepository._ordered_entries(document_entries)
    base_corpus: list[Regulation] = []
    if getattr(config, "include_official_corpus", True):
        base_corpus.extend(build_official_corpus())
    if getattr(config, "include_mock_corpus", False):
        base_corpus.extend(build_corpus(seed=config.seed))
    corpus = base_corpus + uploaded_regulations
    # Hash the exact snapshot used for chunks, including extraction upgrades.
    # Recovery supplies its confirmed, not-yet-published metadata snapshot.
    fingerprint = index_fingerprint(config, DOCS, document_entries=entries)
    chunks = [chunk for regulation in corpus for chunk in split_regulation(regulation, config.max_chunk_chars, config.overlap_sents)]
    searcher = HybridSearcher(config)
    searcher.build(chunks)
    searcher.save(str(index_path), article_version=DocumentRepository.article_build_version(), index_fingerprint=fingerprint)
    result = {"chunks": len(chunks), "documents": len(corpus), "uploaded": len(uploaded_regulations)}
    # Reuse this instance after upload/reindex. Loading a just-saved index
    # would build semantic embeddings a second time on the same corpus.
    return (result, searcher) if return_searcher else result


def _fmt_vn_date(iso_date: str) -> str:
    parts = (iso_date or "").split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else iso_date


_LLM_REFUSAL_LEAD_PATTERNS = (
    r"\bchưa\s+tìm\s+(?:được|thấy)\s+(?:căn\s+cứ|thông\s+tin|quy\s+định)\b",
    r"\bkhông\s+tìm\s+thấy\s+(?:căn\s+cứ|thông\s+tin|quy\s+định)\b",
    r"\b(?:tài\s+liệu|bằng\s+chứng|văn\s+bản|quy\s+định)\s+(?:hiện\s+có|được\s+cung\s+cấp|trích\s+dẫn|gốc)?\s*(?:không|chưa)\s+(?:có\s+thông\s+tin|đề\s+cập|nêu\s+(?:rõ|cụ\s+thể|chi\s+tiết)|chứa|quy\s+định|ghi\s+nhận)\b",
    r"\b(?:nguồn|kho)\s+(?:hiện\s+có|dữ\s+liệu|văn\s+bản)\s+(?:hiện\s+tại\s+)?(?:không|chưa)\s+(?:có\s+thông\s+tin|đề\s+cập|đủ\s+căn\s+cứ|nêu\s+(?:rõ|cụ\s+thể))\b",
    r"\bkhông\s+đủ\s+(?:căn\s+cứ|thông\s+tin)\s+(?:trong\s+tài\s+liệu\s+)?để\s+trả\s+lời\b",
    r"\b(?:nằm\s+)?ngoài\s+phạm\s+vi\s+(?:quy\s+chế|tài\s+liệu|cơ\s+sở\s+tri\s+thức|hỗ\s+trợ)\b",
    r"\bkhông\s+nằm\s+trong\s+phạm\s+vi\b",
    r"\b(?:hiện\s+)?(?:chưa|không)\s+có\s+(?:thông\s+tin|dữ\s+liệu|quy\s+định)\s+(?:cụ\s+thể|chi\s+tiết)\s+về\b",
)

_ANSWER_ADMITS_MISSING_PATTERNS = (
    r"\b(?:tài\s+liệu|bằng\s+chứng|nguồn|kho\s+văn\s+bản|văn\s+bản)\b.{0,40}\b(?:chưa|không)\s+(?:có\s+(?:thông\s+tin|toàn\s+văn|biểu\s+mức|dữ\s+liệu|quy\s+định)|đề\s+cập|nêu\s+(?:rõ|cụ\s+thể|chi\s+tiết))\b",
    r"\bchưa\s+lưu\s+toàn\s+văn\b",
    r"\bchưa\s+đủ\s+căn\s+cứ\b",
    r"\bchưa\s+có\s+văn\s+bản(?:/biểu\s+mức)?\s+chính\s+thức\b",
)


def _answer_admits_missing_info(answer: str) -> bool:
    """Detect when an answer honestly discloses missing source data (hard invariant: never label A)."""
    clean = normalize(answer or "").lower()
    if not clean:
        return True
    return any(re.search(pat, clean) for pat in _ANSWER_ADMITS_MISSING_PATTERNS)


def _is_llm_refusal(answer: str) -> bool:
    """Detect when a grounded LLM rewrite itself abstains because the retrieved text does not answer the query."""
    clean = normalize(answer or "").lower()
    if not clean:
        return True
    lead = clean[:280]
    if any(re.search(pat, lead) for pat in _LLM_REFUSAL_LEAD_PATTERNS):
        # Distinguish a full refusal from a long, transparent partial answer that
        # explicitly pivots to concrete cited guidance ("tuy nhiên", "riêng về", "theo thông báo").
        has_substantive_pivot = (
            len(clean) > 360
            and bool(re.search(r"\b(?:tuy\s+nhiên|riêng\s+về|theo\s+thông\s+báo|theo\s+quyết\s+định|cổng\s+một\s+cửa|onegate|sv\.dhhp\.edu\.vn)\b", clean))
        )
        if not has_substantive_pivot:
            return True
    if len(clean) <= 360 and re.search(
        r"\b(?:rất\s+tiếc|xin\s+lỗi)\b.*\b(?:không\s+có\s+thông\s+tin|chưa\s+có\s+thông\s+tin|không\s+đề\s+cập|chưa\s+đề\s+cập|chưa\s+nêu|không\s+nêu|không\s+hỗ\s+trợ)\b",
        clean,
    ):
        return True
    return False


_TIER_B_FOLLOWUP_FILLERS = frozenset({
    "the", "con", "vay", "sao", "nhu", "tinh", "khi", "tu", "tro", "len", "xuong",
    "bao", "nhieu", "nao", "gi", "thi", "la", "duoc", "khong", "co", "cua", "cho",
    "ve", "voi", "trong", "tai", "theo", "den", "can", "phai", "lam", "neu", "va",
    "hoac", "hay", "muc", "cach", "quy", "dinh", "truong", "dai", "hoc", "sinh", "vien",
})

_UNRELATED_FOLLOWUP_CONCEPTS = (
    "wifi", "ky tuc xa", "ktx", "phuc khao", "thoi tiet", "quan an", "nha hang",
    "tra sua", "ca phe", "hoc bong", "bao luu", "bhyt", "bao hiem y te",
)


def _tier_b_entry_supports_followup(question: str, entry) -> bool:
    """Check whether a follow-up turn is genuinely grounded in the previous Tier B entry."""
    q_folded = fold_vi(question)
    if not q_folded:
        return False
    q_norm = normalize(question).lower()
    q_ascii = strip_accents(q_norm)
    q_has_acc = has_diacritics(q_norm)
    if any(KnowledgeLibrary._phrase_present(q_norm, q_ascii, q_has_acc, ft, q_folded) for ft in entry.forbidden_terms):
        return False
    entry_folded = entry.folded_text or fold_vi(f"{entry.canonical_target} {entry.answer}")
    for concept in _UNRELATED_FOLLOWUP_CONCEPTS:
        if re.search(rf"(?<!\w){re.escape(concept)}(?!\w)", q_folded) and concept not in entry_folded:
            return False
    if is_context_dependent(question):
        return True
    raw_words = q_folded.split()
    specific = [
        w for w in raw_words
        if w not in NORMALIZED_VI_STOPWORDS and w not in _TIER_B_FOLLOWUP_FILLERS
    ]
    if not specific:
        return False
    entry_words = set(entry_folded.split())
    matched = [w for w in specific if w in entry_words]
    if len(matched) / len(specific) < 0.70:
        return False
    # Require at least one intact adjacent bigram from the follow-up to appear in the previous entry.
    bigrams = [f"{a} {b}" for a, b in zip(raw_words, raw_words[1:]) if a in specific or b in specific]
    return any(bg in entry_folded for bg in bigrams)


def _build_citation_only_doc_pair(
    question: str,
    doc_codes: set[str],
    citing_hits: list,
    knowledge: KnowledgeLibrary | None = None,
) -> tuple[str, list[Reference]]:
    """Build a transparent disclosure when a pure doc-code lookup (e.g. 'VBHN 5205') has
    no full text in the archive and only appears via cross-references in other official docs.
    """
    codes_sorted = sorted(doc_codes)
    code_label = ", ".join(codes_sorted)
    # Extract any natural description of the cited document directly from citing corpus/Tier B text.
    descriptions: list[str] = []
    search_texts = [h.chunk.text for h in citing_hits]
    if knowledge is not None:
        for ent in knowledge.tier_b_entries:
            if any(re.search(rf"(?<!\d){re.escape(c)}(?!\d)", ent.answer) for c in codes_sorted):
                search_texts.append(ent.answer)
    for txt in search_texts:
        for c in codes_sorted:
            m = re.search(
                rf"(?i)(?:văn\s+bản\s+hợp\s+nhất|quyết\s+định|thông\s+báo|quy\s+định|kế\s+hoạch)"
                rf"(?:\s+số)?\s+{re.escape(c)}(?:/[\wĐđ-]+)?(?:\s+ngày\s+\d{{1,2}}/\d{{1,2}}/20\d{{2}})?\s+"
                rf"(?:về\s+[^.;()\n]{{8,120}}|ban\s+hành\s+[^.;()\n]{{8,120}})",
                txt,
            )
            if m:
                desc = " ".join(m.group(0).split()).strip(" .,;:")
                desc = re.sub(
                    r"(?i)\s+và\s+(?:TB|QĐ|KH|TT|NĐ|VBHN|Thông\s+báo|Quyết\s+định|Kế\s+hoạch|các\s+thông\s+báo)\b.*$",
                    "",
                    desc,
                ).strip(" .,;:")
                if desc and desc not in descriptions:
                    descriptions.append(desc)
    # Deduplicate citing documents neutrally (do not let an expulsion notice masquerade as the target doc).
    unique_hits = []
    seen_rids: set[str] = set()
    for h in citing_hits:
        if h.chunk.rid not in seen_rids:
            seen_rids.add(h.chunk.rid)
            unique_hits.append(h)
    # Prefer general academic/training notices over expulsion review notices in the listing order.
    unique_hits.sort(
        key=lambda h: (
            1 if re.search(r"thôi\s+học|buộc\s+thôi\s+học", h.chunk.reg_title.lower()) else 0,
            h.chunk.rid,
        )
    )
    selected = unique_hits[:3]
    lines = [
        f"Kho văn bản hiện tại **chưa lưu toàn văn** văn bản mang ký hiệu bạn tra cứu ({question.strip() or code_label}), "
        "nên hệ thống chưa thể trích trực tiếp các điều, khoản chi tiết của văn bản gốc."
    ]
    if descriptions:
        lines.append(f"Theo các văn bản chính thức dẫn chiếu trong kho, đây là: **{descriptions[0]}**.")
    if selected:
        cite_bullets = "\n".join(
            f"- **{h.chunk.rid}** — {h.chunk.reg_title} ({h.chunk.aid})"
            for h in selected
        )
        lines.append(
            "Các văn bản chính thức hiện có trong kho có dẫn chiếu tới ký hiệu này gồm:\n"
            + cite_bullets
        )
    lines.append(
        "Để xem đầy đủ điều khoản gốc, bạn vui lòng tra cứu trực tiếp trên Cổng thông tin Trường Đại học Hải Phòng "
        "(https://dhhp.edu.vn) hoặc liên hệ Phòng Quản lý đào tạo (Phòng 104, Nhà A2)."
    )
    refs = [
        Reference(
            rid=h.chunk.rid,
            reg_title=h.chunk.reg_title,
            aid=h.chunk.aid,
            art_heading=h.chunk.art_heading,
            clause_ids=list(h.chunk.clause_ids),
            excerpt=f"Văn bản chính thức dẫn chiếu tới {code_label}: {h.chunk.reg_title} ({h.chunk.aid}).",
            confidence_tier="B",
            is_mock=is_mock_regulation(h.chunk.rid),
            grounding_layer="tier_a",
        )
        for h in selected
    ]
    return "\n\n".join(lines), refs


def _qd2079_score_verdict(sub_question: str, refs: list[Reference]) -> str:
    """Grounded deterministic comparison against exact QĐ 2079/QĐ-ĐHHP Điều 2, 5, 6 thresholds."""
    if not any(r.rid == "2079/QĐ-ĐHHP" for r in refs):
        return ""
    q_ascii = strip_accents(normalize(sub_question).lower())
    if not re.search(r"\b(?:co\s+dat|dat\s+chuan|duoc\s+cong\s+nhan|duoc\s+mien|du\s+chuan|chuan\s+dau\s+ra)\b", q_ascii):
        return ""

    ielts_m = re.search(r"\bielts\s*(\d+(?:[.,]\d+)?)\b", q_ascii)
    if ielts_m:
        raw = ielts_m.group(1)
        try:
            val = float(raw.replace(",", "."))
        except ValueError:
            return ""
        if 5.0 <= val <= 9.0:
            return (
                f"**Kết luận vế Ngoại ngữ (IELTS {raw}):** **Đạt** mức quy đổi từ **Bậc 4/6** trở lên "
                "(IELTS 5.0–5.5 tương đương Bậc 4/6 theo Bảng 2 Điều 6 QĐ 2079/QĐ-ĐHHP), đáp ứng và vượt chuẩn tối thiểu "
                "Tiếng Anh Bậc 3/6 (IELTS 4.0–4.5) cho các ngành đào tạo chung cũng như B1 (CEFR) cho các ngành trọng điểm "
                "*(lưu ý: các ngành Ngôn ngữ Anh, SP Tiếng Anh, SP Anh–Nhật, SP Anh–Hàn yêu cầu ngoại ngữ thứ 2 riêng theo Bảng 1 Điều 2)*."
            )
        if 4.0 <= val < 5.0:
            return (
                f"**Kết luận vế Ngoại ngữ (IELTS {raw}):** **Đạt** mức quy đổi **Bậc 3/6** "
                "(IELTS 4.0–4.5 theo Bảng 2 Điều 6 QĐ 2079/QĐ-ĐHHP), đáp ứng chuẩn đầu ra Tiếng Anh Bậc 3/6 cho các ngành đào tạo chung "
                "*(lưu ý: các ngành trọng điểm yêu cầu B1 CEFR; các ngành Ngoại ngữ yêu cầu ngoại ngữ thứ 2 riêng theo Bảng 1 Điều 2)*."
            )
        if 0.0 < val < 4.0:
            return (
                f"**Kết luận vế Ngoại ngữ (IELTS {raw}):** **Chưa đạt** chuẩn đầu ra Tiếng Anh tối thiểu "
                "(Bảng 2 Điều 6 QĐ 2079/QĐ-ĐHHP yêu cầu từ IELTS 4.0–4.5 trở lên cho Bậc 3/6)."
            )

    mos_m = re.search(r"\bmos(?:\s+(word|excel|powerpoint))?\s*(\d{3,4})\b", q_ascii)
    if mos_m:
        subj = (mos_m.group(1) or "").capitalize()
        raw = mos_m.group(2)
        val = int(raw)
        if val >= 700:
            if subj:
                return (
                    f"**Kết luận vế Tin học (MOS {subj} {raw}):** Điểm môn {subj} đạt ngưỡng **≥ 700** theo Bảng 3 Điều 6 QĐ 2079/QĐ-ĐHHP; "
                    "tuy nhiên để được công nhận đủ chuẩn đầu ra Tin học bằng chứng chỉ MOS, sinh viên cần đạt đủ **cả 03 môn MOS Word ≥ 700, MOS Excel ≥ 700 và MOS PowerPoint ≥ 700** "
                    "*(riêng nhóm ngành CNTT được miễn chuẩn đầu ra Tin học theo Điều 1–2)*."
                )
            return (
                f"**Kết luận vế Tin học (MOS {raw}):** Đạt ngưỡng **≥ 700** mỗi môn theo Bảng 3 Điều 6 QĐ 2079/QĐ-ĐHHP "
                "(cần đủ cả 03 môn Word, Excel, PowerPoint ≥ 700; nhóm ngành CNTT được miễn)."
            )
        return (
            f"**Kết luận vế Tin học (MOS {subj + ' ' if subj else ''}{raw}):** **Chưa đạt** ngưỡng tối thiểu **≥ 700 điểm/môn** "
            "theo Bảng 3 Điều 6 QĐ 2079/QĐ-ĐHHP."
        )

    th_m = re.search(r"\btin\s+hoc(?:\s+co\s+so)?(?:\s+(?:dat|duoc|tbc|diem))?\s*(\d+(?:[.,]\d+)?)\b", q_ascii)
    if th_m:
        raw = th_m.group(1)
        try:
            val = float(raw.replace(",", "."))
        except ValueError:
            return ""
        if 7.0 <= val <= 10.0:
            return (
                f"**Kết luận vế Tin học (điểm {raw}/10):** **Đạt** chuẩn đầu ra Tin học theo Khoản 3 Điều 6 QĐ 2079/QĐ-ĐHHP "
                "nếu các học phần Tin học cơ sở đều đạt và có điểm trung bình chung (TBC) từ **7,0/10** trở lên "
                "*(riêng nhóm ngành CNTT được miễn theo Điều 1–2; nếu là điểm thi đánh giá CĐR Tin học tại Trường theo Điều 5 thì yêu cầu ≥ 5/10 từng phần Lý thuyết và Thực hành)*."
            )
        if 5.0 <= val < 7.0:
            return (
                f"**Kết luận vế Tin học (điểm {raw}/10):** Nếu là TBC học phần Tin học cơ sở thì **chưa đủ mức 7,0/10** để xét miễn thi theo Khoản 3 Điều 6 QĐ 2079/QĐ-ĐHHP; "
                "còn nếu là điểm thi đánh giá CĐR Tin học do Trường tổ chức (Điều 5) thì mức **≥ 5/10 từng phần** Lý thuyết và Thực hành là **đạt**."
            )
        if 0.0 < val < 5.0:
            return (
                f"**Kết luận vế Tin học (điểm {raw}/10):** **Chưa đạt** (dưới mức 7,0/10 TBC học phần theo Khoản 3 Điều 6 "
                "và dưới mức 5/10 từng phần thi CĐR theo Điều 5 QĐ 2079/QĐ-ĐHHP)."
            )
    return ""


def _build_tier_b_reference(entry, *, excerpt_override: str | None = None, confidence_override: str | None = None) -> Reference:
    tier_lbl = confidence_override or entry.confidence_tier
    aid_lbl = entry.statutory_clause or f"Thông báo chính thức (Mức {tier_lbl})"
    eff_end = entry.valid_until or entry.review_deadline
    heading_lbl = (
        f"Mức tin cậy {tier_lbl} · Kiểm chứng {_fmt_vn_date(entry.verified_date)}"
        f" · Hiệu lực/rà soát đến {_fmt_vn_date(eff_end)}"
    )
    urls_list = list(entry.source_urls or ([entry.source_url] if entry.source_url else []))
    urls_joined = "\n".join(f"- {u}" for u in urls_list) if len(urls_list) > 1 else entry.source_url
    body_txt = excerpt_override if excerpt_override is not None else entry.answer
    return Reference(
        rid=entry.entry_id,
        reg_title=entry.source_title,
        aid=aid_lbl,
        art_heading=heading_lbl,
        clause_ids=[],
        excerpt=f"{body_txt}\nNguồn tra cứu chính thức:\n{urls_joined}" if len(urls_list) > 1 else f"{body_txt}\nNguồn tra cứu chính thức: {entry.source_url}",
        confidence_tier=tier_lbl,
        verified_date=entry.verified_date,
        review_deadline=entry.review_deadline,
        valid_from=entry.valid_from,
        valid_until=entry.valid_until or "",
        source_url=entry.source_url,
        source_urls=urls_list,
        is_mock=False,
        grounding_layer="tier_b",
    )


_VI_ASCII_SIGNAL_WORDS = frozenset({
    "hoc", "phi", "sinh", "vien", "truong", "diem", "thi", "bao", "luu", "quy",
    "dinh", "bhyt", "ktx", "cdr", "khong", "nhu", "nao", "khi", "dau", "dong",
    "nop", "dang", "tinh", "muc", "xet", "duoc", "cua", "cho", "tai", "vao",
    "chuan", "nganh", "khoa", "thoi", "gian", "giay", "bang", "lam", "sao",
    "phuc", "khao", "hoan", "rut", "chuyen", "gui", "thong", "quyet", "nhap",
    "tot", "nghiep", "bong", "ren", "luyen", "nhieu", "nhung",
})
_EN_QUERY_SIGNAL_WORDS = frozenset({
    "what", "how", "when", "where", "who", "which", "why", "is", "are", "was",
    "were", "do", "does", "did", "can", "could", "should", "would", "will", "the",
    "for", "of", "in", "on", "at", "to", "from", "about", "with", "tell", "me",
    "please", "tuition", "fee", "fees", "deadline", "scholarship", "exam", "exams",
    "credit", "credits", "semester", "university", "student", "students", "dormitory",
    "dorm", "insurance", "regulation", "regulations", "rule", "rules", "requirement",
    "requirements", "graduation", "register", "registration", "grade", "grades",
    "retake", "leave", "policy", "schedule", "calendar", "major", "course", "courses",
    "office", "contact", "weather", "today", "calculate", "average", "english",
})
ENGLISH_ONLY_NOTICE = (
    "HocVu AI hiện chỉ hỗ trợ tra cứu quy chế và thông báo học vụ bằng tiếng Việt. "
    "Bạn vui lòng đặt câu hỏi bằng tiếng Việt (có dấu hoặc không dấu), ví dụ: "
    "“Lịch thu học phí học kỳ 1 năm học 2026–2027 khi nào?” hoặc "
    "“Chuẩn đầu ra Ngoại ngữ theo QĐ 2079 quy định thế nào?”.\n\n"
    "HocVu AI currently supports Vietnamese academic regulation queries only. "
    "Please ask your question in Vietnamese (with or without diacritics) so the assistant can cite verified Hai Phong University documents."
)


def _is_english_only_query(question: str) -> bool:
    raw = (question or "").strip()
    if not raw or has_diacritics(raw):
        return False
    words = re.findall(r"[a-z]{2,}", raw.lower())
    if len(words) < 3:
        return False
    word_set = set(words)
    if word_set & _VI_ASCII_SIGNAL_WORDS:
        return False
    en_hits = sum(1 for w in words if w in _EN_QUERY_SIGNAL_WORDS)
    return en_hits >= 2 and (en_hits / len(words)) >= 0.40


class HocVuEngine:
    def __init__(
        self,
        config: AppConfig,
        searcher: HybridSearcher,
        *,
        documents=None,
        enable_tier_b: bool = True,
        knowledge: KnowledgeLibrary | None = None,
    ):
        self.config = config
        self.searcher = searcher
        self.enable_tier_b = enable_tier_b
        self.knowledge = knowledge if knowledge is not None else KnowledgeLibrary()
        self.classifier = Classifier()
        self.generator = Generator(config)
        self.llm = GroundedLLM(config)
        self.session = session_store(SESSION_DB)
        self.documents = documents if documents is not None else document_repository(DOCS)
        self._corpus_lock = threading.RLock()
        self._swap_lock = threading.Lock()
        self._eval_lock = threading.Lock()
        self._indexed_revision = getattr(self.documents, "revision", None)
        self._builtin_corpus = (
            (build_official_corpus() if getattr(config, "include_official_corpus", True) else [])
            + (build_corpus(seed=config.seed) if getattr(config, "include_mock_corpus", False) else [])
        )
        self._corpus_categories = {
            reg.rid: reg.category for reg in (build_official_corpus() + build_corpus(seed=config.seed))
        }
        has_mock_chunks = any(is_mock_regulation(c.rid) for c in searcher.chunks)
        self._suggestion_topics = (
            build_suggestion_topics(config.seed)
            if (getattr(config, "include_mock_corpus", False) or has_mock_chunks)
            else OFFICIAL_STARTER_TOPICS
        )
        self._qa_index = build_qa_index(config.seed) if has_mock_chunks else []
        self._eval_cache: tuple[tuple, dict] | None = None
        self._health_doc_cache: tuple[float, object, int, int] | None = None

    @classmethod
    def load(cls, config: AppConfig, index_path: Path):
        return cls.load_or_build(config, index_path)

    @classmethod
    def load_or_build(cls, config: AppConfig, index_path: Path):
        """Load the saved index, rebuilding it when missing or stale.

        Check uploaded-document extraction versions and a fingerprint of the
        built-in corpus, splitter, chunking settings and uploaded manifest. A matching index is
        loaded as is; older indexes without metadata are rebuilt once.
        """
        repository = document_repository(DOCS)
        with rollback_index(repository, index_path), writing(repository):
            searcher = cls._load_searcher(config, index_path)
            return cls(config, searcher, documents=repository)

    @staticmethod
    def _load_searcher(config, index_path):
        if index_path.exists():
            try:
                searcher = HybridSearcher.load(
                    str(index_path), config,
                    article_version=DocumentRepository.article_build_version(),
                    index_fingerprint=index_fingerprint(config, DOCS),
                )
                return searcher
            except StaleIndexError as exc:
                print(f"Rebuilding search index: {exc}")
        _, searcher = build_index(config, return_searcher=True, index_path=index_path)
        return searcher

    def _get_swap_lock(self) -> threading.Lock:
        lock = getattr(self, "_swap_lock", None)
        if lock is None:
            lock = threading.Lock()
            self._swap_lock = lock
        return lock

    def _refresh_corpus(self):
        """Other processes may have committed a new durable document revision."""
        repository = self.documents
        if not getattr(repository, "durable", False):
            return
        if repository.state.revision() != self._indexed_revision:
            with self._corpus_lock:
                if repository.state.revision() != self._indexed_revision:
                    with rollback_index(repository, INDEX_JSON), writing(repository):
                        _, searcher = build_index(self.config, return_searcher=True)
                    with self._get_swap_lock():
                        self.searcher = searcher
                        self._indexed_revision = repository.revision

    def _safe_record_authoring_gap(
        self,
        question: str,
        *,
        matched_question_id: str,
        category: str,
        status: str,
        needed_document: str,
    ) -> None:
        if not hasattr(self.session, "record_authoring_gap"):
            return
        try:
            self.session.record_authoring_gap(
                question,
                matched_question_id=matched_question_id,
                category=category,
                status=status,
                needed_document=needed_document,
            )
        except Exception:
            logger.warning("Could not persist runtime authoring gap", exc_info=True)

    def ask(
        self,
        question: str,
        session_id: str,
        ref_date: str | None = None,
        with_audio: bool = False,
        use_context: bool = True,
        use_ai: bool = False,
        llm_mode: str | None = None,
        allow_open_ai: bool = False,
        record_session: bool = True,
        use_tier_b: bool | None = None,
    ) -> Response:
        started = time.perf_counter()
        self._refresh_corpus()
        with self._get_swap_lock():
            searcher = self.searcher
        if record_session:
            self.ensure_session_open(session_id)
        question = (question or "").strip()
        intent = self.classifier.classify(question)
        refused, reason, references, hits, confidence = False, "", [], [], 0.0
        lexical_coverage = 0.0
        requested_llm_mode = normalize_llm_mode(llm_mode) if llm_mode is not None else (
            normalize_llm_mode(self.config.llm_backend) if use_ai else "off"
        )
        should_use_ai = (requested_llm_mode != "off") if llm_mode is not None else bool(use_ai)
        ai_status = "off"
        ai_error = ""
        ai_provider = ""
        using_semantic = False
        context_used = False
        if ref_date is not None:
            today_date = _parse_iso_date(ref_date)
            today_str = str(ref_date).strip()
        else:
            today_date = date.today()
            today_str = today_date.isoformat()
        retrieval_ms = 0.0
        generation_ms = 0.0
        llm_ms = 0.0
        context_question = context_root = question
        unlinked = None
        repeated_follow_up = False
        question_for_gen: str | None = None
        compound_advisory_skipped = False
        tier_b_active = self.enable_tier_b if use_tier_b is None else bool(use_tier_b)
        grounding_layer = "none"
        confidence_tier = ""
        verified_date = ""
        review_deadline = ""
        valid_until = ""
        source_url = ""
        source_urls: list[str] = []
        is_mock_grounding = False
        tier_c_blocked = False
        tier_b_handled = False
        invalid_ref_date = today_date is None

        english_only = _is_english_only_query(question) if (not invalid_ref_date and question and intent == Intent.ACADEMIC_RULES) else False
        gpa_result = (
            (try_calculate_gpa(question) or try_gpa_guide(question))
            if (not invalid_ref_date and not english_only and question and intent == Intent.ACADEMIC_RULES)
            else None
        )

        pure_doc_codes = searcher.extract_doc_codes(question) if question else set()
        pure_doc_lookup = bool(
            question and pure_doc_codes and searcher._is_pure_doc_code_lookup(question, pure_doc_codes)
        )
        early_compound_subs = (
            split_compound_questions(question)
            if (
                not invalid_ref_date
                and not english_only
                and gpa_result is None
                and question
                and intent == Intent.ACADEMIC_RULES
                and not pure_doc_lookup
                and not overview_request(question)
                and not question_focus(question).kind.startswith("metadata_")
            )
            else []
        )
        early_factual_subs = [sq for sq in early_compound_subs if not is_advisory_clause(sq)]
        is_multi_part_compound = len(early_factual_subs) >= 2
        previous_turn_for_tb = (
            self.session.latest_grounded_turn(session_id)
            if (use_context and not invalid_ref_date and not english_only and gpa_result is None and question and intent == Intent.ACADEMIC_RULES and tier_b_active)
            else None
        )

        if (
            not invalid_ref_date
            and not english_only
            and gpa_result is None
            and question
            and intent == Intent.ACADEMIC_RULES
            and tier_b_active
            and not pure_doc_lookup
            and not overview_request(question)
            and not question_focus(question).kind.startswith("metadata_")
        ):
            t_tb = time.perf_counter()
            skip_standalone_tb = (
                (use_context and is_contextual_follow_up(question) and is_context_dependent(question))
                or (use_context and is_conditional_follow_up(question))
            )
            tb_res = (
                self.knowledge.match_tier_b(question, ref_date=today_str)
                if not skip_standalone_tb
                else None
            )
            # For multi-part compound asks that are NOT an exact canonical Tier B entry,
            # decompose and retrieve each sub-question independently so no clause is dropped.
            if is_multi_part_compound and tb_res is not None and not tb_res.matched_exact:
                tb_res = None
            elif (
                is_multi_part_compound
                and tb_res is not None
                and tb_res.entry is not None
                and tb_res.matched_exact
            ):
                # Even on an exact match, never let a single-topic Tier B entry drop a second
                # distinct topic in a compound question (e.g. "Học phí và BHYT").
                entry_folded = tb_res.entry.folded_text or fold_vi(tb_res.entry.answer)
                if not all(
                    any(tok in entry_folded for tok in content_tokens(sq) if len(tok) >= 3)
                    for sq in early_factual_subs
                ):
                    tb_res = None
            # Contextual follow-up onto a previous Tier B turn (e.g., Turn 1 quy đổi học bạ ->
            # Turn 2 điểm ưu tiên từ 22,5) when standalone matching didn't match a new topic.
            if (tb_res is None or tb_res.outcome == "none") and previous_turn_for_tb:
                prev_entry = self.knowledge.get_tier_b_entry(previous_turn_for_tb.get("rid", ""))
                if (
                    prev_entry is not None
                    and prev_entry.confidence_tier != "C"
                    and prev_entry.status != "unverified_community"
                    and prev_entry.is_active_at(today_date)
                    and _tier_b_entry_supports_followup(question, prev_entry)
                ):
                    from .knowledge_library import TierBMatchResult
                    tb_res = TierBMatchResult(outcome="matched", entry=prev_entry, score=0.90, matched_exact=False)
                    context_used = True
                    context_question = f"{previous_turn_for_tb['question']} | {question}"
                    context_root = previous_turn_for_tb["question"]

            if tb_res is not None and tb_res.outcome == "matched" and tb_res.entry is not None:
                entry = tb_res.entry
                if (
                    not context_used
                    and previous_turn_for_tb
                    and previous_turn_for_tb.get("rid") == entry.entry_id
                    and (is_contextual_follow_up(question) or is_conditional_follow_up(question))
                ):
                    context_used = True
                    context_question = f"{previous_turn_for_tb['question']} | {question}"
                    context_root = previous_turn_for_tb["question"]
                retrieval_ms = (time.perf_counter() - t_tb) * 1000
                t_gen = time.perf_counter()
                urls_list = list(entry.source_urls or ([entry.source_url] if entry.source_url else []))
                references = [_build_tier_b_reference(entry)]
                answer = entry.answer
                confidence = tb_res.score
                lexical_coverage = tb_res.score
                grounding_layer = "tier_b"
                confidence_tier = entry.confidence_tier
                verified_date = entry.verified_date
                review_deadline = entry.review_deadline
                valid_until = entry.valid_until or ""
                source_url = entry.source_url
                source_urls = urls_list
                is_mock_grounding = False
                if should_use_ai:
                    t_llm = time.perf_counter()
                    llm_q = (
                        f"Ngữ cảnh câu trước: {previous_turn_for_tb['question']}\nCâu hỏi tiếp nối hiện tại: {question}"
                        if (context_used and previous_turn_for_tb)
                        else question
                    )
                    try:
                        rewritten = self.llm.rewrite(
                            llm_q, answer, references, hits=[],
                            mode=requested_llm_mode if llm_mode is not None else None,
                        )
                        ai_status = "on"
                        ai_provider = self.llm.last_provider
                        if _is_llm_refusal(rewritten):
                            answer = rewritten
                            refused = True
                            reason = "Insufficient grounded context"
                            references = []
                            grounding_layer = "none"
                            confidence_tier = ""
                            verified_date = ""
                            review_deadline = ""
                            valid_until = ""
                            source_url = ""
                            source_urls = []
                            is_mock_grounding = False
                        else:
                            answer = rewritten
                    except LLMError as exc:
                        ai_status = "fallback"
                        ai_error = str(exc)
                    llm_ms = (time.perf_counter() - t_llm) * 1000
                generation_ms = max(0.0, (time.perf_counter() - t_gen) * 1000 - llm_ms)
                tier_b_handled = True
            elif tb_res is not None and tb_res.outcome == "expired" and tb_res.entry is not None:
                entry = tb_res.entry
                retrieval_ms = (time.perf_counter() - t_tb) * 1000
                refused = True
                eff_cutoff = entry.effective_expiry_date() or entry.review_deadline
                vu_date = _parse_iso_date(entry.valid_until)
                expired_by_validity = bool(entry.valid_until and (vu_date is None or today_date > vu_date))
                reason = "Expired notice validity" if expired_by_validity else "Expired review deadline"
                cutoff_kind = "đã hết thời hạn áp dụng theo đợt" if expired_by_validity else "đã quá hạn rà soát định kỳ"
                answer = (
                    f"Câu trả lời đã biên soạn từ nguồn “{entry.source_title}” {cutoff_kind} "
                    f"(mốc hết hạn: {_fmt_vn_date(eff_cutoff)}, ngày tra cứu: {_fmt_vn_date(today_str)}). "
                    "Hệ thống tự động hạ trạng thái xuống chưa kiểm chứng (qua_han_ra_soat), không trả lời như thông tin hiện hành "
                    "và đã chuyển câu hỏi vào hàng chờ biên soạn để cập nhật thông báo mới."
                )
                grounding_layer = "expired_tier_b"
                confidence_tier = "UNVERIFIED_EXPIRED"
                verified_date = entry.verified_date
                review_deadline = entry.review_deadline
                valid_until = entry.valid_until or ""
                source_url = entry.source_url
                source_urls = list(entry.source_urls or ([entry.source_url] if entry.source_url else []))
                tier_b_handled = True
                if record_session:
                    dq = self.knowledge.match_demand_question(question)
                    self._safe_record_authoring_gap(
                        question,
                        matched_question_id=dq.question_id if dq else "",
                        category=dq.category if dq else entry.category,
                        status="qua_han_ra_soat",
                        needed_document=f"Cần cập nhật thông báo mới thay thế nguồn đã hết hạn ({eff_cutoff}): {entry.source_title}",
                    )
            elif tb_res is not None and tb_res.outcome == "blocked_tier_c":
                tier_c_blocked = True

        if invalid_ref_date:
            answer = "Ngày tham chiếu không hợp lệ (định dạng chuẩn YYYY-MM-DD). Hệ thống từ chối tra cứu để bảo đảm tính hiệu lực của văn bản."
            refused = True
            reason = "Invalid reference date"
        elif tier_b_handled:
            pass
        elif not question:
            answer, refused, reason = "Bạn hãy nhập câu hỏi về quy chế đào tạo.", True, "Empty question"
        elif intent == Intent.GREETING:
            answer, confidence = "Chào bạn! Tôi hỗ trợ tra cứu quy chế đào tạo. Bạn có thể hỏi về tín chỉ, đăng ký học phần, bảo lưu, tốt nghiệp hoặc học vụ.", 1.0
        elif intent == Intent.TOXIC:
            answer, refused, reason = "Tôi chỉ hỗ trợ các câu hỏi về quy chế đào tạo trong môi trường an toàn.", True, "Unsafe request"
        elif english_only:
            answer, refused, reason = ENGLISH_ONLY_NOTICE, True, "Unsupported language (Vietnamese only)"
        elif gpa_result is not None:
            answer = gpa_result.answer
            confidence = 1.0
            lexical_coverage = 1.0
            grounding_layer = "calculator"
            confidence_tier = "A"
            verified_date = "2026-12-24"
            review_deadline = "2027-12-31"
            source_url = "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767"
            source_urls = [source_url]
            references = [
                Reference(
                    rid="TT-08-2021-BGDDT",
                    reg_title="Thông tư số 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học (Công cụ tính GPA xác định)",
                    aid="Điều 10",
                    art_heading="Đánh giá kết quả học tập theo tín chỉ (Thang điểm 10 & quy đổi thang điểm 4)",
                    clause_ids=["1", "2"],
                    excerpt=(
                        "Điểm trung bình học kỳ và điểm trung bình tích lũy được tính theo trung bình cộng có trọng số số tín chỉ của các học phần "
                        "(thang điểm 10 và quy đổi thang điểm 4: A = 4,0 từ 8,5; B = 3,0 từ 7,0; C = 2,0 từ 5,5; D = 1,0 từ 4,0; F = 0,0 dưới 4,0).\n"
                        "Nguồn văn bản: https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767"
                    ),
                    confidence_tier="A",
                    verified_date=verified_date,
                    review_deadline=review_deadline,
                    valid_from="2021-05-03",
                    source_url=source_url,
                    source_urls=source_urls,
                    is_mock=False,
                    grounding_layer="tier_b",
                )
            ]
        elif overview_request(question):
            t_ret = time.perf_counter()
            answer, references, hits, confidence = answer_overview(
                overview_request(question), searcher, today_str,
            )
            retrieval_ms = (time.perf_counter() - t_ret) * 1000
            refused = not bool(references)
            reason = "Insufficient grounded context" if refused else ""
        elif question_focus(question).kind.startswith("metadata_") and not is_comparison_query(question):
            t_ret = time.perf_counter()
            answer, references, hits, confidence = answer_metadata(
                question_focus(question), searcher, today_str,
            )
            retrieval_ms = (time.perf_counter() - t_ret) * 1000
            refused = not bool(references)
            reason = "Insufficient grounded context" if refused else ""
        else:
            t_ret = time.perf_counter()
            scenario = is_attendance_training_scenario(question)
            comparison = is_comparison_query(question)
            version_comparison = is_version_comparison_query(question)
            subjects = comparison_subjects(question) if comparison and not version_comparison else ()
            historical = version_comparison or is_historical_query(question, ref_year=today_date.year)
            retrieval_question = expand_retrieval_query(comparison_topic(question) if comparison else question)
            is_follow_up = is_contextual_follow_up(question)
            # Coverage can only rerank clauses present in this bounded pool.
            # Eligibility thresholds can rank below the first 12 BM25 hits
            # when generic "conditions/receive" wording favours other rules.
            # Keep recall separate from the unchanged evidence/refusal gates.
            retrieval_limit = max(self.config.top_k, 20)

            def retrieve(query):
                return searcher.rerank_by_coverage(
                    query,
                    searcher.search(
                        query, retrieval_limit, today_str, include_expired=historical,
                    ),
                    ref_date=None if historical else today_str,
                )

            # Always try the current subject first. A discourse prefix such as
            # "Thế còn học phí?" must not force a previous, unrelated topic in.
            hits = retrieve(retrieval_question)
            citation_only_doc_pair = None
            if pure_doc_lookup and pure_doc_codes:
                primary_id_hits = [
                    h for h in hits
                    if searcher._doc_code_matches_chunk(pure_doc_codes, h.chunk, rid_only=True)
                ]
                if primary_id_hits:
                    # Strictly prioritize the exact target document in its natural article order (Điều 1 / Mục 1 first).
                    hits = sorted(primary_id_hits, key=lambda h: (h.chunk.rid, h.chunk.seq))
                else:
                    citing_hits = [
                        h for h in hits
                        if searcher._doc_code_matches_chunk(pure_doc_codes, h.chunk, rid_only=False)
                    ]
                    if citing_hits:
                        citation_only_doc_pair = _build_citation_only_doc_pair(
                            question, pure_doc_codes, citing_hits, knowledge=self.knowledge,
                        )
                        hits = citing_hits
            if subjects:
                # Give both sides their own bounded retrieval allowance;
                # combined-query ranking can otherwise omit the shorter side.
                by_id = {(hit.chunk.rid, hit.chunk.cid): hit for hit in hits}
                for subject in subjects:
                    for hit in retrieve(expand_retrieval_query(subject)):
                        by_id.setdefault((hit.chunk.rid, hit.chunk.cid), hit)
                hits = list(by_id.values())
            dependent = is_context_dependent(question)
            # A connective alone does not license borrowing evidence for an
            # unsupported new subject ("Thế còn wifi?"). Only an actual
            # reference/ellipsis needs its antecedent to resolve the query.
            if use_context and is_follow_up and dependent:
                context_q, root = self.session.contextualize(
                    session_id, retrieval_question, limit=self.config.max_history,
                )
                if context_q != retrieval_question:
                    root_ascii = strip_accents(normalize(root).lower())
                    q_ascii_fu = strip_accents(normalize(question).lower())
                    tuition_facet_re = re.search(
                        r"\b(?:han\s+(?:nop|dong)|thoi\s+han|lich\s+(?:thu|dong)|cach\s+(?:dong|nop)|(?:dong|nop)\s+(?:o\s+dau|qua\s+dau)|cong\s+(?:nop|dong))\b",
                        q_ascii_fu,
                    )
                    tuition_facet_evidence_re = (
                        r"\b(?:han\s+(?:nop|dong)|thoi\s+han|thoi\s+gian\s+thu|lich\s+thu|dot\s+\d|thanh\s+toan|sv\.dhhp|cong\s+thong\s+tin)\b"
                    )
                    context_hits = [hit for hit in retrieve(context_q) if searcher.has_root_topic(root, hit)]
                    if "hoc phi" in root_ascii and tuition_facet_re:
                        context_hits = [
                            h for h in context_hits
                            if re.search(tuition_facet_evidence_re, strip_accents(f"{h.chunk.art_heading} {h.chunk.text}").lower())
                        ]
                    if context_hits and searcher.has_specific_evidence(context_q, context_hits):
                        hits, retrieval_question = context_hits, context_q
                        context_used = True
                        context_question, context_root = context_q, root
                    elif "hoc phi" in root_ascii and tuition_facet_re:
                        # Previous turn scoped tuition by a specific major ("Học phí ngành CNTT 2026-2027")
                        # and the follow-up asks a universal tuition administrative facet ("Còn hạn nộp thì sao?"):
                        # resolve against the school-wide tuition root so TB 3465 / TB 4382 can match cleanly.
                        yr_m = re.search(r"\b20\d{2}(?:[-–]20\d{2})?\b", root)
                        broad_root = f"Học phí {yr_m.group(0)}" if yr_m else "Học phí"
                        broad_q = f"{broad_root} | {retrieval_question}"
                        broad_hits = [
                            hit for hit in retrieve(broad_q)
                            if searcher.has_root_topic(broad_root, hit)
                            and re.search(tuition_facet_evidence_re, strip_accents(f"{hit.chunk.art_heading} {hit.chunk.text}").lower())
                        ]
                        if broad_hits and searcher.has_specific_evidence(broad_q, broad_hits):
                            hits, retrieval_question = broad_hits, broad_q
                            context_used = True
                            context_question, context_root = broad_q, broad_root
            # Generic "conditions" can match any regulation. Without a usable
            # antecedent, never answer a reference-only question from such hits.
            if dependent and not context_used:
                hits = []
            # "Nếu ... thì sao?" names its own condition but may ask how it
            # affects the previous answer. Use the earlier topic only when one
            # clause of that same article also states the new condition; the
            # history never supplies evidence the clause itself lacks.
            if (use_context and not dependent and not comparison and not scenario
                    and is_conditional_follow_up(question)):
                previous = self.session.latest_grounded_turn(session_id)
                if previous:
                    def same_article(hit):
                        return (hit.chunk.rid, hit.chunk.aid) == (previous["rid"], previous["article_id"])

                    linked = [
                        hit for hit in retrieve(f"{previous['question']} | {retrieval_question}")
                        if same_article(hit) and searcher.has_specific_evidence(retrieval_question, [hit])
                    ]
                    if linked:
                        hits, context_used = linked, True
                        context_question = f"{previous['question']} | {question}"
                        context_root = previous["question"]
                    else:
                        unlinked = previous
            if historical and not comparison:
                # When the student explicitly asks for the old rule, an
                # expired source is the intended evidence, not a fallback.
                expired = [hit for hit in hits if hit.chunk.valid_until]
                hits = expired + [hit for hit in hits if not hit.chunk.valid_until]
            # Query-time fallback is local to this response; the encoder stays
            # available for a later retry. Do not use raw BM25 as cosine confidence.
            using_semantic = any(hit.vec != 0 for hit in hits)
            lexical_coverage = searcher.lexical_coverage(question_focus(retrieval_question).topic, hits)
            confidence = min(1.0, hits[0].score) if using_semantic and hits else lexical_coverage
            floor = self.config.semantic_floor if using_semantic else self.config.lexical_coverage_floor
            # Scenario expansion deliberately adds the regulation vocabulary
            # needed to retrieve both attendance and training-score evidence.
            if scenario and not using_semantic:
                floor = min(floor, 0.30)
            if is_follow_up and context_used and not using_semantic:
                # The pronouns in a short follow-up are intentionally not in
                # the document; its earlier turn supplies the actual topic.
                floor = min(floor, 0.40)
            def has_joint_grounded_hit(q_str: str, candidate_hits: list, sem_active: bool, lex_fl: float) -> bool:
                topic_cov = question_focus(q_str).topic
                for cand in candidate_hits:
                    if not searcher.has_specific_evidence(q_str, [cand]):
                        continue
                    if (sem_active and cand.vec > 0 and min(1.0, cand.score) >= self.config.semantic_floor) or (
                        searcher.lexical_coverage(topic_cov, cand) >= lex_fl
                    ):
                        return True
                return False

            specific_evidence = searcher.has_specific_evidence(retrieval_question, hits)
            if specific_evidence and not scenario and not comparison:
                eff_lex_floor = floor if not using_semantic else self.config.lexical_coverage_floor
                if not has_joint_grounded_hit(retrieval_question, hits, using_semantic, eff_lex_floor):
                    specific_evidence = False
            if comparison and not version_comparison:
                selected = self.generator.select_comparison_evidence(question, hits)
                # A comparison is supported only when *each* requested side is
                # grounded. Pool-wide max coverage cannot establish that.
                specific_evidence = bool(selected)
                lexical_coverage = min((
                    searcher.lexical_coverage(subject, hit)
                    for subject, hit in zip(subjects, selected)
                ), default=0.0)
                confidence = min((
                    min(1.0, hit.score) if hit.vec != 0
                    else searcher.lexical_coverage(subject, hit)
                    for subject, hit in zip(subjects, selected)
                ), default=0.0)
                floor = 0.0  # Per-side lexical/semantic floors were checked above.
            compound_advisory_skipped = False
            compound_answer_pair = None
            if (not hits or confidence < floor or not specific_evidence) and not comparison and not dependent and not scenario:
                # 1. Retry after stripping purely illustrative '(ví dụ ...)' parentheticals.
                stripped_q = strip_illustrative_parentheticals(question)
                if stripped_q and stripped_q != question:
                    s_ret_q = expand_retrieval_query(stripped_q)
                    s_hits = retrieve(s_ret_q)
                    s_sem = any(h.vec != 0 for h in s_hits)
                    s_cov = searcher.lexical_coverage(question_focus(s_ret_q).topic, s_hits)
                    s_conf = min(1.0, s_hits[0].score) if s_sem and s_hits else s_cov
                    s_floor = self.config.semantic_floor if s_sem else self.config.lexical_coverage_floor
                    s_spec = searcher.has_specific_evidence(s_ret_q, s_hits)
                    if s_spec and not has_joint_grounded_hit(s_ret_q, s_hits, s_sem, self.config.lexical_coverage_floor):
                        s_spec = False
                    if s_hits and s_conf >= s_floor and s_spec:
                        hits, retrieval_question = s_hits, s_ret_q
                        using_semantic, lexical_coverage, confidence, floor, specific_evidence = (
                            s_sem, s_cov, s_conf, s_floor, s_spec,
                        )
                        question_for_gen = stripped_q

            if (
                citation_only_doc_pair is None
                and (is_multi_part_compound or not hits or confidence < floor or not specific_evidence)
                and not comparison
                and not dependent
                and not scenario
            ):
                # 2. Compound decomposition: evaluate each factual sub-question independently (Official Tier A -> Tier B -> Mock Tier A).
                sub_qs = early_compound_subs or split_compound_questions(question)
                if len(sub_qs) >= 2:
                    factual_subs = [sq for sq in sub_qs if not is_advisory_clause(sq)]
                    advisory_subs = [sq for sq in sub_qs if is_advisory_clause(sq)]
                    if factual_subs:
                        sub_answers, sub_refs, sub_hits_all = [], [], []
                        seen_ans, seen_ref, seen_hit = set(), set(), set()
                        sub_confs, sub_covs = [], []
                        ungrounded_subs: list[str] = []
                        any_sem = False
                        any_official_matched = False

                        def _merge_ref(ref: Reference) -> None:
                            key = (ref.rid, ref.aid)
                            if key not in seen_ref:
                                seen_ref[key] = ref
                                sub_refs.append(ref)
                            else:
                                existing = seen_ref[key]
                                for cid in (ref.clause_ids or []):
                                    if cid not in existing.clause_ids:
                                        existing.clause_ids.append(cid)

                        def _append_tier_a_sub(sq_label: str, sq_ans: str, sq_refs: list[Reference], sq_hits: list, sq_sem: bool, sq_conf: float, sq_cov: float) -> None:
                            nonlocal any_sem, any_official_matched
                            any_sem = any_sem or sq_sem
                            if any(not is_mock_regulation(r.rid) for r in sq_refs):
                                any_official_matched = True
                            sub_confs.append(sq_conf)
                            sub_covs.append(sq_cov)
                            verdict = _qd2079_score_verdict(sq_label, sq_refs)
                            block_parts = [verdict] if verdict else []
                            for para in sq_ans.split("\n\n"):
                                p_clean = para.strip()
                                if p_clean and p_clean not in seen_ans:
                                    seen_ans.add(p_clean)
                                    block_parts.append(p_clean)
                            if block_parts:
                                sub_answers.append("\n\n".join(block_parts))
                            for ref in sq_refs:
                                _merge_ref(ref)
                            for h in sq_hits[:4]:
                                h_key = (h.chunk.rid, h.chunk.cid)
                                if h_key not in seen_hit:
                                    seen_hit.add(h_key)
                                    sub_hits_all.append(h)

                        seen_ref = {}
                        for sq in factual_subs:
                            sq_matched = False
                            # 0a. Deterministic GPA calculation/guide for GPA sub-clauses in compound asks
                            sq_gpa = try_calculate_gpa(sq) or try_gpa_guide(sq)
                            if sq_gpa is not None:
                                gpa_ref = Reference(
                                    rid="TT-08-2021-BGDDT",
                                    reg_title="Thông tư số 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học (Công cụ tính GPA xác định)",
                                    aid="Điều 10",
                                    art_heading="Đánh giá kết quả học tập theo tín chỉ (Thang điểm 10 & quy đổi thang điểm 4)",
                                    clause_ids=["1", "2"],
                                    excerpt=(
                                        "Điểm trung bình học kỳ và điểm trung bình tích lũy được tính theo trung bình cộng có trọng số số tín chỉ của các học phần "
                                        "(thang điểm 10 và quy đổi thang điểm 4: A = 4,0 từ 8,5; B = 3,0 từ 7,0; C = 2,0 từ 5,5; D = 1,0 từ 4,0; F = 0,0 dưới 4,0).\n"
                                        "Nguồn văn bản: https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767"
                                    ),
                                    confidence_tier="A",
                                    verified_date="2026-12-24",
                                    review_deadline="2027-12-31",
                                    valid_from="2021-05-03",
                                    source_url="https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767",
                                    source_urls=["https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767"],
                                    is_mock=False,
                                    grounding_layer="tier_b",
                                )
                                _merge_ref(gpa_ref)
                                if sq_gpa.answer.strip() not in seen_ans:
                                    seen_ans.add(sq_gpa.answer.strip())
                                    sub_answers.append(sq_gpa.answer.strip())
                                sub_confs.append(1.0)
                                sub_covs.append(1.0)
                                any_official_matched = True
                                sq_matched = True
                                continue

                            # First try official (non-mock) Tier A directly so multi-doc official asks
                            # (e.g. QĐ 3457 tuition + TB 3465 deadline) cite each exact primary document.
                            sq_ret = expand_retrieval_query(sq)
                            sq_hits = retrieve(sq_ret)

                            # 0b. Absent doc-code disclosure per sub-question (e.g. "GPA và VBHN 5205 quy định thế nào?")
                            sq_doc_codes = searcher.extract_doc_codes(sq)
                            if sq_doc_codes and not any(
                                searcher._doc_code_matches_chunk(sq_doc_codes, h.chunk, rid_only=True)
                                for h in sq_hits
                            ):
                                citing_sq = [
                                    h for h in sq_hits
                                    if searcher._doc_code_matches_chunk(sq_doc_codes, h.chunk, rid_only=False)
                                ]
                                if citing_sq:
                                    c_ans, c_refs = _build_citation_only_doc_pair(
                                        sq, sq_doc_codes, citing_sq, knowledge=self.knowledge,
                                    )
                                    if c_ans.strip() not in seen_ans:
                                        seen_ans.add(c_ans.strip())
                                        sub_answers.append(c_ans.strip())
                                    for r in c_refs:
                                        _merge_ref(r)
                                    for h in citing_sq[:3]:
                                        h_key = (h.chunk.rid, h.chunk.cid)
                                        if h_key not in seen_hit:
                                            seen_hit.add(h_key)
                                            sub_hits_all.append(h)
                                    sub_confs.append(0.80)
                                    sub_covs.append(0.80)
                                    any_official_matched = True
                                    sq_matched = True
                                    continue

                            sq_sem = any(h.vec != 0 for h in sq_hits)
                            sq_cov = searcher.lexical_coverage(question_focus(sq_ret).topic, sq_hits)
                            sq_conf = min(1.0, sq_hits[0].score) if sq_sem and sq_hits else sq_cov
                            sq_floor = self.config.semantic_floor if sq_sem else self.config.lexical_coverage_floor
                            sq_spec = searcher.has_specific_evidence(sq_ret, sq_hits)
                            if sq_spec and not has_joint_grounded_hit(sq_ret, sq_hits, sq_sem, self.config.lexical_coverage_floor):
                                sq_spec = False
                            tier_a_candidate = None
                            if sq_hits and sq_conf >= sq_floor and sq_spec:
                                sq_ans, sq_refs = self.generator.generate(sq, sq_hits, comparison=False)
                                if sq_refs:
                                    tier_a_candidate = (sq, sq_ans, sq_refs, sq_hits, sq_sem, sq_conf, sq_cov)
                                    if all(not is_mock_regulation(r.rid) for r in sq_refs):
                                        _append_tier_a_sub(*tier_a_candidate)
                                        sq_matched = True
                            if not sq_matched and tier_b_active:
                                sq_tb = self.knowledge.match_tier_b(sq, ref_date=today_str)
                                if sq_tb.outcome == "matched" and sq_tb.entry is not None:
                                    e_tb = sq_tb.entry
                                    ref_tb = _build_tier_b_reference(e_tb)
                                    _merge_ref(ref_tb)
                                    p_clean = e_tb.answer.strip()
                                    if p_clean and p_clean not in seen_ans:
                                        seen_ans.add(p_clean)
                                        sub_answers.append(p_clean)
                                    sub_confs.append(sq_tb.score)
                                    sub_covs.append(sq_tb.score)
                                    any_official_matched = True
                                    sq_matched = True
                            if not sq_matched and tier_a_candidate is not None:
                                _append_tier_a_sub(*tier_a_candidate)
                                sq_matched = True
                            if not sq_matched:
                                ungrounded_subs.append(sq)
                        all_grounded = len(ungrounded_subs) == 0
                        # Allow transparent partial answering for clean 2-part compound asks when at least
                        # one verified official document/entry grounds one part, explicitly disclosing the missing part.
                        allow_partial = len(factual_subs) == 2 and any_official_matched
                        if sub_refs and (all_grounded or allow_partial):
                            if ungrounded_subs:
                                missing_list = "; ".join(f"“{u}”" for u in ungrounded_subs)
                                sub_answers.append(
                                    f"**Lưu ý phần chưa đủ căn cứ văn bản gốc:** Hệ thống chưa có văn bản/biểu mức chính thức cho phần câu hỏi {missing_list}, "
                                    "vì vậy chỉ trích dẫn phần nội dung đã có căn cứ ở trên và không suy đoán phần còn thiếu."
                                )
                            hits = sub_hits_all
                            using_semantic = any_sem
                            lexical_coverage = min(sub_covs)
                            confidence = min(sub_confs)
                            floor = 0.0
                            specific_evidence = True
                            compound_answer_pair = ("\n\n".join(sub_answers), sub_refs)
                            compound_advisory_skipped = bool(advisory_subs)

            retrieval_ms = (time.perf_counter() - t_ret) * 1000
            t_gen = time.perf_counter()
            if citation_only_doc_pair is not None:
                answer, references = citation_only_doc_pair
                refused = False
                reason = ""
                confidence = 0.80
                lexical_coverage = 0.80
                confidence_tier = "B"
                grounding_layer = "tier_a"
            elif compound_answer_pair is None and (not hits or confidence < floor or not specific_evidence):
                answer, refused, reason = DECLINE_MSG, True, "Insufficient grounded context"
            else:
                if compound_answer_pair is not None:
                    answer, references = compound_answer_pair
                else:
                    gen_q = question_for_gen if question_for_gen is not None else (retrieval_question if context_used else question)
                    scenario_answer = self.generator.generate_attendance_training_scenario(hits, question) if scenario else None
                    answer, references = scenario_answer or self.generator.generate(
                        gen_q, hits, comparison=comparison,
                    )
                    # LỖI 3 non-pure transparency: when the query explicitly cites a doc code
                    # (e.g. QĐ 58, QĐ 2550, VBHN 5205) whose full text is NOT stored in the archive
                    # (no rid_only match), transparently disclose missing full text & never keep Label A.
                    q_doc_codes = searcher.extract_doc_codes(question)
                    if (
                        references
                        and q_doc_codes
                        and not pure_doc_lookup
                        and not any(
                            searcher._doc_code_matches_chunk(q_doc_codes, h.chunk, rid_only=True)
                            for h in hits
                            if any(r.rid == h.chunk.rid for r in references)
                        )
                    ):
                        code_disp = ", ".join(sorted(q_doc_codes))
                        answer = (
                            f"*(Lưu ý: Kho văn bản hiện tại chưa lưu toàn văn văn bản mang số hiệu **{code_disp}**; "
                            f"thông tin dưới đây chỉ trích từ văn bản chính thức dẫn chiếu có sẵn trong kho.)*\n\n"
                            + answer
                        )
                    # LỖI 2 transparency: if the only matching Tier A period notice (TB/KH) has all
                    # schedule dates strictly before today_date (and user didn't ask historically),
                    # explicitly clarify its period rather than presenting an old term as active.
                    if (
                        references
                        and not historical
                        and not comparison
                        and not pure_doc_lookup
                        and hits
                        and all(re.search(r"/(?:tb|kh)-", ref.rid.lower()) for ref in references)
                    ):
                        primary_chunk = next((h.chunk for h in hits if h.chunk.rid == references[0].rid and h.chunk.aid == references[0].aid), hits[0].chunk)
                        sched_dates = searcher.notice_schedule_dates(answer)
                        if sched_dates and max(sched_dates) < today_date:
                            answer = (
                                f"*(Lưu ý thời hiệu kỳ học: thông báo hiện có trong kho là **{primary_chunk.rid}** — phiên bản {primary_chunk.version}, "
                                f"có mốc thời gian áp dụng đã qua tính đến ngày {_fmt_vn_date(today_str)}; chưa có thông báo mới hơn cho kỳ tiếp theo.)*\n\n"
                                + answer
                            )
                refused = not bool(references)
                reason = "Insufficient grounded context" if refused else ""
                if should_use_ai and not refused:
                    t_llm = time.perf_counter()
                    try:
                        rewritten = self.llm.rewrite(
                            question, answer, references, hits=hits,
                            mode=requested_llm_mode if llm_mode is not None else None,
                        )
                        ai_status = "on"
                        ai_provider = self.llm.last_provider
                        if _is_llm_refusal(rewritten):
                            answer = rewritten
                            refused = True
                            reason = "Insufficient grounded context"
                            references = []
                        else:
                            answer = rewritten
                    except LLMError as exc:
                        ai_status = "fallback"
                        ai_error = str(exc)
                    llm_ms = (time.perf_counter() - t_llm) * 1000
                if use_context and context_used and not refused and references:
                    previous_turn = self.session.latest_grounded_turn(session_id)
                    previous_keys = (
                        _reference_keys(previous_turn.get("references"))
                        if isinstance(previous_turn, dict) else set()
                    )
                    current_keys = _reference_keys(references)
                    if previous_keys and current_keys and current_keys <= previous_keys:
                        repeated_follow_up = True
                        if FOLLOW_UP_COMPLETE_NOTE.lower() not in answer.lower():
                            answer = f"{answer}\n\n{FOLLOW_UP_COMPLETE_NOTE}"
            generation_ms = max(0.0, (time.perf_counter() - t_gen) * 1000 - llm_ms)

        # Post-Tier-A honest partial fallback (A4): when Tier A has no full VBHN 5205
        # leave-of-absence conditions yet, transparently disclose the missing regulation
        # while directing students to the verified CTSV03 OneGate procedure (Mức B, never A).
        if (
            refused
            and tier_b_active
            and not invalid_ref_date
            and not english_only
            and not tier_b_handled
            and not tier_c_blocked
            and question
            and intent == Intent.ACADEMIC_RULES
        ):
            q_f = fold_vi(question)
            asks_leave_cond = (
                ("bao luu" in q_f or "nghi hoc tam thoi" in q_f)
                and "dieu kien" in q_f
                and not any(
                    tok in q_f
                    for tok in ("toi da", "bao nhieu hoc ky", "bao lau", "mot ky", "1 ky", "2 ky", "hai ky", "buoc thoi hoc", "hoc phi")
                )
            )
            if asks_leave_cond:
                ctsv03_entry = self.knowledge.get_tier_b_entry("TB-HPU-027")
                if ctsv03_entry is not None and ctsv03_entry.is_active_at(today_date):
                    partial_ans = (
                        "Kho văn bản hiện có chưa lưu toàn văn Văn bản hợp nhất số 5205/VBHN-ĐHHP nên hệ thống chưa thể "
                        "kết luận chi tiết các điều kiện và thời hạn tối đa được bảo lưu kết quả học tập; "
                        "bạn vui lòng đối chiếu VBHN 5205/VBHN-ĐHHP hoặc liên hệ Phòng Quản lý đào tạo (Phòng 104, Nhà A2).\n\n"
                        "Riêng về thủ tục nộp đơn khi đủ điều kiện, sinh viên thực hiện trực tuyến trên Cổng Một cửa OneGate qua "
                        "thủ tục **CTSV03 — Đơn xin nghỉ học tạm thời và bảo lưu kết quả học tập** tại "
                        "https://onegate.dhhp.edu.vn/ticket/center/1030 (tra cứu tiến độ tại https://onegate.dhhp.edu.vn/search, "
                        "nhận kết quả/tư vấn tại Trung tâm SSC Phòng 101 Nhà A7, email ssc@dhhp.edu.vn)."
                    )
                    refused = False
                    reason = ""
                    answer = partial_ans
                    confidence = 0.80
                    lexical_coverage = 0.80
                    grounding_layer = "tier_b"
                    confidence_tier = "B"
                    verified_date = ctsv03_entry.verified_date
                    review_deadline = ctsv03_entry.review_deadline
                    valid_until = ctsv03_entry.valid_until or ""
                    source_url = "https://onegate.dhhp.edu.vn/ticket/center/1030"
                    source_urls = [
                        "https://onegate.dhhp.edu.vn/ticket/center/1030",
                        "https://onegate.dhhp.edu.vn/search",
                    ]
                    is_mock_grounding = False
                    references = [
                        _build_tier_b_reference(
                            ctsv03_entry,
                            excerpt_override=partial_ans,
                            confidence_override="B",
                        )
                    ]

        if refused:
            references = []
            if grounding_layer != "expired_tier_b":
                grounding_layer = "none"
                confidence_tier = ""
        elif references and grounding_layer not in {"tier_b", "calculator"}:
            grounding_layer = "tier_a"
            for ref in references:
                if getattr(ref, "grounding_layer", "") == "tier_b":
                    continue
                mock_flag = is_mock_regulation(ref.rid)
                ref.grounding_layer = "tier_a"
                ref.is_mock = mock_flag
                ref.confidence_tier = "MOCK" if mock_flag else "A"
            is_mock_grounding = any(bool(r.is_mock) for r in references)
            if is_mock_grounding:
                confidence_tier = "MOCK"
            elif all(getattr(r, "confidence_tier", "A") == "B" for r in references):
                confidence_tier = "B"
            else:
                confidence_tier = "A"

        # Hard invariant (A3): Label A ONLY accompanies complete grounded clause answers;
        # any response admitting missing corpus detail must NEVER carry confidence_tier="A".
        if not refused and confidence_tier == "A" and _answer_admits_missing_info(answer):
            confidence_tier = "B"
            for ref in references:
                if getattr(ref, "confidence_tier", "") == "A":
                    ref.confidence_tier = "B"

        sample_reference: dict | None = None
        if refused and not invalid_ref_date and not english_only and question and intent == Intent.ACADEMIC_RULES and not tier_b_handled:
            if tier_c_blocked:
                reason = "Unverified community source (Tier C blocked)"
            else:
                sample_reference = self.knowledge.match_sample_qa_reference(question)
            if record_session:
                dq = self.knowledge.match_demand_question(question)
                self._safe_record_authoring_gap(
                    question,
                    matched_question_id=dq.question_id if dq else "",
                    category=dq.category if dq else "",
                    status="unverified_tier_c" if tier_c_blocked else "chua_co_du_lieu",
                    needed_document="Cần kiểm chứng bằng thông báo/quy chế chính thức của Trường ĐH Hải Phòng",
                )
        elif refused and not invalid_ref_date and not english_only and question and intent == Intent.ACADEMIC_RULES and not tier_c_blocked:
            sample_reference = self.knowledge.match_sample_qa_reference(question)

        open_ai_explanation: dict | None = None
        if refused and allow_open_ai and not invalid_ref_date and question and intent != Intent.TOXIC:
            t_open = time.perf_counter()
            open_mode = requested_llm_mode if requested_llm_mode in {"api", "local_qwen"} else None
            try:
                explained = self.llm.open_explain(
                    question,
                    mode=open_mode,
                    sample_reference=sample_reference,
                )
                ai_status = "open_advisory"
                ai_provider = self.llm.last_provider
                open_ai_explanation = {
                    "text": explained,
                    "provider": self.llm.last_provider,
                    "mode": self.llm.last_mode,
                    "based_on_sample_id": sample_reference["question_id"] if sample_reference else None,
                    "disclaimer": (
                        "Nội dung do AI diễn giải mở theo câu hỏi tùy biến để tham khảo, chưa được xác minh "
                        "bằng văn bản quy chế gốc của Trường Đại học Hải Phòng và không thay thế thông báo/quy chế chính thức."
                    ),
                }
            except LLMError as exc:
                ai_status = "fallback"
                ai_error = str(exc)
            llm_ms += (time.perf_counter() - t_open) * 1000

        follow_ups = (
            build_follow_ups(question, references, searcher.chunks, self._qa_index)
            if references and not refused and intent == Intent.ACADEMIC_RULES and not overview_request(question)
            else []
        )
        card = (
            overview_card(answer, references, hits, confidence)
            if overview_request(question) and not refused
            else build_card(
                answer, references, hits, confidence,
                best_suggestions(question, self._suggestion_topics) if refused else None,
                follow_ups=follow_ups,
            )
        )
        if sample_reference is not None:
            card["sample_reference"] = sample_reference
        if open_ai_explanation is not None:
            card["open_ai_explanation"] = open_ai_explanation
        if repeated_follow_up and card.get("verdict_segments"):
            last_segment = card["verdict_segments"][-1]
            if last_segment.get("text") == FOLLOW_UP_COMPLETE_NOTE:
                last_segment["cites"] = []
        active_provider = (
            "tier_b_verified"
            if grounding_layer == "tier_b"
            else ("bm25" if hits and not using_semantic else searcher.provider)
        )
        top_hits = [
            {
                "rid": hit.chunk.rid,
                "aid": hit.chunk.aid,
                "art_heading": hit.chunk.art_heading,
                "clause_ids": list(hit.chunk.clause_ids),
                "score": round(float(hit.score), 4),
                "bm25": round(float(hit.bm25), 4),
                "vec": round(float(hit.vec), 4),
            }
            for hit in hits[:3]
        ]
        timing = {
            "total_ms": (time.perf_counter() - started) * 1000,
            "retrieval_ms": retrieval_ms,
            "generation_ms": generation_ms,
            "llm_ms": llm_ms,
        }
        response = Response(
            query=question, answer=answer, references=references, confidence=confidence,
            refused=refused, refusal_reason=reason, intent=intent.value, retrieved=hits,
            audio_url=None, providers={"retrieval": active_provider, "voice": "browser", "llm": ai_status},
            timing=timing, session_id=session_id,
            metadata={
                "grounded": bool(references),
                "grounding_layer": grounding_layer,
                "confidence_tier": confidence_tier or None,
                "verified_date": verified_date or None,
                "review_deadline": review_deadline or None,
                "valid_until": valid_until or None,
                "source_url": source_url or None,
                "source_urls": source_urls or None,
                "is_mock": is_mock_grounding,
                "tier_c_blocked": tier_c_blocked,
                "sample_reference": sample_reference,
                "open_ai_explanation": open_ai_explanation,
                "ai_mode": ai_status,
                "ai_error": ai_error or None,
                "llm_mode": requested_llm_mode,
                "ai_provider": ai_provider or None,
                "lexical_coverage": round(lexical_coverage, 4),
                "retrieval_provider": active_provider,
                "ref_date": today_str,
                "context_used": context_used,
                "chunks_searched": len(searcher.chunks),
                "candidates_considered": len(hits),
                "top_hits": top_hits,
            },
            card=card,
        )
        response.card["grounding_layer"] = grounding_layer
        if confidence_tier:
            response.card["confidence_tier"] = confidence_tier
        if verified_date:
            response.card["verified_date"] = verified_date
        if review_deadline:
            response.card["review_deadline"] = review_deadline
        if valid_until:
            response.card["valid_until"] = valid_until
        if source_url:
            response.card["source_url"] = source_url
        if source_urls:
            response.card["source_urls"] = source_urls
        response.card["is_mock"] = is_mock_grounding
        if references and not refused:
            # Saved with the card so a restored answer shows how it was worded.
            response.card["answer_mode"] = ai_status
            if compound_advisory_skipped:
                response.card["notes"] = [{
                    "icon": "scope",
                    "text": "Quy chế hiện hành chỉ quy định điều kiện và thủ tục học vụ nêu trên, không đưa ra lời khuyên lựa chọn chủ quan giữa các phương án.",
                }, *response.card.get("notes", [])][:5]
            if unlinked and not any(
                (ref.rid, ref.aid) == (unlinked["rid"], unlinked["article_id"]) for ref in references
            ):
                # State plainly that the two questions were not connected.
                response.card["notes"] = [{
                    "icon": "scope",
                    "text": (
                        "HocVu trả lời riêng cho câu hỏi này và chưa tìm thấy điều khoản nối nó với "
                        f"câu hỏi trước (“{unlinked['question'][:160]}”). Nếu bạn muốn hỏi về mối liên hệ, "
                        "hãy nêu cả hai nội dung trong cùng một câu."
                    ),
                }, *response.card.get("notes", [])][:5]
        if record_session and not refused and references and intent == Intent.ACADEMIC_RULES:
            self.session.add_turn(
                session_id, question, answer, intent.value, references[0].aid, references[0].rid,
                context_question=context_question, context_root=context_root,
                response=response.to_dict(),
            )
        elif record_session and question:
            # The student must find every exchange again after a reload, but a
            # greeting or refusal is display-only and never becomes context.
            self.session.add_display_turn(
                session_id, question, answer, intent.value, response=response.to_dict(),
            )
        # Also discard non-recorded replies if deletion completed during
        # retrieval or generation.
        if record_session:
            self.ensure_session_open(session_id)
        return response

    def health_document_count(self, ttl_seconds: float = 5.0) -> int:
        # Read purely from the in-memory searcher snapshot via the short _swap_lock so
        # /api/health never blocks behind slow document uploads/OCR or hits disk/DB.
        with self._get_swap_lock():
            chunks = self.searcher.chunks
        return len({chunk.rid for chunk in chunks})

    def suggestion_topics(self) -> list[dict]:
        return self._suggestion_topics

    def list_documents(self) -> list[dict]:
        self._refresh_corpus()
        with self._corpus_lock:
            return self._list_documents()

    def _list_documents(self) -> list[dict]:
        docs = {}
        chunk_counts = {}
        for chunk in self.searcher.chunks:
            chunk_counts[chunk.rid] = chunk_counts.get(chunk.rid, 0) + 1
            rid_is_mock = is_mock_regulation(chunk.rid)
            docs.setdefault(chunk.rid, {
                "rid": chunk.rid, "title": chunk.reg_title, "version": chunk.version,
                "valid_from": chunk.valid_from, "valid_until": chunk.valid_until,
                "kind": "demo" if rid_is_mock else "official",
                "is_mock": rid_is_mock,
            })
        for rid, doc in docs.items():
            doc["chunk_count"] = chunk_counts.get(rid, 0)
        for item in self.documents.list():
            docs[item["rid"]] = {
                **item, "kind": "uploaded", "is_mock": False,
                "version": f"Quyết định {item['decision_number']}" if item.get("decision_number") else "Tải lên",
                "valid_from": item.get("document_date") or item["uploaded_at"][:10],
                "valid_until": None, "chunk_count": chunk_counts.get(item["rid"], 0),
            }
        return list(docs.values())

    def add_document(self, filename: str, content: bytes, use_ocr: bool = False, metadata: dict | None = None) -> dict:
        return self.add_documents([{
            "filename": filename, "content": content, "use_ocr": use_ocr, "metadata": metadata,
        }])["items"][0]

    def add_documents(self, uploads: list[dict]) -> dict:
        with self._corpus_lock, rollback_index(self.documents, INDEX_JSON):
            with self.documents.adding_many(uploads) as items:
                stats, searcher = build_index(self.config, return_searcher=True)
            with self._get_swap_lock():
                self.searcher = searcher
                self._indexed_revision = getattr(self.documents, "revision", None)
        return {"items": items, "index": stats}

    def remove_document(self, item_id: str) -> None:
        self.remove_documents([item_id])

    def remove_documents(self, item_ids: list[str]) -> dict:
        with self._corpus_lock, rollback_index(self.documents, INDEX_JSON):
            with self.documents.removing_many(item_ids) as result:
                stats, searcher = build_index(self.config, return_searcher=True)
            with self._get_swap_lock():
                self.searcher = searcher
                self._indexed_revision = getattr(self.documents, "revision", None)
        return {**result, "index": stats}

    def update_document_date(self, item_id: str, document_date: str) -> dict:
        with self._corpus_lock, rollback_index(self.documents, INDEX_JSON):
            with self.documents.change_date(item_id, document_date) as item:
                _, searcher = build_index(self.config, return_searcher=True)
            with self._get_swap_lock():
                self.searcher = searcher
                self._indexed_revision = getattr(self.documents, "revision", None)
        return item

    def document_text(self, item_id: str) -> dict:
        self._refresh_corpus()
        with self._corpus_lock:
            result = self.documents.get_text(item_id)
            item = next((entry for entry in self.documents.list() if entry["id"] == item_id), None)
            result["chunk_count"] = sum(1 for chunk in self.searcher.chunks if item and chunk.rid == item["rid"])
            return result

    def rebuild_index(self) -> dict:
        with self._corpus_lock:
            with rollback_index(self.documents, INDEX_JSON), writing(self.documents):
                result, searcher = build_index(self.config, return_searcher=True)
            with self._get_swap_lock():
                self.searcher = searcher
                self._indexed_revision = getattr(self.documents, "revision", None)
        return result

    def storage_status(self) -> dict:
        self._refresh_corpus()
        return {
            "backend": storage_backend(),
            "persistent": getattr(self.documents, "durable", False),
            "document_revision": getattr(self.documents, "revision", None),
        }

    def backup_storage(self) -> dict:
        from .storage_transfer import backup_local, backup_persistent
        with self._corpus_lock:
            if getattr(self.documents, "durable", False):
                result = backup_persistent(self.documents)
            else:
                result = backup_local(SESSION_DB.parent)
        # Do not expose filesystem paths or the private backup's object key.
        return {
            "filename": Path(result["path"]).name,
            "documents": result["documents"], "turns": result["turns"],
            "persistent_copy": bool(result.get("backup_key")),
        }

    def list_sources(self) -> list[dict]:
        return [chunk.to_dict() for chunk in self.searcher.chunks]

    def system_overview(self) -> dict:
        """Public, non-sensitive architecture and corpus statistics for transparency."""
        self._refresh_corpus()
        with self._corpus_lock:
            searcher = self.searcher
            chunks = list(searcher.chunks)
            docs = self._list_documents()
        today_dt = date.today()
        corpus_categories = self._corpus_categories
        articles_by_rid: dict[str, set[str]] = {}
        for chunk in chunks:
            articles_by_rid.setdefault(chunk.rid, set()).add(chunk.aid)
        public_docs = []
        category_counts: dict[str, dict[str, int]] = {}
        active_docs = 0
        expired_docs = 0
        total_articles = 0
        for doc in docs:
            rid = str(doc.get("rid", ""))
            valid_from = str(doc.get("valid_from") or "")
            valid_until = doc.get("valid_until")
            vu_dt = _parse_iso_date(str(valid_until)) if valid_until else None
            is_active = bool(not valid_until or (vu_dt is not None and vu_dt >= today_dt))
            if is_active:
                active_docs += 1
            else:
                expired_docs += 1
            cat = corpus_categories.get(rid) or (
                "Tài liệu tải lên" if doc.get("kind") == "uploaded" else "Quy chế khác"
            )
            chunk_count = int(doc.get("chunk_count") or 0)
            article_count = len(articles_by_rid.get(rid, set()))
            total_articles += article_count
            public_docs.append({
                "rid": rid,
                "title": str(doc.get("title", "")),
                "version": str(doc.get("version", "")),
                "category": cat,
                "valid_from": valid_from,
                "valid_until": valid_until,
                "active": is_active,
                "kind": "uploaded" if doc.get("kind") == "uploaded" else ("demo" if doc.get("is_mock") else "official"),
                "is_mock": bool(doc.get("is_mock", False)),
                "article_count": article_count,
                "chunk_count": chunk_count,
            })
            bucket = category_counts.setdefault(cat, {"documents": 0, "articles": 0, "chunks": 0})
            bucket["documents"] += 1
            bucket["articles"] += article_count
            bucket["chunks"] += chunk_count
        raw_sem_error = searcher.semantic_error
        public_sem_error = (
            None
            if not raw_sem_error
            else ("disabled" if "disabled" in raw_sem_error.lower() else "unavailable")
        )
        return {
            "corpus": {
                "total_documents": len(public_docs),
                "active_documents": active_docs,
                "expired_documents": expired_docs,
                "total_articles": total_articles,
                "total_chunks": len(chunks),
                "categories": [
                    {"category": name, **counts}
                    for name, counts in sorted(category_counts.items())
                ],
                "documents": public_docs,
            },
            "pipeline": {
                "retrieval_provider": searcher.provider,
                "semantic_enabled": bool(self.config.semantic_enabled),
                "semantic_active": bool(searcher.semantic and searcher.semantic.available),
                "semantic_error": public_sem_error,
                "embedding_model": self.config.embedding_model,
                "llm_backend": self.config.llm_backend,
                "llm_configured": self.llm.configured,
                "llm_modes": self.llm.status(probe_ollama=True),
                "top_k": self.config.top_k,
                "lexical_coverage_floor": self.config.lexical_coverage_floor,
                "semantic_floor": self.config.semantic_floor,
                "max_chunk_chars": self.config.max_chunk_chars,
                "overlap_sents": self.config.overlap_sents,
                "max_history": self.config.max_history,
                "tts_engine": "Microsoft Edge-TTS Neural + Web Speech API fallback",
                "stt_engine": "Web Speech API (vi-VN) + Academic Term Post-Processing",
            },
        }

    def evaluation_summary(self) -> dict:
        """Compute repeatable offline retrieval/refusal metrics in memory without touching user history."""
        self._refresh_corpus()
        cache_key = (self._indexed_revision, len(self.searcher.chunks), self.searcher.provider)
        if self._eval_cache and self._eval_cache[0] == cache_key:
            return self._eval_cache[1]
        with self._eval_lock:
            cache_key = (self._indexed_revision, len(self.searcher.chunks), self.searcher.provider)
            if self._eval_cache and self._eval_cache[0] == cache_key:
                return self._eval_cache[1]
            questions = build_qa(self._builtin_corpus, seed=self.config.seed)
            grounded_correct = article_correct_count = refusals_correct = 0
            article_total = 0
            in_scope_total = out_scope_total = 0
            latencies: list[float] = []
            by_category: dict[str, dict[str, int]] = {}
            for item in questions:
                t0 = time.perf_counter()
                resp = self.ask(
                    item.question,
                    session_id=f"eval-summary-{item.qid}",
                    ref_date="2026-10-20",
                    use_context=False,
                    record_session=False,
                    use_tier_b=False,
                )
                latencies.append((time.perf_counter() - t0) * 1000)
                cat_bucket = by_category.setdefault(item.category, {"total": 0, "correct": 0})
                cat_bucket["total"] += 1
                if item.should_refuse:
                    out_scope_total += 1
                    ok = bool(resp.refused)
                    refusals_correct += int(ok)
                    cat_bucket["correct"] += int(ok)
                else:
                    in_scope_total += 1
                    cited_rids = {ref.rid for ref in resp.references}
                    doc_ok = bool(cited_rids.intersection(item.source_rids)) and not resp.refused
                    grounded_correct += int(doc_ok)
                    if item.source_aids:
                        article_total += 1
                        art_ok = not resp.refused and any(
                            ref.rid in item.source_rids and ref.aid in item.source_aids
                            for ref in resp.references
                        )
                        article_correct_count += int(art_ok)
                        cat_bucket["correct"] += int(art_ok)
                    else:
                        cat_bucket["correct"] += int(doc_ok)
            summary = {
                "total": len(questions),
                "in_scope_total": in_scope_total,
                "out_of_scope_total": out_scope_total,
                "grounded_retrieval_accuracy": round(grounded_correct / max(1, in_scope_total), 4),
                "article_grounded_retrieval_accuracy": round(article_correct_count / max(1, article_total), 4),
                "article_grounded_retrieval_total": article_total,
                "out_of_scope_refusal_accuracy": round(refusals_correct / max(1, out_scope_total), 4),
                "avg_latency_ms": round(statistics.fmean(latencies), 2) if latencies else 0.0,
                "median_latency_ms": round(statistics.median(latencies), 2) if latencies else 0.0,
                "retrieval_provider": self.searcher.provider,
                "ref_date": "2026-10-20",
                "by_category": [
                    {"category": name, **counts, "accuracy": round(counts["correct"] / max(1, counts["total"]), 4)}
                    for name, counts in sorted(by_category.items())
                ],
                "notes": [
                    f"Đo tự động trên bộ kiểm thử quy chế ({len(questions)} câu hỏi có nhãn văn bản, điều và câu ngoài phạm vi).",
                    "Chỉ số đúng điều yêu cầu cùng một trích dẫn khớp đồng thời cả văn bản và điều nguồn.",
                    "Bổ sung bộ kiểm thử thực tế 217 câu hỏi chuẩn (500 bài đăng) từ cộng đồng sinhvien.dhhp.",
                ],
            }
            self._eval_cache = (cache_key, summary)
            return summary

    def history(self, session_id: str, *, owner: str | None = None) -> list[dict]:
        # max_history bounds the context window, not the visible transcript.
        return self.session.get_history(session_id, HISTORY_DISPLAY_LIMIT, owner=owner)

    def authorize_session(self, session_id: str, owner: str, *, create: bool = False):
        self.session.authorize(session_id, owner, create=create)

    def list_conversations(self, owner: str) -> list[dict]:
        return self.session.list_conversations(owner)

    def delete_history(self, session_id: str) -> int:
        return self.session.delete_history(session_id)

    def ensure_session_open(self, session_id: str):
        self.session.ensure_open(session_id)

    def history_status(self, session_id: str, *, owner: str | None = None) -> dict:
        return {"session_id": session_id, "closed": self.session.is_closed(session_id, owner=owner)}

    def knowledge_stats(self, ref_date: str | None = None) -> dict:
        """Public demand-library vs grounding-library coverage breakdown by provenance."""
        return self.knowledge.coverage_summary(ref_date=ref_date or date.today().isoformat())

    def sample_qa_library(
        self,
        *,
        query: str = "",
        category: str = "ALL",
        provenance: str = "ALL",
        origin: str = "ALL",
        page: int = 1,
        page_size: int = 24,
    ) -> dict:
        """Browse the parallel 500-question sample QA library alongside regulation documents."""
        return self.knowledge.sample_qa_library(
            query=query,
            category=category,
            provenance=provenance,
            origin=origin,
            page=page,
            page_size=page_size,
        )

    def authoring_queue(
        self,
        *,
        provenance: str | None = None,
        include_mock_only: bool = True,
        ref_date: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> dict:
        """Return prioritized Authoring Queue (Library 1 gaps + live runtime unanswered queries)."""
        runtime_rows: list[dict] = []
        if hasattr(self.session, "list_authoring_gaps"):
            try:
                runtime_rows = self.session.list_authoring_gaps()
            except Exception:
                logger.warning("Could not load runtime authoring gaps", exc_info=True)
        return self.knowledge.authoring_queue(
            runtime_rows=runtime_rows,
            provenance_filter=provenance or None,
            include_mock_only=include_mock_only,
            ref_date=ref_date or date.today().isoformat(),
            limit=limit,
            offset=offset,
        )
