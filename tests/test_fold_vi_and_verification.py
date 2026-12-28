"""Symmetric Vietnamese diacritic folding (`fold_vi`) & verification suite (`bo_kiem_chung_sau_sua.md`).

Covers:
- Unit tests for `fold_vi` and `fold_vi_tokens` (đ/Đ, stacked diacritics, 3 doc-code forms, empty/punct)
- Stored `folded_text` backfill and display-original invariant (folded text never exposed to UI/API)
- Accented vs unaccented symmetry across all 9 required topic pairs
- A1–A7 verification checks (exact A1 query, A2 two-turn follow-up, A3 Label-A invariant,
  A4 leave-of-absence condition partial guidance, A5 F-grade retake & GPA, A6 remarking, A7 KTX)
- Unaccented out-of-scope refusals (weather, restaurants)
- Group B non-regression (QĐ 1063/QĐ1063/QĐ-1063, VBHN 5205/VBHN5205, QĐ 2079, BHYT, TKB, GPA 7.71/3.14)
- Group C minor fixes (C1 deduplicated QĐ 2079 notes, C2 transparent VBHN 5205 version label)
"""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.engine import HocVuEngine, _answer_admits_missing_info, _is_llm_refusal
from core.knowledge_library import KnowledgeLibrary, TierBCompiledEntry
from core.models import Chunk
from core.nlp import fold_vi, fold_vi_tokens
from core.official_corpus import build_official_corpus
from core.searcher import HybridSearcher
from core.settings import AppConfig
from core.splitter import split_regulation


