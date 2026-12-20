"""Structured presentation data for grounded answer cards.

This module only packages evidence already selected by the retrieval pipeline;
it never creates a new institutional claim.
"""
from __future__ import annotations

import re
from collections import defaultdict

from .corpus import build_corpus, build_qa
from .models import Reference, RankedChunk
from .nlp import content_tokens


TOPIC_LABELS = {
    "factual": "Quy định học vụ",
    "conditional": "Điều kiện áp dụng",
    "comparison": "So sánh quy định",
}


def build_suggestion_topics(seed: int) -> list[dict]:
    """Return only in-scope, answerable questions from the bundled QA set."""
    grouped: dict[str, list[str]] = defaultdict(list)
    for item in build_qa(build_corpus(seed=seed), seed=seed):
        if not item.should_refuse:
            grouped[item.category].append(item.question)
    return [
        {"topic": TOPIC_LABELS.get(category, category), "questions": sorted(set(questions))[:6]}
        for category, questions in sorted(grouped.items())
        if questions
    ]


def build_qa_index(seed: int) -> list[dict]:
    """Index in-scope QA pairs by source regulation and article for grounded follow-ups."""
    return [
        {
            "question": item.question,
            "rids": set(item.source_rids),
            "aids": set(item.source_aids),
            "key": " ".join(content_tokens(item.question)),
        }
        for item in build_qa(build_corpus(seed=seed), seed=seed)
        if not item.should_refuse and item.source_rids
    ]


def build_follow_ups(
    question: str,
    references: list[Reference],
    chunks: list,
    qa_index: list[dict],
    limit: int = 3,
) -> list[str]:
    """Return grounded follow-up questions strictly tied to the cited regulation/article."""
    if not references or limit <= 0:
        return []
    question_key = " ".join(content_tokens(question))
    cited_rids = {ref.rid for ref in references if ref.rid}
    cited_pairs = {(ref.rid, ref.aid) for ref in references if ref.rid and ref.aid}
    cited_clauses = {
        (ref.rid, ref.aid, cid)
        for ref in references for cid in (ref.clause_ids or ())
        if ref.rid and ref.aid
    }
    suggestions: list[str] = []
    seen_keys = {question_key}

    # 1. Grounded questions from the exact same article, then the same regulation.
    ranked_qa = []
    for entry in qa_index:
        if entry["key"] in seen_keys:
            continue
        if not (entry["rids"] & cited_rids):
            continue
        same_article = any((rid, aid) in cited_pairs for rid in entry["rids"] for aid in entry["aids"])
        ranked_qa.append((0 if same_article else 1, entry["question"], entry["key"]))
    ranked_qa.sort(key=lambda row: (row[0], row[1]))
    for _, text, key in ranked_qa:
        if key not in seen_keys:
            suggestions.append(text)
            seen_keys.add(key)
            if len(suggestions) >= limit:
                return suggestions

    # 2. If the cited article has uncited sibling clauses (e.g. uploaded PDFs),
    # offer a grounded contextual elaboration prompt.
    has_uncited_sibling = any(
        (chunk.rid, chunk.aid) in cited_pairs
        and any((chunk.rid, chunk.aid, cid) not in cited_clauses for cid in (chunk.clause_ids or ()))
        for chunk in chunks
    )
    if has_uncited_sibling and len(suggestions) < limit:
        prompt = "Còn điều kiện nào khác?"
        key = " ".join(content_tokens(prompt))
        if key not in seen_keys:
            suggestions.append(prompt)
            seen_keys.add(key)
    return suggestions[:limit]


def best_suggestions(question: str, topics: list[dict], limit: int = 3) -> list[str]:
    query_terms = set(content_tokens(question))
    question_key = " ".join(content_tokens(question))
    candidates = [
        candidate for topic in topics for candidate in topic["questions"]
        if " ".join(content_tokens(candidate)) != question_key
    ]
    scored = sorted(
        candidates,
        key=lambda candidate: (-len(query_terms.intersection(content_tokens(candidate))), candidate),
    )
    return scored[:limit]


def _source_chunks(references: list[Reference], hits: list[RankedChunk]):
    chunks = []
    for reference in references:
        match = next(
            (hit.chunk for hit in hits if hit.chunk.rid == reference.rid and hit.chunk.aid == reference.aid),
            None,
        )
        chunks.append(match)
    return chunks


