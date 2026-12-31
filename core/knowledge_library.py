"""Demand-driven dual-library knowledge architecture for HocVu AI.

Separates:
1. Library 1 — Demand Library (`library_1_demand.json`): 500 canonical student
   questions with strict provenance (`dhhp_real`, `other_university_real`,
   `synthetic`) and zero answers. `frequency` counts ONLY real HPU posts.
2. Library 2 — Grounding Library (`library_2_grounding.json`):
   - Tier A (`tier_a_regulations`): clause-split regulations with explicit
     `is_mock` metadata (`MOCK` vs `REAL`).
   - Tier B (`tier_b_compiled_answers`): verified real official answers with
     `confidence_tier` (`A` | `B` | `C`), `source_title`, `source_url`,
     `verified_date`, and `review_deadline`.
3. Bridge (`library_bridge_mapping.json`): explicit mapping from each question
   in Library 1 to Tier B / Tier A grounding + prioritized Authoring Queue.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
import json
import logging
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlsplit

from .nlp import ACADEMIC_TOKEN_ALIASES, accent_key, accented_content_tokens, fold_vi, fold_vi_tokens, has_diacritics, normalize, strip_accents
from .settings import ROOT

logger = logging.getLogger("hocvu.knowledge")

LIBRARY_1_PATH = ROOT / "data" / "library_1_demand.json"
LIBRARY_2_PATH = ROOT / "data" / "library_2_grounding.json"
BRIDGE_PATH = ROOT / "data" / "library_bridge_mapping.json"
SAMPLE_QA_500_PATH = ROOT / "data" / "library_sample_qa_500.json"

MOCK_REGULATION_RIDS: frozenset[str] = frozenset({
    "QD-DTDC-HPU-2026",
    "QD-TTTN-HPU-2026",
    "QD-HBHT-HPU-2026",
    "QD-RLSV-HPU-2026",
    "QD-DTDC-HPU-2024",
    "QD-DKHP-HPU-2026",
    "QD-CCDR-HPU-2026",
})

_NON_SPECIFIC_WORDS = frozenset({
    "đại", "học", "trường", "sinh", "viên", "quy", "định", "văn", "bản",
    "có", "không", "là", "gì", "như", "thế", "nào", "ra", "sao", "ở", "đâu",
    "khi", "bao", "giờ", "làm", "được", "thì", "và", "hoặc", "hay", "của",
    "cho", "về", "với", "trong", "tại", "theo", "từ", "đến", "cần", "phải",
    "em", "mình", "xin", "hỏi", "ạ", "dạ", "muốn", "hải", "phòng",
})
_NON_SPECIFIC_ASCII = frozenset(strip_accents(w) for w in _NON_SPECIFIC_WORDS)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SOCIAL_PROFILE_RE = re.compile(
    r"(?i)\bhttps?://(?:www\.|m\.)?(?:facebook\.com|fb\.com|zalo\.me)/(?!groups/sinhvien\.dhhp\b)[^\s,;)]+"
)
_PHONE_RE = re.compile(r"\b(?:\+?84|0)(?:[\s.-]?\d){8,10}\b")
_DOB_RE = re.compile(
    r"(?i)\b(?:ngày\s+sinh|sinh\s+ngày|sn)\s*[:=-]?\s*\d{1,2}[/-]\d{1,2}[/-](?:19|20)\d{2}\b"
)
_LONG_ID_RE = re.compile(r"\b\d{8,13}\b")
_MSSV_RE = re.compile(
    r"(?i)\b(?:mssv|msv|mã\s+sinh\s+viên|mã\s+sv|số\s+báo\s+danh|sbd|cccd|cmnd)\s*[:#=-]?\s*"
    r"[A-Za-z0-9]{2,10}(?:[./-][A-Za-z0-9]{2,10}){0,3}\b"
)
_SEP_STUDENT_CODE_RE = re.compile(r"\b(?:SV|K\d{2})[./-][A-Za-z0-9]{2,10}(?:[./-][A-Za-z0-9]{2,10}){1,3}\b|\b\d{2}/[A-Z]{2,8}/\d{2,6}\b")
_NAME_STOP_WORDS = (
    r"mã|mssv|msv|cccd|cmnd|sđt|đt|số|email|mail|lớp|khoa|ngành|khóa|sinh|ngày|"
    r"cho|xin|muốn|hỏi|nhờ|đang|học|ở|cần"
)
_NAME_INTRO_CASED_RE = re.compile(
    r"(?i)\b(?:em\s+tên\s+là|mình\s+tên\s+là|tôi\s+tên\s+là|tên\s+em\s+là|tên\s+mình\s+là|"
    r"họ\s+và\s+tên\s*[:=-]?|em\s+là|mình\s+là)\s+"
    r"(?:[A-ZÀ-ỸĐ][a-zà-ỹđ]+(?:\s+[A-ZÀ-ỸĐ][a-zà-ỹđ]+){1,4})"
)
_NAME_INTRO_LOWER_RE = re.compile(
    rf"(?i)\b(?:em\s+tên\s+là|mình\s+tên\s+là|tôi\s+tên\s+là|tên\s+em\s+là|tên\s+mình\s+là|họ\s+và\s+tên\s*[:=-]?)\s+"
    rf"(?!{_NAME_STOP_WORDS}\b)[a-zà-ỹđ]+(?:\s+(?!{_NAME_STOP_WORDS}\b)[a-zà-ỹđ]+){{1,3}}"
)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def safe_http_url(url: str | None) -> str:
    """Allow only well-formed http(s) URLs without embedded credentials."""
    candidate = (url or "").strip()
    if not candidate:
        return ""
    parts = urlsplit(candidate)
    if parts.scheme not in {"http", "https"} or not parts.netloc or parts.username or parts.password:
        return ""
    return candidate


def is_mock_regulation(rid: str) -> bool:
    """Return True when a regulation ID belongs to the bundled MOCK corpus."""
    return (rid or "").strip() in MOCK_REGULATION_RIDS


def redact_student_pii(text: str) -> str:
    """Strip personal identifiers (name intros, DOB, MSSV/CCCD, phone, email, social URLs) before logging."""
    cleaned = normalize(text or "").strip()
    cleaned = _SOCIAL_PROFILE_RE.sub("[LIÊN_KẾT_CÁ_NHÂN_ĐÃ_ẨN]", cleaned)
    cleaned = _EMAIL_RE.sub("[EMAIL_ĐÃ_ẨN]", cleaned)
    cleaned = _DOB_RE.sub("[NGÀY_SINH_ĐÃ_ẨN]", cleaned)
    cleaned = _MSSV_RE.sub("[MÃ_ĐỊNH_DANH_ĐÃ_ẨN]", cleaned)
    cleaned = _SEP_STUDENT_CODE_RE.sub("[MÃ_ĐỊNH_DANH_ĐÃ_ẨN]", cleaned)
    cleaned = _PHONE_RE.sub("[SĐT_ĐÃ_ẨN]", cleaned)
    cleaned = _LONG_ID_RE.sub("[MÃ_SỐ_ĐÃ_ẨN]", cleaned)
    cleaned = _NAME_INTRO_CASED_RE.sub("[HỌ_TÊN_ĐÃ_ẨN]", cleaned)
    cleaned = _NAME_INTRO_LOWER_RE.sub("[HỌ_TÊN_ĐÃ_ẨN]", cleaned)
    return cleaned


def _norm_question_key(text: str, *, keep_accents: bool = True) -> str:
    norm = normalize(text or "").lower()
    if not keep_accents:
        norm = strip_accents(norm)
    words = re.findall(r"\w+", norm)
    return " ".join(words)


def _specific_forms(text: str, *, use_accents: bool) -> set[str]:
    tokens = accented_content_tokens(text)
    forms: set[str] = set()
    for tok in tokens:
        if tok.isdigit():
            continue
        if use_accents and has_diacritics(tok):
            if tok not in _NON_SPECIFIC_WORDS:
                forms.add(f"a:{accent_key(tok)}")
        else:
            asc = strip_accents(tok)
            if asc not in _NON_SPECIFIC_ASCII:
                forms.add(f"s:{asc}")
    return forms


def _parse_iso_date(val: str | None) -> date | None:
    if not isinstance(val, str) or not _ISO_DATE_RE.fullmatch(val):
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


def validate_iso_date_str(val: str | None) -> str | None:
    """Validate an optional strict YYYY-MM-DD calendar date at API/engine boundaries."""
    if val is None:
        return None
    if not isinstance(val, str):
        raise ValueError("Ngày tra cứu ref_date phải có định dạng hợp lệ YYYY-MM-DD.")
    trimmed = val.strip()
    if not trimmed:
        return None
    if _parse_iso_date(trimmed) is None:
        raise ValueError("Ngày tra cứu ref_date phải có định dạng hợp lệ YYYY-MM-DD.")
    return trimmed


@dataclass
class DemandQuestion:
    question_id: str
    category: str
    canonical_question: str
    frequency: int
    provenance: str
    first_seen: str | None = None
    last_seen: str | None = None
    source_links: list[str] = field(default_factory=list)
    comment_sources: list[str] = field(default_factory=list)
    comment_count_max: int | None = None
    external_sources: list[str] = field(default_factory=list)
    external_source_type: str | None = None
    generated_basis: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> DemandQuestion:
        return cls(
            question_id=d["question_id"],
            category=d["category"],
            canonical_question=d["canonical_question"],
            frequency=int(d.get("frequency", 0)),
            provenance=d["provenance"],
            first_seen=d.get("first_seen"),
            last_seen=d.get("last_seen"),
            source_links=list(d.get("source_links") or []),
            comment_sources=list(d.get("comment_sources") or []),
            comment_count_max=d.get("comment_count_max"),
            external_sources=list(d.get("external_sources") or []),
            external_source_type=d.get("external_source_type"),
            generated_basis=d.get("generated_basis"),
        )


@dataclass
class TierBCompiledEntry:
    entry_id: str
    category: str
    canonical_target: str
    match_questions: list[str]
    required_anchor_groups: list[list[str]]
    forbidden_terms: list[str]
    answer: str
    confidence_tier: str          # "A" | "B" | "C"
    source_title: str
    source_url: str
    source_published_date: str
    verified_date: str
    review_deadline: str
    valid_from: str = ""
    valid_until: str | None = None
    sources: list[dict[str, str]] = field(default_factory=list)
    source_urls: list[str] = field(default_factory=list)
    is_mock: bool = False
    status: str = "verified"      # "verified" | "qua_han_ra_soat" | "qua_han_hieu_luc" | "unverified_community"
    statutory_clause: str = ""
    notes: str = ""
    folded_text: str = ""         # internal symmetric folded text (never displayed)
    folded_questions: list[str] = field(default_factory=list)

    def effective_expiry_date(self) -> str:
        """Return the earliest applicable expiry/review cutoff date (ISO YYYY-MM-DD)."""
        dates = [d for d in (self.valid_until, self.review_deadline) if d]
        return min(dates) if dates else ""

    def is_expired_at(self, at_date: date | str | None) -> bool:
        if self.status in {"qua_han_ra_soat", "qua_han_hieu_luc"}:
            return True
        parsed_at = at_date if isinstance(at_date, date) else _parse_iso_date(at_date)
        # Fail-closed: an unparseable or missing reference date never bypasses expiry checks.
        if parsed_at is None:
            return True
        if self.valid_until:
            vu = _parse_iso_date(self.valid_until)
            if vu is None or parsed_at > vu:
                return True
        if self.review_deadline:
            dl = _parse_iso_date(self.review_deadline)
            if dl is None or parsed_at > dl:
                return True
        return False

    def is_active_at(self, at_date: date | str | None) -> bool:
        """Return True iff the entry is both effective (valid_from <= at_date) and not expired."""
        parsed_at = at_date if isinstance(at_date, date) else _parse_iso_date(at_date)
        if parsed_at is None:
            return False
        if self.valid_from:
            vf = _parse_iso_date(self.valid_from)
            if vf is None or parsed_at < vf:
                return False
        return not self.is_expired_at(parsed_at)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> TierBCompiledEntry:
        raw_sources = []
        for s in d.get("sources") or ():
            sd = dict(s)
            sd["url"] = safe_http_url(sd.get("url"))
            if sd["url"]:
                raw_sources.append(sd)
        primary_url = safe_http_url(d.get("source_url"))
        candidate_urls = list(d.get("source_urls") or [])
        if not candidate_urls and raw_sources:
            candidate_urls = [s["url"] for s in raw_sources]
        if not candidate_urls and primary_url:
            candidate_urls = [primary_url]
        dedup_urls: list[str] = []
        for u in candidate_urls:
            clean_u = safe_http_url(u)
            if clean_u and clean_u not in dedup_urls:
                dedup_urls.append(clean_u)
        if not primary_url and dedup_urls:
            primary_url = dedup_urls[0]
        match_qs = list(d.get("match_questions") or [])
        canonical = d["canonical_target"]
        folded_qs = list(d.get("folded_questions") or [])
        if not folded_qs:
            folded_qs = [fold_vi(q) for q in [canonical, *match_qs] if q]
        folded_txt = str(d.get("folded_text") or "")
        if not folded_txt:
            folded_txt = fold_vi(
                f"{d['entry_id']} {canonical} {' '.join(match_qs)} {d['source_title']} {d.get('statutory_clause', '')} {d['answer']}"
            )
        return cls(
            entry_id=d["entry_id"],
            category=d["category"],
            canonical_target=canonical,
            match_questions=match_qs,
            required_anchor_groups=[list(g) for g in (d.get("required_anchor_groups") or [])],
            forbidden_terms=list(d.get("forbidden_terms") or []),
            answer=d["answer"],
            confidence_tier=d["confidence_tier"],
            source_title=d["source_title"],
            source_url=primary_url,
            source_published_date=d.get("source_published_date", ""),
            verified_date=d["verified_date"],
            review_deadline=d["review_deadline"],
            valid_from=d.get("valid_from", d.get("source_published_date", "")),
            valid_until=d.get("valid_until"),
            sources=raw_sources,
            source_urls=dedup_urls,
            is_mock=bool(d.get("is_mock", False)),
            status=d.get("status", "verified"),
            statutory_clause=d.get("statutory_clause", ""),
            notes=d.get("notes", ""),
            folded_text=folded_txt,
            folded_questions=folded_qs,
        )


@dataclass
class TierBMatchResult:
    outcome: str                  # "matched" | "expired" | "blocked_tier_c" | "none"
    entry: TierBCompiledEntry | None = None
    score: float = 0.0
    matched_exact: bool = False


class KnowledgeLibrary:
    """In-memory queryable Dual-Library + Bridge manager."""

    def __init__(
        self,
        *,
        library_1_path: Path = LIBRARY_1_PATH,
        library_2_path: Path = LIBRARY_2_PATH,
        bridge_path: Path = BRIDGE_PATH,
    ):
        self.library_1_path = Path(library_1_path)
        self.library_2_path = Path(library_2_path)
        self.bridge_path = Path(bridge_path)
        self.demand_questions: list[DemandQuestion] = []
        self.tier_b_entries: list[TierBCompiledEntry] = []
        self.tier_a_metadata: list[dict[str, Any]] = []
        self.bridge_rows: list[dict[str, Any]] = []

        self._demand_by_exact_acc: dict[str, DemandQuestion] = {}
        self._demand_by_exact_asc: dict[str, DemandQuestion] = {}
        self._tier_b_by_id: dict[str, TierBCompiledEntry] = {}
        self._tier_b_exact_acc: dict[str, TierBCompiledEntry] = {}
        self._tier_b_exact_asc: dict[str, TierBCompiledEntry] = {}
        self._tier_b_exact_folded: dict[str, TierBCompiledEntry] = {}
        self._load()

    def get_tier_b_entry(self, entry_id: str) -> TierBCompiledEntry | None:
        return self._tier_b_by_id.get((entry_id or "").strip())

    def _load(self) -> None:
        if self.library_1_path.is_file():
            raw1 = json.loads(self.library_1_path.read_text(encoding="utf-8"))
            for item in raw1.get("questions", []):
                dq = DemandQuestion.from_dict(item)
                self.demand_questions.append(dq)
                self._demand_by_exact_acc[_norm_question_key(dq.canonical_question, keep_accents=True)] = dq
                self._demand_by_exact_asc[_norm_question_key(dq.canonical_question, keep_accents=False)] = dq
        else:
            logger.warning("Demand library file missing: %s", self.library_1_path)

        if self.library_2_path.is_file():
            raw2 = json.loads(self.library_2_path.read_text(encoding="utf-8"))
            self.tier_a_metadata = list(raw2.get("tier_a_regulations", []))
            for item in raw2.get("tier_b_compiled_answers", []):
                entry = TierBCompiledEntry.from_dict(item)
                self.tier_b_entries.append(entry)
                self._tier_b_by_id[entry.entry_id] = entry
                for q_text in [entry.canonical_target, *entry.match_questions]:
                    if q_text:
                        self._tier_b_exact_acc.setdefault(_norm_question_key(q_text, keep_accents=True), entry)
                        self._tier_b_exact_asc.setdefault(_norm_question_key(q_text, keep_accents=False), entry)
                for fq in entry.folded_questions:
                    if fq:
                        self._tier_b_exact_folded.setdefault(fq, entry)
        else:
            logger.warning(
                "Grounding library file missing: %s — Tier B official verified answers are unavailable!",
                self.library_2_path,
            )

        if self.bridge_path.is_file():
            raw_b = json.loads(self.bridge_path.read_text(encoding="utf-8"))
            self.bridge_rows = list(raw_b.get("mappings", []))
        else:
            logger.warning("Bridge mapping file missing: %s", self.bridge_path)

    def match_demand_question(self, question: str) -> DemandQuestion | None:
        key_acc = _norm_question_key(question, keep_accents=True)
        if key_acc in self._demand_by_exact_acc:
            return self._demand_by_exact_acc[key_acc]
        if not has_diacritics(question):
            key_asc = _norm_question_key(question, keep_accents=False)
            return self._demand_by_exact_asc.get(key_asc)
        return None

    @staticmethod
    def _phrase_present(
        query_norm: str,
        query_ascii: str,
        query_has_accents: bool,
        phrase: str,
        query_folded: str = "",
    ) -> bool:
        p_norm = normalize(phrase).lower().strip()
        if not p_norm:
            return False
        if query_has_accents and has_diacritics(p_norm):
            return bool(re.search(rf"\b{re.escape(p_norm)}\b", query_norm))
        p_folded = fold_vi(p_norm)
        q_fold = query_folded or fold_vi(query_norm)
        if p_folded and re.search(rf"(?<!\w){re.escape(p_folded)}(?!\w)", q_fold):
            return True
        p_asc = strip_accents(p_norm)
        return bool(re.search(rf"\b{re.escape(p_asc)}\b", query_ascii))

    def _evaluate_entry_lifecycle(
        self,
        entry: TierBCompiledEntry,
        ref_date: str | None,
        *,
        score: float,
        matched_exact: bool,
    ) -> TierBMatchResult:
        if entry.confidence_tier == "C" or entry.status == "unverified_community":
            return TierBMatchResult(outcome="blocked_tier_c", entry=entry, score=score, matched_exact=matched_exact)
        if ref_date is None or (isinstance(ref_date, str) and not ref_date.strip()):
            at = date.today()
        else:
            at = _parse_iso_date(ref_date)
            if at is None:
                # Fail-closed when caller supplies an invalid date string.
                return TierBMatchResult(outcome="none")
        if entry.valid_from:
            vf = _parse_iso_date(entry.valid_from)
            if vf is None or at < vf:
                return TierBMatchResult(outcome="none")
        if entry.is_expired_at(at):
            return TierBMatchResult(outcome="expired", entry=entry, score=score, matched_exact=matched_exact)
        return TierBMatchResult(outcome="matched", entry=entry, score=score, matched_exact=matched_exact)

    def match_tier_b(
        self,
        question: str,
        ref_date: str | None = None,
        *,
        allow_exact: bool = True,
    ) -> TierBMatchResult:
        """Match a student question against Tier B compiled answers with strict relevance & expiry gates."""
        if not question or not self.tier_b_entries:
            return TierBMatchResult(outcome="none")

        raw_cased = normalize(question).strip()
        raw_norm = raw_cased.lower()
        q_has_acc = has_diacritics(raw_norm)
        q_ascii = strip_accents(raw_norm)
        q_folded = fold_vi(raw_cased)
        # Expand only explicit academic abbreviations (BHYT, KTX, GPA, VBHN, CĐR, ĐRL, TKB, GDQP, ...)
        # without injecting broad prose synonyms that could accidentally match expired Tier B notices.
        exp_parts: list[str] = []
        for raw_tok in re.findall(r"\w+", raw_norm):
            alias = ACADEMIC_TOKEN_ALIASES.get(strip_accents(raw_tok))
            if alias:
                exp_parts.append(" ".join(alias))
        q_abbrev_exp = " ".join(exp_parts)
        q_norm_match = f"{raw_norm} {q_abbrev_exp}".strip() if q_abbrev_exp else raw_norm
        q_ascii_match = strip_accents(q_norm_match)
        q_folded_match = f"{q_folded} {fold_vi(q_abbrev_exp)}".strip() if q_abbrev_exp else q_folded

        # 1. Exact canonical/variant match (disabled in paraphrase generalization tests via allow_exact=False)
        if allow_exact:
            key_acc = _norm_question_key(raw_cased, keep_accents=True)
            if key_acc in self._tier_b_exact_acc:
                return self._evaluate_entry_lifecycle(
                    self._tier_b_exact_acc[key_acc], ref_date, score=1.0, matched_exact=True,
                )
            if q_folded and q_folded in self._tier_b_exact_folded:
                return self._evaluate_entry_lifecycle(
                    self._tier_b_exact_folded[q_folded],
                    ref_date,
                    score=0.99 if q_has_acc else 0.98,
                    matched_exact=True,
                )
            if not q_has_acc:
                key_asc = _norm_question_key(raw_cased, keep_accents=False)
                if key_asc in self._tier_b_exact_asc:
                    return self._evaluate_entry_lifecycle(
                        self._tier_b_exact_asc[key_asc], ref_date, score=0.98, matched_exact=True,
                    )

        # 2. High-precision anchor + specific-term coverage paraphrase match
        q_forms = _specific_forms(raw_cased, use_accents=q_has_acc)
        if not q_forms:
            return TierBMatchResult(outcome="none")

        # Extract any uppercase credential/exam codes in query to prevent cross-credential confusion
        query_codes: set[str] = set()
        if not raw_cased.isupper():
            for tok in re.findall(r"\b[A-ZĐ][A-Z0-9Đ]{2,}\b", raw_cased):
                low_tok = tok.lower()
                if low_tok not in {"pdf", "otp", "sms", "atm", "ubnd", "hpu", "dhhp", "đhhp", "vbhn"}:
                    query_codes.add(low_tok)

        query_years = set(re.findall(r"\b(20\d{2})\b", raw_norm))
        best_entry: TierBCompiledEntry | None = None
        best_score = 0.0

        for entry in self.tier_b_entries:
            # Forbidden term check (also catches abbreviated forms like KTX -> ký túc xá)
            if any(self._phrase_present(q_norm_match, q_ascii_match, q_has_acc, ft, q_folded_match) for ft in entry.forbidden_terms):
                continue

            # Explicit year check (e.g., query asks specifically about 2024 on a 2026 notice)
            entry_blob = f"{entry.canonical_target} {' '.join(entry.match_questions)} {entry.answer}".lower()
            entry_folded = entry.folded_text or fold_vi(entry_blob)
            if len(query_years) == 1:
                yr = next(iter(query_years))
                if yr not in entry_folded:
                    continue

            # Uppercase credential code check (also accept known academic abbreviation expansions)
            if query_codes:
                codes_ok = True
                for c in query_codes:
                    c_asc = strip_accents(c)
                    c_folded = fold_vi(c)
                    exp = ACADEMIC_TOKEN_ALIASES.get(c_asc)
                    exp_folded = fold_vi(" ".join(exp)) if exp else ""
                    if not (
                        re.search(rf"\b{re.escape(c)}\b", entry_blob)
                        or (c_folded and re.search(rf"(?<!\w){re.escape(c_folded)}(?!\w)", entry_folded))
                        or (exp_folded and exp_folded in entry_folded)
                    ):
                        codes_ok = False
                        break
                if not codes_ok:
                    continue

            # Every required anchor OR-group must match (recognizing expanded academic abbreviations)
            if not entry.required_anchor_groups:
                continue
            anchors_ok = True
            for group in entry.required_anchor_groups:
                if not any(self._phrase_present(q_norm_match, q_ascii_match, q_has_acc, phrase, q_folded_match) for phrase in group):
                    anchors_ok = False
                    break
            if not anchors_ok:
                continue

            # Compute specific-term coverage against closest target variant AND compiled answer evidence
            ans_forms = _specific_forms(entry.answer, use_accents=q_has_acc)
            variant_peak = 0.0
            for variant in [entry.canonical_target, *entry.match_questions]:
                v_forms = _specific_forms(variant, use_accents=q_has_acc)
                if not v_forms:
                    continue
                q_cov_var = len(q_forms & v_forms) / len(q_forms)
                q_cov_ans = len(q_forms & (v_forms | ans_forms)) / len(q_forms)
                v_cov = len(q_forms & v_forms) / len(v_forms)
                # Require strong support of the student's specific query terms in the entry's verified answer
                # plus substantive overlap with the entry's question frame so unrelated sub-topics don't slip in.
                cand_score = 0.0
                if q_cov_var >= 0.65 and v_cov >= 0.45:
                    cand_score = 0.65 * q_cov_var + 0.35 * v_cov
                if q_cov_ans >= 0.68 and q_cov_var >= 0.35 and v_cov >= 0.28:
                    ans_blended = 0.65 * (0.90 * q_cov_ans) + 0.35 * max(v_cov, q_cov_var)
                    if ans_blended > cand_score:
                        cand_score = ans_blended
                if cand_score > 0 and q_has_acc:
                    # Small tie-break bonus for exact accented match
                    cand_score = min(0.97, cand_score + 0.01)
                if cand_score > variant_peak:
                    variant_peak = cand_score

            if variant_peak > best_score:
                best_score = variant_peak
                best_entry = entry

        if best_entry is not None and best_score >= 0.64:
            return self._evaluate_entry_lifecycle(
                best_entry, ref_date, score=round(min(0.97, best_score), 4), matched_exact=False,
            )
        return TierBMatchResult(outcome="none")

    def coverage_summary(self, ref_date: str | None = None) -> dict[str, Any]:
        """Compute coverage strictly separated by provenance (`dhhp_real` never mixed with others)."""
        effective_ref = validate_iso_date_str(ref_date) or date.today().isoformat()
        by_prov: dict[str, dict[str, Any]] = {}
        entry_by_id = {e.entry_id: e for e in self.tier_b_entries}
        at = _parse_iso_date(effective_ref)

        for row in self.bridge_rows:
            prov = row["provenance"]
            freq = int(row.get("frequency", 0)) if prov == "dhhp_real" else 0
            bucket = by_prov.setdefault(prov, {
                "provenance": prov,
                "questions_total": 0,
                "hpu_real_posts_total": 0,
                "grounded_tier_b_real_questions": 0,
                "grounded_tier_b_real_posts": 0,
                "grounded_tier_a_real_questions": 0,
                "grounded_tier_a_real_posts": 0,
                "grounded_tier_a_mock_only_questions": 0,
                "grounded_tier_a_mock_only_posts": 0,
                "total_answered_two_tier_questions": 0,
                "total_answered_two_tier_posts": 0,
                "expired_review_questions": 0,
                "expired_review_posts": 0,
                "unverified_tier_c_questions": 0,
                "unverified_tier_c_posts": 0,
                "chua_co_du_lieu_questions": 0,
                "chua_co_du_lieu_posts": 0,
            })
            bucket["questions_total"] += 1
            bucket["hpu_real_posts_total"] += freq

            tb_ids = row.get("tier_b_entry_ids") or []
            ta_cites = row.get("tier_a_citations") or []
            active_tb = False
            expired_tb = False
            tier_c_only = False

            for eid in tb_ids:
                ent = entry_by_id.get(eid)
                if not ent:
                    continue
                if ent.confidence_tier == "C" or ent.status == "unverified_community":
                    tier_c_only = True
                    continue
                vf = _parse_iso_date(ent.valid_from)
                if at and vf and at < vf:
                    continue
                if ent.is_expired_at(at):
                    expired_tb = True
                else:
                    active_tb = True

            if active_tb:
                bucket["grounded_tier_b_real_questions"] += 1
                bucket["grounded_tier_b_real_posts"] += freq
                bucket["total_answered_two_tier_questions"] += 1
                bucket["total_answered_two_tier_posts"] += freq
            elif expired_tb:
                bucket["expired_review_questions"] += 1
                bucket["expired_review_posts"] += freq
            elif ta_cites:
                ta_is_mock = all(bool(c.get("is_mock", False)) for c in ta_cites)
                if ta_is_mock:
                    bucket["grounded_tier_a_mock_only_questions"] += 1
                    bucket["grounded_tier_a_mock_only_posts"] += freq
                else:
                    bucket["grounded_tier_a_real_questions"] += 1
                    bucket["grounded_tier_a_real_posts"] += freq
                bucket["total_answered_two_tier_questions"] += 1
                bucket["total_answered_two_tier_posts"] += freq
            elif tier_c_only:
                bucket["unverified_tier_c_questions"] += 1
                bucket["unverified_tier_c_posts"] += freq
            else:
                bucket["chua_co_du_lieu_questions"] += 1
                bucket["chua_co_du_lieu_posts"] += freq

        for b in by_prov.values():
            qt = max(1, b["questions_total"])
            pt = b["hpu_real_posts_total"]
            b["tier_b_real_question_rate"] = round(b["grounded_tier_b_real_questions"] / qt, 4)
            b["two_tier_question_rate"] = round(b["total_answered_two_tier_questions"] / qt, 4)
            if pt > 0:
                b["tier_b_real_post_rate"] = round(b["grounded_tier_b_real_posts"] / pt, 4)
                b["two_tier_post_rate"] = round(b["total_answered_two_tier_posts"] / pt, 4)
            else:
                b["tier_b_real_post_rate"] = None
                b["two_tier_post_rate"] = None

        dhhp_bucket = by_prov.get("dhhp_real", {})
        other_q = by_prov.get("other_university_real", {}).get("questions_total", 0)
        synth_q = by_prov.get("synthetic", {}).get("questions_total", 0)
        tier_a_mock_count = sum(1 for r in self.tier_a_metadata if r.get("is_mock"))
        tier_a_real_count = len(self.tier_a_metadata) - tier_a_mock_count
        tier_a_note = (
            f"Tầng A gồm {tier_a_real_count} văn bản chính thức của Trường ĐH Hải Phòng (0 văn bản [MOCK])."
            if tier_a_mock_count == 0
            else f"Tầng A hiện có {tier_a_real_count} văn bản chính thức và {tier_a_mock_count} văn bản [MOCK], tách riêng khỏi Tầng B nguồn thật."
        )
        return {
            "ref_date": effective_ref,
            "measurement_note": (
                f"Tần suất (hpu_real_posts_total = {dhhp_bucket.get('hpu_real_posts_total', 0)}) chỉ tính trên "
                f"{dhhp_bucket.get('questions_total', 0)} câu hỏi thật của sinh viên ĐH Hải Phòng (dhhp_real). "
                f"{other_q} câu hỏi trường khác (other_university_real) và {synth_q} câu tự sinh (synthetic) có "
                f"frequency = 0, tách biệt hoàn toàn. {tier_a_note}"
            ),
            "total_canonical_questions": len(self.demand_questions),
            "tier_b_entries_total": len(self.tier_b_entries),
            "tier_a_regulations_total": len(self.tier_a_metadata),
            "headline_dhhp_real": dhhp_bucket,
            "by_provenance": by_prov,
        }

    def authoring_queue(
        self,
        *,
        runtime_rows: list[dict[str, Any]] | None = None,
        provenance_filter: str | None = None,
        include_mock_only: bool = True,
        ref_date: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return prioritized Authoring Queue combining ungrounded Library 1 items + runtime student queries."""
        effective_ref = validate_iso_date_str(ref_date) or date.today().isoformat()
        runtime_by_qid: dict[str, dict[str, Any]] = {}
        standalone_runtime: list[dict[str, Any]] = []
        for r in runtime_rows or []:
            mqid = r.get("matched_question_id") or ""
            if mqid:
                hits_inc = int(r.get("runtime_hits", 1))
                last_at = r.get("last_asked_at") or ""
                if mqid in runtime_by_qid:
                    runtime_by_qid[mqid]["runtime_hits"] = int(runtime_by_qid[mqid]["runtime_hits"]) + hits_inc
                    if last_at > (runtime_by_qid[mqid].get("last_asked_at") or ""):
                        runtime_by_qid[mqid]["last_asked_at"] = last_at
                else:
                    runtime_by_qid[mqid] = {**r, "runtime_hits": hits_inc}
            else:
                standalone_runtime.append(r)

        entry_by_id = {e.entry_id: e for e in self.tier_b_entries}
        at = _parse_iso_date(effective_ref)
        queue_items: list[dict[str, Any]] = []

        for row in self.bridge_rows:
            prov = row["provenance"]
            if provenance_filter and prov != provenance_filter:
                continue
            tb_ids = row.get("tier_b_entry_ids") or []
            ta_cites = row.get("tier_a_citations") or []
            status = "chua_co_du_lieu"
            active_tb = False
            for eid in tb_ids:
                ent = entry_by_id.get(eid)
                if not ent:
                    continue
                if ent.confidence_tier == "C" or ent.status == "unverified_community":
                    status = "unverified_tier_c"
                    continue
                vf = _parse_iso_date(ent.valid_from)
                if at and vf and at < vf:
                    continue
                if ent.is_expired_at(at):
                    status = "qua_han_ra_soat"
                else:
                    active_tb = True
            if active_tb:
                continue
            if status == "chua_co_du_lieu" and ta_cites:
                ta_is_mock = all(bool(c.get("is_mock", False)) for c in ta_cites)
                if not ta_is_mock:
                    continue
                if not include_mock_only:
                    continue
                status = "grounded_tier_a_mock"

            qid = row["question_id"]
            rt = runtime_by_qid.get(qid)
            freq = int(row.get("frequency", 0)) if prov == "dhhp_real" else 0
            rt_hits = int(rt["runtime_hits"]) if rt else 0
            queue_items.append({
                "question_id": qid,
                "category": row["category"],
                "question": row["canonical_question"],
                "provenance": prov,
                "frequency": freq,
                "runtime_hits": rt_hits,
                "status": status,
                "needed_document": row.get("needed_document") or "Văn bản/thông báo chính thức của Trường Đại học Hải Phòng",
                "source_links_count": len(row.get("source_links") or []),
                "last_asked_at": rt.get("last_asked_at") if rt else row.get("last_seen"),
            })

        if not provenance_filter or provenance_filter == "runtime_live":
            for idx, r in enumerate(standalone_runtime, 1):
                queue_items.append({
                    "question_id": f"RT-{idx:04d}",
                    "category": r.get("category") or "Câu hỏi phát sinh trực tiếp",
                    "question": r["sanitized_question"],
                    "provenance": "runtime_live",
                    "frequency": 0,
                    "runtime_hits": int(r.get("runtime_hits", 1)),
                    "status": r.get("status") or "chua_co_du_lieu",
                    "needed_document": r.get("needed_document") or "Cần rà soát bổ sung thông báo/quy chế chính thức của ĐHHP",
                    "source_links_count": 0,
                    "last_asked_at": r.get("last_asked_at"),
                })

        prov_rank = {"dhhp_real": 0, "runtime_live": 1, "other_university_real": 2, "synthetic": 3}
        status_rank = {"qua_han_ra_soat": 0, "chua_co_du_lieu": 1, "unverified_tier_c": 2, "grounded_tier_a_mock": 3}
        queue_items.sort(key=lambda it: (
            prov_rank.get(it["provenance"], 9),
            -it["frequency"],
            -it["runtime_hits"],
            status_rank.get(it["status"], 9),
            it["question_id"],
        ))

        dhhp_gaps = [it for it in queue_items if it["provenance"] == "dhhp_real"]
        non_dhhp = [it for it in queue_items if it["provenance"] in {"other_university_real", "synthetic"}]
        safe_offset = max(0, int(offset))
        sliced_items = (
            queue_items[safe_offset: safe_offset + max(1, int(limit))]
            if limit is not None
            else queue_items[safe_offset:]
        )
        return {
            "ref_date": effective_ref,
            "total_queue_items": len(queue_items),
            "offset": safe_offset,
            "limit": limit,
            "returned_items": len(sliced_items),
            "queue_composition_note": (
                "Tổng mục trong tệp hàng chờ gồm: (1) câu hỏi thật ĐHHP chưa có nguồn chính thức (chua_co_du_lieu + "
                "qua_han_ra_soat + unverified_tier_c), (2) câu hỏi thật ĐHHP đang dùng tạm quy chế [MOCK] chờ thay bằng "
                "văn bản thật (grounded_tier_a_mock), và (3) câu hỏi mở rộng từ trường khác / tổng hợp (frequency = 0)."
            ),
            "dhhp_real_ungrounded_questions": sum(1 for it in dhhp_gaps if it["status"] != "grounded_tier_a_mock"),
            "dhhp_real_ungrounded_posts": sum(it["frequency"] for it in dhhp_gaps if it["status"] != "grounded_tier_a_mock"),
            "dhhp_real_white_gap_questions": sum(1 for it in dhhp_gaps if it["status"] == "chua_co_du_lieu"),
            "dhhp_real_white_gap_posts": sum(it["frequency"] for it in dhhp_gaps if it["status"] == "chua_co_du_lieu"),
            "dhhp_real_expired_or_tier_c_questions": sum(
                1 for it in dhhp_gaps if it["status"] in {"qua_han_ra_soat", "unverified_tier_c"}
            ),
            "dhhp_real_expired_or_tier_c_posts": sum(
                it["frequency"] for it in dhhp_gaps if it["status"] in {"qua_han_ra_soat", "unverified_tier_c"}
            ),
            "dhhp_real_mock_only_questions": sum(1 for it in dhhp_gaps if it["status"] == "grounded_tier_a_mock"),
            "dhhp_real_mock_only_posts": sum(it["frequency"] for it in dhhp_gaps if it["status"] == "grounded_tier_a_mock"),
            "non_dhhp_zero_freq_questions": len(non_dhhp),
            "runtime_live_questions": len(standalone_runtime),
            "items": sliced_items,
        }

    def _load_sample_qa_payload(self) -> dict:
        cached = getattr(self, "_sample_qa_cache", None)
        if cached is not None:
            return cached
        path = getattr(self, "sample_qa_path", SAMPLE_QA_500_PATH)
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = {"summary": {"total_questions": 0, "by_origin": {}, "by_provenance": {}, "by_category": []}, "items": []}
        else:
            data = {"summary": {"total_questions": 0, "by_origin": {}, "by_provenance": {}, "by_category": []}, "items": []}
        self._sample_qa_cache = data
        return data

    def sample_qa_count(self) -> int:
        return len(self._load_sample_qa_payload().get("items") or [])

    def _sample_qa_index(self) -> tuple[dict[str, dict], dict[str, dict], list[tuple[dict, frozenset[str]]]]:
        cached = getattr(self, "_sample_qa_lookup_cache", None)
        if cached is not None:
            return cached
        payload = self._load_sample_qa_payload()
        by_acc: dict[str, dict] = {}
        by_asc: dict[str, dict] = {}
        tokenized: list[tuple[dict, frozenset[str]]] = []
        stop = frozenset({
            "la", "va", "cua", "cac", "co", "duoc", "cho", "trong", "de", "voi", "mot", "nhung",
            "nay", "khi", "tai", "se", "do", "khong", "ve", "nhu", "theo", "tu", "neu", "da",
            "thi", "den", "hoac", "cung", "hay", "phai", "dang", "nen", "nao", "ma", "con",
            "bao", "nhieu", "may", "gi", "sao", "the", "sinh", "vien", "truong", "hoc", "hoi",
            "toi", "ban", "em", "minh", "nha", "nhe", "a", "o", "dau", "can", "lam", "ra", "bi",
            "dhhp", "hpu", "hai", "phong", "dai", "muon", "xin", "bai", "thu", "tuc", "quy",
            "dinh", "thong", "tin", "cach", "mat", "lau",
        })
        for it in payload.get("items") or []:
            if it.get("answer_origin") not in {"sample_draft", "expired_or_unverified"}:
                continue
            q_text = str(it.get("question") or "").strip()
            if not q_text or not str(it.get("sample_answer") or "").strip():
                continue
            by_acc.setdefault(_norm_question_key(q_text, keep_accents=True), it)
            fq = str(it.get("folded_question") or "") or fold_vi(q_text)
            if fq:
                by_asc.setdefault(fq, it)
            by_asc.setdefault(_norm_question_key(q_text, keep_accents=False), it)
            toks = frozenset(w for w in fold_vi_tokens(fq) if len(w) >= 2 and w not in stop)
            if len(toks) >= 2:
                tokenized.append((it, toks))
        result = (by_acc, by_asc, tokenized)
        self._sample_qa_lookup_cache = result
        return result

    @staticmethod
    def _format_sample_reference(item: dict) -> dict[str, Any]:
        safe_urls = []
        for u in item.get("source_urls") or []:
            cleaned = safe_http_url(u)
            if cleaned and cleaned not in safe_urls:
                safe_urls.append(cleaned)
        return {
            "question_id": str(item.get("question_id") or ""),
            "question": str(item.get("question") or ""),
            "category": str(item.get("category") or ""),
            "provenance": str(item.get("provenance") or ""),
            "answer_origin": str(item.get("answer_origin") or "sample_draft"),
            "confidence_tier": str(item.get("confidence_tier") or "SAMPLE"),
            "sample_answer": str(item.get("sample_answer") or ""),
            "office_contact": str(item.get("office_contact") or ""),
            "source_urls": safe_urls,
            "needed_document": str(item.get("needed_document") or ""),
            "disclaimer": (
                "Chưa có văn bản quy chế gốc chính thức để kết luận — nội dung dưới đây "
                "là gợi ý tham khảo (chờ xác minh) từ Thư viện 500 câu hỏi mẫu."
            ),
        }

    def match_sample_qa_reference(self, question: str) -> dict[str, Any] | None:
        """Find a closely matching sample-draft reference from the 500-QA library for refused queries.

        Strictly separated from verified Tier A / Tier B grounding: never turns a refusal
        into an official grounded answer, and uses conservative thresholds so off-topic
        chitchat or adversarial queries do not receive unrelated sample drafts.
        """
        raw = (question or "").strip()
        if not raw:
            return None
        by_acc, by_asc, tokenized = self._sample_qa_index()
        key_acc = _norm_question_key(raw, keep_accents=True)
        if key_acc in by_acc:
            return self._format_sample_reference(by_acc[key_acc])
        q_folded = fold_vi(raw)
        if q_folded in by_asc:
            return self._format_sample_reference(by_asc[q_folded])
        key_asc = _norm_question_key(raw, keep_accents=False)
        if key_asc in by_asc:
            return self._format_sample_reference(by_asc[key_asc])

        stop = frozenset({
            "la", "va", "cua", "cac", "co", "duoc", "cho", "trong", "de", "voi", "mot", "nhung",
            "nay", "khi", "tai", "se", "do", "khong", "ve", "nhu", "theo", "tu", "neu", "da",
            "thi", "den", "hoac", "cung", "hay", "phai", "dang", "nen", "nao", "ma", "con",
            "bao", "nhieu", "may", "gi", "sao", "the", "sinh", "vien", "truong", "hoc", "hoi",
            "toi", "ban", "em", "minh", "nha", "nhe", "a", "o", "dau", "can", "lam", "ra", "bi",
            "dhhp", "hpu", "hai", "phong", "dai", "muon", "xin", "bai", "thu", "tuc", "quy",
            "dinh", "thong", "tin", "cach", "mat", "lau",
        })
        q_ascii = q_folded
        q_toks = frozenset(w for w in fold_vi_tokens(q_folded) if len(w) >= 2 and w not in stop)
        # Strict fuzzy gate: short/broad freeform refused queries (e.g. "Phúc khảo bài thi",
        # "KTX đăng ký thế nào?") must refuse cleanly rather than attaching loose/off-topic sample drafts.
        if len(q_toks) < 5:
            return None

        # High-specificity domain anchors: prevent cross-topic sample suggestions
        # (e.g. "phúc khảo bài thi" must NEVER suggest Q0244 "thi chuẩn đầu ra ... phúc khảo"
        # or "thi năng khiếu"; KTX asks must NEVER attach loose generic drafts).
        domain_concepts = (
            ("phuc khao", "phuc tra"),
            ("nang khieu",),
            ("xet tuyen", "tuyen sinh"),
            ("tieng anh", "ielts", "toeic", "vstep"),
            ("hoc bong", "hbkkht"),
            ("ky tuc xa", "ktx"),
            ("bao luu",),
            ("chuyen nganh", "song nganh"),
            ("hoc phi",),
            ("bao hiem", "bhyt"),
            ("tot nghiep", "khoa luan", "do an"),
            ("hoc lai", "diem f", "cai thien diem"),
            ("chuan dau ra", "cdr", "chung chi"),
            ("le phi", "gia phong"),
            ("nhap hoc", "tan sinh vien"),
        )
        specialized_domains = {1, 2, 3, 4, 5, 6, 7, 12, 13, 14}
        q_domains = {
            idx for idx, phrases in enumerate(domain_concepts)
            if any(re.search(rf"\b{re.escape(p)}\b", q_ascii) for p in phrases)
        }

        min_inter = 4
        best_item: dict | None = None
        best_score = 0.0
        for it, cand_toks in tokenized:
            inter = len(q_toks & cand_toks)
            if inter < min_inter:
                continue
            cand_ascii = str(it.get("folded_question") or "") or fold_vi(str(it.get("question") or ""))
            c_domains = {
                idx for idx, phrases in enumerate(domain_concepts)
                if any(re.search(rf"\b{re.escape(p)}\b", cand_ascii) for p in phrases)
            }
            # Require shared domain when student named one, and NEVER introduce a specialized
            # sub-topic (such as CĐR/chứng chỉ, năng khiếu, tuyển sinh, học bổng, bảo lưu) not asked by the user.
            if q_domains and not (q_domains & c_domains):
                continue
            if (c_domains - q_domains) & specialized_domains:
                continue
            q_cov = inter / len(q_toks)
            c_cov = inter / len(cand_toks)
            if q_cov < 0.78 or c_cov < 0.65:
                continue
            f1 = (2.0 * q_cov * c_cov) / (q_cov + c_cov) if (q_cov + c_cov) > 0 else 0.0
            if f1 < 0.72:
                continue
            # Slight tie-break in favor of real DHHP student demand entries
            bonus = 0.02 if it.get("provenance") == "dhhp_real" else 0.0
            score = f1 + bonus
            if score > best_score:
                best_score = score
                best_item = it
        return self._format_sample_reference(best_item) if best_item is not None else None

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
        """Browse and filter the 500-question parallel Knowledge QA Library (read-only public view)."""
        payload = self._load_sample_qa_payload()
        all_items: list[dict] = list(payload.get("items") or [])
        q_folded = fold_vi(query or "")
        cat_f = (category or "ALL").strip()
        prov_f = (provenance or "ALL").strip()
        orig_f = (origin or "ALL").strip()

        filtered: list[dict] = []
        for it in all_items:
            if cat_f and cat_f != "ALL" and it.get("category") != cat_f:
                continue
            if prov_f and prov_f != "ALL" and it.get("provenance") != prov_f:
                continue
            if orig_f and orig_f != "ALL" and it.get("answer_origin") != orig_f:
                continue
            if q_folded:
                hay = str(it.get("folded_text") or "") or fold_vi(
                    f"{it.get('question_id', '')} {it.get('question', '')} "
                    f"{it.get('sample_answer', '')} {it.get('category', '')} "
                    f"{it.get('office_contact', '')} {it.get('needed_document', '')}"
                )
                if q_folded not in hay:
                    hay_words = set(hay.split())
                    if not all(tok in hay_words or tok in hay for tok in q_folded.split()):
                        continue
            filtered.append(it)

        safe_size = max(1, min(int(page_size), 100))
        total_filtered = len(filtered)
        total_pages = max(1, (total_filtered + safe_size - 1) // safe_size)
        safe_page = max(1, min(int(page), total_pages))
        start = (safe_page - 1) * safe_size
        # Never expose internal folded_* index fields in public display payloads.
        page_items = [
            {k: v for k, v in it.items() if k not in {"folded_text", "folded_question"}}
            for it in filtered[start: start + safe_size]
        ]

        return {
            "library_name": payload.get("library_name", "Thư viện 500 câu hỏi & câu trả lời mẫu"),
            "description": payload.get("description", ""),
            "grounding_policy": payload.get("grounding_policy", ""),
            "summary": payload.get("summary") or {
                "total_questions": len(all_items),
                "by_origin": {},
                "by_provenance": {},
                "by_category": [],
            },
            "page": safe_page,
            "page_size": safe_size,
            "total_filtered": total_filtered,
            "total_pages": total_pages,
            "items": page_items,
        }
