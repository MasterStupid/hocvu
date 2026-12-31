"""Regression tests for the 6 code & retrieval fixes from the 27/12/2026 live retest.

Covers general mechanisms (no hardcoding) for:
- LỖI 1: Compound multi-part queries retrieve & answer every grounded part (QĐ 3457 + TB 3465)
         and transparently disclose missing sub-parts (never Label A when partial).
- LỖI 2: Active/current period notice (TB 6008, 21/12/2026) beats superseded HK I notice (TB 3216)
         without letting newer procedural catalogs (OneGate) outrank permanent Decisions (QĐ 2079);
         past-period-only notices explicitly disclose their semester/period.
- LỖI 3: Pure document-code lookup prioritizes exact rid match (QĐ 3457 / QĐ 1063), or transparently
         discloses citation-only status (VBHN 5205) with Label B — never letting an expulsion
         notice (5961/TB-ĐHHP) masquerade as the requested regulation.
- LỖI 4: In-corpus tool/definition intents ("Tính GPA giúp em", "Cách tính GPA...",
         "OneGate là gì?", "onegate la gi") return grounded instructions/overview with citation.
- LỖI 5: Freeform refused queries (Phúc khảo, KTX) refuse cleanly without off-topic
         sample_reference attachments (Q0244 / Q0310), while exact 500-QA library clicks still work.
- LỖI 6: Zero mid-clause / mid-operator truncation across splitter, _excerpt, LLM token cap,
         provider MAX_TOKENS detection, and verify_grounded_rewrite dangling-ending guard.
"""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.engine import HocVuEngine
from core.generator import _excerpt
from core.gpa_calculator import try_gpa_guide
from core.knowledge_library import KnowledgeLibrary
from core.llm import GroundedLLM, LLMError, _TRUNCATED_ENDING_RE, verify_grounded_rewrite
from core.models import Reference
from core.official_corpus import build_official_corpus
from core.scenarios import split_compound_questions
from core.searcher import HybridSearcher
from core.settings import AppConfig
from core.splitter import split_regulation