def _display_date(value: str) -> str:
    parts = value.split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else value


def build_notes(references: list[Reference], hits: list[RankedChunk]) -> list[dict]:
    """Extract compact, source-derived context for the answer card."""
    notes: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for ref in references:
        if getattr(ref, "grounding_layer", "") == "tier_b":
            tier = getattr(ref, "confidence_tier", "B")
            tier_desc = (
                "Mức tin cậy A — Văn bản pháp quy có Điều/Khoản"
                if tier == "A"
                else f"Mức tin cậy {tier} — Thông báo/hướng dẫn chính thức của Trường"
            )
            if ("tier", tier_desc) not in seen:
                notes.append({"icon": "document", "text": tier_desc})
                seen.add(("tier", tier_desc))
            v_date = getattr(ref, "verified_date", "")
            r_dl = getattr(ref, "review_deadline", "")
            if v_date and ("verified", v_date) not in seen:
                dl_txt = f" · Hạn rà soát: {_display_date(r_dl)}" if r_dl else ""
                notes.append({"icon": "calendar", "text": f"Kiểm chứng nguồn ngày {_display_date(v_date)}{dl_txt}"})
                seen.add(("verified", v_date))
        elif getattr(ref, "is_mock", False) and ("mock_warn", "mock") not in seen:
            notes.append({
                "icon": "scope",
                "text": "Nguồn quy chế mô phỏng [MOCK] phục vụ kiểm thử kiến trúc điều khoản — chờ thay thế bằng văn bản chính thức của Trường ĐH Hải Phòng.",
            })
            seen.add(("mock_warn", "mock"))
    for chunk in _source_chunks(references, hits):
        if not chunk:
            continue
        if chunk.valid_from and ("effective", chunk.valid_from) not in seen:
            notes.append({"icon": "calendar", "text": f"Hiệu lực từ {_display_date(chunk.valid_from)}"})
            seen.add(("effective", chunk.valid_from))
        if chunk.version and ("version", chunk.version) not in seen:
            notes.append({"icon": "document", "text": f"Phiên bản: {chunk.version}"})
            seen.add(("version", chunk.version))
        for sentence in re.split(r"(?<=[.!?])\s+", chunk.text):
            if "áp dụng cho" in sentence.lower():
                key = ("scope", sentence)
                if key not in seen:
                    notes.append({"icon": "scope", "text": sentence.strip()})
                    seen.add(key)
                break
        for sentence in re.split(r"(?<=[.!?])\s+", chunk.text):
            if "thay thế" in sentence.lower():
                key = ("replacement", sentence)
                if key not in seen:
                    notes.append({"icon": "replace", "text": sentence.strip()})
                    seen.add(key)
                break
    return notes[:5]


def build_grounding(references: list[Reference], normalized_score: float) -> dict:
    source_count = len(references)
    level = 0 if not source_count else 2 if source_count == 1 else 3 if source_count == 2 else 4
    if source_count and normalized_score > 0.7:
        level = min(5, level + 1)
    label = "mạnh" if level >= 4 else "trung bình" if level == 3 else "yếu"
    return {"level": level, "label": label, "source_count": source_count}


def build_card(
    answer: str,
    references: list[Reference],
    hits: list[RankedChunk],
    normalized_score: float,
    suggestions: list[str] | None = None,
    follow_ups: list[str] | None = None,
) -> dict:
    paragraphs = [paragraph.strip() for paragraph in answer.split("\n\n") if paragraph.strip()]
    # Stage 1 mapping: generator output preserves selected chunk order. For
    # explanatory scenario paragraphs, the same deterministic order remains
    # preferable to an ungrounded semantic guess.
    verdict_segments = [
        {"text": paragraph, "cites": [min(index + 1, len(references))] if references else []}
        for index, paragraph in enumerate(paragraphs)
    ]
    card = {
        "verdict_segments": verdict_segments,
        "grounding": build_grounding(references, normalized_score),
        "notes": build_notes(references, hits),
        "suggestions": suggestions or [],
    }
    if follow_ups:
        card["follow_ups"] = follow_ups
    return card
