"""Regression tests grounded in the real 217-question (500-post) sinhvien.dhhp dataset."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.corpus import build_corpus
from core.engine import HocVuEngine
from core.searcher import HybridSearcher
from core.settings import AppConfig
from core.splitter import split_regulation

ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / "data" / "fanpage_sinhvien_dhhp.json"
OUT_OF_SCOPE_CATEGORIES = {
    "Tuyển sinh & nhập học",
    "Học phí",
    "Giấy tờ, hành chính & tài khoản sinh viên",
    "Ký túc xá & đời sống",
    "Quân sự (GDQP-AN)",
}


class FanpageRealStudentQueriesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        cls.config = AppConfig(semantic_enabled=False)
        cls.corpus = build_corpus(seed=cls.config.seed)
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
        self.engine = HocVuEngine(self.config, self.searcher, enable_tier_b=False)

    def ask(self, question: str):
        return self.engine.ask(
            question,
            "fanpage-test",
            ref_date="2026-10-20",
            use_context=False,
            record_session=False,
        )

    def test_saved_fanpage_dataset_integrity(self):
        self.assertEqual(self.dataset["total_posts"], 500)
        self.assertEqual(self.dataset["total_canonical_questions"], 217)
        items = self.dataset["items"]
        self.assertEqual(len(items), 217)
        self.assertEqual(sum(int(item["frequency"]) for item in items), 500)
        categories = {item["category"] for item in items}
        self.assertEqual(len(categories), 12)

    def test_baseline_off_topic_false_positives_are_eliminated(self):
        off_topic_queries = (
            "Trường có đào tạo từ xa không?",
            "Thứ Bảy phòng Đào tạo có làm việc không?",
            "Ngành Ngôn ngữ Trung của trường học như thế nào?",
            "Nên học ngành Văn học hay Kế toán doanh nghiệp của trường?",
            "Các ngành công nghệ của trường học như thế nào?",
            "Ngành Ngôn ngữ Anh của trường học như thế nào?",
            "Ngành Điện công nghiệp và dân dụng của trường học như thế nào?",
            "Nên học ngành Điện cơ hay Công nghệ thông tin?",
            "Trường có bỏ ngành Việt Nam học không?",
            "Ngành Kế toán nên chọn chuyên ngành nào?",
            "Điểm bằng đúng điểm chuẩn thì có phải xét tiêu chí phụ không?",
            "Đăng ký ký túc xá chỉ để ngủ trưa có được không?",
            "Đi thực tập có đổi sang trường/địa điểm thực tập khác được không?",
            "Xét tuyển học bạ: trường có xét không, thủ tục/các bước đăng ký và thời gian nộp hồ sơ như thế nào?",
            "Có chứng chỉ HSK3 có được vào ngành Ngôn ngữ Trung không?",
            "Trường có nhận học sinh tốt nghiệp GDTX (giáo dục thường xuyên) không?",
            "Trường có tổ chức thi chứng chỉ tiếng Anh B2 không, đăng ký thế nào?",
            "Môn Công nghệ số có khác môn Tin học cơ sở không?",
            "Đăng ký học lại nhiều môn cùng kỳ thì lịch thi có bị trùng không?",
            "Ngành Sư phạm Tiểu học có được đăng ký học thêm tiếng Anh để dạy tiểu học bằng tiếng Anh không?",
        )
        for query in off_topic_queries:
            with self.subTest(query=query):
                resp = self.ask(query)
                self.assertTrue(resp.refused, f"Expected safe refusal for off-topic query: {query} -> {resp.references}")
                self.assertEqual(resp.references, [])

    def test_all_out_of_scope_fanpage_categories_refuse_safely(self):
        for item in self.dataset["items"]:
            if item["category"] in OUT_OF_SCOPE_CATEGORIES:
                with self.subTest(id=item["id"], question=item["canonical_question"]):
                    resp = self.ask(item["canonical_question"])
                    self.assertTrue(
                        resp.refused,
                        f"Out-of-scope fanpage item {item['id']} ({item['category']}) should refuse: "
                        f"{item['canonical_question']} -> {[(r.rid, r.aid) for r in resp.references]}",
                    )

    def test_grounded_enrolled_student_fanpage_questions_cite_exact_articles(self):
        cases = (
            (
                "Muốn chuyển ngành thì làm thế nào, điều kiện và thủ tục ra sao?",
                "QD-DKHP-HPU-2026",
                "Điều 4",
                "chuyển ngành",
            ),
            (
                "Trường có cho học song ngành không, nên đổi ngành hay học song ngành thì tốt hơn khi học không tốt?",
                "QD-DTDC-HPU-2026",
                "Điều 6",
                "2.8",
            ),
            (
                "Muốn mở lớp học phần/học lại/học cải thiện theo nhu cầu (gom sinh viên cùng nợ môn hoặc cùng nhu cầu) thì cần bao nhiêu người, đăng ký/đề nghị mở lớp như thế nào, khi nào học?",
                "QD-DKHP-HPU-2026",
                "Điều 3",
                "15 sinh viên",
            ),
            (
                "Chứng chỉ MOS có quy đổi chuẩn đầu ra Tin học được không? TOEIC quy đổi chuẩn đầu ra tiếng Anh cần bao nhiêu điểm?",
                "QD-CCDR-HPU-2026",
                "Điều 3",
                "700/1000",
            ),
            (
                "Trường có thi/kiểm tra tiếng Anh đầu vào không? Chuẩn đầu ra tiếng Anh cần TOEIC/IELTS bao nhiêu điểm?",
                "QD-CCDR-HPU-2026",
                "Điều 1",
                "kiểm tra tiếng Anh đầu vào",
            ),
            (
                "Kiểm tra thông tin chứng chỉ trên trang sinh viên thì xem ở mục nào?",
                "QD-CCDR-HPU-2026",
                "Điều 4",
                "mục Chứng chỉ",
            ),
            (
                "Kiểm tra tiếng Anh đầu vào không đạt thì có phải đóng thêm tiền học tiếng Anh không?",
                "QD-CCDR-HPU-2026",
                "Điều 1",
                "bổ trợ",
            ),
            (
                "Đăng ký học phần rồi thì lịch học cụ thể như thế nào, xem ở đâu?",
                "QD-DKHP-HPU-2026",
                "Điều 1",
                "Thời khóa biểu",
            ),
            (
                "Muốn rút hoặc đổi học phần đã đăng ký (ví dụ ngoại ngữ 2) thì xin rút như thế nào?",
                "QD-DKHP-HPU-2026",
                "Điều 1",
                "2 tuần đầu",
            ),
            (
                "Các học phần trong từng học kỳ sinh viên phải tự đăng ký phải không?",
                "QD-DKHP-HPU-2026",
                "Điều 1",
                "tự đăng ký",
            ),
            (
                "Sinh viên năm nhất, học kỳ 2 đã được đăng kí học vượt chưa?",
                "QD-DKHP-HPU-2026",
                "Điều 2",
                "2.50",
            ),
            (
                "Học phần bị điểm F thì có bắt buộc đăng ký học lại không?",
                "QD-DKHP-HPU-2026",
                "Điều 3",
                "điểm F",
            ),
            (
                "Thi học phần được mang tài liệu gì vào phòng thi?",
                "QD-DKHP-HPU-2026",
                "Điều 5",
                "đề thi mở",
            ),
            (
                "Mất CCCD (chưa có thẻ sinh viên) thì đi thi dùng CCCD trên VNeID được không?",
                "QD-DKHP-HPU-2026",
                "Điều 5",
                "VNeID",
            ),
            (
                "Bảng quy đổi điểm thang 4 (GPA) xem ở đâu, quy đổi như thế nào?",
                "QD-DKHP-HPU-2026",
                "Điều 5",
                "4.0",
            ),
            (
                "Đã tốt nghiệp (kể cả khóa cũ chưa lấy bằng) thì lấy bằng ở đâu, cần mang giấy tờ gì, có gửi bưu chính hoặc nhờ người lấy hộ được không?",
                "QD-CCDR-HPU-2026",
                "Điều 4",
                "giấy ủy quyền",
            ),
            (
                "Thời gian tối đa để ra trường (4 năm) tính từ khi nhập học hay từ đợt xét tốt nghiệp đầu tiên?",
                "QD-DKHP-HPU-2026",
                "Điều 4",
                "tính từ khi nhập học",
            ),
        )
        for question, rid, aid, snippet in cases:
            with self.subTest(question=question):
                resp = self.ask(question)
                self.assertFalse(resp.refused, f"Unexpectedly refused grounded fanpage question: {question}")
                self.assertIn(snippet, resp.answer)
                self.assertIn((rid, aid), [(r.rid, r.aid) for r in resp.references])


if __name__ == "__main__":
    unittest.main()