class FoldViUnitTests(unittest.TestCase):
    def test_d_stroke_and_stacked_diacritics(self):
        self.assertEqual(fold_vi("Đào tạo Đại học Hải Phòng"), "dao tao dai hoc hai phong")
        self.assertEqual(fold_vi("điện thoại ĐRL đỗ đại học"), "dien thoai drl do dai hoc")
        # Stacked diacritics: ế, ộ, ữ, ậ, ệ, ổ, ỡ, ự, ằ, ắ, ẵ, ặ, ề, ễ, ể
        self.assertEqual(
            fold_vi("Tiếng Việt: kế hoạch, hội đồng, ngữ văn, bậc 3/6, điểm rèn luyện, nỗ lực, bằng cấp"),
            "tieng viet ke hoach hoi dong ngu van bac 3 6 diem ren luyen no luc bang cap",
        )
        self.assertEqual(fold_vi("ế ộ ữ ậ ệ ổ ỡ ự ằ ắ ẵ ặ ề ễ ể"), "e o u a e o o u a a a a e e e")

    def test_doc_code_three_forms_fold_identically(self):
        self.assertEqual(fold_vi("QĐ1063"), "qd 1063")
        self.assertEqual(fold_vi("QĐ-1063"), "qd 1063")
        self.assertEqual(fold_vi("QĐ 1063"), "qd 1063")
        self.assertEqual(fold_vi("qd1063"), "qd 1063")

        self.assertEqual(fold_vi("VBHN5205"), "vbhn 5205")
        self.assertEqual(fold_vi("VBHN-5205"), "vbhn 5205")
        self.assertEqual(fold_vi("VBHN 5205"), "vbhn 5205")

        self.assertEqual(fold_vi("CTSV03"), "ctsv 03")
        self.assertEqual(fold_vi("CTSV-03"), "ctsv 03")
        self.assertEqual(fold_vi("CTSV 03"), "ctsv 03")

        # fold_vi_tokens retains BOTH split tokens and joined code token symmetrically
        for variant in ("CTSV03", "CTSV-03", "CTSV 03"):
            toks = fold_vi_tokens(variant)
            self.assertIn("ctsv", toks)
            self.assertIn("03", toks)
            self.assertIn("ctsv03", toks)

    def test_empty_and_punctuation_only_strings(self):
        self.assertEqual(fold_vi(""), "")
        self.assertEqual(fold_vi("   \t\n  "), "")
        self.assertEqual(fold_vi("---!!!...???/()[]"), "")
        self.assertEqual(fold_vi_tokens(""), [])
        self.assertEqual(fold_vi_tokens("...---!!!"), [])

    def test_backfill_and_display_original_invariant(self):
        # Legacy chunk dict without folded_text must auto-backfill via fold_vi
        legacy_chunk_dict = {
            "cid": "c1",
            "rid": "1063/QĐ-ĐHHP",
            "reg_title": "Quyết định nội quy giảng đường",
            "version": "2024",
            "valid_from": "2024-01-01",
            "valid_until": None,
            "aid": "Điều 4",
            "art_heading": "Nội quy phòng học",
            "clause_ids": ["1"],
            "text": "Nội quy phòng học\nSinh viên giữ gìn vệ sinh giảng đường.",
            "seq": 1,
        }
        chunk = Chunk.from_dict(legacy_chunk_dict)
        self.assertIn("1063 qd dhhp", chunk.folded_text)
        self.assertIn("noi quy phong hoc", chunk.folded_text)
        self.assertIn("giang duong", chunk.folded_text)
        # Original accented text untouched
        self.assertIn("Nội quy phòng học", chunk.text)

        # Legacy TierBCompiledEntry dict without folded_text/folded_questions must auto-backfill
        legacy_tb = {
            "entry_id": "TB-TEST",
            "category": "Học phí",
            "canonical_target": "Học phí năm học 2026-2027 đóng khi nào?",
            "match_questions": ["Lịch thu học phí 2026-2027"],
            "required_anchor_groups": [["học phí"], ["2026"]],
            "forbidden_terms": [],
            "answer": "Thông báo 4382/TB-ĐHHP quy định lịch thu học phí.",
            "confidence_tier": "B",
            "source_title": "Thông báo 4382/TB-ĐHHP",
            "source_url": "https://sv.dhhp.edu.vn/",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-06-30",
        }
        ent = TierBCompiledEntry.from_dict(legacy_tb)
        self.assertIn("4382 tb dhhp", ent.folded_text)
        self.assertIn("hoc phi nam hoc 2026 2027 dong khi nao", ent.folded_questions)

        # Public sample_qa_library must never leak folded_* fields and must keep accented display text
        kb = KnowledgeLibrary()
        res = kb.sample_qa_library(query="hoc phi 2026", page=1, page_size=5)
        self.assertGreater(res["total_filtered"], 0)
        for item in res["items"]:
            self.assertNotIn("folded_text", item)
            self.assertNotIn("folded_question", item)