class Retest2712FixesTests(unittest.TestCase):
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
        cls.knowledge = KnowledgeLibrary()

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.engine.SESSION_DB", root / "sessions.db"))
        self.enterContext(patch("core.engine.DOCS", root / "documents"))
        self.engine = HocVuEngine(self.config, self.searcher, enable_tier_b=True, knowledge=self.knowledge)

    def ask(self, question: str, *, ref_date: str = "2026-12-27", use_ai: bool = False):
        return self.engine.ask(
            question,
            "retest-2712",
            ref_date=ref_date,
            use_context=False,
            use_ai=use_ai,
            record_session=False,
        )

    # ── LỖI 1: Compound multi-intent retrieval & honest partial disclosure ───
    def test_bug1_compound_tuition_and_deadline_covers_both_docs(self):
        subs = split_compound_questions("Học phí năm học 2026-2027 là bao nhiêu và hạn nộp khi nào?")
        self.assertEqual(len(subs), 2)

        for q in (
            "Học phí năm học 2026-2027 là bao nhiêu và hạn nộp khi nào?",
            "Học phí ngành CNTT 2026-2027 là bao nhiêu và hạn đóng học phí học kỳ 1 khi nào?",
            "Học phí năm học 2026-2027 bao nhiêu tiền, hạn nộp học phí khi nào?",
        ):
            with self.subTest(q=q):
                r = self.ask(q)
                self.assertFalse(r.refused)
                rids = {ref.rid for ref in r.references}
                self.assertIn("3457/QĐ-ĐHHP", rids)
                self.assertIn("3465/TB-ĐHHP", rids)
                # Must cite standard undergraduate program (Mục 1.1: 2.178.000 / 697.000), NOT second-major (Mục 1.3)
                self.assertIn("2.178.000", r.answer)
                self.assertIn("697.000", r.answer)
                self.assertNotIn("Chương trình đào tạo thứ 2", r.answer)
                # Must include tuition deadline dates from TB 3465
                self.assertIn("08/10/2026", r.answer)
                self.assertIn("25/10/2026", r.answer)
                self.assertFalse(_TRUNCATED_ENDING_RE.search(r.answer.strip()))

    def test_bug1_compound_partial_discloses_missing_part_and_never_label_a(self):
        r = self.ask("Học phí 2026-2027 bao nhiêu và lệ phí ký túc xá bao nhiêu?")
        self.assertFalse(r.refused)
        self.assertIn("2.178.000", r.answer)
        self.assertIn("chưa có văn bản", r.answer.lower())
        self.assertIn("ký túc xá", r.answer.lower())
        # Hard Label-A invariant: partial answer admitting missing info MUST NOT carry Label A
        self.assertEqual(r.metadata.get("confidence_tier"), "B")
        self.assertNotEqual(r.metadata.get("confidence_tier"), "A")

    # ── LỖI 2: Active current notice beats old HK I notice; permanent QĐ safe ─
    def test_bug2_retake_registration_prefers_active_tb6008_over_old_tb3216(self):
        for q in (
            "Đăng ký học lại như thế nào?",
            "Đăng ký học lại khi nào?",
            "học lại đăng ký khi nào",
            "Lịch đăng ký học lại học cải thiện điểm?",
        ):
            with self.subTest(q=q):
                r = self.ask(q, ref_date="2026-12-27")
                self.assertFalse(r.refused)
                self.assertEqual(r.references[0].rid, "6008/TB-ĐHHP")
                # Exact signed scan date of TB 6008 row 3: 18/01/2027 – 31/01/2027
                self.assertIn("18/01/2027", r.answer)
                self.assertIn("31/01/2027", r.answer)
                self.assertNotIn("3216/TB-ĐHHP", [ref.rid for ref in r.references])

        # Tier B canonical retake query also leads with active TB 6008
        r_open = self.ask("Khi nào mở đăng ký học lại?", ref_date="2026-12-27")
        self.assertFalse(r_open.refused)
        self.assertIn("6008/TB-ĐHHP", r_open.answer)
        self.assertIn("18/01/2027", r_open.answer)

    def test_bug2_recency_never_demotes_permanent_decision_under_onegate(self):
        # Regression check: OneGate (valid_from 2026-01-01) must NEVER outrank QĐ 2079 (2022-06-29) on "cdr"
        r_cdr = self.ask("cdr", ref_date="2026-12-27")
        self.assertFalse(r_cdr.refused)
        self.assertEqual(r_cdr.references[0].rid, "2079/QĐ-ĐHHP")

    def test_bug2_past_period_only_notice_discloses_period(self):
        # Asking about Ngoại ngữ cơ sở 3 (TB 3385, learning started 17/08/2026) on 2026-12-27
        # has only a past-schedule notice — must transparently disclose its semester/period.
        r = self.ask("Thời khóa biểu Ngoại ngữ cơ sở 3 học từ ngày nào?", ref_date="2026-12-27")
        self.assertFalse(r.refused)
        self.assertEqual(r.references[0].rid, "3385/TB-ĐHHP")
        self.assertIn("Lưu ý thời hiệu kỳ học", r.answer)

    # ── LỖI 3: Pure doc-code lookup vs citation-only disclosure ──────────────
    def test_bug3_vbhn5205_citation_only_disclosure_never_masquerades_as_expulsion(self):
        for q in ("VBHN 5205", "VBHN 5205 quy định những gì?", "vbhn 5205 la gi"):
            with self.subTest(q=q):
                r = self.ask(q)
                self.assertFalse(r.refused)
                self.assertIn("chưa lưu toàn văn", r.answer.lower())
                self.assertIn("Quy chế đào tạo trình độ đại học", r.answer)
                # Must not attach trailing unrelated notice title to the extracted description
                self.assertNotIn("và TB 2169", r.answer)
                # Expulsion notice must NOT be the sole/first document pretending to be VBHN 5205
                self.assertNotEqual(r.references[0].rid, "5961/TB-ĐHHP")
                # Must NEVER carry Label A when admitting missing full text
                self.assertEqual(r.metadata.get("confidence_tier"), "B")

    def test_bug3_exact_doc_codes_still_return_primary_doc_label_a(self):
        for q, expected_rid, expected_aid in (
            ("QĐ 3457", "3457/QĐ-ĐHHP", "Mục 1.1"),
            ("TB 3465", "3465/TB-ĐHHP", "Mục 1"),
            ("TB 6008", "6008/TB-ĐHHP", "Mục 1"),
            ("QĐ 1063", "1063/QĐ-ĐHHP", "Mục 1 (Khoản 1–3)"),
        ):
            with self.subTest(q=q):
                r = self.ask(q)
                self.assertFalse(r.refused)
                self.assertEqual(r.references[0].rid, expected_rid)
                self.assertEqual(r.references[0].aid, expected_aid)
                self.assertEqual(r.metadata.get("confidence_tier"), "A")

    # ── LỖI 4: In-corpus GPA guide & OneGate definition ──────────────────────
    def test_bug4_gpa_guide_and_onegate_definition(self):
        self.assertIsNotNone(try_gpa_guide("Tính GPA giúp em"))
        self.assertIsNone(try_gpa_guide("Học lại môn điểm F thì ảnh hưởng GPA thế nào?"))

        for q in ("Tính GPA giúp em", "Cách tính GPA như thế nào?", "Công thức tính điểm GPA thang 4"):
            with self.subTest(gpa=q):
                r = self.ask(q)
                self.assertFalse(r.refused)
                self.assertEqual(r.references[0].rid, "TT-08-2021-BGDDT")
                self.assertIn("Tổng số tín chỉ", r.answer)
                self.assertIn("8,5", r.answer)
                self.assertNotIn("5961/TB-ĐHHP", [ref.rid for ref in r.references])

        for q in ("OneGate là gì?", "OneGate là gì", "onegate la gi"):
            with self.subTest(onegate=q):
                r = self.ask(q)
                self.assertFalse(r.refused)
                self.assertEqual(r.references[0].rid, "ONEGATE-HPU-2026")
                self.assertEqual(r.references[0].aid, "Mục 1")
                self.assertIn("https://onegate.dhhp.edu.vn", r.answer)
                self.assertIn("28 thủ tục", r.answer)

    # ── LỖI 5: Clean refusal with ZERO off-topic sample_reference ────────────
    def test_bug5_refusals_have_no_off_topic_sample_reference(self):
        for q in (
            "Phúc khảo bài thi",
            "Thủ tục phúc khảo bài thi thế nào?",
            "thu tuc phuc khao bai thi",
            "KTX đăng ký thế nào?",
            "Lệ phí ký túc xá là bao nhiêu?",
            "ktx",
            "thời tiết hải phòng hôm nay",
        ):
            with self.subTest(q=q):
                r = self.ask(q)
                self.assertTrue(r.refused)
                self.assertEqual(r.references, [])
                self.assertIsNone(r.metadata.get("confidence_tier"))
                self.assertIsNone((r.card or {}).get("sample_reference"))

        # Direct sample-QA matcher must NOT attach Q0244 (CĐR) to generic remarking or Q0310 to short KTX asks
        self.assertIsNone(self.knowledge.match_sample_qa_reference("Thủ tục phúc khảo bài thi thế nào?"))
        self.assertIsNone(self.knowledge.match_sample_qa_reference("Lệ phí ký túc xá là bao nhiêu?"))
        # Exact 500-QA library question click still matches its exact sample
        exact_q = (
            "Tân sinh viên hạn đóng học phí nhập học trực tuyến khi nào, "
            "có phải đóng trước khi nhập học trực tiếp không, đóng ngay khi nhập học online có an toàn không?"
        )
        matched = self.knowledge.match_sample_qa_reference(exact_q)
        self.assertIsNotNone(matched)
        self.assertEqual(matched["question_id"], "Q0394")

    # ── LỖI 6: Zero mid-clause / mid-operator truncation ─────────────────────
    def test_bug6_no_mid_clause_or_dangling_operator_truncation(self):
        # 1. verify_grounded_rewrite rejects dangling comparison/operator cutoffs like "Hệ số ≤"
        base_answer = "Mức học phí học lại lớp dưới 5 sinh viên theo TB 3465/TB-ĐHHP: 1 SV nhân 3; 2 SV nhân 2; 3 SV nhân 1,5; 4 SV nhân 1,2."
        ref = Reference(
            rid="3465/TB-ĐHHP",
            reg_title="Thông báo 3465",
            aid="Mục 2",
            art_heading="Hệ số lớp dưới 5 SV",
            clause_ids=["1"],
            excerpt=base_answer,
        )
        with self.assertRaises(LLMError):
            verify_grounded_rewrite(
                "Mức học phí học lại lớp dưới 5 sinh viên: Hệ số ≤",
                question="Học phí lớp học lại dưới 5 sinh viên?",
                extractive_answer=base_answer,
                references=[ref],
            )
        with self.assertRaises(LLMError):
            verify_grounded_rewrite(
                "Theo QĐ 3457 và TB 3465, học phí gồm:",
                question="Học phí và hạn nộp?",
                extractive_answer=base_answer,
                references=[ref],
            )

        # 2. _excerpt ends at a clean sentence/clause boundary, never mid-operator
        sample_text = (
            "Mức thu học phí năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP)\n"
            "Khối ngành V: 2.178.000 đồng/tháng; ngành Công nghệ thông tin là 697.000 đồng/tín chỉ. "
            "Đối với lớp học lại dưới 5 sinh viên áp dụng Hệ số ≤ 3 tùy theo sĩ số thực tế của từng lớp học phần theo TB 3465/TB-ĐHHP."
        )
        exc = _excerpt(sample_text, limit=180)
        self.assertFalse(_TRUNCATED_ENDING_RE.search(exc.strip()), f"Truncated excerpt: {exc!r}")

        # 3. Gemini MAX_TOKENS finishReason raises LLMError so engine falls back cleanly to complete extractive text
        llm = GroundedLLM(AppConfig(llm_backend="gemini", gemini_key="test-key"))
        fake_max_tokens_resp = {
            "candidates": [
                {
                    "finishReason": "MAX_TOKENS",
                    "content": {"parts": [{"text": "Học phí CNTT 2.178.000 đồng/tháng. Hệ số ≤"}]},
                }
            ]
        }
        with patch.object(llm, "_call_http_json", return_value=fake_max_tokens_resp):
            with self.assertRaises(LLMError) as ctx:
                llm.rewrite("Học phí CNTT và hạn nộp?", base_answer, [ref], mode="api")
            self.assertIn("cắt cụt", str(ctx.exception).lower())

        # 4. No chunk of QĐ 3457, TB 3465, or TB 6008 ends mid-clause or with a dangling operator
        for c in self.chunks:
            if c.rid in {"3457/QĐ-ĐHHP", "3465/TB-ĐHHP", "6008/TB-ĐHHP"}:
                self.assertFalse(
                    _TRUNCATED_ENDING_RE.search(c.text.strip()),
                    f"Chunk {c.rid} {c.aid} ({c.cid}) looks truncated: {c.text[-60:]!r}",
                )

    # ── 5-Point Audit Hardening (31/12/2026) ─────────────────────────────────
    def test_audit_3112_compound_abbreviations_missing_gaps_and_platform(self):
        import os
        from core.llm import LLM_TIMEOUT_SECONDS
        from core.models import TestQuestion
        from core.storage_backend import blob_storage, is_durable_backend, storage_backend
        from core.blob_storage import PostgresBlobStorage

        # 1a. Shared-predicate & multi-aspect compound queries cover EVERY grounded part
        r_hp_bhyt = self.ask("Học phí và BHYT năm 2026-2027 là bao nhiêu?", ref_date="2026-12-31")
        self.assertFalse(r_hp_bhyt.refused)
        self.assertIn("2.178.000", r_hp_bhyt.answer)
        self.assertIn("683.100", r_hp_bhyt.answer)

        r_mg_hb = self.ask("Miễn giảm học phí và học bổng KKHT điều kiện thế nào?", ref_date="2026-12-31")
        self.assertFalse(r_mg_hb.refused)
        rids_mg_hb = {ref.rid for ref in r_mg_hb.references}
        self.assertIn("4438/TB-ĐHHP", rids_mg_hb)
        self.assertIn("1779/KH-ĐHHP", rids_mg_hb)

        # 1b. Combined abbreviations route to the right primary docs
        for q, expected_rid in (
            ("hp cntt", "3457/QĐ-ĐHHP"),
            ("hp clc", "3457/QĐ-ĐHHP"),
            ("dkhp hk2", "6008/TB-ĐHHP"),
            ("drl", "1057/TB-ĐHHP"),
            ("bhyt k25", "5680/TB-ĐHHP"),
        ):
            with self.subTest(abbrev=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused, f"Abbreviation {q!r} refused")
                self.assertEqual(r.references[0].rid, expected_rid)

        # tkb k26 must hit a schedule notice (3216 or 3385), NEVER 1063 classroom rules
        r_tkb_k26 = self.ask("tkb k26", ref_date="2026-12-31")
        self.assertFalse(r_tkb_k26.refused)
        self.assertIn(r_tkb_k26.references[0].rid, {"3216/TB-ĐHHP", "3385/TB-ĐHHP"})

        # Học vượt must hit 3216/TB-ĐHHP Mục 2, NEVER 1063/QĐ-ĐHHP
        r_hv = self.ask("Đăng ký học vượt làm thế nào?", ref_date="2026-12-31")
        self.assertFalse(r_hv.refused)
        self.assertEqual(r_hv.references[0].rid, "3216/TB-ĐHHP")

        # Additional VBHN 5205 phrasings never masquerade as expulsion or tuition
        for q in ("tra cứu VBHN 5205", "quy chế đào tạo 5205", "VBHN 5205/VBHN-ĐHHP"):
            with self.subTest(vbhn=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                self.assertIn("chưa lưu toàn văn", r.answer.lower())
                self.assertEqual(r.metadata.get("confidence_tier"), "B")
                self.assertNotEqual(r.references[0].rid, "5961/TB-ĐHHP")

        # 2. Speed & concise extractive fallback: timeout reduced below 25s, no duplicated headings
        self.assertLessEqual(LLM_TIMEOUT_SECONDS, 15.0)
        r_comp = self.ask("Học phí năm học 2026-2027 là bao nhiêu và hạn nộp khi nào?", ref_date="2026-12-31")
        self.assertEqual(
            r_comp.answer.count("Mức thu học phí Đào tạo đại học — Chương trình đào tạo chuẩn năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP)"),
            1,
        )

        # 3. Genuine missing-data items cleanly refuse or disclose citation-only (NEVER Label A)
        for q in (
            "Thủ tục phúc khảo bài thi thế nào?",
            "Đăng ký ký túc xá như thế nào, giá phòng bao nhiêu?",
            "Học quân sự nội trú ở đâu, mang theo gì?",
            "Lịch nghỉ Tết Nguyên đán năm 2027 khi nào?",
            "QĐ 309 quy định tiêu chí rèn luyện như thế nào?",
        ):
            with self.subTest(missing=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertTrue(r.refused, f"Expected clean refusal for missing topic: {q}")
                self.assertEqual(r.references, [])
        for q in (
            "Tiêu chí chấm điểm rèn luyện theo QĐ 58 là gì?",
            "Mức tiền học bổng khuyến khích học tập theo QĐ 2550 là bao nhiêu?",
        ):
            with self.subTest(missing_full_text=q):
                r = self.ask(q, ref_date="2026-12-31")
                if not r.refused:
                    self.assertIn("chưa lưu toàn văn", r.answer.lower())
                    self.assertNotEqual(r.metadata.get("confidence_tier"), "A")

        # 4. Standard PostgreSQL durable storage backend is wired alongside Replit & local
        with patch.dict(os.environ, {"HV_STORAGE_BACKEND": "postgres"}, clear=False):
            self.assertEqual(storage_backend(), "postgres")
            self.assertTrue(is_durable_backend())
            self.assertIsInstance(blob_storage(), PostgresBlobStorage)

        # 5. Pytest collection hygiene: TestQuestion is marked non-test
        self.assertFalse(TestQuestion.__test__)

    # ── Live 31/12/2026 40-Question Audit Regressions ────────────────────────
    def test_retest_3112_40q_audit_guarantees(self):
        # 1. Compound splitting: mandatory examples + partial missing disclosure
        r_hp_han = self.ask("Học phí CNTT bao nhiêu và hạn đóng khi nào?", ref_date="2026-12-31")
        self.assertFalse(r_hp_han.refused)
        rids_hp_han = {r.rid for r in r_hp_han.references}
        self.assertIn("3457/QĐ-ĐHHP", rids_hp_han)
        self.assertIn("3465/TB-ĐHHP", rids_hp_han)
        self.assertIn("2.178.000", r_hp_han.answer)
        self.assertIn("08/10/2026", r_hp_han.answer)

        r_ielts_th = self.ask("IELTS 5.0 và tin học 7,0 có đạt chuẩn đầu ra không?", ref_date="2026-12-31")
        self.assertFalse(r_ielts_th.refused)
        self.assertIn("2079/QĐ-ĐHHP", {r.rid for r in r_ielts_th.references})
        self.assertIn("Kết luận vế Ngoại ngữ (IELTS 5.0)", r_ielts_th.answer)
        self.assertIn("Kết luận vế Tin học (điểm 7,0/10)", r_ielts_th.answer)
        self.assertIn("Đạt", r_ielts_th.answer)

        r_hp_pk = self.ask("Học phí CNTT bao nhiêu và thủ tục phúc khảo thế nào?", ref_date="2026-12-31")
        self.assertFalse(r_hp_pk.refused)
        self.assertIn("2.178.000", r_hp_pk.answer)
        self.assertIn("chưa đủ căn cứ", r_hp_pk.answer.lower())
        self.assertEqual(r_hp_pk.metadata.get("confidence_tier"), "B")

        r_qtkd = self.ask("Học phí ngành QTKD bao nhiêu và đóng qua đâu?", ref_date="2026-12-31")
        self.assertFalse(r_qtkd.refused)
        self.assertEqual({r.rid for r in r_qtkd.references}, {"3457/QĐ-ĐHHP", "4382/TB-ĐHHP"})

        # 2. Combined multi-abbreviations (accented & unaccented): BHYT, KTX, GPA, VBHN, CĐR, ĐRL, TKB, GDQP
        for q in ("BHYT và KTX năm 2026-2027 thế nào?", "bhyt va ktx nam 2026-2027 the nao?"):
            with self.subTest(bhyt_ktx=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                self.assertIn("683.100", r.answer)
                self.assertIn("chưa đủ căn cứ", r.answer.lower())
                self.assertEqual(r.metadata.get("confidence_tier"), "B")

        for q in ("CĐR tiếng Anh và ĐRL tính thế nào?", "cdr va drl tinh the nao?"):
            with self.subTest(cdr_drl=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                rids = {ref.rid for ref in r.references}
                self.assertIn("2079/QĐ-ĐHHP", rids)
                self.assertIn("1057/TB-ĐHHP", rids)
                self.assertNotIn("24-QĐ/HSV", rids)

        for q in ("TKB K26 và GDQP đóng bao nhiêu?", "tkb k26 va gdqp dong bao nhieu"):
            with self.subTest(tkb_gdqp=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                rids = {ref.rid for ref in r.references}
                self.assertIn("3216/TB-ĐHHP", rids)
                self.assertIn("3457/QĐ-ĐHHP", rids)
                self.assertIn("2.178.000", r.answer)

        for q in ("GPA và VBHN 5205 quy định thế nào?", "gpa va vbhn 5205"):
            with self.subTest(gpa_vbhn=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                self.assertIn("TT-08-2021-BGDDT", {ref.rid for ref in r.references})
                self.assertIn("chưa lưu toàn văn", r.answer.lower())

        r_hp_dkhp = self.ask("hp cntt va dkhp hk2", ref_date="2026-12-31")
        self.assertFalse(r_hp_dkhp.refused)
        self.assertEqual({ref.rid for ref in r_hp_dkhp.references}, {"3457/QĐ-ĐHHP", "6008/TB-ĐHHP"})

        # 3. Year consistency (BHYT 2026-2027 only TB 5680, zero 2025-2026) & latest retake TB 6008
        for q in ("BHYT năm 2026-2027 đóng bao nhiêu tiền?", "bhyt 2026 2027 k25 dong bao nhieu"):
            with self.subTest(bhyt_year=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                self.assertIn("683.100", r.answer)
                self.assertIn("398.475", r.answer)
                self.assertIn("5680/TB-ĐHHP", r.answer)
                self.assertNotIn("2025-2026", r.answer)
                self.assertNotIn("2025–2026", r.answer)

        for q in ("Đăng ký học lại khi nào và ở đâu?", "hoc lai dang ky khi nao"):
            with self.subTest(retake=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                self.assertEqual({ref.rid for ref in r.references}, {"6008/TB-ĐHHP"})
                self.assertIn("18/01/2027", r.answer)

        # 4. Short definitions with official links
        for q in ("OneGate là gì", "onegate la gi"):
            with self.subTest(onegate=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                self.assertIn("https://onegate.dhhp.edu.vn", r.answer)
        for q in ("GPA tính thế nào theo quy chế", "gpa tinh the nao theo quy che"):
            with self.subTest(gpa_def=q):
                r = self.ask(q, ref_date="2026-12-31")
                self.assertFalse(r.refused)
                self.assertIn("08/2021/TT-BGDĐT", r.answer)
                self.assertIn("https://sv.dhhp.edu.vn", r.answer)

        # 5. Uniform-credit GPA calculator, multi-turn tuition follow-up, and clean graduation refusal
        r_calc = self.ask("Tính GPA giúp mình: 3 môn 3 tín chỉ được 8.0, 7.5, 7.6", ref_date="2026-12-31")
        self.assertFalse(r_calc.refused)
        self.assertIn("7,70 / 10", r_calc.answer)
        self.assertIn("3,00 / 4,00", r_calc.answer)

        r_fu1 = self.engine.ask(
            "Học phí ngành CNTT năm 2026-2027 là bao nhiêu?",
            "fu-3112",
            ref_date="2026-12-31",
            use_context=True,
            record_session=True,
        )
        r_fu2 = self.engine.ask(
            "Còn hạn nộp thì sao?",
            "fu-3112",
            ref_date="2026-12-31",
            use_context=True,
            record_session=True,
        )
        self.assertFalse(r_fu1.refused)
        self.assertFalse(r_fu2.refused)
        self.assertEqual(r_fu2.references[0].rid, "3465/TB-ĐHHP")
        self.assertNotIn("5680/TB-ĐHHP", {ref.rid for ref in r_fu2.references})

        r_xettn = self.ask("Điều kiện xét tốt nghiệp đại học là gì?", ref_date="2026-12-31")
        self.assertTrue(r_xettn.refused)
        self.assertEqual(r_xettn.references, [])

        # KTX comma-clause refusal must NOT leak to library opening hours
        r_ktx_open = self.ask("Ký túc xá có mở cửa không, thời gian mở cửa thế nào?", ref_date="2026-12-31")
        self.assertTrue(r_ktx_open.refused)
        self.assertEqual(r_ktx_open.references, [])


if __name__ == "__main__":
    unittest.main()
