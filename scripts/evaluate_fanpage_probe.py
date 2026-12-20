"""Đánh giá thực nghiệm HocVu AI trên 217 câu hỏi chuẩn hóa (500 bài đăng công khai)
từ nhóm Facebook sinhvien.dhhp, đối chiếu đồng thời theo phân nhóm chủ đề và theo
nhãn vàng điều khoản (gold_citations) do người chấm kiểm tra thủ công tới cấp Khoản.

Cách chạy:
    python scripts/evaluate_fanpage_probe.py --out data/results/fanpage_probe_result.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT_OF_SCOPE_CATEGORIES = {
    "Tuyển sinh & nhập học",
    "Học phí",
    "Giấy tờ, hành chính & tài khoản sinh viên",
    "Ký túc xá & đời sống",
    "Quân sự (GDQP-AN)",
}


def wilson_ci_95(k: int, n: int) -> dict[str, float]:
    """Compute exact 95% Wilson score confidence interval for binomial proportion k/n."""
    if n <= 0:
        return {"point": 0.0, "low": 0.0, "high": 0.0}
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n) / denom
    return {
        "point": round(p, 4),
        "low": round(max(0.0, center - half), 4),
        "high": round(min(1.0, center + half), 4),
    }


def run_probe(*, semantic: bool = False, ref_date: str = "2026-10-20") -> dict:
    data_dir = Path(tempfile.mkdtemp(prefix="hocvu-fanpage-"))
    os.environ.update({
        "HV_DATA_DIR": str(data_dir),
        "HV_STORAGE_BACKEND": "local",
        "HV_LLM": "local",
        "HV_SEMANTIC": "1" if semantic else "0",
    })
    try:
        from core.corpus import build_corpus
        from core.engine import HocVuEngine
        from core.searcher import HybridSearcher
        from core.settings import AppConfig
        from core.splitter import split_regulation

        dataset_path = ROOT / "data" / "fanpage_sinhvien_dhhp.json"
        dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
        items = dataset["items"]

        config = AppConfig(semantic_enabled=semantic)
        corpus = build_corpus(seed=config.seed)
        chunks = [
            chunk
            for reg in corpus
            for chunk in split_regulation(reg, config.max_chunk_chars, config.overlap_sents)
        ]
        searcher = HybridSearcher(config)
        searcher.build(chunks)
        engine = HocVuEngine(config, searcher, enable_tier_b=False)

        answered_items = []
        by_category: dict[str, dict] = {}
        latencies_ms: list[float] = []

        gold_q_total = 0
        gold_p_total = 0
        gold_answered_q = 0
        gold_answered_p = 0
        gold_article_exact_q = 0
        gold_article_exact_p = 0
        gold_primary_article_q = 0
        gold_clause_exact_q = 0
        gold_clause_exact_p = 0
        gold_article_strict_set_q = 0
        gold_clause_strict_set_q = 0
        total_gold_article_refs = 0
        total_gold_clause_refs = 0
        total_predicted_article_refs = 0
        matched_predicted_article_refs = 0
        total_predicted_clause_refs = 0
        matched_predicted_clause_refs = 0
        extra_article_citation_q = 0
        extra_clause_citation_q = 0
        extra_citation_items: list[dict] = []
        partial_clause_items: list[dict] = []
        ungrounded_false_positives: list[dict] = []

        for item in items:
            cat = item["category"]
            freq = int(item["frequency"])
            in_acad_domain = cat not in OUT_OF_SCOPE_CATEGORIES
            gold_list = item.get("gold_citations") or []

            bucket = by_category.setdefault(cat, {
                "category": cat,
                "in_academic_scope_domain": in_acad_domain,
                "questions_total": 0,
                "posts_total": 0,
                "gold_answerable_questions": 0,
                "gold_answerable_posts": 0,
                "questions_answered": 0,
                "posts_answered": 0,
                "gold_article_exact_questions": 0,
                "gold_article_exact_posts": 0,
                "gold_clause_exact_questions": 0,
                "gold_clause_exact_posts": 0,
                "questions_refused": 0,
                "posts_refused": 0,
            })
            bucket["questions_total"] += 1
            bucket["posts_total"] += freq
            if gold_list:
                bucket["gold_answerable_questions"] += 1
                bucket["gold_answerable_posts"] += freq
                gold_q_total += 1
                gold_p_total += freq

            t0 = time.perf_counter()
            resp = engine.ask(
                item["canonical_question"],
                session_id=f"fp-{item['id']}",
                ref_date=ref_date,
                use_context=False,
                record_session=False,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000
            latencies_ms.append(elapsed_ms)

            answered = (not resp.refused) and bool(resp.references)
            pred_articles = {(r.rid, r.aid) for r in resp.references} if answered else set()
            pred_clauses = {
                (r.rid, r.aid, str(cid))
                for r in resp.references
                for cid in r.clause_ids
            } if answered else set()

            req_articles = {(g["rid"], g["aid"]) for g in gold_list}
            req_clauses = {
                (g["rid"], g["aid"], str(cid))
                for g in gold_list
                for cid in g.get("clauses", [])
            }

            article_exact = bool(gold_list) and answered and req_articles.issubset(pred_articles)
            primary_exact = (
                bool(gold_list)
                and answered
                and (resp.references[0].rid, resp.references[0].aid) in req_articles
            )
            clause_exact = bool(gold_list) and answered and req_clauses.issubset(pred_clauses)

            if gold_list:
                total_gold_article_refs += len(req_articles)
                total_gold_clause_refs += len(req_clauses)
                if answered:
                    gold_answered_q += 1
                    gold_answered_p += freq
                    total_predicted_article_refs += len(pred_articles)
                    matched_predicted_article_refs += len(pred_articles & req_articles)
                    total_predicted_clause_refs += len(pred_clauses)
                    matched_predicted_clause_refs += len(pred_clauses & req_clauses)
                    if pred_articles == req_articles:
                        gold_article_strict_set_q += 1
                    if pred_clauses == req_clauses:
                        gold_clause_strict_set_q += 1
                    extra_arts = sorted(f"{r} {a}" for (r, a) in (pred_articles - req_articles))
                    extra_cls = sorted(f"{r} {a} Khoản {c}" for (r, a, c) in (pred_clauses - req_clauses))
                    if extra_arts:
                        extra_article_citation_q += 1
                    if extra_cls:
                        extra_clause_citation_q += 1
                    if extra_arts or extra_cls:
                        extra_citation_items.append({
                            "id": item["id"],
                            "frequency": freq,
                            "question": item["canonical_question"],
                            "extra_articles": extra_arts,
                            "extra_clauses": extra_cls,
                        })
                if article_exact:
                    gold_article_exact_q += 1
                    gold_article_exact_p += freq
                    bucket["gold_article_exact_questions"] += 1
                    bucket["gold_article_exact_posts"] += freq
                if primary_exact:
                    gold_primary_article_q += 1
                if clause_exact:
                    gold_clause_exact_q += 1
                    gold_clause_exact_p += freq
                    bucket["gold_clause_exact_questions"] += 1
                    bucket["gold_clause_exact_posts"] += freq
                elif answered:
                    missing_clauses = sorted(
                        f"{r} {a} Khoản {c}" for (r, a, c) in (req_clauses - pred_clauses)
                    )
                    partial_clause_items.append({
                        "id": item["id"],
                        "frequency": freq,
                        "question": item["canonical_question"],
                        "gold_citations": gold_list,
                        "predicted_citations": [
                            {"rid": r.rid, "aid": r.aid, "clauses": list(r.clause_ids)}
                            for r in resp.references
                        ],
                        "missing_clauses": missing_clauses,
                    })
            elif answered:
                ungrounded_false_positives.append({
                    "id": item["id"],
                    "category": cat,
                    "in_academic_scope_domain": in_acad_domain,
                    "frequency": freq,
                    "question": item["canonical_question"],
                    "predicted_citations": [
                        {"rid": r.rid, "aid": r.aid, "clauses": list(r.clause_ids)}
                        for r in resp.references
                    ],
                })

            if answered:
                bucket["questions_answered"] += 1
                bucket["posts_answered"] += freq
                answered_items.append({
                    "id": item["id"],
                    "category": cat,
                    "in_academic_scope_domain": in_acad_domain,
                    "frequency": freq,
                    "question": item["canonical_question"],
                    "confidence": round(float(resp.confidence), 4),
                    "has_gold_label": bool(gold_list),
                    "gold_article_exact": article_exact,
                    "gold_clause_exact": clause_exact,
                    "gold_citations": gold_list,
                    "citations": [
                        {"rid": r.rid, "aid": r.aid, "heading": r.art_heading, "clauses": list(r.clause_ids)}
                        for r in resp.references
                    ],
                    "answer": resp.answer,
                })
            else:
                bucket["questions_refused"] += 1
                bucket["posts_refused"] += freq

        total_q = sum(b["questions_total"] for b in by_category.values())
        total_p = sum(b["posts_total"] for b in by_category.values())
        ans_q = sum(b["questions_answered"] for b in by_category.values())
        ans_p = sum(b["posts_answered"] for b in by_category.values())

        acad_buckets = [b for b in by_category.values() if b["in_academic_scope_domain"]]
        oos_buckets = [b for b in by_category.values() if not b["in_academic_scope_domain"]]

        acad_q_total = sum(b["questions_total"] for b in acad_buckets)
        acad_p_total = sum(b["posts_total"] for b in acad_buckets)
        acad_q_ans = sum(b["questions_answered"] for b in acad_buckets)
        acad_p_ans = sum(b["posts_answered"] for b in acad_buckets)

        oos_q_total = sum(b["questions_total"] for b in oos_buckets)
        oos_p_total = sum(b["posts_total"] for b in oos_buckets)
        oos_q_ans = sum(b["questions_answered"] for b in oos_buckets)
        oos_p_ans = sum(b["posts_answered"] for b in oos_buckets)

        ungrounded_total_q = total_q - gold_q_total
        ungrounded_total_p = total_p - gold_p_total
        intra_domain_ungrounded_q = acad_q_total - gold_q_total
        intra_domain_ungrounded_fp_q = sum(
            1 for fp in ungrounded_false_positives if fp["in_academic_scope_domain"]
        )

        ordered_cats = sorted(by_category.values(), key=lambda x: x["posts_total"], reverse=True)
        return {
            "source": dataset["source"],
            "period": dataset["period"],
            "ref_date": ref_date,
            "provider": searcher.provider,
            "corpus_note": (
                "Kho 7 văn bản quy chế mô phỏng chuẩn hóa (MOCK demonstration corpus); "
                "trong đó QD-DKHP-HPU-2026 và QD-CCDR-HPU-2026 được biên soạn sau khi khảo sát 500 bài đăng."
            ),
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "processor": platform.processor(),
            },
            "corpus_documents": len(corpus),
            "corpus_chunks": len(chunks),
            "overall": {
                "questions_total": total_q,
                "posts_total": total_p,
                "questions_answered": ans_q,
                "posts_answered": ans_p,
                "question_coverage_rate": round(ans_q / max(1, total_q), 4),
                "post_coverage_rate": round(ans_p / max(1, total_p), 4),
                "avg_latency_ms": round(statistics.fmean(latencies_ms), 3),
                "median_latency_ms": round(statistics.median(latencies_ms), 3),
            },
            "enrolled_academic_domain": {
                "questions_total": acad_q_total,
                "posts_total": acad_p_total,
                "questions_answered": acad_q_ans,
                "posts_answered": acad_p_ans,
                "question_coverage_rate": round(acad_q_ans / max(1, acad_q_total), 4),
                "post_coverage_rate": round(acad_p_ans / max(1, acad_p_total), 4),
            },
            "out_of_scope_domain": {
                "questions_total": oos_q_total,
                "posts_total": oos_p_total,
                "questions_answered_false_positives": oos_q_ans,
                "posts_answered_false_positives": oos_p_ans,
                "oos_false_positive_question_rate": round(oos_q_ans / max(1, oos_q_total), 4),
                "safe_refusal_question_rate": round((oos_q_total - oos_q_ans) / max(1, oos_q_total), 4),
                "safe_refusal_post_rate": round((oos_p_total - oos_p_ans) / max(1, oos_p_total), 4),
            },
            "gold_annotation_protocol": {
                "annotator_type": "Nhóm tác giả đề tài tự rà soát và gán nhãn nội bộ (2 thành viên rà soát độc lập, thảo luận thống nhất khi có khác biệt; KHÔNG phải người gán độc lập mù bên ngoài nhóm).",
                "corpus_scope": "73 đoạn (41 Điều) của 7 văn bản quy chế mô phỏng [MOCK] trong core/corpus.py tại ngày tham chiếu 2026-10-20.",
                "inclusion_rule": "Một câu hỏi được gán gold_citations khi và chỉ khi tồn tại ít nhất một Khoản trong 6 văn bản [MOCK] còn hiệu lực quy định trực tiếp mệnh đề được hỏi; các câu hỏi xin lời khuyên cảm tính, hỏi lịch/biểu phí theo đợt hoặc đề thi môn lẻ được gán gold_citations = [] (kỳ vọng từ chối).",
                "methodological_limitation": "Do cùng nhóm nghiên cứu vừa thiết kế 2 văn bản bổ sung (QD-DKHP, QD-CCDR) vừa gán nhãn vàng, bộ nhãn này đóng vai trò kiểm định độ khớp Điều/Khoản nội bộ, chưa thay thế đánh giá mù bởi chuyên gia khảo thí độc lập.",
            },
            "gold_evaluation": {
                "gold_answerable_questions": gold_q_total,
                "gold_answerable_posts": gold_p_total,
                "gold_answered_questions": gold_answered_q,
                "gold_answered_posts": gold_answered_p,
                "article_recall_questions": gold_article_exact_q,
                "article_exact_questions": gold_article_exact_q,
                "article_exact_posts": gold_article_exact_p,
                "article_exact_question_rate": round(gold_article_exact_q / max(1, gold_q_total), 4),
                "article_exact_question_ci95": wilson_ci_95(gold_article_exact_q, gold_q_total),
                "article_exact_post_rate": round(gold_article_exact_p / max(1, gold_p_total), 4),
                "article_strict_set_exact_questions": gold_article_strict_set_q,
                "article_strict_set_exact_ci95": wilson_ci_95(gold_article_strict_set_q, gold_q_total),
                "primary_citation_in_gold_questions": gold_primary_article_q,
                "strict_clause_exact_questions": gold_clause_exact_q,
                "strict_clause_exact_posts": gold_clause_exact_p,
                "strict_clause_exact_question_rate": round(gold_clause_exact_q / max(1, gold_q_total), 4),
                "strict_clause_exact_question_ci95": wilson_ci_95(gold_clause_exact_q, gold_q_total),
                "strict_clause_exact_post_rate": round(gold_clause_exact_p / max(1, gold_p_total), 4),
                "clause_strict_set_exact_questions": gold_clause_strict_set_q,
                "clause_strict_set_exact_ci95": wilson_ci_95(gold_clause_strict_set_q, gold_q_total),
                "citation_precision": {
                    "gold_article_citations_total": total_gold_article_refs,
                    "predicted_article_citations_total": total_predicted_article_refs,
                    "matched_article_citations": matched_predicted_article_refs,
                    "micro_article_precision": round(
                        matched_predicted_article_refs / max(1, total_predicted_article_refs), 4
                    ),
                    "micro_article_recall": round(
                        matched_predicted_article_refs / max(1, total_gold_article_refs), 4
                    ),
                    "micro_article_f1": round(
                        (2 * matched_predicted_article_refs)
                        / max(1, total_predicted_article_refs + total_gold_article_refs),
                        4,
                    ),
                    "questions_with_extra_article_citations": extra_article_citation_q,
                    "extra_article_citation_question_rate": round(
                        extra_article_citation_q / max(1, gold_answered_q), 4
                    ),
                    "gold_clause_citations_total": total_gold_clause_refs,
                    "predicted_clause_citations_total": total_predicted_clause_refs,
                    "matched_clause_citations": matched_predicted_clause_refs,
                    "micro_clause_precision": round(
                        matched_predicted_clause_refs / max(1, total_predicted_clause_refs), 4
                    ),
                    "micro_clause_recall": round(
                        matched_predicted_clause_refs / max(1, total_gold_clause_refs), 4
                    ),
                    "micro_clause_f1": round(
                        (2 * matched_predicted_clause_refs)
                        / max(1, total_predicted_clause_refs + total_gold_clause_refs),
                        4,
                    ),
                    "questions_with_extra_clause_citations": extra_clause_citation_q,
                    "extra_clause_citation_question_rate": round(
                        extra_clause_citation_q / max(1, gold_answered_q), 4
                    ),
                    "extra_citation_items": extra_citation_items,
                },
                "partial_clause_items": partial_clause_items,
                "unanswerable_questions_total": ungrounded_total_q,
                "unanswerable_posts_total": ungrounded_total_p,
                "intra_domain_unanswerable_questions": intra_domain_ungrounded_q,
                "intra_domain_false_positive_questions": intra_domain_ungrounded_fp_q,
                "all_unanswerable_false_positive_questions": len(ungrounded_false_positives),
                "ungrounded_false_positives": ungrounded_false_positives,
            },
            "by_category": ordered_cats,
            "answered_items": answered_items,
        }
    finally:
        shutil.rmtree(data_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--semantic", action="store_true")
    parser.add_argument("--out", type=str, default="")
    args = parser.parse_args()

    result = run_probe(semantic=args.semantic)
    ge = result["gold_evaluation"]
    print(
        f"Corpus: {result['corpus_documents']} docs / {result['corpus_chunks']} chunks | "
        f"Overall answered: {result['overall']['questions_answered']}/{result['overall']['questions_total']} questions "
        f"({result['overall']['posts_answered']}/{result['overall']['posts_total']} posts) | "
        f"Gold Article exact: {ge['article_exact_questions']}/{ge['gold_answerable_questions']} "
        f"| Gold Clause exact: {ge['strict_clause_exact_questions']}/{ge['gold_answerable_questions']} "
        f"(partial: {[x['id'] for x in ge['partial_clause_items']]}) | "
        f"Ungrounded FP (all 188 unanswerable): {ge['all_unanswerable_false_positive_questions']}"
    )
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
