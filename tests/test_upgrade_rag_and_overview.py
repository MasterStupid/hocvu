"""Regression tests for upgraded RAG paraphrases, hallucination guards, trace & overview APIs."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from core.corpus import build_corpus
from core.engine import HocVuEngine
from core.searcher import HybridSearcher
from core.settings import AppConfig
from core.splitter import split_regulation
from server import app as server


class UpgradedRagGroundingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = AppConfig(semantic_enabled=False)
        cls.chunks = [
            chunk for regulation in build_corpus()
            for chunk in split_regulation(regulation, 800, 1)
        ]
        cls.searcher = HybridSearcher(cls.config)
        cls.searcher.build(cls.chunks)

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.engine.SESSION_DB", root / "sessions.db"))
        self.enterContext(patch("core.engine.DOCS", root / "documents"))
        self.engine = HocVuEngine(self.config, self.searcher)

    def ask(self, question: str, *, session: str = "upgrade-test", use_context: bool = False):
        return self.engine.ask(
            question, session, ref_date="2026-10-20",
            use_context=use_context, record_session=use_context,
        )

    def test_colloquial_paraphrases_cite_exact_articles(self):
        cases = (
            ("Ra trường cần bao nhiêu tín chỉ hệ kỹ sư?", "QD-TTTN-HPU-2026", "Điều 4", "160 tín chỉ"),
            ("Bao lâu thì lấy được bằng sau khi có quyết định tốt nghiệp?", "QD-TTTN-HPU-2026", "Điều 6", "30 ngày"),
            ("Đi thực tập mấy tuần?", "QD-TTTN-HPU-2026", "Điều 2", "12 tuần"),
            ("Mặc sai đồng phục bị trừ mấy điểm rèn luyện?", "QD-RLSV-HPU-2026", "Điều 2", "5 điểm"),
            ("Cảnh báo học vụ áp dụng khi nào?", "QD-DTDC-HPU-2026", "Điều 7", "1.2"),
            ("Năm 2024, TOEIC tối thiểu là bao nhiêu?", "QD-DTDC-HPU-2024", "Điều 2", "350"),
        )
        for question, rid, aid, snippet in cases:
            with self.subTest(question=question):
                resp = self.ask(question)
                self.assertFalse(resp.refused, f"Unexpectedly refused: {question}")
                self.assertIn(snippet, resp.answer)
                self.assertIn((rid, aid), [(r.rid, r.aid) for r in resp.references])

    def test_out_of_scope_leading_subject_questions_are_refused(self):
        refusals = (
            "Điểm chuẩn ngành Công nghệ thông tin năm nay là bao nhiêu?",
            "Mật khẩu wifi ký túc xá là gì?",
            "Năm 2024, mật khẩu wifi ký túc xá là gì?",
            "Bao lâu thì lấy được bằng lái xe?",
            "Đi du lịch mấy tuần?",
            "Trường có bán đồng phục không?",
            "Quy định Quasar áp dụng khi nào?",
        )
        for question in refusals:
            with self.subTest(question=question):
                resp = self.ask(question)
                self.assertTrue(resp.refused, f"Should have refused: {question} -> {resp.references}")
                self.assertEqual(resp.references, [])

    def test_multiturn_elaboration_and_warning_followups(self):
        first = self.ask("Cảnh báo học vụ áp dụng khi nào?", session="mt-warn", use_context=True)
        self.assertFalse(first.refused)
        second = self.ask("Còn điều kiện nào khác?", session="mt-warn", use_context=True)
        self.assertFalse(second.refused)
        self.assertTrue(second.metadata.get("context_used"))
        self.assertIn(("QD-DTDC-HPU-2026", "Điều 7"), [(r.rid, r.aid) for r in second.references])

        s1 = self.ask("Học bổng loại giỏi cần điều kiện gì?", session="mt-hb", use_context=True)
        self.assertFalse(s1.refused)
        s2 = self.ask("Cụ thể hơn?", session="mt-hb", use_context=True)
        self.assertFalse(s2.refused)
        self.assertTrue(s2.metadata.get("context_used"))
        self.assertIn(("QD-HBHT-HPU-2026", "Điều 2"), [(r.rid, r.aid) for r in s2.references])

    def test_grounded_response_includes_followups_and_rag_telemetry(self):
        resp = self.ask("Sinh viên được bảo lưu tối đa bao nhiêu học kỳ?")
        self.assertFalse(resp.refused)
        self.assertIn("follow_ups", resp.card)
        self.assertTrue(1 <= len(resp.card["follow_ups"]) <= 3)
        self.assertIn("retrieval_ms", resp.timing)
        self.assertIn("generation_ms", resp.timing)
        self.assertIn("total_ms", resp.timing)
        self.assertGreater(resp.metadata.get("chunks_searched", 0), 0)
        self.assertTrue(resp.metadata.get("top_hits"))


class SystemOverviewAndEvaluationApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(server, "browser_auth_enabled", True))
        self.enterContext(patch.object(server, "requires_api_token", True))
        self.enterContext(patch.object(server.config, "api_token", "synthetic-test-token"))
        self.enterContext(patch.object(server, "request_limiter", server.SlidingWindowLimiter()))
        config = AppConfig(semantic_enabled=False, api_token="synthetic-test-token")
        chunks = [c for reg in build_corpus() for c in split_regulation(reg, 800, 1)]
        searcher = HybridSearcher(config)
        searcher.build(chunks)
        self.enterContext(patch("core.engine.SESSION_DB", self.root / "sessions.db"))
        self.enterContext(patch("core.engine.DOCS", self.root / "documents"))
        self.engine = HocVuEngine(config, searcher)
        self.enterContext(patch.object(server, "get_engine", return_value=self.engine))
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app), base_url="http://test",
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_insights_page_and_public_overview_endpoints_work_without_admin_auth(self):
        page = await self.client.get("/insights")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn("www-authenticate", page.headers)

        overview = await self.client.get("/api/system-overview")
        self.assertEqual(overview.status_code, 200)
        body = overview.json()
        self.assertGreater(body["corpus"]["total_documents"], 0)
        self.assertGreater(body["corpus"]["total_chunks"], 0)
        self.assertIn("pipeline", body)
        self.assertNotIn("synthetic-test-token", overview.text)
        for doc in body["corpus"]["documents"]:
            self.assertNotIn("filename", doc)
            self.assertNotIn("extracted_path", doc)

        ev = await self.client.get("/api/evaluation")
        self.assertEqual(ev.status_code, 200)
        ev_data = ev.json()
        self.assertEqual(ev_data["grounded_retrieval_accuracy"], 1.0)
        self.assertEqual(ev_data["article_grounded_retrieval_accuracy"], 1.0)
        self.assertEqual(ev_data["out_of_scope_refusal_accuracy"], 1.0)
        self.assertGreater(ev_data["total"], 40)


if __name__ == "__main__":
    unittest.main()