class VerificationSuiteTests(unittest.TestCase):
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

    def ask(self, question: str, *, session_id: str = "verif-s", use_context: bool = False, record_session: bool = False, use_ai: bool = False):
        return self.engine.ask(
            question,
            session_id,
            ref_date="2026-12-24",
            use_context=use_context,
            use_ai=use_ai,
            record_session=record_session,
        )

    # ── Accented / Unaccented Symmetry (all required pairs) ──────────────────
    def test_accented_unaccented_symmetry_all_required_pairs(self):
        pairs = [
            ("hoc_phi_2026_2027", "học phí năm học 2026-2027 là bao nhiêu", "hoc phi nam hoc 2026-2027 la bao nhieu", False, "TB-HPU-035"),
            ("lich_thu_hoc_phi", "lịch thu học phí năm học 2026-2027 khi nào?", "lich thu hoc phi nam hoc 2026-2027 khi nao?", False, "TB-HPU-035"),
            ("dk_bao_luu", "điều kiện bảo lưu kết quả học tập", "dieu kien bao luu ket qua hoc tap", False, "TB-HPU-027"),
            ("tt_bao_luu", "thủ tục bảo lưu kết quả học tập như thế nào?", "thu tuc bao luu ket qua hoc tap nhu the nao?", False, "TB-HPU-027"),
            ("phuc_khao", "thủ tục phúc khảo bài thi thế nào?", "thu tuc phuc khao bai thi the nao?", True, None),
            ("hoc_lai_diem_f", "học lại môn điểm F thì ảnh hưởng GPA thế nào?", "hoc lai mon diem f thi anh huong gpa the nao?", False, "TB-HPU-016"),
            ("ky_tuc_xa", "ký túc xá đăng ký thế nào?", "ky tuc xa dang ky the nao?", True, None),
            ("cdr_cntt", "chuẩn đầu ra ngành CNTT", "chuan dau ra nganh cntt", False, "TB-HPU-056"),
            ("bhyt_2027", "mức đóng bảo hiểm y tế sinh viên năm 2027 là bao nhiêu?", "muc dong bao hiem y te sinh vien nam 2027 la bao nhieu?", False, "TB-HPU-034"),
        ]
        for label, q_acc, q_no, expected_refused, expected_rid in pairs:
            with self.subTest(pair=label):
                r_acc = self.ask(q_acc)
                r_no = self.ask(q_no)
                self.assertEqual(r_acc.refused, expected_refused, f"{label} accented refused mismatch")
                self.assertEqual(r_no.refused, expected_refused, f"{label} unaccented refused mismatch")
                top_acc = r_acc.references[0].rid if r_acc.references else None
                top_no = r_no.references[0].rid if r_no.references else None
                self.assertEqual(top_acc, top_no, f"{label} top-1 mismatch: {top_acc} vs {top_no}")
                self.assertEqual(top_acc, expected_rid, f"{label} unexpected top-1: {top_acc}")
                if not expected_refused:
                    # Display must always retain original accented Vietnamese text
                    self.assertTrue(any(ord(ch) > 127 for ch in r_no.answer), f"{label} answer missing accented text")

    # ── A1: Verbatim unaccented tuition query ────────────────────────────────
    def test_a1_verbatim_unaccented_tuition_2026_2027(self):
        resp = self.ask("hoc phi nam hoc 2026-2027 la bao nhieu")
        self.assertFalse(resp.refused)
        self.assertEqual(resp.references[0].rid, "TB-HPU-035")
        self.assertIn("08/10/2026", resp.answer)
        self.assertIn("4382/TB-ĐHHP", resp.answer)
        self.assertIn("3457", resp.answer)
        self.assertIn("697.000", resp.answer)
        self.assertIn("19/07/2027", resp.answer)
        self.assertEqual(resp.metadata.get("confidence_tier"), "B")

    # ── A2: Two-turn follow-up on score conversion -> priority points >= 22.5 ─
    def test_a2_two_turn_followup_priority_score_22_5(self):
        for sid, turn2 in (
            ("a2-s1", "Thế còn điểm ưu tiên khi tổng điểm từ 22,5 trở lên thì tính thế nào?"),
            ("a2-s2", "Điểm ưu tiên khi tổng từ 22,5 thì sao?"),
            ("a2-s3", "con diem uu tien khi tong tu 22,5 tro len thi tinh the nao?"),
        ):
            with self.subTest(turn2=turn2):
                r1 = self.ask(
                    "Điểm quy đổi học bạ cao hơn điểm chuẩn thì có đỗ không?",
                    session_id=sid, use_context=True, record_session=True,
                )
                self.assertFalse(r1.refused)
                self.assertEqual(r1.references[0].rid, "TB-HPU-001")

                r2 = self.ask(turn2, session_id=sid, use_context=True, record_session=True)
                self.assertFalse(r2.refused)
                self.assertEqual(r2.references[0].rid, "TB-HPU-001")
                self.assertIn("22,50", r2.answer)
                self.assertIn("7,50", r2.answer)
                self.assertNotIn("1779/KH-ĐHHP", [r.rid for r in r2.references])

        # Unrelated follow-up after Turn 1 must still refuse cleanly
        r1 = self.ask(
            "Điểm quy đổi học bạ cao hơn điểm chuẩn thì có đỗ không?",
            session_id="a2-oos", use_context=True, record_session=True,
        )
        self.assertFalse(r1.refused)
        r_oos = self.ask("Thế còn wifi ký túc xá?", session_id="a2-oos", use_context=True, record_session=True)
        self.assertTrue(r_oos.refused)
        self.assertEqual(r_oos.references, [])

    # ── A3: Hard Label-A invariant & CNTT CĐR ────────────────────────────────
    def test_a3_label_a_invariant_and_cdr_cntt(self):
        # Refusal or missing-detail admission by LLM MUST strip references and NEVER keep Label A
        self.assertTrue(_is_llm_refusal("Tài liệu hiện có chưa nêu cụ thể về chuẩn đầu ra ngành CNTT."))
        self.assertTrue(_answer_admits_missing_info("Kho văn bản hiện có chưa lưu toàn văn VBHN 5205."))

        with patch.object(
            self.engine.llm,
            "rewrite",
            return_value="Tài liệu hiện có không có thông tin chi tiết về chuẩn đầu ra ngành CNTT.",
        ):
            r_llm_ref = self.ask("chuẩn đầu ra ngành CNTT", use_ai=True)
        self.assertTrue(r_llm_ref.refused)
        self.assertEqual(r_llm_ref.references, [])
        self.assertIsNone(r_llm_ref.metadata.get("confidence_tier"))
        self.assertNotIn("confidence_tier", r_llm_ref.card)

        # In normal grounded mode, CNTT CĐR cites QĐ 2079 (IT exempt + Foreign Language Bậc 3/6 / HSK 3)
        r_cntt = self.ask("chuẩn đầu ra ngành CNTT")
        self.assertFalse(r_cntt.refused)
        self.assertIn("2079/QĐ-ĐHHP", r_cntt.answer)
        self.assertIn("CNTT", r_cntt.answer)

        # Bare abbreviation `cdr` still resolves cleanly to QĐ 2079
        r_cdr = self.ask("cdr")
        self.assertFalse(r_cdr.refused)
        self.assertTrue(r_cdr.references)

    # ── A4: Leave-of-absence condition honest partial guidance (never A) ─────
    def test_a4_leave_of_absence_conditions_honest_partial_and_never_label_a(self):
        for q in ("điều kiện bảo lưu là gì?", "dieu kien bao luu ket qua hoc tap"):
            with self.subTest(q=q):
                resp = self.ask(q)
                self.assertFalse(resp.refused)
                self.assertIn("5205", resp.answer)
                self.assertIn("CTSV03", resp.answer)
                self.assertIn("https://onegate.dhhp.edu.vn/ticket/center/1030", resp.answer)
                self.assertEqual(resp.metadata.get("confidence_tier"), "B")
                self.assertNotEqual(resp.metadata.get("confidence_tier"), "A")

    # ── A5, A6, A7 & Unaccented Out-Of-Scope ─────────────────────────────────
    def test_a5_a6_a7_and_unaccented_oos(self):
        # A5: Retake F + GPA stays on topic (Thông tư 08/2021), never scholarship
        r_f = self.ask("học lại môn điểm F thì ảnh hưởng GPA thế nào?")
        self.assertFalse(r_f.refused)
        self.assertEqual(r_f.references[0].rid, "TB-HPU-016")
        self.assertIn("GPA", r_f.answer)
        self.assertNotIn("1779/KH-ĐHHP", [r.rid for r in r_f.references])

        # A6: Remarking refuses cleanly with zero off-topic drift
        for q in ("thủ tục phúc khảo bài thi", "thu tuc phuc khao bai thi"):
            r_pk = self.ask(q)
            self.assertTrue(r_pk.refused)
            self.assertEqual(r_pk.references, [])
            self.assertIsNone(r_pk.metadata.get("confidence_tier"))

        # A7: KTX both abbreviated & full (accented/unaccented) refuse cleanly (NEVER 1063/QĐ-ĐHHP)
        for q in ("ktx", "ký túc xá đăng ký thế nào?", "ky tuc xa dang ky the nao?", "le phi ky tuc xa"):
            r_ktx = self.ask(q)
            self.assertTrue(r_ktx.refused, f"Expected refusal for {q}, got {r_ktx.references}")
            self.assertEqual(r_ktx.references, [])
            self.assertIsNone(r_ktx.metadata.get("confidence_tier"))

        # Unaccented out-of-scope: weather, restaurants
        for q in (
            "thoi tiet hai phong hom nay the nao",
            "quan an ngon gan truong dai hoc hai phong",
            "tra sua gan cong truong dhhp",
        ):
            r_oos = self.ask(q)
            self.assertTrue(r_oos.refused, f"Expected OOS refusal for {q}, got {r_oos.references}")
            self.assertEqual(r_oos.references, [])
            self.assertIsNone(r_oos.metadata.get("confidence_tier"))

    # ── Group B: Non-regression including 3 doc-code forms & GPA 7.71/3.14 ───
    def test_group_b_non_regression(self):
        for q in ("QĐ 1063", "QĐ1063", "QĐ-1063", "qd1063"):
            r = self.ask(q)
            self.assertFalse(r.refused, f"Failed for {q}")
            self.assertEqual(r.references[0].rid, "1063/QĐ-ĐHHP")
            self.assertEqual(r.metadata.get("confidence_tier"), "A")

        for q in ("VBHN 5205", "VBHN5205", "VBHN-5205", "vbhn5205"):
            r = self.ask(q)
            self.assertFalse(r.refused, f"Failed for {q}")
            self.assertIn("5205", r.answer)
            self.assertIn("chưa lưu toàn văn", r.answer.lower())
            self.assertIn("quy chế đào tạo", r.answer.lower())
            # Must NEVER carry Label A when admitting the archive lacks the full text
            self.assertEqual(r.metadata.get("confidence_tier"), "B")
            self.assertNotEqual(r.metadata.get("confidence_tier"), "A")

        for q in ("QĐ 2079", "QĐ2079", "QĐ-2079"):
            r = self.ask(q)
            self.assertFalse(r.refused, f"Failed for {q}")
            self.assertEqual(r.references[0].rid, "2079/QĐ-ĐHHP")
            self.assertEqual(r.metadata.get("confidence_tier"), "A")

        # BHYT abbreviated & full -> 683.100
        for q in ("bhyt đóng bao nhiêu tiền", "mức đóng bảo hiểm y tế sinh viên năm 2027 là bao nhiêu"):
            r = self.ask(q)
            self.assertFalse(r.refused)
            self.assertIn("683.100", r.answer)

        # Schedule / TKB -> sv.dhhp.edu.vn
        r_tkb = self.ask("Xem lịch học thời khóa biểu ở đâu?")
        self.assertFalse(r_tkb.refused)
        self.assertIn("sv.dhhp.edu.vn", r_tkb.answer)

        # GPA exact default: 3TC*8.0 + 2TC*8.0 + 2TC*7.0 = 54/7 = 7.71 (scale 10), 3.00 (5-level scale 4)
        for q_gpa in (
            "Tính GPA: môn 1 3 tín chỉ được 8.0, môn 2 2 tín chỉ được 8.0, môn 3 2 tín chỉ được 7.0",
            "Tính GPA: 3TC×8,0 + 2TC×8,0 + 2TC×7,0",
        ):
            r_gpa = self.ask(q_gpa)
            self.assertFalse(r_gpa.refused)
            self.assertIn("7,71", r_gpa.answer)
            self.assertIn("3,00", r_gpa.answer)

    # ── Group C: Minor fixes (C1 no dup notes on QĐ 2079, C2 VBHN 5205 label) ─
    def test_group_c_minor_fixes(self):
        r2079 = self.ask("QĐ 2079")
        self.assertFalse(r2079.refused)
        notes_texts = [n["text"] for n in (r2079.card or {}).get("notes", [])]
        self.assertEqual(len(notes_texts), len(set(notes_texts)), f"Duplicate notes found: {notes_texts}")

        r5205 = self.ask("VBHN 5205")
        self.assertFalse(r5205.refused)
        self.assertIn("chưa lưu toàn văn", r5205.answer.lower())
        self.assertIn("dẫn chiếu", r5205.answer.lower())

    # ── New official documents (2026-12-25): QĐ 3457, TB 3465, TB 6008 ───────
    def test_new_docs_qd3457_tb3465_tb6008_accented_and_unaccented(self):
        for q, expected_rid in (
            ("QĐ 3457", "3457/QĐ-ĐHHP"),
            ("QĐ3457", "3457/QĐ-ĐHHP"),
            ("qd-3457", "3457/QĐ-ĐHHP"),
            ("TB 3465", "3465/TB-ĐHHP"),
            ("TB3465", "3465/TB-ĐHHP"),
            ("TB 6008", "6008/TB-ĐHHP"),
            ("TB6008", "6008/TB-ĐHHP"),
        ):
            with self.subTest(doc_code=q):
                r = self.ask(q)
                self.assertFalse(r.refused, f"Failed doc code lookup {q}")
                self.assertEqual(r.references[0].rid, expected_rid)
                self.assertEqual(r.metadata.get("confidence_tier"), "A")

        # QĐ 3457 specific rates (accented & unaccented)
        for q, expected_token in (
            ("Học phí 1 tín chỉ ngành Công nghệ thông tin là bao nhiêu?", "697.000"),
            ("hoc phi 1 tin chi nganh cntt la bao nhieu", "697.000"),
            ("Học phí ngành Thương mại điện tử bao nhiêu tiền một tín chỉ?", "600.000"),
            ("Học phí chương trình chất lượng cao Thiết kế game và vi mạch bán dẫn là bao nhiêu?", "1.045.000"),
            ("Học phí chương trình đào tạo thứ 2 bao nhiêu một tín chỉ?", "589.000"),
            ("Học phí đào tạo sau đại học thạc sĩ tiến sĩ là bao nhiêu?", "4.992.500"),
            ("Học phí học phần Giáo dục Quốc phòng là bao nhiêu?", "2.178.000"),
        ):
            with self.subTest(qd3457=q):
                r = self.ask(q)
                self.assertFalse(r.refused, f"Expected grounded answer for: {q}")
                self.assertEqual(r.references[0].rid, "3457/QĐ-ĐHHP")
                self.assertEqual(r.metadata.get("confidence_tier"), "A")
                self.assertIn(expected_token, r.answer)

        # TB 3465 <5 student retake multiplier (accented & unaccented)
        for q in (
            "Lớp học lại dưới 5 sinh viên học phí tính thế nào?",
            "lop hoc lai duoi 5 sinh vien hoc phi tinh the nao",
        ):
            with self.subTest(tb3465=q):
                r = self.ask(q)
                self.assertFalse(r.refused, f"Expected grounded answer for: {q}")
                self.assertIn("3465/TB-ĐHHP", r.references[0].rid)
                self.assertIn("1,5", r.answer)
                self.assertIn("1,2", r.answer)

        # TB 6008 HK II 2026-2027 retake registration for K24 & earlier (accented & unaccented)
        for q in (
            "Đăng ký học lại học cải thiện điểm học kỳ 2 năm học 2026-2027 cho khóa 24 khi nào?",
            "dang ky hoc lai hoc cai thien diem hoc ky 2 nam hoc 2026-2027 cho khoa 24 khi nao",
        ):
            with self.subTest(tb6008=q):
                r = self.ask(q)
                self.assertFalse(r.refused, f"Expected grounded answer for: {q}")
                self.assertIn("18/01/2027", r.answer)
                self.assertIn("31/01/2027", r.answer)


if __name__ == "__main__":
    unittest.main()
