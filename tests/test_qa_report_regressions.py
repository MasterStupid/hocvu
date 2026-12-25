"""Regression tests for every P0/P1/P2 issue reported in the 2026-12-24 hocvu.app QA audit."""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from core.engine import HocVuEngine, _is_english_only_query, _is_llm_refusal
from core.gpa_calculator import try_calculate_gpa
from core.official_corpus import OFFICIAL_STARTER_TOPICS, build_official_corpus
from core.searcher import HybridSearcher
from core.settings import AppConfig
from core.splitter import split_regulation
from server import app as server


class QAReportEngineRegressionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = AppConfig(semantic_enabled=False, include_official_corpus=True, include_mock_corpus=False)
        cls.corpus = build_official_corpus()
        cls.chunks = [
            chunk
            for reg in cls.corpus
            for chunk in split_regulation(reg, cls.config.max_chunk_chars, cls.config.overlap_sents)
        ]
        cls.searcher = HybridSearcher(cls.config)
        cls.searcher.build(cls.chunks)

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.engine.SESSION_DB", root / "sessions.db"))
        self.enterContext(patch("core.engine.DOCS", root / "documents"))
        self.engine = HocVuEngine(self.config, self.searcher, enable_tier_b=True)

    def ask(self, question: str, *, use_ai: bool = False, use_tier_b: bool = True):
        return self.engine.ask(
            question,
            "qa-report-session",
            ref_date="2026-12-24",
            use_context=False,
            use_ai=use_ai,
            record_session=False,
            use_tier_b=use_tier_b,
        )

    # ── P0 #1: Kill confident wrong / cross-topic answers ────────────────────
    def test_p0_retake_grade_f_never_falls_into_scholarship(self):
        for q in (
            "Bị điểm F có được thi lại không?",
            "Học lại điểm F thì đăng ký thế nào?",
            "Trượt môn điểm F phải làm gì?",
        ):
            with self.subTest(q=q):
                resp = self.ask(q)
                self.assertFalse(resp.refused)
                rids = [r.rid for r in resp.references]
                self.assertNotIn("1779/KH-ĐHHP", rids)
                self.assertNotIn("5606/QĐ-ĐHHP", rids)
                self.assertIn("TB-HPU-016", rids)

        # Retake per-credit tuition is now grounded in QĐ 3457/QĐ-ĐHHP + TB 3465/TB-ĐHHP
        fee_resp = self.ask("Học lại điểm F mất bao nhiêu tiền?")
        self.assertFalse(fee_resp.refused)
        self.assertTrue(any(r.rid in {"3457/QĐ-ĐHHP", "3465/TB-ĐHHP"} for r in fee_resp.references))
        self.assertIn("697.000", fee_resp.answer)

        # Genuinely ungrounded fee ask (remarking fee) must still refuse cleanly without unrelated sample
        missing_fee_resp = self.ask("Phúc khảo bài thi mất bao nhiêu tiền?")
        self.assertTrue(missing_fee_resp.refused)
        self.assertEqual(missing_fee_resp.references, [])
        self.assertIsNone((missing_fee_resp.card or {}).get("sample_reference"))

    def test_p0_remarking_never_matches_qd2079_or_talent_exam_sample(self):
        for q in (
            "Phúc khảo bài thi",
            "phúc khảo điểm thi",
            "Tôi muốn phúc khảo bài thi",
            "Thủ tục phúc khảo bài thi thế nào?",
        ):
            with self.subTest(q=q):
                resp = self.ask(q)
                self.assertTrue(resp.refused, f"Expected refusal for {q}, got {resp.references}")
                self.assertEqual(resp.references, [])
                self.assertIsNone(resp.metadata.get("confidence_tier"))
                sref = (resp.card or {}).get("sample_reference")
                if sref:
                    self.assertNotIn("năng khiếu", sref["question"].lower())

    def test_p0_leave_of_absence_routes_to_onegate_ctsv03_not_expulsion_or_qd2079(self):
        proc_resp = self.ask("Thủ tục bảo lưu kết quả học tập như thế nào?")
        self.assertFalse(proc_resp.refused)
        self.assertIn("TB-HPU-027", [r.rid for r in proc_resp.references])
        self.assertIn("CTSV03", proc_resp.answer)
        self.assertIn("https://onegate.dhhp.edu.vn/ticket/center/1030", proc_resp.answer)

        # Unverified duration/eligibility question must NOT misroute to 2079/QĐ-ĐHHP or 5961/TB-ĐHHP
        dur_resp = self.ask("Xin bảo lưu một kỳ có được không?")
        self.assertTrue(dur_resp.refused, f"Expected safe refusal, got {dur_resp.references}")
        self.assertEqual(dur_resp.references, [])

    # ── P0 #2: Refusals must never carry Tin cậy A or stray sources ──────────
    def test_p0_weather_and_out_of_scope_refuse_without_badges_or_sources(self):
        for q in (
            "Thời tiết Hải Phòng hôm nay thế nào?",
            "Ai là tổng thống Mỹ?",
            "ktx trường đại học hải phòng",
        ):
            with self.subTest(q=q):
                resp = self.ask(q)
                self.assertTrue(resp.refused, f"Expected refusal for {q}, got {resp.references}")
                self.assertEqual(resp.references, [])
                self.assertIsNone(resp.metadata.get("confidence_tier"))
                self.assertNotIn("confidence_tier", resp.card)

    def test_p0_llm_refusal_clears_references_and_confidence_tier(self):
        self.assertTrue(_is_llm_refusal("Rất tiếc, tài liệu hiện có không có thông tin về thời tiết Hải Phòng."))
        self.assertTrue(_is_llm_refusal("Tài liệu được cung cấp chưa đề cập đến vấn đề bạn hỏi."))
        self.assertFalse(_is_llm_refusal("Theo Thông báo 4382/TB-ĐHHP, lịch thu học phí HK I từ 08/10/2026 đến 25/10/2026."))

        # Even if retrieval found a chunk, if the LLM itself abstains, Engine must sync refusal & clear sources
        with patch.object(self.engine.llm, "rewrite", return_value="Tài liệu hiện có không có thông tin để trả lời câu hỏi này."):
            resp = self.ask("QĐ 1063 quy định những gì?", use_ai=True, use_tier_b=False)
        self.assertTrue(resp.refused)
        self.assertEqual(resp.references, [])
        self.assertIsNone(resp.metadata.get("confidence_tier"))
        self.assertEqual(resp.metadata.get("grounding_layer"), "none")

    # ── P1 #3, #4, #5: Unaccented, abbreviations & document number lookup ────
    def test_p1_unaccented_and_abbreviated_queries_succeed(self):
        cases = (
            ("hoc phi hoc ky 1 dong khi nao", "08/10/2026"),
            ("hoc phi nam 2026 dong khi nao", "08/10/2026"),
            ("muc dong bhyt nam 2027 bao nhieu", "683.100"),
            ("dong bhyt o dau", "onboard.dhhp.edu.vn"),
            ("bhyt dong bao nhieu tien", "683.100"),
            ("cdr ngoại ngữ", "2079/QĐ-ĐHHP"),
        )
        for q, expected in cases:
            with self.subTest(q=q):
                resp = self.ask(q)
                self.assertFalse(resp.refused, f"Expected grounded answer for {q}")
                self.assertTrue(resp.references)
                combined = resp.answer + " " + " ".join(r.rid for r in resp.references)
                self.assertIn(expected, combined)

    def test_p1_document_number_lookup_finds_exact_official_doc(self):
        r1063 = self.ask("QĐ 1063")
        self.assertFalse(r1063.refused)
        self.assertEqual(r1063.references[0].rid, "1063/QĐ-ĐHHP")

        r1063_full = self.ask("QĐ 1063 quy định những gì?")
        self.assertFalse(r1063_full.refused)
        self.assertEqual(r1063_full.references[0].rid, "1063/QĐ-ĐHHP")

        r5205 = self.ask("VBHN 5205")
        self.assertFalse(r5205.refused)
        self.assertIn("5205", r5205.answer)

        r2079 = self.ask("QĐ 2079 quy định gì?")
        self.assertFalse(r2079.refused)
        self.assertEqual(r2079.references[0].rid, "2079/QĐ-ĐHHP")

        # Non-existent doc code must still refuse cleanly
        r9999 = self.ask("QĐ 9999 quy định gì?")
        self.assertTrue(r9999.refused)

    # ── P1 #6: Compound query with grounded + ungrounded parts ───────────────
    def test_p1_compound_tuition_and_deadline_answers_grounded_part_honestly(self):
        # Now that QĐ 3457 is in the corpus, BOTH tuition rates and semester-1 deadline are grounded
        both_resp = self.ask("Học phí bao nhiêu và hạn nộp học phí kỳ 1 khi nào?")
        self.assertFalse(both_resp.refused)
        self.assertIn("08/10/2026", both_resp.answer)
        self.assertTrue(any(tok in both_resp.answer for tok in ("600.000", "697.000", "1.876.000", "2.178.000")))

        # A compound ask combining a genuinely missing fee (KTX) + grounded deadline still flags the missing part honestly
        partial_resp = self.ask("Lệ phí ký túc xá bao nhiêu và hạn nộp học phí kỳ 1 khi nào?")
        self.assertFalse(partial_resp.refused)
        self.assertIn("08/10/2026", partial_resp.answer)
        self.assertIn("chưa đủ căn cứ", partial_resp.answer.lower())

    # ── P1 #7: Every starter suggestion displayed in UI must be answerable ───
    def test_p1_all_starter_suggestions_return_grounded_answers(self):
        total = 0
        for group in OFFICIAL_STARTER_TOPICS:
            for q in group["questions"]:
                total += 1
                with self.subTest(question=q):
                    resp = self.ask(q)
                    self.assertFalse(resp.refused, f"Starter suggestion refused: {q}")
                    self.assertTrue(resp.references, f"Starter suggestion missing references: {q}")
        self.assertGreaterEqual(total, 13)

    # ── P1 #8: Expanded official corpus depth (>= 26 docs, >= 100 chunks) ────
    def test_p1_official_corpus_depth_expanded_with_zero_mock(self):
        self.assertGreaterEqual(len(self.corpus), 26)
        self.assertGreaterEqual(len(self.chunks), 100)
        self.assertTrue(all(not reg.is_mock for reg in self.corpus))

    # ── P2 #9: Deterministic GPA calculator works in strict Extractive mode ──
    def test_p2_deterministic_gpa_calculator_exact_arithmetic(self):
        res_771 = try_calculate_gpa("Tính GPA: môn 1 được 8.0 (3 tín chỉ), môn 2 được 7.5 (2 tín chỉ), môn 3 được 7.5 (2 tín chỉ)")
        self.assertIsNotNone(res_771)
        self.assertIn("7,71", res_771.answer)

        resp = self.ask("Tính điểm trung bình tích lũy GPA nếu môn 1 được 8.5 (3 tín chỉ), môn 2 được 7.0 (2 tín chỉ), môn 3 được 7.5 (2 tín chỉ)")
        self.assertFalse(resp.refused)
        self.assertIn("7,79", resp.answer)
        self.assertIn("3,43", resp.answer)
        self.assertTrue(resp.references)

    # ── P2 #15: English-only query returns bilingual Vietnamese-only notice ──
    def test_p2_english_only_query_returns_bilingual_notice(self):
        self.assertTrue(_is_english_only_query("What is the tuition deadline for semester 1?"))
        self.assertFalse(_is_english_only_query("hoc phi nam 2026 dong khi nao"))
        self.assertFalse(_is_english_only_query("IELTS bao nhiêu thì đạt chuẩn đầu ra?"))

        resp = self.ask("What is the tuition deadline for semester 1?")
        self.assertTrue(resp.refused)
        self.assertEqual(resp.references, [])
        self.assertEqual(resp.refusal_reason, "Unsupported language (Vietnamese only)")
        self.assertIn("tiếng Việt", resp.answer)
        self.assertIn("Vietnamese", resp.answer)


class QAReport404RoutingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.object(server, "browser_auth_enabled", False))
        self.enterContext(patch.object(server, "request_limiter", server.SlidingWindowLimiter()))
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app), base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_p2_unknown_html_route_returns_404_spa_page_not_raw_json(self):
        resp = await self.client.get("/khong-ton-tai-abc")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("text/html", resp.headers.get("content-type", ""))
        self.assertIn("<!doctype html", resp.text.lower())

    async def test_p2_unknown_api_route_still_returns_404_json(self):
        unauth = await self.client.get("/api/khong-ton-tai-abc")
        self.assertEqual(unauth.status_code, 401)
        self.assertIn("application/json", unauth.headers.get("content-type", ""))

        auth = await self.client.get(
            "/api/khong-ton-tai-abc",
            headers={"X-HocVu-Token": server.config.api_token},
        )
        self.assertEqual(auth.status_code, 404)
        self.assertIn("application/json", auth.headers.get("content-type", ""))
        self.assertIn("detail", auth.json())


if __name__ == "__main__":
    unittest.main()
