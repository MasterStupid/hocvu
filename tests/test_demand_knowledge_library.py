"""Unit and API integration tests for the Demand-Driven Dual-Library + Bridge system."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from core.corpus import build_corpus
from core.engine import HocVuEngine
from core.knowledge_library import (
    BRIDGE_PATH,
    LIBRARY_1_PATH,
    LIBRARY_2_PATH,
    KnowledgeLibrary,
    redact_student_pii,
)
from core.searcher import HybridSearcher
from core.settings import AppConfig
from core.splitter import split_regulation
import server.app as server_app


class DemandKnowledgeLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = AppConfig(semantic_enabled=False)
        cls.corpus = build_corpus(seed=cls.config.seed)
        cls.chunks = [
            chunk
            for reg in cls.corpus
            for chunk in split_regulation(reg, cls.config.max_chunk_chars, cls.config.overlap_sents)
        ]
        cls.searcher = HybridSearcher(cls.config)
        cls.searcher.build(cls.chunks)
        cls.kb = KnowledgeLibrary()

    def setUp(self):
        self.tmp_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.engine.SESSION_DB", self.tmp_dir / "sessions.db"))
        self.enterContext(patch("core.engine.DOCS", self.tmp_dir / "documents"))
        self.engine = HocVuEngine(self.config, self.searcher, knowledge=self.kb)

    def test_library_1_demand_contains_500_questions_strict_provenance_and_no_answers(self):
        raw1 = json.loads(LIBRARY_1_PATH.read_text(encoding="utf-8"))
        self.assertFalse(raw1["contains_answers"])
        questions = raw1["questions"]
        self.assertEqual(len(questions), 500)
        dhhp = [q for q in questions if q["provenance"] == "dhhp_real"]
        other = [q for q in questions if q["provenance"] == "other_university_real"]
        synth = [q for q in questions if q["provenance"] == "synthetic"]
        self.assertEqual(len(dhhp), 314)
        self.assertEqual(len(other), 71)
        self.assertEqual(len(synth), 115)
        self.assertEqual(sum(q["frequency"] for q in dhhp), 832)
        self.assertTrue(all(q["frequency"] == 0 for q in other))
        self.assertTrue(all(q["frequency"] == 0 for q in synth))
        self.assertTrue(all("answer" not in q for q in questions))

    def test_library_2_grounding_official_tier_a_zero_mock_and_tier_b_framing(self):
        raw2 = json.loads(LIBRARY_2_PATH.read_text(encoding="utf-8"))
        tier_a = raw2["tier_a_regulations"]
        tier_b = raw2["tier_b_compiled_answers"]
        self.assertGreaterEqual(len(tier_a), 21)
        self.assertTrue(all(reg["is_mock"] is False for reg in tier_a))
        self.assertTrue(all(reg.get("source_authenticity_label") == "OFFICIAL" for reg in tier_a))
        self.assertIn("2079/QĐ-ĐHHP", {reg["rid"] for reg in tier_a})
        self.assertGreaterEqual(len(tier_b), 56)
        distinct_valid_until = {e["valid_until"] for e in tier_b if e.get("valid_until")}
        self.assertGreaterEqual(len(distinct_valid_until), 6)
        self.assertIn("2026-09-15", distinct_valid_until)
        for entry in tier_b:
            self.assertIn(entry["confidence_tier"], {"A", "B", "C"})
            self.assertTrue(entry["source_title"])
            self.assertTrue(entry["source_url"])
            self.assertGreaterEqual(len(entry.get("source_urls") or []), 1)
            self.assertIn("valid_until", entry)
            self.assertTrue(entry["verified_date"])
            self.assertTrue(entry["review_deadline"])
            self.assertFalse(entry["is_mock"])
            if entry["confidence_tier"] == "B" and entry["status"] == "verified":
                self.assertTrue(
                    entry["answer"].startswith("Theo "),
                    f"Tier B notice entry {entry['entry_id']} must frame answer with 'Theo ...': {entry['answer'][:60]}",
                )

    def test_bridge_mapping_covers_all_500_and_orders_authoring_queue_by_frequency(self):
        raw_b = json.loads(BRIDGE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(raw_b["mappings"]), 500)
        stats = self.engine.knowledge_stats(ref_date="2026-12-16")
        self.assertEqual(stats["headline_dhhp_real"]["questions_total"], 314)
        self.assertEqual(stats["headline_dhhp_real"]["hpu_real_posts_total"], 832)
        self.assertEqual(stats["by_provenance"]["other_university_real"]["hpu_real_posts_total"], 0)
        self.assertEqual(stats["by_provenance"]["synthetic"]["hpu_real_posts_total"], 0)

        queue = self.engine.authoring_queue(provenance="dhhp_real", ref_date="2026-12-16")
        freqs = [item["frequency"] for item in queue["items"]]
        self.assertEqual(freqs, sorted(freqs, reverse=True))
        self.assertEqual(freqs[0], 35)  # Q0290 demand-class headcount question

    def test_two_tier_flow_tier_b_first_then_tier_a_mock_then_refusal_queue(self):
        # 1. Active multi-source Tier B verified match on 2026-12-16
        r_active = self.engine.ask(
            "Điểm quy đổi học bạ cao hơn điểm chuẩn thì có đỗ không, điểm ưu tiên khu vực được cộng như thế nào?",
            session_id="s-tb-active",
            ref_date="2026-12-16",
            record_session=True,
        )
        self.assertFalse(r_active.refused)
        self.assertEqual(r_active.metadata["grounding_layer"], "tier_b")
        self.assertEqual(r_active.metadata["confidence_tier"], "B")
        self.assertFalse(r_active.metadata["is_mock"])
        self.assertEqual(r_active.metadata["verified_date"], "2026-12-16")
        self.assertEqual(r_active.metadata["valid_until"], "2027-03-25")
        self.assertGreaterEqual(len(r_active.metadata["source_urls"]), 3)
        self.assertGreaterEqual(len(r_active.references[0].source_urls), 3)

        # 2a. Supplementary admission notice 3650/TB-ĐHHP (valid_until = 2026-09-15) is active BEFORE 2026-09-15
        r_tb_valid = self.engine.ask(
            "Đợt xét tuyển bổ sung/đợt 2 khi nào, còn tuyển ngành nào, đăng ký cần hồ sơ gì?",
            session_id="s-tb-valid",
            ref_date="2026-09-10",
            record_session=True,
        )
        self.assertFalse(r_tb_valid.refused)
        self.assertEqual(r_tb_valid.metadata["grounding_layer"], "tier_b")
        self.assertEqual(r_tb_valid.metadata["valid_until"], "2026-09-15")
        self.assertIn("3650/TB-ĐHHP", r_tb_valid.answer)

        # 2b. On 2026-12-16 (past valid_until = 2026-09-15), 3650/TB-ĐHHP automatically downgrades to qua_han_ra_soat!
        r_exp = self.engine.ask(
            "Đợt xét tuyển bổ sung/đợt 2 khi nào, còn tuyển ngành nào, đăng ký cần hồ sơ gì?",
            session_id="s-exp",
            ref_date="2026-12-16",
            record_session=True,
        )
        self.assertTrue(r_exp.refused)
        self.assertEqual(r_exp.refusal_reason, "Expired notice validity")
        self.assertEqual(r_exp.metadata["confidence_tier"], "UNVERIFIED_EXPIRED")
        self.assertIn("qua_han_ra_soat", r_exp.answer)

        # 2c. Paraphrase matching without exact canonical lookup (allow_exact=False)
        para_match = self.kb.match_tier_b(
            "Tra cứu kết quả trúng tuyển đại học chính quy năm nay trên trang nào của trường?",
            ref_date="2026-12-16",
            allow_exact=False,
        )
        self.assertEqual(para_match.outcome, "matched")
        self.assertFalse(para_match.matched_exact)
        self.assertEqual(para_match.entry.entry_id, "TB-HPU-005")

        # 3. Tier C community source -> blocked from direct answering
        r_tc = self.engine.ask(
            "Có tuyến xe buýt nào đi từ nội thành sang trường không, giờ giấc và giá vé thế nào?",
            session_id="s-tc",
            ref_date="2026-12-16",
            record_session=True,
        )
        self.assertTrue(r_tc.refused)
        self.assertTrue(r_tc.metadata["tier_c_blocked"])

        # 4. Tier A [MOCK] fallback -> clearly tagged is_mock=True and confidence_tier='MOCK'
        r_ta = self.engine.ask(
            "Sinh viên được bảo lưu tối đa bao nhiêu học kỳ?",
            session_id="s-ta",
            ref_date="2026-12-16",
            record_session=True,
        )
        self.assertFalse(r_ta.refused)
        self.assertEqual(r_ta.metadata["grounding_layer"], "tier_a")
        self.assertEqual(r_ta.metadata["confidence_tier"], "MOCK")
        self.assertTrue(r_ta.metadata["is_mock"])
        self.assertTrue(r_ta.references[0].is_mock)

        # 5. Unanswered student query with personal info -> refused & logged to queue with PII scrubbed
        raw_pii_q = (
            "Em tên là Nguyễn Văn An, mã sinh viên 2411029384, sđt 0912345678, email an.nv@gmail.com: "
            "cho em hỏi học phí ngành Thương mại điện tử kỳ này mỗi tín chỉ bao nhiêu tiền?"
        )
        r_miss = self.engine.ask(raw_pii_q, session_id="s-miss", ref_date="2026-12-16", record_session=True)
        self.assertTrue(r_miss.refused)
        gaps = self.engine.session.list_authoring_gaps()
        live_texts = " ".join(g["sanitized_question"] for g in gaps)
        self.assertNotIn("0912345678", live_texts)
        self.assertNotIn("an.nv@gmail.com", live_texts)
        self.assertNotIn("2411029384", live_texts)
        self.assertIn("Thương mại điện tử", live_texts)

    def test_pii_redaction_helper(self):
        s = redact_student_pii("Mình tên là Trần Thị Bích, CCCD 031206001234, ĐT 0987654321, mail bich@dhhp.edu.vn hỏi KTX")
        self.assertNotIn("031206001234", s)
        self.assertNotIn("0987654321", s)
        self.assertNotIn("bich@dhhp.edu.vn", s)
        self.assertNotIn("Trần Thị Bích", s)


class DemandKnowledgeApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.engine.SESSION_DB", self.tmp_dir / "sessions.db"))
        self.enterContext(patch("core.engine.DOCS", self.tmp_dir / "documents"))
        cfg = AppConfig(api_token="test-admin-secret", semantic_enabled=False)
        corpus = build_corpus(seed=cfg.seed)
        chunks = [c for r in corpus for c in split_regulation(r, cfg.max_chunk_chars, cfg.overlap_sents)]
        searcher = HybridSearcher(cfg)
        searcher.build(chunks)
        eng = HocVuEngine(cfg, searcher)
        self.enterContext(patch.object(server_app, "config", cfg))
        self.enterContext(patch.object(server_app, "engine", eng))
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server_app.app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_public_knowledge_stats_and_protected_admin_authoring_queue(self):
        pub = await self.client.get("/api/knowledge/stats")
        self.assertEqual(pub.status_code, 200)
        body = pub.json()
        self.assertEqual(body["total_canonical_questions"], 500)
        self.assertEqual(body["headline_dhhp_real"]["questions_total"], 314)
        self.assertEqual(body["headline_dhhp_real"]["hpu_real_posts_total"], 832)

        unauth = await self.client.get("/api/admin/authoring-queue")
        self.assertEqual(unauth.status_code, 401)

        auth = await self.client.get(
            "/api/admin/authoring-queue?provenance=dhhp_real",
            headers={"X-HocVu-Token": "test-admin-secret"},
        )
        self.assertEqual(auth.status_code, 200)
        qdata = auth.json()
        self.assertGreater(len(qdata["items"]), 200)
        self.assertTrue(all(it["provenance"] == "dhhp_real" for it in qdata["items"]))
        freqs = [it["frequency"] for it in qdata["items"]]
        self.assertEqual(freqs, sorted(freqs, reverse=True))

    async def test_refused_sample_qa_question_attaches_sample_reference_while_staying_refused(self):
        owner = "c" * 64
        q_sample = (
            "Tân sinh viên hạn đóng học phí nhập học trực tuyến khi nào, "
            "có phải đóng trước khi nhập học trực tiếp không, "
            "đóng ngay khi nhập học online có an toàn không?"
        )
        resp = await self.client.post(
            "/api/ask",
            json={"question": q_sample, "session_id": "sample-ref-sess", "use_ai": False},
            headers={"X-HocVu-Owner": owner},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        # Official RAG contract stays fail-closed (refused=True, references=[], grounded=False)
        self.assertTrue(data["refused"])
        self.assertEqual(data["references"], [])
        self.assertFalse(data["metadata"]["grounded"])
        # Sample reference from the 500-QA library is attached separately with clear disclaimer
        sref = data["card"].get("sample_reference")
        self.assertIsNotNone(sref)
        self.assertEqual(sref["question_id"], "Q0394")
        self.assertIn("học phí", sref["sample_answer"].lower())
        self.assertIn("Phòng Kế hoạch", sref["office_contact"])

        # Off-topic chitchat must NOT attach any unrelated sample reference
        oos = await self.client.post(
            "/api/ask",
            json={"question": "bạn chào lại toioi đi", "session_id": "sample-ref-oos", "use_ai": False},
            headers={"X-HocVu-Owner": owner},
        )
        self.assertEqual(oos.status_code, 200)
        self.assertTrue(oos.json()["refused"])
        self.assertIsNone(oos.json()["card"].get("sample_reference"))
        self.assertIsNone(oos.json()["card"].get("open_ai_explanation"))

        # Opt-in allow_open_ai produces open_ai_explanation with disclaimer while keeping refused=True
        with patch("core.llm.GroundedLLM.open_explain", return_value="Xin chào bạn! Mình là HocVu AI, bạn cần hỗ trợ gì nào?"):
            opt_in = await self.client.post(
                "/api/ask",
                json={"question": "bạn chào lại tôi đi", "session_id": "open-ai-sess", "use_ai": True, "llm_mode": "api", "allow_open_ai": True},
                headers={"X-HocVu-Owner": owner},
            )
        self.assertEqual(opt_in.status_code, 200)
        odata = opt_in.json()
        self.assertTrue(odata["refused"])
        self.assertEqual(odata["references"], [])
        self.assertFalse(odata["metadata"]["grounded"])
        exp = odata["card"].get("open_ai_explanation")
        self.assertIsNotNone(exp)
        self.assertIn("Xin chào", exp["text"])
        self.assertIn("không thay thế", exp["disclaimer"].lower())

    def test_expanded_official_hpu_tier_b_entries_and_expiry_gate(self):
        """Verify Dec 2026 official HPU corpus expansion (OneGate 28 + Zalo/Downloads official notices)."""
        kl = KnowledgeLibrary()
        self.assertGreaterEqual(len(kl.tier_b_entries), 55)
        cfg = AppConfig(semantic_enabled=False)
        corpus = build_corpus(seed=cfg.seed)
        chunks = [c for r in corpus for c in split_regulation(r, cfg.max_chunk_chars, cfg.overlap_sents)]
        searcher = HybridSearcher(cfg)
        searcher.build(chunks)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("core.engine.SESSION_DB", root / "s.db"), patch("core.engine.DOCS", root / "docs"):
                eng = HocVuEngine(cfg, searcher)
                cases = [
                    ("TB-HPU-023", "Phòng Một cửa của trường nằm ở đâu?", "101"),
                    ("TB-HPU-025", "Xin giấy xác nhận vay vốn sinh viên nộp trên OneGate thế nào?", "onegate.dhhp.edu.vn/ticket/center/1033"),
                    ("TB-HPU-026", "Bị mất thẻ sinh viên muốn cấp lại thẻ sinh viên thì nộp thủ tục ở đâu?", "1035"),
                    ("TB-HPU-033", "Cách lấy tài khoản email @hpuni.edu.vn và Office 365 200GB cho sinh viên?", "4671/TB-ĐHHP"),
                    ("TB-HPU-034", "Mức đóng BHYT bắt buộc năm 2027 cho sinh viên K24, K25, K26 là bao nhiêu và đóng qua đâu?", "683.100"),
                    ("TB-HPU-035", "Thời hạn đóng học phí học kỳ 1 năm học 2026-2027 và phí hoạt động sinh viên 100.000đ nộp ở đâu?", "4382/TB-ĐHHP"),
                    ("TB-HPU-035", "Lịch thu học phí năm học 2026-2027 học kỳ 1, học kỳ 2 đợt 1 K24 và đợt 2 K25-K27 như thế nào?", "24/01/2027"),
                    ("TB-HPU-040", "Mức thưởng danh hiệu sinh viên Xuất sắc, Giỏi và tập thể lớp theo Quyết định 5606?", "5606/QĐ-ĐHHP"),
                    ("TB-HPU-042", "Quy định bắt buộc mặc đồng phục sinh viên Trường ĐH Hải Phòng từ năm học 2026-2027 thế nào?", "3485/TB-ĐHHP"),
                    ("TB-HPU-043", "Nội quy phòng học giảng đường Trường ĐH Hải Phòng gồm những quy định gì?", "1063/QĐ-ĐHHP"),
                    ("TB-HPU-044", "Giá vé gửi xe tháng xe máy và xe đạp ở nhà xe Trường ĐH Hải Phòng là bao nhiêu?", "100.000"),
                    ("TB-HPU-045", "Thư viện Nhà C4 mở cửa ngoài giờ đến mấy giờ và có phải trả sách trước khi xét tốt nghiệp không?", "5444/TB-ĐHHP"),
                    ("TB-HPU-050", "Điểm trúng tuyển đại học chính quy năm 2026 ngành Luật và quy đổi điểm HSA TSA SPT?", "21,75"),
                    ("TB-HPU-051", "Tuyển sinh Thạc sĩ đợt 2 năm 2026 gồm những ngành nào, lệ phí và điều kiện miễn ngoại ngữ?", "157"),
                    ("TB-HPU-053", "Chính sách thu hút nhân lực chất lượng cao trợ giảng giảng viên theo Thông báo 4372?", "4372/TB-ĐHHP"),
                    ("TB-HPU-055", "Sinh viên muốn tìm việc làm qua Trung tâm Dịch vụ và Hỗ trợ sinh viên SSC thì đăng ký thế nào?", "2013/ĐHHP-SSC"),
                    ("TB-HPU-056", "Chuẩn đầu ra Ngoại ngữ, Tin học theo Quyết định 2079/QĐ-ĐHHP quy định thế nào và IELTS, TOEIC bao nhiêu thì đạt?", "2079/QĐ-ĐHHP"),
                ]
                for expected_id, q, expected_snippet in cases:
                    with self.subTest(entry=expected_id):
                        resp = eng.ask(q, session_id="expanded-tier-b", ref_date="2026-12-24", use_ai=False, record_session=False)
                        self.assertFalse(resp.refused, f"{expected_id} refused: {resp.answer}")
                        self.assertEqual(resp.references[0].rid, expected_id)
                        self.assertIn(expected_snippet, resp.answer)

                # Expired 2026 Tet holiday notice (valid_until=2026-03-01) must fail-closed on 2026-12-24
                expired_resp = eng.ask(
                    "Lịch nghỉ Tết Nguyên đán Bính Ngọ 2026 của sinh viên Trường ĐH Hải Phòng từ ngày nào?",
                    session_id="expanded-tier-b-exp",
                    ref_date="2026-12-24",
                    use_ai=False,
                    record_session=False,
                )
                self.assertTrue(expired_resp.refused)
                self.assertIn("hết thời hạn", expired_resp.answer.lower())
                self.assertIn("qua_han_ra_soat", expired_resp.answer.lower())


if __name__ == "__main__":
    unittest.main()
