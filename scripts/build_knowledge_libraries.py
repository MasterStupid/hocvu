"""Xây dựng Thư viện 1 (Nhu cầu), Thư viện 2 (Căn cứ Tầng A + Tầng B) và Cầu nối ánh xạ
từ tập 500 câu hỏi khảo sát chuẩn hóa và các văn bản/thông báo chính thức đã kiểm chứng.

Cách chạy:
    python scripts/build_knowledge_libraries.py
"""
from __future__ import annotations

import collections
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SURVEY_500_PATH = ROOT / "data" / "survey_500_canonical_questions.json"
OUT_LIB1 = ROOT / "data" / "library_1_demand.json"
OUT_LIB2 = ROOT / "data" / "library_2_grounding.json"
OUT_BRIDGE = ROOT / "data" / "library_bridge_mapping.json"
OUT_QUEUE = ROOT / "data" / "authoring_queue_seed.json"

VERIFIED_DATE = "2026-12-16"


def build_tier_b_entries() -> list[dict]:
    """22 compiled entries backed strictly by real, verified public official HPU & MOET sources
    (zero fabrication; includes 1 expired-deadline entry and 1 Tier-C community entry for lifecycle verification).
    """
    return [
        {
            "entry_id": "TB-HPU-001",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Điểm quy đổi học bạ cao hơn điểm chuẩn thì có đỗ không, điểm ưu tiên khu vực được cộng như thế nào?",
            "match_questions": [
                "Điểm quy đổi học bạ cao hơn điểm chuẩn thì có đỗ không, điểm ưu tiên khu vực được cộng như thế nào?",
                "Điểm học bạ quy đổi như thế nào, xem bảng/link quy đổi ở đâu, điểm hiển thị đã gồm điểm cộng/ưu tiên chưa?",
                "Điểm trên giấy báo trúng tuyển cao hơn điểm thi THPT, điểm trúng tuyển được tính như thế nào?",
                "Điểm ưu tiên khu vực khi tổng điểm từ 22,5 trở lên được tính như thế nào?",
            ],
            "required_anchor_groups": [
                ["quy đổi", "điểm ưu tiên", "ưu tiên khu vực", "điểm trúng tuyển được tính"],
                ["học bạ", "điểm chuẩn", "khu vực", "thang điểm 30", "22,5", "22.5", "22,50", "tổng điểm"],
            ],
            "forbidden_terms": ["ngành logistics", "năm trước", "chứng chỉ ngoại ngữ", "ielts", "vstep"],
            "answer": (
                "Theo Quy tắc quy đổi độ lệch điểm ngưỡng đầu vào và điểm trúng tuyển giữa các phương thức tuyển sinh năm 2026 "
                "và Quy định Điểm ưu tiên khu vực, đối tượng và điểm cộng đăng ngày 26/03/2026 trên Cổng thông tin Trường Đại học Hải Phòng: "
                "(1) Điểm xét tuyển của phương thức học bạ (PT2), xét kết hợp chứng chỉ ngoại ngữ (PT3) và đánh giá năng lực/tư duy (PT4) "
                "đều được quy đổi tương đương về thang điểm 30 của phương thức điểm thi tốt nghiệp THPT (PT1) theo công thức nội suy tuyến tính bách phân vị trên từng tổ hợp. "
                "Thí sinh tra cứu điểm quy đổi gốc tại công cụ chính thức https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026 "
                "(lưu ý điểm nhập và hiển thị trên công cụ quy đổi là điểm gốc chưa bao gồm điểm ưu tiên). "
                "Nếu tổng điểm sau quy đổi cộng với điểm ưu tiên/điểm cộng hợp lệ đạt từ mức điểm chuẩn trúng tuyển (quy về PT1) trở lên "
                "và thỏa mãn điều kiện sơ tuyển, thứ tự nguyện vọng trên Hệ thống của Bộ GD&ĐT thì thí sinh trúng tuyển (vì vậy điểm trúng tuyển ghi nhận là tổng điểm đã cộng điểm ưu tiên/điểm thưởng hợp lệ). "
                "(2) Mức điểm ưu tiên khu vực (thang điểm 30 cho 03 môn không nhân hệ số, chỉ áp dụng trong năm tốt nghiệp THPT và 01 năm kế tiếp): "
                "KV1 cộng 0,75 điểm; KV2-NT cộng 0,50 điểm; KV2 cộng 0,25 điểm; KV3 là 0 điểm (nhóm đối tượng UT1 cộng 2,00 điểm, UT2 cộng 1,00 điểm). "
                "Đối với thí sinh đạt tổng điểm từ 22,50 trở lên, điểm ưu tiên giảm dần theo công thức: "
                "Điểm ưu tiên = [(30 - Tổng điểm đạt được) / 7,50] × Mức điểm ưu tiên quy định (làm tròn đến hàng phần trăm)."
            ),
            "confidence_tier": "B",
            "source_title": "Quy tắc quy đổi điểm tương đương (62517), Quy định Điểm ưu tiên khu vực, đối tượng và điểm cộng (62516) ngày 26/03/2026 & Công cụ quy đổi 2026 — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62516.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62516.html",
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62517.html",
                "https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026",
            ],
            "sources": [
                {"title": "Quy định Điểm ưu tiên khu vực, đối tượng và điểm cộng năm 2026 (bài đăng 62516)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62516.html", "published_date": "2026-03-26"},
                {"title": "Quy tắc quy đổi độ lệch điểm ngưỡng đầu vào và điểm trúng tuyển năm 2026 (bài đăng 62517)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62517.html", "published_date": "2026-03-26"},
                {"title": "Công cụ quy đổi điểm tương đương tuyển sinh đại học 2026 — ĐHHP", "url": "https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026", "published_date": "2026-07-10"},
            ],
            "source_published_date": "2026-03-26",
            "valid_from": "2026-03-26",
            "valid_until": "2027-03-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "Đối chiếu đồng thời với https://dhhp.edu.vn/post/tin-tuyen-sinh-62517.html và https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026.",
        },
        {
            "entry_id": "TB-HPU-002",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Xét tuyển học bạ: trường có xét không, thủ tục/các bước đăng ký và thời gian nộp hồ sơ như thế nào?",
            "match_questions": [
                "Xét tuyển học bạ: trường có xét không, thủ tục/các bước đăng ký và thời gian nộp hồ sơ như thế nào?",
                "Đăng ký xét tuyển/xét học bạ cần làm trên web trường, web của Bộ hay cả hai? Có cần nộp hồ sơ giấy/học bạ bản cứng về trường không?",
                "Chưa có giấy chứng nhận tốt nghiệp tạm thời thì có đăng ký xét tuyển học bạ được không?",
                "Điểm thi trên ngưỡng đảm bảo chất lượng đầu vào thì có được xét học bạ không?",
            ],
            "required_anchor_groups": [
                ["xét tuyển học bạ", "xét học bạ"],
                ["thủ tục", "đăng ký", "web của bộ", "web trường", "nộp hồ sơ", "ngưỡng đảm bảo", "chứng nhận tốt nghiệp tạm thời"],
            ],
            "forbidden_terms": ["ngành nào", "sư phạm tiếng anh", "giáo dục tiểu học", "bổ sung", "đợt 2", "điểm chuẩn"],
            "answer": (
                "Theo Thông tin Đối tượng, điều kiện và phương thức xét tuyển Đại học chính quy năm 2026 (bài đăng 62511) "
                "và Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 của Trường Đại học Hải Phòng: "
                "(1) Trường Đại học Hải Phòng CÓ xét tuyển kết quả học tập THPT (học bạ — Phương thức 2 / PT2), sử dụng điểm trung bình chung "
                "kết quả học tập cả năm của các lớp 10, 11, 12 theo tổ hợp môn (áp dụng cho các ngành ngoài nhóm đào tạo giáo viên [trừ Giáo dục thể chất], "
                "Ngôn ngữ Anh, Ngôn ngữ Trung Quốc và Đông phương học). Đối với thí sinh tốt nghiệp từ năm 2026, điều kiện dự tuyển chung là phải được công nhận "
                "tốt nghiệp THPT tại thời điểm xét tuyển trước khi công bố kết quả chính thức và có tổng điểm 03 môn kỳ thi tốt nghiệp THPT theo tổ hợp "
                "(hoặc Toán, Ngữ văn và 01 môn khác) đạt tối thiểu 15,00/30 điểm (riêng ngành Luật theo PT2 yêu cầu học lực cả năm lớp 12 xếp loại Tốt/Giỏi trở lên và tổng 3 môn thi THPT ≥ 18,00 điểm). "
                "(2) Về kênh đăng ký và hồ sơ: Thí sinh thực hiện kê khai đăng ký trên Hệ thống tuyển sinh trực tuyến của Trường (https://dkxt.dhhp.edu.vn) "
                "theo lịch mở cổng của Trường và BẮT BUỘC đăng ký nguyện vọng xét tuyển trên Hệ thống hỗ trợ tuyển sinh chung của Bộ GD&ĐT "
                "(https://thisinh.thitotnghiepthpt.edu.vn) theo kế hoạch chung của Bộ; khi chưa có bằng/giấy chứng nhận tốt nghiệp tạm thời lúc sơ tuyển trực tuyến, "
                "thí sinh kê khai điểm học bạ trước và hoàn thiện minh chứng tốt nghiệp trước thời điểm xét tuyển chính thức. "
                "Trong đợt nhận hồ sơ trực tiếp tại Trường (hoặc hậu kiểm khi nhập học), hồ sơ PT2 gồm: Phiếu đăng ký xét tuyển theo mẫu, bản sao chứng thực CCCD, "
                "bản sao chứng thực học bạ THPT, bản sao chứng thực bằng tốt nghiệp THPT (hoặc giấy chứng nhận tốt nghiệp tạm thời) và giấy tờ ưu tiên (nếu có); lệ phí xét tuyển PT2 là 50.000 đồng/hồ sơ."
            ),
            "confidence_tier": "B",
            "source_title": "Đối tượng, điều kiện và phương thức xét tuyển Đại học chính quy năm 2026 (62511) & Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
                "https://dhhp.edu.vn/post/p-75949.html",
            ],
            "sources": [
                {"title": "Đối tượng, điều kiện và phương thức xét tuyển Đại học chính quy năm 2026 (bài đăng 62511)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html", "published_date": "2026-03-26"},
                {"title": "Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 về hồ sơ và lệ phí xét tuyển ĐHCQ 2026 (bài đăng 75949)", "url": "https://dhhp.edu.vn/post/p-75949.html", "published_date": "2026-08-26"},
            ],
            "source_published_date": "2026-03-26",
            "valid_from": "2026-03-26",
            "valid_until": "2027-03-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-003",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Ngành nào có/không xét tuyển bằng học bạ (ví dụ Sư phạm Tiếng Anh, Giáo dục Tiểu học, Công nghệ thông tin)?",
            "match_questions": [
                "Ngành nào có/không xét tuyển bằng học bạ (ví dụ Sư phạm Tiếng Anh, Giáo dục Tiểu học, Công nghệ thông tin)?",
            ],
            "required_anchor_groups": [
                ["ngành nào"],
                ["học bạ"],
            ],
            "forbidden_terms": ["điểm chuẩn", "bổ sung"],
            "answer": (
                "Theo Thông báo Ngành/chuyên ngành/chương trình tuyển sinh đại học chính quy năm 2026 (bài đăng 62515 ngày 26/03/2026) "
                "và Mục 2.2 Thông tin phương thức xét tuyển năm 2026 (bài đăng 62511) của Trường Đại học Hải Phòng: "
                "(1) Các ngành KHÔNG xét tuyển bằng học bạ THPT (không áp dụng PT2 và PT3.2) gồm: các ngành đào tạo giáo viên/sư phạm "
                "(như Sư phạm Tiếng Anh, Giáo dục Tiểu học, Giáo dục Mầm non, Sư phạm Toán học, Sư phạm Ngữ văn — TRỪ ngành Giáo dục thể chất), "
                "ngành Ngôn ngữ Anh, ngành Ngôn ngữ Trung Quốc và ngành Đông phương học (Nhật Bản học). "
                "(2) Các ngành CÓ xét tuyển bằng học bạ THPT (áp dụng PT2) gồm: ngành Công nghệ thông tin (gồm cả Trí tuệ nhân tạo & Khoa học dữ liệu, Thiết kế game & Multimedia CLC), "
                "Kinh tế, Logistics và vận tải đa phương thức, Quản trị kinh doanh, Marketing, Thương mại điện tử, Tài chính - Ngân hàng, Kế toán, Luật, Văn học, "
                "Tâm lý học giáo dục, Công tác xã hội, Quản trị dịch vụ du lịch và lữ hành, Công nghệ kỹ thuật xây dựng, Công nghệ chế tạo máy, "
                "Công nghệ kỹ thuật cơ điện tử, Công nghệ kỹ thuật điện - điện tử, Kiến trúc và ngành Giáo dục thể chất."
            ),
            "confidence_tier": "B",
            "source_title": "Ngành/chuyên ngành/chương trình tuyển sinh đại học chính quy năm 2026 (62515) & Phương thức xét tuyển 2026 (62511) ngày 26/03/2026 — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62515.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62515.html",
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
            ],
            "sources": [
                {"title": "Ngành/chuyên ngành/chương trình tuyển sinh đại học chính quy năm 2026 (bài đăng 62515)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62515.html", "published_date": "2026-03-26"},
                {"title": "Đối tượng, điều kiện và phương thức xét tuyển Đại học chính quy năm 2026 (bài đăng 62511)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html", "published_date": "2026-03-26"},
            ],
            "source_published_date": "2026-03-26",
            "valid_from": "2026-03-26",
            "valid_until": "2027-03-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-004",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Đợt xét tuyển bổ sung/đợt 2 khi nào, còn tuyển ngành nào, đăng ký cần hồ sơ gì?",
            "match_questions": [
                "Đợt xét tuyển bổ sung/đợt 2 khi nào, còn tuyển ngành nào, đăng ký cần hồ sơ gì?",
            ],
            "required_anchor_groups": [
                ["xét tuyển bổ sung", "đợt 2"],
                ["tuyển", "ngành", "hồ sơ", "khi nào"],
            ],
            "forbidden_terms": ["thi năng khiếu"],
            "answer": (
                "Theo Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 của Hiệu trưởng Trường Đại học Hải Phòng về việc Xét tuyển bổ sung đại học chính quy năm 2026: "
                "(1) Thời gian nhận đăng ký xét tuyển bổ sung: thí sinh nộp trực tiếp tại Trường từ ngày 27/08/2026 đến 17h00 ngày 15/09/2026 "
                "(trong giờ hành chính các ngày trong tuần, trừ ngày lễ, Thứ bảy và Chủ nhật) tại Phòng Khảo thí và Đảm bảo chất lượng – Nhà C2, Số 171 Phan Đăng Lưu, phường Phù Liễn, Hải Phòng. "
                "(2) Các ngành còn chỉ tiêu xét bổ sung năm 2026 (tổng 62 chỉ tiêu): "
                "- Quản trị kinh doanh (chương trình Kinh doanh số và đổi mới sáng tạo – Chất lượng cao, mã 734010120): 17 chỉ tiêu, xét PT1, PT2, PT3, PT4, mức điểm nhận hồ sơ PT1 là 22,00 điểm (tổ hợp A00, A01, C01, C03, C04, D01); "
                "- Đông phương học (chuyên ngành Nhật Bản học, mã 731060801): 45 chỉ tiêu, xét PT1 và PT3.1, mức điểm nhận hồ sơ PT1 là 17,00 điểm (tổ hợp C00, D01, D04, D06, DD2). "
                "(3) Hồ sơ đăng ký: với PT1 gồm Phiếu đăng ký xét tuyển theo mẫu và bản sao chứng thực CCCD; với PT2 (học bạ) nộp thêm bản sao chứng thực học bạ THPT, "
                "bản sao chứng thực bằng tốt nghiệp THPT (hoặc tương đương) và giấy tờ ưu tiên (nếu có); với PT3 nộp Phiếu đăng ký quy đổi chứng chỉ ngoại ngữ, bản sao chứng thực CCCD và bản sao chứng chỉ ngoại ngữ. "
                "Lệ phí xét tuyển là 50.000 đồng/hồ sơ (PT1, PT2, PT4) và 100.000 đồng/hồ sơ đối với xét điểm cộng hoặc quy đổi chứng chỉ ngoại ngữ."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 về việc Xét tuyển bổ sung đại học chính quy năm 2026 (hết hạn nhận hồ sơ 15/09/2026) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/p-75949.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/p-75949.html",
            ],
            "sources": [
                {"title": "Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 về việc Xét tuyển bổ sung đại học chính quy năm 2026 (bài đăng 75949)", "url": "https://dhhp.edu.vn/post/p-75949.html", "published_date": "2026-08-26"},
            ],
            "source_published_date": "2026-08-26",
            "valid_from": "2026-08-26",
            "valid_until": "2026-09-15",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2026-09-15",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "Thông báo theo đợt có thời hạn nộp hồ sơ đến hết 17h00 ngày 15/09/2026 (valid_until=2026-09-15): còn hiệu lực khi tra cứu trong khoảng 26/08–15/09/2026, tự động hạ nhãn xuống qua_han_ra_soat sau ngày 15/09/2026 (kể cả tại ngày 16/12/2026).",
        },
        {
            "entry_id": "TB-HPU-005",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Đã có kết quả trúng tuyển chưa, tra cứu ở đâu?",
            "match_questions": [
                "Đã có kết quả trúng tuyển chưa, tra cứu ở đâu?",
                "Kết quả xét tuyển học bạ xem ở đâu, đã có chưa?",
                "Trường có công bố danh sách trúng tuyển không hay chỉ công bố điểm chuẩn?",
            ],
            "required_anchor_groups": [
                ["kết quả trúng tuyển", "kết quả xét tuyển học bạ", "danh sách trúng tuyển"],
                ["tra cứu", "xem ở đâu", "công bố", "đã có chưa"],
            ],
            "forbidden_terms": ["không khớp", "sai ngày sinh", "giấy báo"],
            "answer": (
                "Theo Thông báo Điểm trúng tuyển đại học chính quy năm 2026 ngày 09/08/2026 (bài đăng 75916) và Cổng tra cứu trúng tuyển chính thức của Trường Đại học Hải Phòng: "
                "Trường công bố bảng điểm chuẩn trúng tuyển trên cổng thông tin https://dhhp.edu.vn/post/tin-tuyen-sinh-75916.html đồng thời mở cổng tra cứu kết quả trúng tuyển cá nhân "
                "(cho tất cả các phương thức đã lọc ảo chung, bao gồm xét học bạ) từ ngày 15/08/2026 tại địa chỉ https://tuyensinh.dhhp.edu.vn/lookup. "
                "Thí sinh nhập đầy đủ 12 chữ số Căn cước công dân (CCCD) hoặc Số báo danh vào ô tìm kiếm trên trang https://tuyensinh.dhhp.edu.vn/lookup để kiểm tra kết quả trúng tuyển của mình, "
                "đồng thời đăng nhập Hệ thống tuyển sinh chung của Bộ GD&ĐT (https://thisinh.thitotnghiepthpt.edu.vn) để đối chiếu và thực hiện xác nhận nhập học trực tuyến theo quy định."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo Điểm trúng tuyển ĐHCQ năm 2026 ngày 09/08/2026 (75916) & Cổng tra cứu trúng tuyển (tuyensinh.dhhp.edu.vn/lookup) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-75916.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-75916.html",
                "https://tuyensinh.dhhp.edu.vn/lookup",
            ],
            "sources": [
                {"title": "Thông báo Điểm trúng tuyển đại học chính quy năm 2026 (bài đăng 75916)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-75916.html", "published_date": "2026-08-09"},
                {"title": "Cổng tra cứu kết quả trúng tuyển bằng CCCD/SBD — Trường ĐH Hải Phòng", "url": "https://tuyensinh.dhhp.edu.vn/lookup", "published_date": "2026-08-15"},
            ],
            "source_published_date": "2026-08-09",
            "valid_from": "2026-08-09",
            "valid_until": "2027-07-31",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-07-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-006",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Không đăng ký được nguyện vọng/xét tuyển trên hệ thống (lỗi thanh toán, OTP, quên mật khẩu, không có phương thức) thì xử lý thế nào, có nộp hồ sơ trực tiếp tại trường được không?",
            "match_questions": [
                "Không đăng ký được nguyện vọng/xét tuyển trên hệ thống (lỗi thanh toán, OTP, quên mật khẩu, không có phương thức) thì xử lý thế nào, có nộp hồ sơ trực tiếp tại trường được không?",
            ],
            "required_anchor_groups": [
                ["không đăng ký được", "lỗi thanh toán", "otp"],
                ["nguyện vọng", "xét tuyển"],
            ],
            "forbidden_terms": ["học phí học kỳ"],
            "answer": (
                "Theo hướng dẫn hỗ trợ thí sinh trên Cổng thông tin tuyển sinh (https://tuyensinh.dhhp.edu.vn) và Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 của Trường Đại học Hải Phòng: "
                "(1) Khi gặp sự cố kỹ thuật trên hệ thống đăng ký xét tuyển của Trường (https://dkxt.dhhp.edu.vn) hoặc vướng mắc khi đăng ký nguyện vọng, thanh toán lệ phí, OTP, "
                "thí sinh liên hệ trực tiếp bộ phận thường trực tuyển sinh của Trường qua Hotline 0398.171.171 / 0773.171.171 hoặc email tuyensinh@dhhp.edu.vn để được kiểm tra và hỗ trợ xử lý. "
                "(2) Về việc nộp hồ sơ trực tiếp tại Trường: trong đợt xét tuyển chung đợt 1, thí sinh bắt buộc phải đăng ký nguyện vọng thành công trên Hệ thống tuyển sinh chung của Bộ GD&ĐT "
                "(https://thisinh.thitotnghiepthpt.edu.vn) theo quy chế của Bộ; còn trong các đợt Trường thông báo thu hồ sơ trực tiếp (như đợt xét tuyển bổ sung theo Thông báo 3650/TB-ĐHHP từ 27/08/2026 đến 15/09/2026), "
                "thí sinh được nộp hồ sơ trực tiếp trong giờ hành chính (thứ Hai đến thứ Sáu) tại Phòng Khảo thí và Đảm bảo chất lượng – Nhà C2, Số 171 Phan Đăng Lưu, phường Phù Liễn, Hải Phòng."
            ),
            "confidence_tier": "B",
            "source_title": "Thông tin phương thức đăng ký xét tuyển 2026 (62511), Thông báo số 3650/TB-ĐHHP (75949) & Kênh hỗ trợ Cổng tuyển sinh — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
                "https://dhhp.edu.vn/post/p-75949.html",
                "https://tuyensinh.dhhp.edu.vn",
            ],
            "sources": [
                {"title": "Đối tượng, điều kiện và phương thức xét tuyển ĐHCQ năm 2026 (bài đăng 62511)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html", "published_date": "2026-03-26"},
                {"title": "Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 (địa điểm thu hồ sơ trực tiếp Nhà C2)", "url": "https://dhhp.edu.vn/post/p-75949.html", "published_date": "2026-08-26"},
                {"title": "Cổng thông tin tuyển sinh ĐHHP (Hotline hỗ trợ thí sinh 0398.171.171 / 0773.171.171)", "url": "https://tuyensinh.dhhp.edu.vn", "published_date": "2026-03-26"},
            ],
            "source_published_date": "2026-08-26",
            "valid_from": "2026-03-26",
            "valid_until": "2027-03-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-007",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Điểm xét tuyển các ngành ngoại ngữ (Ngôn ngữ Anh, Ngôn ngữ Trung, Sư phạm Anh) được tính như thế nào, môn ngoại ngữ có nhân đôi không?",
            "match_questions": [
                "Điểm xét tuyển các ngành ngoại ngữ (Ngôn ngữ Anh, Ngôn ngữ Trung, Sư phạm Anh) được tính như thế nào, môn ngoại ngữ có nhân đôi không?",
            ],
            "required_anchor_groups": [
                ["nhân đôi", "ngành ngoại ngữ", "sư phạm anh"],
                ["điểm xét tuyển", "môn ngoại ngữ"],
            ],
            "forbidden_terms": [],
            "answer": (
                "Theo Quy định Điểm ưu tiên khu vực, đối tượng (bài đăng 62516), Quy tắc ngưỡng đầu vào (bài đăng 62517 ngày 26/03/2026) "
                "và Thông báo ngưỡng bảo đảm chất lượng đầu vào ngày 10/07/2026 (bài đăng 73811) của Trường Đại học Hải Phòng: "
                "Điểm xét tuyển các ngành Ngôn ngữ Anh, Ngôn ngữ Trung Quốc và Sư phạm Tiếng Anh được tính theo tổng điểm 03 môn trong tổ hợp xét tuyển "
                "theo thang điểm 30 đối với từng môn (KHÔNG nhân hệ số / KHÔNG nhân đôi điểm môn Ngoại ngữ), cộng với điểm ưu tiên khu vực, đối tượng và điểm cộng hợp lệ (tổng điểm xét tuyển không vượt quá 30 điểm). "
                "Lưu ý điều kiện môn Ngoại ngữ: đối với ngành Sư phạm Tiếng Anh và ngành Ngôn ngữ Anh, điểm môn Ngoại ngữ trong tổ hợp xét tuyển phải đạt từ 6,0 điểm trở lên "
                "(ngưỡng bảo đảm chất lượng đầu vào PT1 năm 2026 của ngành Ngôn ngữ Anh và Ngôn ngữ Trung Quốc là 17,50 điểm; nhóm ngành Đào tạo giáo viên là 20,00 điểm)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo ngưỡng bảo đảm chất lượng đầu vào năm 2026 (73811) ngày 10/07/2026 & Quy tắc xét tuyển (62516, 62517) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-73811.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-73811.html",
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62516.html",
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62517.html",
            ],
            "sources": [
                {"title": "Thông báo ngưỡng bảo đảm chất lượng đầu vào đại học chính quy năm 2026 (bài đăng 73811)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-73811.html", "published_date": "2026-07-10"},
                {"title": "Quy định Điểm ưu tiên khu vực, đối tượng và điểm cộng năm 2026 (bài đăng 62516)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62516.html", "published_date": "2026-03-26"},
                {"title": "Quy tắc quy đổi độ lệch điểm ngưỡng đầu vào năm 2026 (bài đăng 62517)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62517.html", "published_date": "2026-03-26"},
            ],
            "source_published_date": "2026-07-10",
            "valid_from": "2026-03-26",
            "valid_until": "2027-03-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-008",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Tân sinh viên bao giờ khai giảng và bắt đầu đi học, ngày nhập học thường vào khoảng nào?",
            "match_questions": [
                "Tân sinh viên bao giờ khai giảng và bắt đầu đi học, ngày nhập học thường vào khoảng nào?",
            ],
            "required_anchor_groups": [
                ["tân sinh viên"],
                ["khai giảng"],
            ],
            "forbidden_terms": ["đồng phục", "học phí"],
            "answer": (
                "Theo chuỗi Thông báo nhập học Khóa 27 ngày 17/08/2026 (bài đăng 75926), Thông báo Tuần sinh hoạt công dân đầu khóa ngày 26/08/2026 (bài đăng 75951), "
                "Lễ Khai giảng năm học 2026–2027 ngày 05/09/2026 (bài đăng 75971) và Thời khóa biểu Học kỳ I K27 ngày 05/09/2026 (bài đăng 75970) của Trường Đại học Hải Phòng: "
                "Hằng năm, tân sinh viên làm thủ tục nhập học vào nửa cuối tháng 8 ngay sau khi công bố điểm chuẩn đợt 1 "
                "(năm 2026, hướng dẫn nhập học K27 ban hành ngày 17/08/2026, đón tân sinh viên nhập học trực tiếp trong khoảng ngày 23–25/08/2026). "
                "Ngay sau nhập học, tân sinh viên bắt đầu học Tuần sinh hoạt công dân – sinh viên đầu khóa từ cuối tháng 8 (năm 2026 bắt đầu sáng 26/08/2026), "
                "dự Lễ Khai giảng năm học mới và bước vào lịch học chính thức Học kỳ I vào đầu tháng 9 (năm học 2026–2027 Khai giảng và ban hành Thời khóa biểu chính thức K27 vào ngày 05/09/2026)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo nhập học K27 (75926 ngày 17/08/2026), Tuần sinh hoạt công dân (75951 ngày 26/08/2026), Lễ Khai giảng & TKB HK I K27 (75970, 75971 ngày 05/09/2026) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/thoi-khoa-bieu-hoc-ky-i-nam-hoc-2026-2027-ap-dung-doi-voi-sinh-vien-dai-hoc-chinh-quy-khoa-27-75970.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/p-75926.html",
                "https://dhhp.edu.vn/post/p-75951.html",
                "https://dhhp.edu.vn/post/p-75971.html",
                "https://dhhp.edu.vn/post/thoi-khoa-bieu-hoc-ky-i-nam-hoc-2026-2027-ap-dung-doi-voi-sinh-vien-dai-hoc-chinh-quy-khoa-27-75970.html",
            ],
            "sources": [
                {"title": "Hướng dẫn nhập học đối với thí sinh trúng tuyển ĐHCQ năm 2026 Khóa 27 (bài đăng 75926)", "url": "https://dhhp.edu.vn/post/p-75926.html", "published_date": "2026-08-17"},
                {"title": "Tuần sinh hoạt công dân sinh viên đầu khóa năm học 2026-2027 (bài đăng 75951)", "url": "https://dhhp.edu.vn/post/p-75951.html", "published_date": "2026-08-26"},
                {"title": "Lễ Khai giảng năm học 2026-2027 (bài đăng 75971)", "url": "https://dhhp.edu.vn/post/p-75971.html", "published_date": "2026-09-05"},
                {"title": "Thời khóa biểu Học kỳ I năm học 2026-2027 đối với SV ĐHCQ Khóa 27 (bài đăng 75970)", "url": "https://dhhp.edu.vn/post/thoi-khoa-bieu-hoc-ky-i-nam-hoc-2026-2027-ap-dung-doi-voi-sinh-vien-dai-hoc-chinh-quy-khoa-27-75970.html", "published_date": "2026-09-05"},
            ],
            "source_published_date": "2026-09-05",
            "valid_from": "2026-08-17",
            "valid_until": "2027-08-15",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-08-15",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-009",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Ngành Ngôn ngữ Anh/Sư phạm có nhận thí sinh ngoại tỉnh không? Ở tỉnh khác đăng ký thi năng khiếu tại trường được không?",
            "match_questions": [
                "Ngành Ngôn ngữ Anh/Sư phạm có nhận thí sinh ngoại tỉnh không? Ở tỉnh khác đăng ký thi năng khiếu tại trường được không?",
                "Đăng ký xét tuyển trên hệ thống của Bộ bị báo trường không nhận hộ khẩu cư trú ở tỉnh khác thì hiểu và xử lý như thế nào?",
                "Vùng tuyển sinh của trường gồm những tỉnh/thành nào, thí sinh ngoài vùng có đăng ký được không?",
            ],
            "required_anchor_groups": [
                ["ngoại tỉnh", "tỉnh khác", "hộ khẩu", "vùng tuyển sinh"],
                ["sư phạm", "ngôn ngữ anh", "tuyển sinh", "đăng ký"],
            ],
            "forbidden_terms": ["ký túc xá"],
            "answer": (
                "Theo Mục 1.1 và Mục 1.2 Thông tin Đối tượng, điều kiện và phương thức xét tuyển Đại học chính quy năm 2026 (bài đăng 62511 ngày 26/03/2026) của Trường Đại học Hải Phòng: "
                "(1) Trường Đại học Hải Phòng tuyển sinh TOÀN QUỐC đối với các ngành ngoài sư phạm: thí sinh ngoại tỉnh được đăng ký bình thường vào ngành Ngôn ngữ Anh, "
                "Ngôn ngữ Trung Quốc, Công nghệ thông tin, Kinh tế, Kiến trúc (kể cả dự thi năng khiếu ngành ngoài sư phạm như Kiến trúc V01) và tất cả các ngành không thuộc nhóm đào tạo giáo viên. "
                "(2) Riêng đối với CÁC NGÀNH ĐÀO TẠO GIÁO VIÊN (sư phạm, gồm cả Giáo dục Mầm non, Giáo dục Tiểu học, Giáo dục Thể chất, Sư phạm Tiếng Anh, Sư phạm Toán, Sư phạm Ngữ văn): "
                "Trường CHỈ xét tuyển thí sinh có hộ khẩu thường trú tại Hải Phòng (được đăng ký trước thời điểm Bộ GD&ĐT mở hệ thống đăng ký xét tuyển đại học) "
                "và chỉ xét ở các nguyện vọng có thứ tự từ 01 đến 05. Do đó, thí sinh có hộ khẩu tỉnh khác khi đăng ký ngành Sư phạm của Trường trên hệ thống Bộ GD&ĐT sẽ nhận cảnh báo không thỏa điều kiện vùng hộ khẩu "
                "và cần chuyển nguyện vọng sang ngành ngoài sư phạm tuyển toàn quốc (như Ngôn ngữ Anh) hoặc cơ sở đào tạo khác."
            ),
            "confidence_tier": "B",
            "source_title": "Mục 1.1 & 1.2 Thông tin Đối tượng, điều kiện và phương thức xét tuyển Đại học chính quy năm 2026 (62511) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
            ],
            "sources": [
                {"title": "Mục 1.1 & 1.2 Thông tin Đối tượng, điều kiện và phương thức xét tuyển ĐHCQ năm 2026 (bài đăng 62511)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html", "published_date": "2026-03-26"},
            ],
            "source_published_date": "2026-03-26",
            "valid_from": "2026-03-26",
            "valid_until": "2027-03-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-010",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Quy đổi chứng chỉ ngoại ngữ (IELTS) khi xét tuyển đăng ký ở đâu, có cần nộp thêm gì không?",
            "match_questions": [
                "Quy đổi chứng chỉ ngoại ngữ (IELTS) khi xét tuyển đăng ký ở đâu, có cần nộp thêm gì không?",
            ],
            "required_anchor_groups": [
                ["quy đổi chứng chỉ ngoại ngữ", "ielts"],
                ["xét tuyển"],
            ],
            "forbidden_terms": ["chuẩn đầu ra", "miễn học phần", "điểm trúng tuyển năm trước"],
            "answer": (
                "Theo Mục 2.3 Thông tin phương thức xét tuyển năm 2026 (bài đăng 62511), Thông báo việc quy đổi chứng chỉ ngoại ngữ trong xét tuyển ngày 13/07/2026 (bài đăng 73819) "
                "và Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 của Trường Đại học Hải Phòng: "
                "Thí sinh sử dụng chứng chỉ ngoại ngữ quốc tế (Tiếng Anh: IELTS, TOEFL iBT, TOEIC; Tiếng Trung: HSK; Tiếng Nhật: JLPT, cấp từ ngày 01/06/2024 đến khi kết thúc đăng ký PT3) "
                "thực hiện đăng ký xét quy đổi trên Hệ thống tuyển sinh trực tuyến của Trường tại https://dkxt.dhhp.edu.vn (hoặc nộp trực tiếp tại Phòng Khảo thí và Đảm bảo chất lượng – Nhà C2 trong đợt nhận trực tiếp). "
                "Hồ sơ cần nộp gồm: Phiếu đăng ký quy đổi chứng chỉ ngoại ngữ (theo mẫu), bản sao chứng thực CCCD và bản sao chứng chỉ ngoại ngữ (lệ phí xét quy đổi: 100.000 đồng/hồ sơ; "
                "nếu có nhiều chứng chỉ cùng một ngoại ngữ chỉ chọn 01 chứng chỉ có điểm quy đổi cao nhất). "
                "Bảng quy đổi sang thang điểm 10 thay thế môn Ngoại ngữ trong tổ hợp xét tuyển năm 2026: "
                "IELTS 5.0 (TOEIC 700–775, HSK3, JLPT N4) = 8,0 điểm; IELTS 5.5 (TOEIC 780–805) = 8,5 điểm; IELTS 6.0 (TOEIC 810–840, HSK4, JLPT N3) = 9,0 điểm; "
                "IELTS 6.5 (TOEIC 845–875) = 9,5 điểm; IELTS 7.0–9.0 (TOEIC 880–990, HSK5–6, JLPT N1–N2) = 10,0 điểm."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo việc quy đổi chứng chỉ ngoại ngữ trong xét tuyển ĐHCQ năm 2026 (73819 ngày 13/07/2026), Thông tin xét tuyển 2026 (62511) & Thông báo 3650/TB-ĐHHP — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
                "https://dhhp.edu.vn/post/p-73819.html",
                "https://dhhp.edu.vn/post/p-75949.html",
            ],
            "sources": [
                {"title": "Mục 2.3 Thông tin phương thức xét tuyển ĐHCQ năm 2026 (bài đăng 62511)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html", "published_date": "2026-03-26"},
                {"title": "Thông báo việc quy đổi chứng chỉ ngoại ngữ trong xét tuyển ĐHCQ năm 2026 (bài đăng 73819)", "url": "https://dhhp.edu.vn/post/p-73819.html", "published_date": "2026-07-13"},
                {"title": "Thông báo số 3650/TB-ĐHHP ngày 26/08/2026 (lệ phí quy đổi chứng chỉ 100.000đ/hồ sơ)", "url": "https://dhhp.edu.vn/post/p-75949.html", "published_date": "2026-08-26"},
            ],
            "source_published_date": "2026-07-13",
            "valid_from": "2026-03-26",
            "valid_until": "2027-03-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-011",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Xếp nguyện vọng xét tuyển học bạ theo thứ tự nào?",
            "match_questions": [
                "Xếp nguyện vọng xét tuyển học bạ theo thứ tự nào?",
                "Xét học bạ vào nhiều ngành cùng lúc thì có được chọn một trong các ngành đó để học không?",
                "Đã đăng ký phương thức xét học bạ, muốn chuyển sang xét điểm thi THPT có được không?",
                "Đăng ký xét tuyển bằng điểm thi mà trượt thì có được xét tiếp bằng học bạ không?",
                "Thí sinh được đăng ký tối đa bao nhiêu nguyện vọng vào trường?",
            ],
            "required_anchor_groups": [
                ["nguyện vọng", "nhiều ngành cùng lúc", "chuyển sang xét điểm thi", "xét tiếp bằng học bạ"],
                ["thứ tự", "tối đa bao nhiêu nguyện vọng", "xét học bạ", "điểm thi"],
            ],
            "forbidden_terms": ["lệ phí", "otp", "hộ khẩu"],
            "answer": (
                "Căn cứ Quy chế tuyển sinh đại học của Bộ Giáo dục và Đào tạo (Thông tư số 08/2022/TT-BGDĐT, sửa đổi, bổ sung bởi Thông tư số 06/2025/TT-BGDĐT — Điều 8, Điều 17, Điều 18) "
                "kết hợp Mục 1.1 và Mục 2 Thông tin xét tuyển năm 2026 của Trường Đại học Hải Phòng (bài đăng 62511 ngày 26/03/2026): "
                "(1) Thí sinh được đăng ký không giới hạn số lượng nguyện vọng vào nhiều ngành khác nhau trên Hệ thống tuyển sinh chung của Bộ GD&ĐT "
                "(riêng các ngành đào tạo giáo viên tại Trường Đại học Hải Phòng chỉ xét tuyển thí sinh đăng ký ở các nguyện vọng có thứ tự từ 01 đến 05). "
                "(2) Các nguyện vọng phải được xếp theo thứ tự ưu tiên giảm dần từ trên xuống dưới (nguyện vọng 1 là nguyện vọng ưu tiên cao nhất); "
                "hệ thống lọc ảo chung chỉ công nhận thí sinh trúng tuyển vào 01 nguyện vọng có thứ tự ưu tiên cao nhất trong số các nguyện vọng đủ điều kiện đỗ (thí sinh không chọn lại ngành thấp hơn sau khi đã đỗ nguyện vọng cao hơn). "
                "(3) Trường Đại học Hải Phòng xét đồng thời các phương thức tuyển sinh (PT1 điểm thi THPT, PT2 học bạ, PT3 chứng chỉ ngoại ngữ kết hợp, PT4 ĐGNL/ĐGTD, PT5 xét tuyển thẳng) "
                "và quy đổi điểm tương đương về cùng thang điểm PT1; vì vậy thí sinh đáp ứng điều kiện của phương thức nào đã đăng ký hợp lệ đều được hệ thống xét tối ưu theo quy chế lọc ảo chung."
            ),
            "confidence_tier": "A",
            "source_title": "Thông tư 08/2022/TT-BGDĐT (sửa đổi bởi Thông tư 06/2025/TT-BGDĐT) của Bộ GD&ĐT & Thông tin xét tuyển ĐHCQ năm 2026 (62511) — Trường Đại học Hải Phòng",
            "source_url": "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=154233",
            "source_urls": [
                "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=154233",
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html",
            ],
            "sources": [
                {"title": "Thông tư số 08/2022/TT-BGDĐT ngày 06/06/2022 ban hành Quy chế tuyển sinh đại học (Điều 8, 17, 18)", "url": "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=154233", "published_date": "2022-06-06"},
                {"title": "Mục 1.1 & Mục 2 Thông tin xét tuyển ĐHCQ năm 2026 của Trường ĐH Hải Phòng (bài đăng 62511)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62511.html", "published_date": "2026-03-26"},
            ],
            "source_published_date": "2026-03-26",
            "valid_from": "2026-03-26",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-03-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "Điều 8, Điều 17, Điều 18 Thông tư 08/2022/TT-BGDĐT",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-012",
            "category": "Ngành, chuyển ngành & song ngành",
            "canonical_target": "Trường có cho học song ngành không, nên đổi ngành hay học song ngành thì tốt hơn khi học không tốt?",
            "match_questions": [
                "Trường có cho học song ngành không, nên đổi ngành hay học song ngành thì tốt hơn khi học không tốt?",
                "Điều kiện để đăng ký học cùng lúc hai chương trình (song ngành) là gì?",
            ],
            "required_anchor_groups": [
                ["hai chương trình", "trường có cho học song ngành", "học cùng lúc"],
                ["điều kiện", "trường có cho", "đăng ký"],
            ],
            "forbidden_terms": ["miễn đóng tiền", "trùng nhau"],
            "answer": (
                "Theo Thông báo về việc đăng ký học cùng lúc hai chương trình học kỳ II, năm học 2026–2027 đăng ngày 01/12/2026 "
                "(căn cứ Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025 về Quy chế đào tạo trình độ đại học của Trường Đại học Hải Phòng): "
                "(1) Trường Đại học Hải Phòng CÓ tổ chức cho sinh viên đại học chính quy đăng ký học cùng lúc hai chương trình (song ngành, được cấp hai văn bằng khi tốt nghiệp). "
                "(2) Điều kiện đăng ký: tại thời điểm đăng ký, sinh viên đã được xếp trình độ năm thứ hai của chương trình thứ nhất và phải đáp ứng 01 trong 02 điều kiện học lực: "
                "(a) Điểm trung bình tích lũy xếp loại Khá trở lên và đáp ứng ngưỡng bảo đảm chất lượng của chương trình thứ hai trong năm tuyển sinh; hoặc "
                "(b) Điểm trung bình tích lũy xếp loại Trung bình và đáp ứng điều kiện trúng tuyển của chương trình thứ hai trong năm tuyển sinh "
                "(lưu ý theo Điều 18 Thông tư 08/2021/TT-BGDĐT, nếu đang thuộc diện cảnh báo học tập hoặc điểm trung bình tích lũy chương trình thứ nhất dưới Trung bình thì không đủ điều kiện theo học chương trình thứ hai; Nhà trường không đưa ra lời khuyên chủ quan giữa đổi ngành và học song ngành). "
                "(3) Quy trình đăng ký và học phí: Bước 1 đăng ký trực tuyến trên Cổng eHPUni (https://sv.dhhp.edu.vn → Đăng ký học phần → Đăng ký học CT2); "
                "Bước 2 nộp hồ sơ giấy (Đơn đăng ký, minh chứng kết quả thi THPT, bản photo học bạ THPT) tại Phòng Quản lý đào tạo – phòng 104 nhà A2. "
                "Mức thu học phí của chương trình thứ hai tính theo tổng số tín chỉ đăng ký và bằng 90% mức học phí theo tín chỉ của chương trình thứ hai."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo về việc đăng ký học cùng lúc hai chương trình học kỳ II, năm học 2026-2027 ngày 01/12/2026 (76223) & Điều 18 Thông tư 08/2021/TT-BGDĐT — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/ve-viec-dang-ky-hoc-cung-luc-hai-chuong-trinh-hoc-ky-ii-nam-hoc-2026-2027-76223.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/ve-viec-dang-ky-hoc-cung-luc-hai-chuong-trinh-hoc-ky-ii-nam-hoc-2026-2027-76223.html",
                "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767",
            ],
            "sources": [
                {"title": "Thông báo đăng ký học cùng lúc hai chương trình HK II năm học 2026-2027 ngày 01/12/2026 (dẫn chiếu 5205/VBHN-ĐHHP; hạn đăng ký đợt HK II đến 25/12/2026)", "url": "https://dhhp.edu.vn/post/ve-viec-dang-ky-hoc-cung-luc-hai-chuong-trinh-hoc-ky-ii-nam-hoc-2026-2027-76223.html", "published_date": "2026-12-01"},
                {"title": "Thông tư số 08/2021/TT-BGDĐT ngày 18/03/2021 của Bộ GD&ĐT (Điều 18)", "url": "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767", "published_date": "2021-03-18"},
            ],
            "source_published_date": "2026-12-01",
            "valid_from": "2026-12-01",
            "valid_until": "2026-12-25",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2026-12-25",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-013",
            "category": "Chứng chỉ & chuẩn đầu ra",
            "canonical_target": "Gần trường có lớp/trung tâm luyện thi chứng chỉ ngoại ngữ, tin học (VSTEP, MOS, TOEIC, tiếng Trung, tiếng Hàn) nào không?",
            "match_questions": [
                "Gần trường có lớp/trung tâm luyện thi chứng chỉ ngoại ngữ, tin học (VSTEP, MOS, TOEIC, tiếng Trung, tiếng Hàn) nào không?",
                "Muốn thi chuẩn đầu ra tiếng Anh của trường thì ôn thi ở đâu?",
            ],
            "required_anchor_groups": [
                ["trung tâm", "ôn thi ở đâu"],
                ["ngoại ngữ", "tin học", "tiếng anh", "chuẩn đầu ra"],
            ],
            "forbidden_terms": ["thầy cô nào dạy thêm theo nhóm", "mất gốc"],
            "answer": (
                "Theo Trang thông tin chính thức về Trung tâm Ngoại ngữ, Tin học và Đào tạo, Bồi dưỡng (thành lập theo Quyết định số 5790/QĐ-ĐHHP ngày 28/10/2024, bài đăng 38811) "
                "và Thông báo số 4622/TB-ĐHHP ngày 16/10/2026 của Trường Đại học Hải Phòng: "
                "Trực thuộc Trường Đại học Hải Phòng có đơn vị đào tạo, bồi dưỡng chính thức là Trung tâm Ngoại ngữ, Tin học và Đào tạo, Bồi dưỡng "
                "(hoạt động tại Trụ sở chính của Trường số 171 Phan Đăng Lưu, phường Phù Liễn, thành phố Hải Phòng). "
                "Trung tâm được Trường giao nhiệm vụ tổ chức ôn tập, thi chuẩn đầu ra Ngoại ngữ, Tin học cho sinh viên; bồi dưỡng, luyện thi các chứng chỉ ngoại ngữ "
                "(tiếng Anh, tiếng Trung, tiếng Hàn, tiếng Nhật, tiếng Đức) và bồi dưỡng, sát hạch chứng chỉ Tin học. "
                "Đối với các lớp ôn tập chuẩn đầu ra Ngoại ngữ, Tin học theo đợt của Trường, sinh viên đăng ký trực tuyến chính thức tại cổng https://exam.dhhp.edu.vn "
                "(Nhà trường không giới thiệu hay xác nhận chất lượng các trung tâm tư nhân tự phát bên ngoài Trường)."
            ),
            "confidence_tier": "B",
            "source_title": "Giới thiệu Trung tâm Ngoại ngữ, Tin học và Đào tạo, Bồi dưỡng (QĐ 5790/QĐ-ĐHHP ngày 28/10/2024, bài đăng 38811) & Thông báo số 4622/TB-ĐHHP — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/trung-tam-ngoai-ngu-tin-hoc-va-dao-tao-thuong-xuyen-38811.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/trung-tam-ngoai-ngu-tin-hoc-va-dao-tao-thuong-xuyen-38811.html",
                "https://dhhp.edu.vn/post/to-chuc-on-tap-va-thi-chuan-dau-ra-ngoai-ngu-tin-hoc-cho-sinh-vien-dai-hoc-he-chinh-quy-dot-2-nam-hoc-2026-2027-76027.html",
                "https://exam.dhhp.edu.vn",
            ],
            "sources": [
                {"title": "Giới thiệu Trung tâm Ngoại ngữ, Tin học và Đào tạo, Bồi dưỡng (QĐ 5790/QĐ-ĐHHP ngày 28/10/2024)", "url": "https://dhhp.edu.vn/post/trung-tam-ngoai-ngu-tin-hoc-va-dao-tao-thuong-xuyen-38811.html", "published_date": "2024-10-28"},
                {"title": "Thông báo số 4622/TB-ĐHHP ngày 16/10/2026 về ôn tập và thi chuẩn đầu ra Ngoại ngữ, Tin học", "url": "https://dhhp.edu.vn/post/to-chuc-on-tap-va-thi-chuan-dau-ra-ngoai-ngu-tin-hoc-cho-sinh-vien-dai-hoc-he-chinh-quy-dot-2-nam-hoc-2026-2027-76027.html", "published_date": "2026-10-16"},
                {"title": "Cổng đăng ký ôn tập và thi chuẩn đầu ra trực tuyến — ĐHHP", "url": "https://exam.dhhp.edu.vn", "published_date": "2026-10-16"},
            ],
            "source_published_date": "2024-10-28",
            "valid_from": "2024-10-28",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-12-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-014",
            "category": "Chứng chỉ & chuẩn đầu ra",
            "canonical_target": "Hiện tại có đăng ký thi chuẩn đầu ra được không, đăng ký như thế nào?",
            "match_questions": [
                "Hiện tại có đăng ký thi chuẩn đầu ra được không, đăng ký như thế nào?",
                "Khi nào có đợt học tiếng Anh chuẩn đầu ra?",
                "Sinh viên khóa cũ còn thiếu chuẩn đầu ra tiếng Anh thì thời hạn tối đa để hoàn thiện là khi nào?",
                "Đề cương/ôn tập thi chuẩn đầu ra Tin học gồm những gì?",
            ],
            "required_anchor_groups": [
                ["chuẩn đầu ra"],
                ["đăng ký thi", "đợt học", "thời hạn tối đa", "đề cương", "ôn tập thi"],
            ],
            "forbidden_terms": ["mos", "icdl", "ielts", "gom sinh viên", "bao nhiêu người", "enrolment key"],
            "answer": (
                "Theo Thông báo số 4622/TB-ĐHHP ngày 16/10/2026 của Trường Đại học Hải Phòng về việc tổ chức ôn tập và thi chuẩn đầu ra Ngoại ngữ, Tin học cho sinh viên đại học hệ chính quy (đợt 2 năm học 2026–2027): "
                "(1) Đối tượng và thời hạn tối đa hoàn thiện: áp dụng cho sinh viên đại học hệ chính quy còn trong thời gian đào tạo tối đa của khóa học nhưng chưa đạt chuẩn đầu ra Ngoại ngữ, Tin học. "
                "(2) Các đợt mở lớp và cách đăng ký: Trường tổ chức theo từng đợt trong năm học (ví dụ năm học 2026–2027: đợt 1 thông báo ngày 08/08/2026 thi ngày 19–20/10/2026; "
                "đợt 2 mở đăng ký từ 19/10/2026 đến 29/11/2026, học ôn từ 30/11/2026 đến 03/01/2027, thi dự kiến ngày 09/01/2027 tại Phòng Lab nhà C4, 171 Phan Đăng Lưu). "
                "Sinh viên đăng ký trực tuyến tại https://exam.dhhp.edu.vn mục “Chuẩn đầu ra” theo 3 bước: nhấn “Đăng kí” → quét mã QR nộp kinh phí → chụp màn hình giao dịch tải lên hệ thống "
                "(lệ phí chỉ thi: Ngoại ngữ 250.000đ, Tin học 150.000đ; vừa ôn vừa thi: Ngoại ngữ 950.000đ/60 tiết, Tin học 400.000đ/30 tiết). "
                "(3) Cấu trúc và nội dung ôn thi: tài liệu ôn tập và thi thử cung cấp trực tuyến trên https://exam.dhhp.edu.vn. "
                "Đề thi chuẩn đầu ra Tin học (Phụ lục II) gồm 2 phần trên máy tính (tổng 20 điểm, đạt khi tổng ≥ 10 và mỗi phần ≥ 5): "
                "Phần 1 Trắc nghiệm (20 câu, 25 phút, 10 điểm: hiểu biết CNTT cơ bản, sử dụng máy tính/hệ điều hành/tiếng Việt, Internet cơ bản) và "
                "Phần 2 Thực hành (75 phút, 10 điểm: Microsoft Word 25 phút/3đ, Microsoft Excel 25 phút/4đ, Microsoft PowerPoint 25 phút/3đ). "
                "Bài thi chuẩn đầu ra Ngoại ngữ (Phụ lục I) gồm 4 kỹ năng Nghe (20đ), Đọc (30đ), Viết (30đ), Nói vấn đáp (20đ), đạt khi tổng ≥ 60/100 và không bài nào dưới điểm liệt kỹ năng (Nghe ≥ 6, Đọc ≥ 9, Viết ≥ 9, Nói ≥ 6)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 4622/TB-ĐHHP ngày 16/10/2026 về việc tổ chức ôn tập và thi chuẩn đầu ra Ngoại ngữ, Tin học đợt 2 năm học 2026-2027 — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/to-chuc-on-tap-va-thi-chuan-dau-ra-ngoai-ngu-tin-hoc-cho-sinh-vien-dai-hoc-he-chinh-quy-dot-2-nam-hoc-2026-2027-76027.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/to-chuc-on-tap-va-thi-chuan-dau-ra-ngoai-ngu-tin-hoc-cho-sinh-vien-dai-hoc-he-chinh-quy-dot-2-nam-hoc-2026-2027-76027.html",
                "https://exam.dhhp.edu.vn",
            ],
            "sources": [
                {"title": "Thông báo số 4622/TB-ĐHHP ngày 16/10/2026 (kèm Phụ lục I & II cấu trúc đề thi Ngoại ngữ, Tin học; đợt 2 thi ngày 09/01/2027)", "url": "https://dhhp.edu.vn/post/to-chuc-on-tap-va-thi-chuan-dau-ra-ngoai-ngu-tin-hoc-cho-sinh-vien-dai-hoc-he-chinh-quy-dot-2-nam-hoc-2026-2027-76027.html", "published_date": "2026-10-16"},
                {"title": "Cổng đăng ký và thi thử chuẩn đầu ra trực tuyến — Trường ĐH Hải Phòng", "url": "https://exam.dhhp.edu.vn", "published_date": "2026-10-16"},
            ],
            "source_published_date": "2026-10-16",
            "valid_from": "2026-10-16",
            "valid_until": "2027-01-10",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-01-10",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-015",
            "category": "Đăng kí học phần, tín chỉ & học vượt",
            "canonical_target": "Đăng ký học phần rồi thì lịch học cụ thể như thế nào, xem ở đâu?",
            "match_questions": [
                "Đăng ký học phần rồi thì lịch học cụ thể như thế nào, xem ở đâu?",
                "Đợt đăng ký học lại/học cải thiện khi nào mở, đăng ký ở đâu và như thế nào?",
                "Lớp học kỳ phụ của một học phần có mở không, đăng ký như thế nào?",
            ],
            "required_anchor_groups": [
                ["đăng ký học phần", "đăng ký học lại", "học cải thiện", "lớp học kỳ phụ"],
                ["lịch học", "xem ở đâu", "khi nào mở", "đăng ký ở đâu", "đăng ký như thế nào"],
            ],
            "forbidden_terms": ["phòng học", "bao nhiêu người", "gom sinh viên", "học phí", "phụ thu", "bóng rổ", "có nên"],
            "answer": (
                "Theo Thông báo số 6008/TB-ĐHHP ngày 21/12/2026 về tổ chức học lại, học cải thiện điểm Học kỳ II năm học 2026–2027 (cho SV ĐHCQ từ K24 trở về trước), "
                "Thông báo Thời khóa biểu học kỳ phụ ngày 24/06/2026 (bài đăng 73769) và chuyên mục Thời khóa biểu của Trường Đại học Hải Phòng: "
                "(1) **Lịch đăng ký học lại, học cải thiện điểm hiện hành — Học kỳ II năm học 2026–2027 (TB 6008/TB-ĐHHP, áp dụng SV ĐHCQ từ K24 trở về trước còn trong thời gian đào tạo):** "
                "• Trước **10/01/2027**: Khoa chuyên môn tổng hợp nhu cầu theo **Mẫu 01** và lập thời khóa biểu dự kiến theo **Mẫu 02**; "
                "• Trước **17/01/2027**: Phòng QLĐT tạo lớp học phần và lập thời khóa biểu; "
                "• **Từ 18/01/2027 đến 31/01/2027**: Sinh viên đăng ký trực tuyến trên Cổng eHPUni (https://sv.dhhp.edu.vn); "
                "• Trước **26/02/2027**: Ban hành thời khóa biểu chính thức; "
                "• **01/03/2027 – 13/06/2027**: Tổ chức học tập (các ngày trong tuần, kể cả Thứ 7 và Chủ nhật theo Mẫu 02); "
                "• **14/06/2027 – 04/07/2027**: Phòng KT&ĐBCL tổ chức thi (liên hệ Phòng QLĐT — chuyên viên Vũ Thị Lan Phương, ĐT: 0978.419.099). "
                "(2) **Xem lịch học & thời khóa biểu:** Sinh viên đăng nhập Cổng thông tin sinh viên eHPUni tại https://sv.dhhp.edu.vn để kiểm tra thời khóa biểu cá nhân, "
                "đồng thời theo dõi văn bản Thời khóa biểu chính thức từng khóa/đợt học tại chuyên mục Đào tạo - Khảo thí → Thời khóa biểu (https://dhhp.edu.vn/category/details/8). "
                "*(Lưu ý: đợt học lại HK I 2026–2027 theo bài đăng 75979 ngày 12/09/2026 đã kết thúc từ 30/09/2026; sinh viên đăng ký đợt mới theo TB 6008/TB-ĐHHP nêu trên.)*"
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 6008/TB-ĐHHP (21/12/2026 — Học lại/cải thiện HK II 2026–2027, Mẫu 01/02), TB 75979 (12/09/2026) & Cổng eHPUni — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html",
                "https://dhhp.edu.vn/post/p-73769.html",
                "https://dhhp.edu.vn/category/details/8",
                "https://sv.dhhp.edu.vn",
            ],
            "sources": [
                {"title": "Thông báo số 6008/TB-ĐHHP ngày 21/12/2026 tổ chức học lại, cải thiện điểm HK II 2026–2027 (ký PGS.TS Nguyễn Thị Hiên, kèm Mẫu 01 & Mẫu 02)", "url": "https://sv.dhhp.edu.vn", "published_date": "2026-12-21"},
                {"title": "Thông báo tổ chức học lại, học cải thiện điểm HK I năm học 2026-2027 ngày 12/09/2026 (bài đăng 75979)", "url": "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html", "published_date": "2026-09-12"},
                {"title": "Thông báo Thời khóa biểu và kế hoạch đăng ký học bổ sung học kỳ phụ ngày 24/06/2026 (bài đăng 73769)", "url": "https://dhhp.edu.vn/post/p-73769.html", "published_date": "2026-06-24"},
                {"title": "Chuyên mục Đào tạo - Khảo thí → Thời khóa biểu — Cổng ĐHHP", "url": "https://dhhp.edu.vn/category/details/8", "published_date": "2026-09-05"},
            ],
            "source_published_date": "2026-12-21",
            "valid_from": "2026-06-24",
            "valid_until": "2027-07-31",
            "verified_date": "2026-12-25",
            "review_deadline": "2027-07-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-016",
            "category": "Học lại, nợ môn & cải thiện điểm",
            "canonical_target": "Học phần bị điểm F thì có bắt buộc đăng ký học lại không?",
            "match_questions": [
                "Học phần bị điểm F thì có bắt buộc đăng ký học lại không?",
                "Bị điểm F có được thi lại hay phải học lại?",
                "Trượt môn bị điểm F thì phải làm gì?",
                "Học lại môn bị điểm F thực hiện thế nào và ảnh hưởng điểm trung bình tích lũy (GPA) ra sao?",
            ],
            "required_anchor_groups": [
                ["điểm f", "học phần không đạt"],
                ["học lại", "thi lại", "bắt buộc", "phải làm gì", "trượt môn", "rớt môn", "gpa", "điểm trung bình", "tích lũy"],
            ],
            "forbidden_terms": ["điểm d", "học phí", "bao nhiêu tiền", "mất bao nhiêu", "học bổng"],
            "answer": (
                "Căn cứ Điều 9 và Điều 10 Quy chế đào tạo trình độ đại học ban hành kèm theo Thông tư số 08/2021/TT-BGDĐT ngày 18/03/2021 của Bộ Giáo dục và Đào tạo "
                "(được Trường Đại học Hải Phòng triển khai tại Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025 và các thông báo tổ chức học lại trên Cổng eHPUni https://sv.dhhp.edu.vn): "
                "(1) **Nghĩa vụ học lại:** Học phần bị điểm F (tương đương 0,0 trên thang điểm 4) là học phần không đạt và **không được tính vào số tín chỉ tích lũy**. "
                "Sinh viên BẮT BUỘC phải đăng ký học lại đối với học phần bắt buộc bị điểm F cho đến khi đạt điểm tích lũy theo quy định; "
                "đối với học phần tự chọn bị điểm F, sinh viên phải đăng ký học lại học phần đó hoặc đổi sang học một học phần tự chọn khác tương đương theo quy định của chương trình đào tạo. "
                "(2) **Ảnh hưởng đến điểm trung bình (GPA):** Trong học kỳ phát sinh điểm F, mức 0,0 làm giảm điểm trung bình học kỳ; "
                "khi sinh viên học lại và đạt học phần đó, **điểm cao nhất** trong các lần đánh giá được chọn để tính vào điểm trung bình tích lũy (GPA) theo Điều 10 Thông tư 08/2021/TT-BGDĐT "
                "(chi tiết triển khai nội bộ theo từng khóa tại Trường ĐH Hải Phòng đối chiếu thêm Văn bản hợp nhất số 5205/VBHN-ĐHHP)."
            ),
            "confidence_tier": "A",
            "source_title": "Thông tư số 08/2021/TT-BGDĐT ngày 18/03/2021 của Bộ Giáo dục và Đào tạo (Điều 9, Điều 10) & Thông báo học lại ngày 12/09/2026 của Trường Đại học Hải Phòng",
            "source_url": "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767",
            "source_urls": [
                "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767",
                "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html",
            ],
            "sources": [
                {"title": "Thông tư số 08/2021/TT-BGDĐT ngày 18/03/2021 ban hành Quy chế đào tạo trình độ đại học (Điều 9, Điều 10)", "url": "https://vbpl.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=147767", "published_date": "2021-03-18"},
                {"title": "Thông báo tổ chức học lại, học cải thiện điểm HK I 2026-2027 ngày 12/09/2026 — ĐHHP (bài đăng 75979)", "url": "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html", "published_date": "2026-09-12"},
            ],
            "source_published_date": "2021-03-18",
            "valid_from": "2021-05-03",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-12-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "Điều 9, Điều 10 Thông tư 08/2021/TT-BGDĐT",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-017",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Không đăng nhập được cổng thông tin sinh viên thì đổi mật khẩu/lấy lại tài khoản như thế nào?",
            "match_questions": [
                "Không đăng nhập được cổng thông tin sinh viên thì đổi mật khẩu/lấy lại tài khoản như thế nào?",
                "Quên mật khẩu tài khoản cổng thông tin sinh viên hoặc email trường thì khôi phục ở đâu, liên hệ bộ phận nào?",
            ],
            "required_anchor_groups": [
                ["cổng thông tin sinh viên", "sv.dhhp.edu.vn", "ehpuni"],
                ["mật khẩu", "đăng nhập", "lấy lại tài khoản"],
            ],
            "forbidden_terms": ["nhập học trực tuyến xong lấy mã sinh viên"],
            "answer": (
                "Theo hướng dẫn trực tuyến trên Trang khôi phục mật khẩu của Cổng thông tin sinh viên eHPUni Trường Đại học Hải Phòng (https://sv.dhhp.edu.vn/help?repass=1, kiểm chứng ngày 16/12/2026): "
                "Khi quên mật khẩu hoặc không đăng nhập được Cổng thông tin sinh viên (https://sv.dhhp.edu.vn), sinh viên chọn mục “Quên mật khẩu” (https://sv.dhhp.edu.vn/help?repass=1) "
                "và nhập đầy đủ, chính xác 05 thông tin cá nhân đã cập nhật trên hệ thống gồm: (1) Mã sinh viên; (2) Họ và tên; (3) Ngày tháng năm sinh; (4) Nơi sinh; và (5) Số điện thoại đã đăng ký trên hệ thống. "
                "Nếu thông tin trùng khớp, mật khẩu mới sẽ được gửi về số điện thoại đã đăng ký (hệ thống lưu ý sinh viên có thể mất phí dịch vụ đổi mật khẩu). "
                "Trường hợp thay đổi số điện thoại, sai lệch dữ liệu cá nhân hoặc sự cố tài khoản email trường, sinh viên liên hệ trực tiếp Phòng Quản lý đào tạo (Phòng 104, Nhà A2, 171 Phan Đăng Lưu) "
                "hoặc Trung tâm Ứng dụng Công nghệ và Chuyển đổi số (CITADT) để được xác minh và cấp lại."
            ),
            "confidence_tier": "B",
            "source_title": "Chức năng khôi phục lại mật khẩu của sinh viên — Cổng thông tin sinh viên eHPUni Trường Đại học Hải Phòng (sv.dhhp.edu.vn/help?repass=1)",
            "source_url": "https://sv.dhhp.edu.vn/help?repass=1",
            "source_urls": [
                "https://sv.dhhp.edu.vn/help?repass=1",
                "https://dhhp.edu.vn/post/ve-viec-dang-ky-hoc-cung-luc-hai-chuong-trinh-hoc-ky-ii-nam-hoc-2026-2027-76223.html",
            ],
            "sources": [
                {"title": "Trang khôi phục mật khẩu sinh viên Cổng eHPUni (5 trường xác minh cá nhân)", "url": "https://sv.dhhp.edu.vn/help?repass=1", "published_date": "2026-01-01"},
                {"title": "Thông báo học vụ ngày 01/12/2026 (Phòng Quản lý đào tạo — Phòng 104 nhà A2)", "url": "https://dhhp.edu.vn/post/ve-viec-dang-ky-hoc-cung-luc-hai-chuong-trinh-hoc-ky-ii-nam-hoc-2026-2027-76223.html", "published_date": "2026-12-01"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-018",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Liên hệ Phòng Đào tạo của trường bằng cách nào, số điện thoại liên hệ là gì?",
            "match_questions": [
                "Liên hệ Phòng Đào tạo của trường bằng cách nào, số điện thoại liên hệ là gì?",
            ],
            "required_anchor_groups": [
                ["phòng đào tạo", "phòng quản lý đào tạo"],
                ["liên hệ", "số điện thoại"],
            ],
            "forbidden_terms": ["thứ bảy"],
            "answer": (
                "Theo Trang giới thiệu Phòng Quản lý đào tạo (bài đăng 38801), Thông báo học vụ ngày 12/09/2026 (bài đăng 75979) "
                "và Thông báo học vụ ngày 01/12/2026 (bài đăng 76223) trên Cổng thông tin điện tử Trường Đại học Hải Phòng: "
                "Từ ngày 06/03/2025 (theo Nghị quyết số 65/NQ-HĐTĐHHP của Hội đồng Trường), Phòng Đào tạo và Phòng Quản lý sau đại học được hợp nhất thành Phòng Quản lý đào tạo. "
                "Sinh viên liên hệ giải quyết thủ tục học vụ trực tiếp tại Phòng Quản lý đào tạo — Phòng 104, Nhà A2, Trụ sở chính Trường Đại học Hải Phòng "
                "(Số 171 Phan Đăng Lưu, phường Phù Liễn, thành phố Hải Phòng). "
                "Các kênh liên hệ chính thức công khai trên Cổng thông tin điện tử Nhà trường (https://dhhp.edu.vn): Hotline 0773.171.171 – 0398.171.171 và Email info@dhhp.edu.vn "
                "(đối với từng đợt đăng ký học phần/học lại cụ thể, thông báo của Phòng Quản lý đào tạo ghi rõ họ tên và số điện thoại chuyên viên phụ trách từng đợt tại cuối văn bản)."
            ),
            "confidence_tier": "B",
            "source_title": "Trang giới thiệu Phòng Quản lý đào tạo (38801) & Thông báo học vụ (75979 ngày 12/09/2026, 76223 ngày 01/12/2026) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/phong-dao-tao-38801.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/phong-dao-tao-38801.html",
                "https://dhhp.edu.vn/post/ve-viec-dang-ky-hoc-cung-luc-hai-chuong-trinh-hoc-ky-ii-nam-hoc-2026-2027-76223.html",
                "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html",
            ],
            "sources": [
                {"title": "Trang giới thiệu Phòng Quản lý đào tạo (NQ 65/NQ-HĐTĐHHP ngày 06/03/2025 & Hotline chân trang dhhp.edu.vn)", "url": "https://dhhp.edu.vn/post/phong-dao-tao-38801.html", "published_date": "2025-03-06"},
                {"title": "Thông báo học cùng lúc hai chương trình ngày 01/12/2026 (địa điểm Phòng 104 nhà A2)", "url": "https://dhhp.edu.vn/post/ve-viec-dang-ky-hoc-cung-luc-hai-chuong-trinh-hoc-ky-ii-nam-hoc-2026-2027-76223.html", "published_date": "2026-12-01"},
                {"title": "Thông báo tổ chức học lại, học cải thiện điểm HK I 2026-2027 ngày 12/09/2026 (bài đăng 75979)", "url": "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html", "published_date": "2026-09-12"},
            ],
            "source_published_date": "2025-03-06",
            "valid_from": "2025-03-06",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-12-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-019",
            "category": "Học phí",
            "canonical_target": "Sinh viên sư phạm của trường có được miễn học phí và nhận trợ cấp của nhà nước không?",
            "match_questions": [
                "Sinh viên sư phạm của trường có được miễn học phí và nhận trợ cấp của nhà nước không?",
            ],
            "required_anchor_groups": [
                ["sư phạm"],
                ["miễn học phí", "trợ cấp", "chi phí sinh hoạt"],
            ],
            "forbidden_terms": ["ra trường không làm giáo viên"],
            "answer": (
                "Căn cứ Điều 4 Nghị định số 116/2020/NĐ-CP ngày 25/09/2020 của Chính phủ quy định về chính sách hỗ trợ tiền đóng học phí, chi phí sinh hoạt đối với sinh viên sư phạm: "
                "Sinh viên ngành đào tạo giáo viên (sư phạm) hệ chính quy thuộc chỉ tiêu được giao và nộp đơn đề nghị hưởng chính sách, cam kết phục vụ trong ngành giáo dục (hoặc bồi hoàn kinh phí nếu không thực hiện đúng cam kết) "
                "được Nhà nước hỗ trợ: (1) Hỗ trợ tiền đóng học phí bằng mức thu học phí của cơ sở đào tạo giáo viên nơi theo học; và "
                "(2) Hỗ trợ 3,63 triệu đồng/tháng để chi trả chi phí sinh hoạt trong thời gian học tập tại trường (theo số tháng thực học, tối đa không quá 10 tháng/năm học và không vượt quá thời gian đào tạo chuẩn của chương trình). "
                "Thời điểm nộp hồ sơ đăng ký và đợt giải ngân cụ thể từng học kỳ tại Trường Đại học Hải Phòng thực hiện theo thông báo của Phòng Chính trị – Công tác sinh viên và Phòng Kế hoạch – Tài chính trên cơ sở dự toán kinh phí cơ quan chủ quản giao."
            ),
            "confidence_tier": "A",
            "source_title": "Nghị định số 116/2020/NĐ-CP ngày 25/09/2020 của Chính phủ quy định về chính sách hỗ trợ tiền đóng học phí, chi phí sinh hoạt đối với sinh viên sư phạm (Điều 4)",
            "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=144061",
            "source_urls": [
                "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=144061",
            ],
            "sources": [
                {"title": "Nghị định số 116/2020/NĐ-CP ngày 25/09/2020 của Chính phủ (Điều 4)", "url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=144061", "published_date": "2020-09-25"},
            ],
            "source_published_date": "2020-09-25",
            "valid_from": "2020-11-15",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-12-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "Điều 4 Nghị định 116/2020/NĐ-CP",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-020",
            "category": "Quân sự (GDQP-AN)",
            "canonical_target": "Giấy luân chuyển nghĩa vụ quân sự khi nhập học xin như thế nào, cần giấy tờ gì để được tạm hoãn?",
            "match_questions": [
                "Giấy luân chuyển nghĩa vụ quân sự khi nhập học xin như thế nào, cần giấy tờ gì để được tạm hoãn?",
            ],
            "required_anchor_groups": [
                ["nghĩa vụ quân sự"],
                ["tạm hoãn", "luân chuyển"],
            ],
            "forbidden_terms": ["quá thời hạn"],
            "answer": (
                "Căn cứ điểm g khoản 1 Điều 41 Luật Nghĩa vụ quân sự số 78/2015/QH13 ngày 19/06/2015 (được sửa đổi, bổ sung năm 2019): "
                "Công dân đang được đào tạo trình độ đại học hệ chính quy thuộc cơ sở giáo dục đại học được TẠM HOÃN gọi nhập ngũ trong thời gian một khóa đào tạo của một trình độ đào tạo. "
                "(1) Về giấy di chuyển/đăng ký nghĩa vụ quân sự khi nhập học: nam thí sinh trúng tuyển mang Giấy báo trúng tuyển/nhập học và giấy tờ tùy thân đến Ban Chỉ huy quân sự cấp xã/phường nơi cư trú "
                "để xin Giấy chứng nhận đăng ký nghĩa vụ quân sự và Giấy giới thiệu di chuyển nghĩa vụ quân sự nộp theo hướng dẫn nhập học của Phòng Chính trị – Công tác sinh viên Trường Đại học Hải Phòng. "
                "(2) Về hồ sơ xin tạm hoãn gọi nhập ngũ hằng năm tại địa phương: sinh viên xin Giấy xác nhận đang là sinh viên đại học hệ chính quy của Trường Đại học Hải Phòng "
                "(kèm bản sao quyết định/giấy báo nhập học đối với tân sinh viên) nộp về Ban Chỉ huy quân sự cấp xã/phường nơi cư trú để Hội đồng Nghĩa vụ quân sự xem xét quyết định tạm hoãn theo quy định."
            ),
            "confidence_tier": "A",
            "source_title": "Luật Nghĩa vụ quân sự số 78/2015/QH13 ngày 19/06/2015 (sửa đổi, bổ sung năm 2019), Điều 41 khoản 1 điểm g",
            "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=70858",
            "source_urls": [
                "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=70858",
            ],
            "sources": [
                {"title": "Luật Nghĩa vụ quân sự số 78/2015/QH13 ngày 19/06/2015 — Cơ sở dữ liệu quốc gia về VBPL (Điều 41 khoản 1 điểm g)", "url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=70858", "published_date": "2015-06-19"},
            ],
            "source_published_date": "2015-06-19",
            "valid_from": "2016-01-01",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-12-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "Điểm g Khoản 1 Điều 41 Luật Nghĩa vụ quân sự 2015",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-021-EXPIRED",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Điểm chuẩn xét học bạ ngành Logistics của trường năm trước là bao nhiêu?",
            "match_questions": [
                "Điểm chuẩn xét học bạ ngành Logistics của trường năm trước là bao nhiêu?",
            ],
            "required_anchor_groups": [
                ["điểm chuẩn"],
                ["logistics"],
                ["năm trước"],
            ],
            "forbidden_terms": [],
            "answer": (
                "Theo bài đăng Điểm trúng tuyển đại học chính quy giai đoạn 2023–2025 ngày 01/04/2026 (bài đăng 62539): "
                "Tệp bảng điểm đính kèm của kỳ tuyển sinh cũ đã hết hạn lưu trữ trên máy chủ công khai và bản tổng hợp này đã quá hạn rà soát chu kỳ tuyển sinh (31/08/2026), cần đối chiếu lại tệp gốc trước khi cung cấp số điểm cụ thể."
            ),
            "confidence_tier": "B",
            "source_title": "Điểm trúng tuyển đại học chính quy giai đoạn 2023-2025 (bài đăng 62539 ngày 01/04/2026) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62539.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/tin-tuyen-sinh-62539.html",
            ],
            "sources": [
                {"title": "Điểm trúng tuyển đại học chính quy giai đoạn 2023-2025 (bài đăng 62539)", "url": "https://dhhp.edu.vn/post/tin-tuyen-sinh-62539.html", "published_date": "2026-04-01"},
            ],
            "source_published_date": "2026-04-01",
            "valid_from": "2026-04-01",
            "valid_until": "2026-08-31",
            "verified_date": "2026-04-15",
            "review_deadline": "2026-08-31",
            "is_mock": False,
            "status": "qua_han_ra_soat",
            "statutory_clause": "",
            "notes": "Mục mẫu minh họa cơ chế tự động hạ nhãn 'qua_han_ra_soat' khi ref_date > review_deadline: engine tuyệt đối không trả lời như dữ liệu còn hiệu lực.",
        },
        {
            "entry_id": "TB-HPU-022-TIERC",
            "category": "Ký túc xá & đời sống",
            "canonical_target": "Có tuyến xe buýt nào đi từ nội thành sang trường không, giờ giấc và giá vé thế nào?",
            "match_questions": [
                "Có tuyến xe buýt nào đi từ nội thành sang trường không, giờ giấc và giá vé thế nào?",
            ],
            "required_anchor_groups": [
                ["xe buýt", "xe bus"],
                ["nội thành", "sang trường", "giá vé"],
            ],
            "forbidden_terms": [],
            "answer": (
                "[Ghi chú cộng đồng chưa kiểm chứng chính thức — Mức C] Chia sẻ của sinh viên trong nhóm Facebook sinhvien.dhhp về các tuyến xe buýt đi qua khu vực Kiến An / Phan Đăng Lưu; "
                "chưa có thông báo chính thức trên cổng dhhp.edu.vn về lộ trình và biểu giá hiện hành nên hệ thống KHÔNG dùng để trả lời trực tiếp."
            ),
            "confidence_tier": "C",
            "source_title": "Tổng hợp thảo luận cộng đồng nhóm sinhvien.dhhp (chưa có thông báo chính thức của Trường/Sở Xây dựng - GTVT)",
            "source_url": "https://facebook.com/groups/sinhvien.dhhp",
            "source_urls": [
                "https://facebook.com/groups/sinhvien.dhhp",
            ],
            "sources": [
                {"title": "Thảo luận cộng đồng chưa kiểm chứng trên nhóm sinhvien.dhhp", "url": "https://facebook.com/groups/sinhvien.dhhp", "published_date": "2026-08-01"},
            ],
            "source_published_date": "2026-08-01",
            "valid_from": "2026-08-01",
            "valid_until": None,
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-06-30",
            "is_mock": False,
            "status": "unverified_community",
            "statutory_clause": "",
            "notes": "Mục mẫu mức tin cậy C (câu trả lời cộng đồng chưa kiểm chứng): engine chặn không trả lời thẳng và giữ trong hàng chờ biên soạn.",
        },
        # ── Đợt cập nhật 2026-12-24: Tích hợp OneGate (28/28 thủ tục thật), 20 văn bản ảnh/PDF ĐHHP & 35 văn bản Zalo chính thức ──
        {
            "entry_id": "TB-HPU-023",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Phòng Một cửa của trường nằm ở đâu?",
            "match_questions": [
                "Phòng Một cửa của trường nằm ở đâu?",
                "Phòng/ban phụ trách công tác sinh viên của trường nằm ở đâu, giờ làm việc như thế nào để nộp bổ sung hồ sơ?",
                "Cổng một cửa OneGate của trường có những thủ tục nào, đăng nhập và tra cứu hồ sơ ở đâu?",
            ],
            "required_anchor_groups": [
                ["một cửa", "onegate", "trung tâm ssc", "công tác sinh viên"],
                ["ở đâu", "nằm ở đâu", "thủ tục", "tra cứu", "giờ làm việc", "liên hệ", "đăng nhập"],
            ],
            "forbidden_terms": ["thứ bảy", "phòng đào tạo"],
            "answer": (
                "Theo Cổng dịch vụ công Một cửa điện tử OneGate (https://onegate.dhhp.edu.vn, kiểm chứng 28/28 biểu mẫu thật ngày 23/12/2026) "
                "và các thông báo hành chính chính thức của Trường Đại học Hải Phòng: "
                "(1) Bộ phận Một cửa — Trung tâm Hỗ trợ, Tư vấn và Dịch vụ sinh viên (SSC) đặt tại **Phòng 101, Nhà A7**, Trường Đại học Hải Phòng "
                "(làm việc Thứ 2 – Thứ 6, 08h00 – 17h00; Email: ssc@dhhp.edu.vn). Riêng Phòng Chính trị – Công tác sinh viên đặt tại **Phòng 107, Nhà A6** "
                "(tiếp nhận hồ sơ miễn giảm học phí, BHYT miễn trừ, giấy nghĩa vụ quân sự, điểm rèn luyện). "
                "(2) Sinh viên đăng ký trực tuyến **28 thủ tục hành chính** trên OneGate (https://onegate.dhhp.edu.vn/ticket) gồm 5 nhóm: "
                "Công tác sinh viên (`CTSV01`–`CTSV09`), Quản lý đào tạo (`QLDT01`–`QLDT08`), Kế hoạch – Tài chính (`KHTC01`–`KHTC04`), "
                "GDQP&AN (`GDQP01`–`GDQP02`) và Khảo thí & ĐBCL (`KTDB01`–`KTDB05`). "
                "Cách thực hiện: đăng nhập tại https://onegate.dhhp.edu.vn/login bằng tài khoản Microsoft trường cấp hoặc mã sinh viên, điền biểu mẫu trực tuyến, "
                "tra cứu tiến độ bằng mã hồ sơ tại https://onegate.dhhp.edu.vn/search và nhận kết quả tại Phòng 101 Nhà A7 (hoặc qua email đối với thủ tục hỗ trợ). "
                "Lưu ý: cổng OneGate không công khai sẵn mức lệ phí hay số ngày trả kết quả; sinh viên kiểm tra trong biểu mẫu sau đăng nhập hoặc hỏi trực tiếp Trung tâm SSC."
            ),
            "confidence_tier": "B",
            "source_title": "Cổng dịch vụ công Một cửa điện tử OneGate ĐHHP (28 thủ tục CTSV/QLĐT/KHTC/GDQP/KTĐB) & Trung tâm SSC Phòng 101 A7",
            "source_url": "https://onegate.dhhp.edu.vn/ticket",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket",
                "https://onegate.dhhp.edu.vn/search",
                "https://onegate.dhhp.edu.vn/contact",
            ],
            "sources": [
                {"title": "Danh mục 28 thủ tục hành chính sinh viên OneGate ĐHHP", "url": "https://onegate.dhhp.edu.vn/ticket", "published_date": "2026-12-23"},
                {"title": "Tra cứu tiến độ hồ sơ OneGate ĐHHP", "url": "https://onegate.dhhp.edu.vn/search", "published_date": "2026-12-23"},
                {"title": "Thông tin liên hệ Bộ phận Một cửa SSC Phòng 101 A7", "url": "https://onegate.dhhp.edu.vn/contact", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "Kiểm chứng trực tiếp 28/28 biểu mẫu thật trên onegate.dhhp.edu.vn ngày 23/12/2026.",
        },
        {
            "entry_id": "TB-HPU-024",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Đăng ký giấy xác nhận sinh viên để bổ sung hồ sơ cá nhân cần gửi thông tin gì và gửi cho bộ phận nào?",
            "match_questions": [
                "Đăng ký giấy xác nhận sinh viên để bổ sung hồ sơ cá nhân cần gửi thông tin gì và gửi cho bộ phận nào?",
                "Xin giấy xác nhận sinh viên ở đâu, làm thủ tục CTSV05 trên OneGate cần chuẩn bị gì?",
                "Xin giấy xác nhận ưu đãi giáo dục làm thủ tục nào trên OneGate?",
            ],
            "required_anchor_groups": [
                ["xác nhận sinh viên", "ctsv05", "ưu đãi giáo dục", "ctsv08"],
                ["thông tin gì", "ở đâu", "bộ phận nào", "thủ tục", "chuẩn bị", "đăng ký", "xin"],
            ],
            "forbidden_terms": ["vay vốn"],
            "answer": (
                "Theo biểu mẫu chính thức trên Cổng Một cửa OneGate Trường Đại học Hải Phòng (kiểm chứng trực tiếp ngày 23/12/2026): "
                "(1) **Đơn xin xác nhận sinh viên (Mã `CTSV05`)**: nộp trực tuyến tại https://onegate.dhhp.edu.vn/ticket/center/1009 "
                "(đăng nhập bằng tài khoản Microsoft trường cấp hoặc mã sinh viên). Sinh viên cần chuẩn bị và điền: số CCCD, ngày cấp, nơi cấp, "
                "địa chỉ thường trú, lý do xin xác nhận (xác nhận sinh viên / vay vốn / lý do khác), email/SĐT liên hệ và chọn cách nhận kết quả "
                "(nhận trực tiếp tại Bộ phận Một cửa SSC Phòng 101 Nhà A7 hoặc qua email). Lưu ý mang lệ phí khi nhận nếu có (trang không niêm yết sẵn mức thu). "
                "(2) **Đơn xin xác nhận ưu đãi giáo dục (Mã `CTSV08`)**: nộp tại https://onegate.dhhp.edu.vn/ticket/center/1034 "
                "(dùng biểu mẫu chuẩn tự điền mã SV/họ tên/lớp/ngành + email/SĐT; nên hỏi trước Trung tâm SSC Phòng 101 A7 xem có cần nộp kèm giấy chứng minh đối tượng ưu đãi bản giấy). "
                "Theo dõi tiến độ bằng mã hồ sơ tại https://onegate.dhhp.edu.vn/search; liên hệ SSC Phòng 101 Nhà A7 (T2–T6, 08h00–17h00, ssc@dhhp.edu.vn)."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate CTSV05 (Xác nhận sinh viên) & CTSV08 (Xác nhận ưu đãi giáo dục) — Trường Đại học Hải Phòng",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1009",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1009",
                "https://onegate.dhhp.edu.vn/ticket/center/1034",
                "https://onegate.dhhp.edu.vn/search",
            ],
            "sources": [
                {"title": "Biểu mẫu CTSV05 — Đơn xin xác nhận sinh viên (OneGate ĐHHP)", "url": "https://onegate.dhhp.edu.vn/ticket/center/1009", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu CTSV08 — Đơn xin xác nhận ưu đãi giáo dục (OneGate ĐHHP)", "url": "https://onegate.dhhp.edu.vn/ticket/center/1034", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-025",
            "category": "Học bổng & hỗ trợ",
            "canonical_target": "Vay vốn sinh viên tại ngân hàng chính sách xã hội điều kiện thế nào, xin giấy xác nhận vay vốn ở trường ra sao và khoản vay được giải ngân, trả nợ như thế nào?",
            "match_questions": [
                "Vay vốn sinh viên tại ngân hàng chính sách xã hội điều kiện thế nào, xin giấy xác nhận vay vốn ở trường ra sao và khoản vay được giải ngân, trả nợ như thế nào?",
                "Muốn vay vốn sinh viên để đóng học phí thì xin giấy xác nhận vay vốn ở đâu, trường xác nhận những thông tin gì?",
                "Thủ tục xin giấy xác nhận vay vốn tín dụng CTSV07 trên OneGate cần chuẩn bị giấy tờ gì?",
            ],
            "required_anchor_groups": [
                ["vay vốn", "ctsv07"],
                ["xác nhận", "thủ tục", "ở đâu", "chuẩn bị", "giấy tờ", "sinh viên"],
            ],
            "forbidden_terms": [],
            "answer": (
                "Theo biểu mẫu chính thức **CTSV07 — Đơn xin vay vốn tín dụng** trên Cổng Một cửa OneGate Trường Đại học Hải Phòng "
                "(https://onegate.dhhp.edu.vn/ticket/center/1033, kiểm chứng trực tiếp ngày 23/12/2026): "
                "(1) **Cách đăng ký tại Trường:** Sinh viên đăng nhập OneGate bằng tài khoản Microsoft của Trường hoặc mã sinh viên, mở thủ tục `CTSV07` tại "
                "https://onegate.dhhp.edu.vn/ticket/center/1033 và chọn đúng biểu mẫu theo nhóm ngành (mã biểu mẫu phụ `1037` / `1038`). "
                "(2) **Thông tin & minh chứng cần chuẩn bị:** hệ đào tạo; đối với nhóm ngành thường cần điền thêm số tài khoản của Trường và ngân hàng; "
                "quét sẵn giấy chứng minh đối tượng để tải lên (sổ hộ nghèo/cận nghèo còn hạn niên độ có dấu gia hạn, hoặc giấy xác nhận mồ côi, khuyết tật, dân tộc thiểu số, vùng đặc biệt khó khăn) và ảnh CCCD rõ nét đủ góc. "
                "(3) **Nhận kết quả & lưu ý:** Theo dõi hồ sơ bằng mã phiếu tại https://onegate.dhhp.edu.vn/search và nhận giấy xác nhận tại Bộ phận Một cửa SSC Phòng 101 Nhà A7 "
                "(T2–T6, 08h00–17h00, ssc@dhhp.edu.vn). Lưu ý: sinh viên đang trong diện đình chỉ/bảo lưu học phần có thể bị trả hồ sơ; "
                "về hạn mức, giải ngân và lịch trả nợ cụ thể thực hiện theo quy định của Ngân hàng Chính sách xã hội tại địa phương sau khi có giấy xác nhận của Trường."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate CTSV07 — Đơn xin vay vốn tín dụng sinh viên (/ticket/center/1033) — Trường Đại học Hải Phòng",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1033",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1033",
                "https://onegate.dhhp.edu.vn/search",
            ],
            "sources": [
                {"title": "Biểu mẫu CTSV07 — Đơn xin vay vốn tín dụng (OneGate ĐHHP)", "url": "https://onegate.dhhp.edu.vn/ticket/center/1033", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-026",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Làm lại thẻ sinh viên và thẻ ngân hàng liên kết của trường ở đâu, thủ tục thế nào?",
            "match_questions": [
                "Làm lại thẻ sinh viên và thẻ ngân hàng liên kết của trường ở đâu, thủ tục thế nào?",
                "Mất hoặc hỏng thẻ sinh viên thì xin làm lại thẻ sinh viên (CTSV09) ở đâu?",
            ],
            "required_anchor_groups": [
                ["làm lại thẻ sinh viên", "cấp lại thẻ sinh viên", "mất thẻ sinh viên", "hỏng thẻ sinh viên", "ctsv09"],
                ["ở đâu", "thủ tục", "thế nào", "onegate", "đăng ký"],
            ],
            "forbidden_terms": ["bao lâu thì được cấp", "nền trắng", "nền xanh", "chụp ảnh thẻ"],
            "answer": (
                "Theo biểu mẫu chính thức **CTSV09 — Đơn xin làm lại thẻ sinh viên** trên Cổng Một cửa OneGate Trường Đại học Hải Phòng "
                "(https://onegate.dhhp.edu.vn/ticket/center/1035, kiểm chứng ngày 23/12/2026): "
                "Khi bị mất hoặc hỏng thẻ sinh viên, sinh viên đăng nhập OneGate bằng tài khoản Microsoft của Trường hoặc mã sinh viên, mở thủ tục `CTSV09` tại "
                "https://onegate.dhhp.edu.vn/ticket/center/1035. Biểu mẫu thuộc nhóm chuẩn (tự điền mã SV, họ tên, ngày sinh, lớp, ngành, nơi sinh + email/SĐT, không có mục tải ảnh thẻ trên trang). "
                "Sinh viên theo dõi tiến độ bằng mã hồ sơ tại https://onegate.dhhp.edu.vn/search và liên hệ/nhận kết quả tại Bộ phận Một cửa Trung tâm SSC Phòng 101 Nhà A7 "
                "(T2–T6, 08h00–17h00, ssc@dhhp.edu.vn) để xác nhận xem có cần nộp thêm ảnh thẻ, lệ phí in lại thẻ hoặc thủ tục liên kết ngân hàng trực tiếp hay không."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate CTSV09 — Đơn xin làm lại thẻ sinh viên (/ticket/center/1035) — Trường Đại học Hải Phòng",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1035",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1035",
                "https://onegate.dhhp.edu.vn/search",
            ],
            "sources": [
                {"title": "Biểu mẫu CTSV09 — Đơn xin làm lại thẻ sinh viên (OneGate ĐHHP)", "url": "https://onegate.dhhp.edu.vn/ticket/center/1035", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-027",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Xin thôi học, rút hồ sơ khi đang học dở thì thủ tục thế nào, bao lâu nhận lại được giấy tờ gốc đã nộp khi nhập học?",
            "match_questions": [
                "Xin thôi học, rút hồ sơ khi đang học dở thì thủ tục thế nào, bao lâu nhận lại được giấy tờ gốc đã nộp khi nhập học?",
                "Đã nghỉ học từ nhiều năm trước, nay cần xin lại học bạ/giấy trúng tuyển thì có xin lại được không, lên khu nào và gặp ai?",
                "Thủ tục xin nghỉ học tạm thời bảo lưu, tiếp tục học sau bảo lưu, thôi học hoặc mượn hồ sơ gốc trên OneGate làm như thế nào?",
                "Thủ tục bảo lưu kết quả học tập như thế nào?",
                "Xin bảo lưu cần thủ tục gì và nộp đơn ở đâu?",
            ],
            "required_anchor_groups": [
                ["thôi học", "rút hồ sơ", "mượn học bạ", "giấy tờ gốc", "xin lại học bạ", "tiếp tục học", "bảo lưu", "nghỉ học tạm thời", "ctsv01", "ctsv02", "ctsv03", "ctsv06"],
                ["thủ tục", "làm như thế nào", "như thế nào", "thế nào", "ở đâu", "khu nào", "gặp ai", "onegate", "đơn xin", "nộp đơn"],
            ],
            "forbidden_terms": ["tối đa", "bao nhiêu học kỳ", "bao lâu", "buộc thôi học", "nợ môn", "học phí", "điều kiện", "điều kiện bảo lưu"],
            "answer": (
                "Theo Cổng Một cửa OneGate Trường Đại học Hải Phòng (kiểm chứng trực tiếp 28/28 thủ tục ngày 23/12/2026), 04 thủ tục hồ sơ học tập/tình trạng học tập nộp trực tuyến gồm: "
                "(1) **Đơn xin thôi học (`CTSV02`)**: https://onegate.dhhp.edu.vn/ticket/center/1029; "
                "(2) **Đơn xin nghỉ học tạm thời và bảo lưu kết quả học tập (`CTSV03`)**: https://onegate.dhhp.edu.vn/ticket/center/1030; "
                "(3) **Đơn xin tiếp tục học tập (`CTSV01`, sau bảo lưu/đình chỉ)**: https://onegate.dhhp.edu.vn/ticket/center/1028; "
                "(4) **Đơn xin mượn giấy tờ trong hồ sơ nhập học (`CTSV06`, như học bạ/bằng gốc)**: https://onegate.dhhp.edu.vn/ticket/center/1032. "
                "Cách thực hiện: đăng nhập OneGate bằng tài khoản Microsoft của Trường hoặc mã sinh viên, điền đúng biểu mẫu chuẩn (kiểm tra kỹ thông tin tự điền và email/SĐT đang dùng), "
                "theo dõi mã hồ sơ tại https://onegate.dhhp.edu.vn/search. Vì 4 thủ tục này dùng biểu mẫu chuẩn (không có mục nhập lý do hay đính kèm trên hệ thống và không công khai sẵn thời gian trả giấy tờ gốc), "
                "sinh viên liên hệ trực tiếp **Bộ phận Một cửa Trung tâm SSC — Phòng 101, Nhà A7** (T2–T6, 08h00–17h00, ssc@dhhp.edu.vn) hoặc Phòng Chính trị – Công tác sinh viên (Phòng 107 Nhà A6) "
                "để được hướng dẫn nộp kèm đơn giấy/minh chứng và lịch nhận lại học bạ/hồ sơ gốc."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate CTSV01 (Tiếp tục học), CTSV02 (Thôi học), CTSV03 (Bảo lưu) & CTSV06 (Mượn giấy tờ gốc) — ĐHHP",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1029",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1028",
                "https://onegate.dhhp.edu.vn/ticket/center/1029",
                "https://onegate.dhhp.edu.vn/ticket/center/1030",
                "https://onegate.dhhp.edu.vn/ticket/center/1032",
            ],
            "sources": [
                {"title": "Biểu mẫu CTSV01 — Đơn xin tiếp tục học tập", "url": "https://onegate.dhhp.edu.vn/ticket/center/1028", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu CTSV02 — Đơn xin thôi học", "url": "https://onegate.dhhp.edu.vn/ticket/center/1029", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu CTSV03 — Đơn xin nghỉ học tạm thời & bảo lưu", "url": "https://onegate.dhhp.edu.vn/ticket/center/1030", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu CTSV06 — Đơn xin mượn giấy tờ trong hồ sơ nhập học", "url": "https://onegate.dhhp.edu.vn/ticket/center/1032", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-028",
            "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
            "canonical_target": "Mất bằng tốt nghiệp thì xin cấp bản sao bằng như thế nào, thông tin trên bằng bị sai (họ tên, ngày sinh) thì đính chính, cấp lại ra sao?",
            "match_questions": [
                "Mất bằng tốt nghiệp thì xin cấp bản sao bằng như thế nào, thông tin trên bằng bị sai (họ tên, ngày sinh) thì đính chính, cấp lại ra sao?",
                "Xin cấp bảng điểm các năm học trước (sinh viên đã ra trường) liên hệ ở đâu?",
                "Giấy chứng nhận tốt nghiệp tạm thời xin khi nào, ở đâu, dùng để xin việc hoặc nộp hồ sơ học tiếp được không và có thời hạn sử dụng bao lâu?",
                "Xin bảng điểm toàn khóa và phụ lục văn bằng bản tiếng Anh để nộp hồ sơ du học, xin việc ở nước ngoài thì thủ tục thế nào, bao lâu nhận được?",
                "Muốn xin hoãn xét tốt nghiệp (QLDT08) thì nộp đơn ở đâu và cần chuẩn bị gì?",
            ],
            "required_anchor_groups": [
                ["bản sao bằng", "bản sao văn bằng", "bảng điểm", "xác nhận tốt nghiệp", "tốt nghiệp tạm thời", "chỉnh sửa văn bằng", "đính chính", "hoãn xét tốt nghiệp", "qldt01", "qldt04", "qldt06", "qldt07", "qldt08"],
                ["xin", "thủ tục", "ở đâu", "liên hệ", "cấp lại", "ra sao", "như thế nào"],
            ],
            "forbidden_terms": ["xác minh văn bằng", "vừa làm", "xếp loại bằng"],
            "answer": (
                "Theo Cổng Một cửa OneGate Trường Đại học Hải Phòng (kiểm chứng trực tiếp 28/28 thủ tục ngày 23/12/2026), các thủ tục về bảng điểm, văn bằng và xác nhận tốt nghiệp đăng ký trực tuyến gồm: "
                "(1) **Cấp bảng sao trích kết quả học tập / bảng điểm (`QLDT04`)**: https://onegate.dhhp.edu.vn/ticket/center/1014 (biểu mẫu chuẩn; liên hệ SSC Phòng 101 A7 nếu cần bản tiếng Anh/phụ lục riêng); "
                "(2) **Cấp bản sao Văn bằng, Chứng chỉ, Phụ lục văn bằng (`QLDT01`)**: https://onegate.dhhp.edu.vn/ticket/center/1016; "
                "(3) **Chỉnh sửa nội dung văn bằng, chứng chỉ khi sai thông tin (`QLDT07`)**: https://onegate.dhhp.edu.vn/ticket/center/1011; "
                "(4) **Xác nhận hoàn thành CTĐT – Xác nhận tốt nghiệp (`QLDT06`)**: https://onegate.dhhp.edu.vn/ticket/center/1012 (biểu mẫu riêng: điền CCCD đầy đủ, nơi sinh, email/SĐT, lý do và cách nhận kết quả, không cần đính kèm); "
                "(5) **Hoãn xét tốt nghiệp (`QLDT08`)**: https://onegate.dhhp.edu.vn/ticket/center/1010 (biểu mẫu riêng: khai học kỳ/năm học xin hoãn, lý do viết sẵn và tải lên minh chứng quét sẵn). "
                "Tra cứu tiến độ tại https://onegate.dhhp.edu.vn/search và nhận kết quả tại Bộ phận Một cửa Trung tâm SSC Phòng 101 Nhà A7 (T2–T6, 08h00–17h00, ssc@dhhp.edu.vn; "
                "lưu ý cổng chưa niêm yết sẵn mức lệ phí và số ngày trả kết quả, cần hỏi trực tiếp SSC hoặc Phòng Quản lý đào tạo Phòng 104 Nhà A2)."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate QLDT01, QLDT04, QLDT06, QLDT07 & QLDT08 (Bảng điểm, Bản sao/chỉnh sửa văn bằng, Xác nhận & Hoãn tốt nghiệp) — ĐHHP",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1016",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1016",
                "https://onegate.dhhp.edu.vn/ticket/center/1014",
                "https://onegate.dhhp.edu.vn/ticket/center/1012",
                "https://onegate.dhhp.edu.vn/ticket/center/1011",
                "https://onegate.dhhp.edu.vn/ticket/center/1010",
            ],
            "sources": [
                {"title": "Biểu mẫu QLDT01 — Cấp bản sao Văn bằng, Chứng chỉ, PLVB", "url": "https://onegate.dhhp.edu.vn/ticket/center/1016", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu QLDT04 — Cấp bảng sao trích kết quả học tập", "url": "https://onegate.dhhp.edu.vn/ticket/center/1014", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu QLDT06 — Xác nhận hoàn thành CTĐT / Xác nhận tốt nghiệp", "url": "https://onegate.dhhp.edu.vn/ticket/center/1012", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu QLDT07 — Chỉnh sửa nội dung văn bằng, chứng chỉ", "url": "https://onegate.dhhp.edu.vn/ticket/center/1011", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu QLDT08 — Hoãn xét tốt nghiệp", "url": "https://onegate.dhhp.edu.vn/ticket/center/1010", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-029",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Muốn chuyển trường sang trường đại học khác (hoặc chuyển từ trường khác về) thì điều kiện và thủ tục hồ sơ như thế nào?",
            "match_questions": [
                "Muốn chuyển trường sang trường đại học khác (hoặc chuyển từ trường khác về) thì điều kiện và thủ tục hồ sơ như thế nào?",
                "Đang học ở trường đại học khác muốn chuyển về trường này học cùng ngành thì điều kiện, thời điểm tiếp nhận và việc công nhận tín chỉ đã học như thế nào?",
                "Nộp đơn xin chuyển ngành QLDT05 trên OneGate ở đường link nào?",
            ],
            "required_anchor_groups": [
                ["chuyển trường", "qldt02", "qldt03", "qldt05"],
                ["thủ tục", "hồ sơ", "điều kiện", "link", "ở đâu", "tiếp nhận", "công nhận"],
            ],
            "forbidden_terms": ["song ngành", "học phí tính theo ngành nào"],
            "answer": (
                "Theo Cổng Một cửa OneGate Trường Đại học Hải Phòng (kiểm chứng trực tiếp ngày 23/12/2026), 03 thủ tục chuyển trường/chuyển ngành nộp trực tuyến gồm: "
                "(1) **Đơn xin chuyển trường đi (`QLDT02`)**: https://onegate.dhhp.edu.vn/ticket/center/1015; "
                "(2) **Đơn xin xét chuyển trường đến ĐH Hải Phòng (`QLDT03`)**: https://onegate.dhhp.edu.vn/ticket/center/1036; "
                "(3) **Đơn xin chuyển ngành (`QLDT05`)**: https://onegate.dhhp.edu.vn/ticket/center/1013. "
                "Cả 3 thủ tục đều sử dụng biểu mẫu chuẩn trên OneGate (tự điền thông tin cá nhân + email/SĐT, chưa có mục đính kèm hồ sơ chuyên môn trên trang). "
                "Sinh viên tạo hồ sơ trực tuyến, theo dõi mã phiếu tại https://onegate.dhhp.edu.vn/search và liên hệ trực tiếp **Bộ phận Một cửa SSC Phòng 101 Nhà A7** "
                "(T2–T6, 08h00–17h00, ssc@dhhp.edu.vn) hoặc **Phòng Quản lý đào tạo (Phòng 104 Nhà A2)** để được hướng dẫn chi tiết hồ sơ giấy, điều kiện tiếp nhận và đối chiếu công nhận tín chỉ theo Quy chế đào tạo."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate QLDT02 (Chuyển trường đi), QLDT03 (Chuyển trường đến) & QLDT05 (Chuyển ngành) — Trường Đại học Hải Phòng",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1015",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1015",
                "https://onegate.dhhp.edu.vn/ticket/center/1036",
                "https://onegate.dhhp.edu.vn/ticket/center/1013",
            ],
            "sources": [
                {"title": "Biểu mẫu QLDT02 — Đơn xin chuyển trường đi", "url": "https://onegate.dhhp.edu.vn/ticket/center/1015", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu QLDT03 — Đơn xin xét chuyển trường đến", "url": "https://onegate.dhhp.edu.vn/ticket/center/1036", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu QLDT05 — Đơn xin chuyển ngành", "url": "https://onegate.dhhp.edu.vn/ticket/center/1013", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-030",
            "category": "Học phí",
            "canonical_target": "Đóng thừa học phí hoặc đóng trùng hai lần cho cùng một kỳ thì số tiền thừa được hoàn lại hay chuyển sang kỳ sau, thủ tục thế nào?",
            "match_questions": [
                "Đóng thừa học phí hoặc đóng trùng hai lần cho cùng một kỳ thì số tiền thừa được hoàn lại hay chuyển sang kỳ sau, thủ tục thế nào?",
                "Đã đóng học phí rồi muốn xin hóa đơn, biên lai thu tiền để phụ huynh lưu hồ sơ hoặc quyết toán thì xin ở đâu, xin cấp lại bản đã mất được không?",
                "Rút học phần đã đăng ký trong kỳ thì khi nào được nhận lại tiền học phần đã đóng, nhận ở đâu?",
                "Sai số tài khoản nhận tiền hoàn học phí hoặc học bổng thì chỉnh sửa thông tin chuyển khoản (KHTC04) ở đâu?",
            ],
            "required_anchor_groups": [
                ["đóng thừa", "đóng trùng", "hoàn tiền dư", "rút học phí", "biên lai", "hóa đơn", "xác nhận đã nộp học phí", "số tài khoản nhận tiền", "nhận lại tiền học phần", "khtc01", "khtc02", "khtc03", "khtc04"],
                ["thủ tục", "ở đâu", "thế nào", "hoàn lại", "xin", "chỉnh sửa", "onegate"],
            ],
            "forbidden_terms": ["tân sinh viên", "nhập học trực tuyến", "mỗi tín chỉ", "thương mại điện tử"],
            "answer": (
                "Theo Cổng Một cửa OneGate Trường Đại học Hải Phòng (kiểm chứng trực tiếp 28/28 thủ tục ngày 23/12/2026), 04 thủ tục tài chính – học phí của Phòng Kế hoạch – Tài chính nộp trực tuyến gồm: "
                "(1) **Đơn xin hoàn tiền dư trong tài khoản HPUni (`KHTC01`)**: https://onegate.dhhp.edu.vn/ticket/center/1017; "
                "(2) **Đơn xin xác nhận đã nộp học phí (`KHTC02`)**: https://onegate.dhhp.edu.vn/ticket/center/1018 — biểu mẫu riêng yêu cầu chuẩn bị CCCD + chứng từ đóng phí để khai học kỳ, năm học, ngày đóng, tài khoản đã chuyển vào, ngân hàng, số tiền và quét biên lai tải lên; "
                "(3) **Đơn xin rút học phí, các khoản kinh phí (`KHTC03`)**: https://onegate.dhhp.edu.vn/ticket/center/1019; "
                "(4) **Đơn xin bổ sung (chỉnh sửa) thông tin chuyển khoản (`KHTC04`)**: https://onegate.dhhp.edu.vn/ticket/center/1020. "
                "Sinh viên đăng nhập OneGate, nộp phiếu trực tuyến, theo dõi tiến độ tại https://onegate.dhhp.edu.vn/search và nhận kết quả tại Bộ phận Một cửa SSC Phòng 101 Nhà A7 "
                "(T2–T6, 08h00–17h00, ssc@dhhp.edu.vn); thắc mắc tài chính liên hệ thêm Phòng Kế hoạch – Tài chính (ĐT: 0225.3.591.136)."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate KHTC01 (Hoàn tiền dư), KHTC02 (Xác nhận đã nộp học phí), KHTC03 (Rút học phí) & KHTC04 (Sửa thông tin chuyển khoản) — ĐHHP",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1018",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1017",
                "https://onegate.dhhp.edu.vn/ticket/center/1018",
                "https://onegate.dhhp.edu.vn/ticket/center/1019",
                "https://onegate.dhhp.edu.vn/ticket/center/1020",
            ],
            "sources": [
                {"title": "Biểu mẫu KHTC01 — Hoàn tiền dư tài khoản HPUni", "url": "https://onegate.dhhp.edu.vn/ticket/center/1017", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu KHTC02 — Xác nhận đã nộp học phí", "url": "https://onegate.dhhp.edu.vn/ticket/center/1018", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu KHTC03 — Rút học phí, các khoản kinh phí", "url": "https://onegate.dhhp.edu.vn/ticket/center/1019", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu KHTC04 — Chỉnh sửa thông tin chuyển khoản", "url": "https://onegate.dhhp.edu.vn/ticket/center/1020", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-031",
            "category": "Thi & phúc khảo",
            "canonical_target": "Bận lịch cá nhân không thể tham gia kỳ thi thì xin hoãn thi như thế nào, nộp đơn trước bao lâu?",
            "match_questions": [
                "Bận lịch cá nhân không thể tham gia kỳ thi thì xin hoãn thi như thế nào, nộp đơn trước bao lâu?",
                "Ốm đau, tai nạn hoặc việc gia đình đột xuất đúng ngày thi, không kịp xin hoãn trước thì có được thi bổ sung không, cần giấy tờ chứng minh gì và nộp cho ai trong bao lâu?",
                "Sắp thi mà trên web không hiện chỗ ngồi/phòng thi thì phải làm sao?",
                "Nộp chứng chỉ để xét chuẩn đầu ra thì nộp bản gốc, bản scan hay bản photo công chứng, trường có giữ bản gốc không và khi nào được trả lại?",
            ],
            "required_anchor_groups": [
                ["hoãn thi", "thi bổ sung", "không hiện chỗ ngồi", "danh sách dự thi", "công nhận điểm", "miễn thi", "nộp chứng chỉ để xét chuẩn đầu ra", "ktdb01", "ktdb02", "ktdb03", "ktdb04", "ktdb05"],
                ["thủ tục", "như thế nào", "làm sao", "nộp", "giấy tờ", "ở đâu", "onegate"],
            ],
            "forbidden_terms": ["phúc khảo", "mang tài liệu", "mất cccd", "vneid"],
            "answer": (
                "Theo Cổng Một cửa OneGate Trường Đại học Hải Phòng (kiểm chứng trực tiếp 28/28 thủ tục ngày 23/12/2026), 05 thủ tục Khảo thí & Đảm bảo chất lượng đăng ký trực tuyến gồm: "
                "(1) **Đơn xin hoãn thi (`KTDB03`)**: https://onegate.dhhp.edu.vn/ticket/center/1025 — biểu mẫu riêng cần khai danh sách học phần xin hoãn, học kỳ/năm học, lý do và quét sẵn giấy minh chứng (giấy khám/điều trị...) để tải lên; "
                "(2) **Đơn xin thi bổ sung (`KTDB04`)**: https://onegate.dhhp.edu.vn/ticket/center/1026 — biểu mẫu riêng khai danh sách học phần, học kỳ/năm học và lý do (không có mục đính kèm trên trang); "
                "(3) **Đơn xin bổ sung vào danh sách dự thi học phần (`KTDB01`, khi không thấy tên/phòng thi trên web)**: https://onegate.dhhp.edu.vn/ticket/center/1023 (lưu ý kiểm tra đã hoàn thành học phí chưa vì nợ học phí theo TB 4382/TB-ĐHHP sẽ không có tên trong danh sách thi); "
                "(4) **Đơn xin công nhận điểm học phần (`KTDB02`)**: https://onegate.dhhp.edu.vn/ticket/center/1024; "
                "(5) **Đơn xin miễn thi, công nhận CĐR Tin học, Ngoại ngữ (`KTDB05`)**: https://onegate.dhhp.edu.vn/ticket/center/1027 — biểu mẫu riêng khai thông tin chứng chỉ (số hiệu, ngày cấp, nơi cấp) và tải lên bản quét chứng chỉ. "
                "Tra cứu tiến độ tại https://onegate.dhhp.edu.vn/search và nhận kết quả/hỏi hạn nộp cụ thể tại Trung tâm SSC Phòng 101 Nhà A7 (T2–T6, 08h00–17h00, ssc@dhhp.edu.vn)."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate KTDB01–KTDB05 (Bổ sung danh sách thi, Công nhận điểm, Hoãn thi, Thi bổ sung & Miễn thi/CĐR) — ĐHHP",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1025",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1023",
                "https://onegate.dhhp.edu.vn/ticket/center/1024",
                "https://onegate.dhhp.edu.vn/ticket/center/1025",
                "https://onegate.dhhp.edu.vn/ticket/center/1026",
                "https://onegate.dhhp.edu.vn/ticket/center/1027",
            ],
            "sources": [
                {"title": "Biểu mẫu KTDB01 — Bổ sung vào danh sách dự thi", "url": "https://onegate.dhhp.edu.vn/ticket/center/1023", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu KTDB02 — Công nhận điểm học phần", "url": "https://onegate.dhhp.edu.vn/ticket/center/1024", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu KTDB03 — Đơn xin hoãn thi", "url": "https://onegate.dhhp.edu.vn/ticket/center/1025", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu KTDB04 — Đơn xin thi bổ sung", "url": "https://onegate.dhhp.edu.vn/ticket/center/1026", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu KTDB05 — Miễn thi, công nhận CĐR Tin học, Ngoại ngữ", "url": "https://onegate.dhhp.edu.vn/ticket/center/1027", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-032",
            "category": "Quân sự (GDQP-AN)",
            "canonical_target": "Không đi học Giáo dục quốc phòng theo lịch của khóa mình thì đăng ký học cùng khóa sau như thế nào?",
            "match_questions": [
                "Không đi học Giáo dục quốc phòng theo lịch của khóa mình thì đăng ký học cùng khóa sau như thế nào?",
                "Chứng chỉ Giáo dục quốc phòng và an ninh được cấp khi nào sau khi học xong, mất chứng chỉ xin cấp lại thế nào và chưa có chứng chỉ thì có được xét tốt nghiệp không?",
            ],
            "required_anchor_groups": [
                ["giáo dục quốc phòng", "gdqp", "quân sự"],
                ["đăng ký học", "bản sao chứng chỉ", "mất chứng chỉ", "cấp lại", "gdqp01", "gdqp02"],
            ],
            "forbidden_terms": ["tiền ăn", "nghĩa vụ quân sự", "tạm hoãn"],
            "answer": (
                "Theo Cổng Một cửa OneGate Trường Đại học Hải Phòng (kiểm chứng trực tiếp ngày 23/12/2026), 02 thủ tục Giáo dục Quốc phòng và An ninh nộp trực tuyến gồm: "
                "(1) **Đơn đăng ký học GDQP&AN (`GDQP01`, dành cho sinh viên đăng ký học bổ sung/học cùng khóa sau)**: https://onegate.dhhp.edu.vn/ticket/center/1021; "
                "(2) **Đơn xin cấp bản sao chứng chỉ GDQP&AN (`GDQP02`, khi mất hoặc cần bản sao chứng chỉ)**: https://onegate.dhhp.edu.vn/ticket/center/1022. "
                "Cả 2 thủ tục dùng biểu mẫu chuẩn (kiểm tra thông tin tự điền và email/SĐT đang dùng), theo dõi tiến độ tại https://onegate.dhhp.edu.vn/search "
                "và nhận kết quả/hỏi lịch ghép lớp cụ thể tại Bộ phận Một cửa Trung tâm SSC Phòng 101 Nhà A7 (T2–T6, 08h00–17h00, ssc@dhhp.edu.vn) hoặc Trung tâm GDQP&AN Trường ĐH Hải Phòng."
            ),
            "confidence_tier": "B",
            "source_title": "Thủ tục OneGate GDQP01 (Đăng ký học GDQP&AN) & GDQP02 (Bản sao chứng chỉ GDQP&AN) — Trường Đại học Hải Phòng",
            "source_url": "https://onegate.dhhp.edu.vn/ticket/center/1021",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/ticket/center/1021",
                "https://onegate.dhhp.edu.vn/ticket/center/1022",
            ],
            "sources": [
                {"title": "Biểu mẫu GDQP01 — Đơn đăng ký học GDQP&AN", "url": "https://onegate.dhhp.edu.vn/ticket/center/1021", "published_date": "2026-12-23"},
                {"title": "Biểu mẫu GDQP02 — Đơn xin cấp bản sao chứng chỉ GDQP&AN", "url": "https://onegate.dhhp.edu.vn/ticket/center/1022", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-033",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Email sinh viên xem ở đâu, trường đã cấp nhưng đăng nhập không thấy/không vào được thì xử lý thế nào?",
            "match_questions": [
                "Email sinh viên xem ở đâu, trường đã cấp nhưng đăng nhập không thấy/không vào được thì xử lý thế nào?",
                "Trường có cấp email sinh viên đuôi .edu không?",
                "Sau khi tốt nghiệp, email và tài khoản sinh viên của trường còn dùng được bao lâu, dữ liệu trong đó có bị xóa không?",
                "Cách lấy tài khoản email @hpuni.edu.vn và Office 365 200GB cho sinh viên?",
            ],
            "required_anchor_groups": [
                ["email sinh viên", "email trường", "mail.hpuni.edu.vn", "hpuni.edu.vn", "đuôi .edu", "tài khoản email"],
                ["xem ở đâu", "cách lấy", "lấy tài khoản", "office 365", "onboard", "đăng nhập", "có cấp", "bao lâu", "bị xóa", "quên mật khẩu", "xử lý"],
            ],
            "forbidden_terms": ["gemini", "cổng thông tin sinh viên thì đổi mật khẩu"],
            "answer": (
                "Theo Thông báo số 4671/TB-ĐHHP ngày 20/10/2026 của Trường Đại học Hải Phòng về việc cấp tài khoản Email và các dịch vụ số miễn phí cho sinh viên đại học chính quy: "
                "(1) **Cấp email đuôi `.edu.vn` và cách lấy tài khoản:** Trường CÓ cấp tài khoản email định danh đuôi `@hpuni.edu.vn` kèm gói Microsoft Office 365 miễn phí (tối đa **200 GB** lưu trữ đám mây: **100 GB Email** + **100 GB OneDrive**, cùng Teams, Office web/mobile, Forms, SharePoint, Sway...). "
                "Sinh viên truy cập https://onboard.dhhp.edu.vn/ (đăng nhập bằng tài khoản và mật khẩu Cổng thông tin sinh viên eHPUni) để lấy địa chỉ Email và mật khẩu đăng nhập lần đầu, "
                "sau đó đăng nhập hộp thư tại http://mail.hpuni.edu.vn/ hoặc https://outlook.office.com/mail/. "
                "(2) **Hỗ trợ sự cố / quên mật khẩu:** Nếu quên mật khẩu hoặc không vào được hộp thư, sinh viên gửi yêu cầu tới Email **Support@hpuni.edu.vn** hoặc liên hệ Trung tâm Ứng dụng CNTT và Chuyển đổi số (CITADT — Chuyên viên Nguyễn Duy Đức, ĐT: 0376.762.034). "
                "(3) **Thời hạn sử dụng & thu hồi:** Thời hạn dùng email thực hiện theo chính sách của Microsoft; tài khoản bị thu hồi nếu sinh viên có quyết định buộc thôi học, "
                "vượt quá dung lượng cho phép sau tối đa 03 lần cảnh báo email mà không cắt giảm, hoặc sử dụng sai mục đích/vi phạm pháp luật."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 4671/TB-ĐHHP ngày 20/10/2026 về cấp tài khoản Email (@hpuni.edu.vn) và dịch vụ số miễn phí Office 365 — Trường Đại học Hải Phòng",
            "source_url": "https://onboard.dhhp.edu.vn/",
            "source_urls": [
                "https://onboard.dhhp.edu.vn/",
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo số 4671/TB-ĐHHP ngày 20/10/2026 (bản chụp chính thức, 2/2 trang)", "url": "https://onboard.dhhp.edu.vn/", "published_date": "2026-10-20"},
            ],
            "source_published_date": "2026-10-20",
            "valid_from": "2026-10-20",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-10-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-034",
            "category": "Học phí",
            "canonical_target": "Đã có thẻ bảo hiểm y tế ở địa phương thì khoản bảo hiểm y tế thu khi nhập học có được hoàn lại không?",
            "match_questions": [
                "Đã có thẻ bảo hiểm y tế ở địa phương thì khoản bảo hiểm y tế thu khi nhập học có được hoàn lại không?",
                "Mức đóng bảo hiểm y tế bắt buộc sinh viên ĐH Hải Phòng năm 2027 là bao nhiêu, nộp ở đâu và miễn trừ thế nào?",
                "Mức đóng BHYT năm học 2026-2027 cho sinh viên K25, K26, K24 là bao nhiêu?",
                "Đóng bảo hiểm y tế sinh viên ở đâu và mức đóng BHYT bao nhiêu tiền?",
            ],
            "required_anchor_groups": [
                ["bảo hiểm y tế", "bhyt"],
                ["mức đóng", "bao nhiêu", "nộp ở đâu", "đóng ở đâu", "ở đâu", "hạn đóng", "miễn", "địa phương", "khai báo", "onboard", "hoàn lại"],
            ],
            "forbidden_terms": ["đổi nơi đăng ký khám", "mất thẻ bảo hiểm", "bảo hiểm thân thể", "bảo hiểm tự nguyện"],
            "answer": (
                "Theo Thông báo số 5680/TB-ĐHHP ngày 07/12/2026 của Trường Đại học Hải Phòng (triển khai trong năm học 2026–2027 cho thẻ BHYT năm 2027, kèm Phụ lục hướng dẫn thanh toán trên HPUni's Onboard) về triển khai BHYT bắt buộc đối với sinh viên Đại học K24, K25, K26: "
                "(1) **Mức phí BHYT năm học 2026–2027 (thẻ năm 2027):** Sinh viên K25, K26 đóng **683.100 đồng** (thời hạn thẻ 12 tháng: 01/01/2027 – 31/12/2027); sinh viên K24 đóng **398.475 đồng** (thời hạn thẻ 07 tháng: 01/01/2027 – 31/07/2027). "
                "(2) **Cách nộp:** Thanh toán trực tuyến bằng mã QR qua hệ thống HPUni's Onboard tại https://onboard.dhhp.edu.vn (đăng nhập tài khoản trường cấp → chọn *Thanh toán BHXH* → xác nhận số tiền → quét mã QR; hạn đóng đợt chính 08/12–18/12/2026; hỗ trợ kỹ thuật: Đinh Công Tân, ĐT 0762.559.696). "
                "(3) **Đối tượng đã có thẻ BHYT / được miễn phí:** Sinh viên thuộc diện cấp BHYT miễn phí (hộ nghèo, cận nghèo, vùng ĐBKK, xã đảo, bảo trợ xã hội...) hoặc đã có mã thẻ BHYT còn hạn sử dụng sau ngày 31/12/2026 **không phải mua BHYT tại Trường**, "
                "nhưng bắt buộc đến **Phòng Chính trị – Công tác sinh viên (Phòng 107, Nhà A6, gặp chuyên viên Cao Đức Toàn)** để khai báo mã BHYT (hạn đợt 2027: 10/12–25/12/2026). "
                "Trường hợp đã nộp trùng/dư tiền học phí hoặc khoản thu trên hệ thống, sinh viên làm thủ tục hoàn tiền dư `KHTC01` trên OneGate (https://onegate.dhhp.edu.vn/ticket/center/1017)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 5680/TB-ĐHHP ngày 07/12/2026 về BHYT bắt buộc SV K24, K25, K26 năm 2027 & Phụ lục HPUni's Onboard — Trường ĐH Hải Phòng",
            "source_url": "https://onboard.dhhp.edu.vn/",
            "source_urls": [
                "https://onboard.dhhp.edu.vn/",
                "https://onegate.dhhp.edu.vn/ticket/center/1017",
            ],
            "sources": [
                {"title": "Thông báo số 5680/TB-ĐHHP ngày 07/12/2026 (bản chính thức ký PHT Trần Quốc Tuấn, 5/5 trang kèm Phụ lục)", "url": "https://onboard.dhhp.edu.vn/", "published_date": "2026-12-07"},
            ],
            "source_published_date": "2026-12-07",
            "valid_from": "2026-12-07",
            "valid_until": "2027-12-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-12-01",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-035",
            "category": "Học phí",
            "canonical_target": "Nộp học phí trực tiếp tại trường thay vì nộp online có được không, hay bắt buộc nộp trực tuyến?",
            "match_questions": [
                "Nộp học phí trực tiếp tại trường thay vì nộp online có được không, hay bắt buộc nộp trực tuyến?",
                "Học phí có được đóng muộn hơn hạn thông báo không, đóng muộn bị xử lý như thế nào?",
                "Nộp học phí online bị lỗi/không tạo được hoá đơn, đóng tiền quên ghi mã, chuyển khoản rồi mà hệ thống vẫn báo nợ học phí hoặc chưa cập nhật thì xử lý thế nào, bao lâu tiền được ghi nhận?",
                "Thời hạn đóng học phí học kỳ I năm học 2026–2027 và phí hoạt động sinh viên 100.000đ nộp ở đâu?",
                "Lịch thu học phí năm học 2026-2027 học kỳ 1, học kỳ 2 đợt 1 K24 và đợt 2 K25-K27 như thế nào?",
                "Học phí năm 2026 đóng khi nào và nộp ở đâu?",
            ],
            "required_anchor_groups": [
                ["học phí"],
                ["trực tiếp", "online", "trực tuyến", "đóng muộn", "bị lỗi", "báo nợ", "chưa cập nhật", "phí hỗ trợ hoạt động", "phí hoạt động", "thời hạn đóng", "hạn đóng", "hạn nộp", "đóng khi nào", "nộp khi nào", "lịch thu", "học kỳ 2", "học kỳ ii", "kỳ phụ", "hè 2027", "4382", "3465", "3457", "2026", "2027"],
            ],
            "forbidden_terms": ["tân sinh viên", "nhập học trực tuyến", "mỗi tín chỉ", "1 tín chỉ", "một tín chỉ", "học phí bao nhiêu", "bao nhiêu tiền", "thương mại điện tử", "bảo lưu", "vay vốn", "dưới 5 sinh viên", "giáo dục quốc phòng", "gdqp", "thạc sĩ", "tiến sĩ", "chương trình thứ 2"],
            "answer": (
                "Theo Quyết định số 3457/QĐ-ĐHHP ngày 13/08/2026 (Phụ lục Mức thu học phí năm học 2026–2027), Thông báo số 3465/TB-ĐHHP ngày 14/08/2026 và Thông báo số 4382/TB-ĐHHP ngày 07/10/2026 của Trường Đại học Hải Phòng: "
                "(1) **Mức thu học phí năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP — tháng / tín chỉ):** "
                "• **Chương trình chuẩn ĐH:** Khối I Sư phạm **2.045.000đ/tháng — 654.000đ/tín chỉ** *(chỉ thu đối với SV sư phạm chính quy không hưởng NĐ 116/2020)*; "
                "Khối III Kinh doanh/Pháp luật (QTKD, TCNH, Marketing, TMĐT, Kế toán, Luật) **1.876.000đ/tháng — 600.000đ/tín chỉ**; "
                "Khối V **2.178.000đ/tháng** (tín chỉ CNTT **697.000đ/tín chỉ**, Kỹ thuật/Kiến trúc **653.000đ/tín chỉ**); "
                "Khối VII Nhân văn/Du lịch **1.997.000đ/tháng — 639.000đ/tín chỉ** *(đơn giá tín chỉ áp dụng cho học lại, cải thiện điểm, ngoài khung)*. "
                "• **Chất lượng cao (CLC):** Khối III **2.814.000đ/tháng — 900.000đ/tín chỉ**; Khối V **3.267.000đ/tháng** (Thiết kế game **1.045.000đ/TC**, Vi mạch bán dẫn **980.000đ/TC**); Khối VII Logistic **2.995.500đ/tháng — 958.000đ/tín chỉ**. "
                "• **Chương trình thứ 2 (tín chỉ):** Khối I **589.000đ**; Khối III chuẩn **540.000đ** / CLC **810.000đ**; Khối V CNTT **627.000đ** / CLC **940.000đ**, Kỹ thuật **588.000đ** / CLC **882.000đ**; Khối VII **575.000đ** / CLC **862.000đ**. "
                "• **VB2 / VLVH / Từ xa / SV nước ngoài:** hệ số ≤ **1,5** mức chuẩn. **Sau ĐH/tháng:** Thạc sĩ Khối I **3.067.500đ**, III **2.814.000đ**, V **3.267.000đ**, VII **2.995.500đ**; Tiến sĩ Khối VII **4.992.500đ**. **GDQP-AN:** ĐH 186 tiết **2.178.000đ/khóa**. "
                "(2) **Lịch thu học phí 05 đợt năm học 2026–2027 (TB 3465 & 4382/TB-ĐHHP):** "
                "• **HK I & kỳ phụ HK I** (K24, K25, K26 và K27 theo kế hoạch nhập học): **08/10/2026 – 25/10/2026**; "
                "• **HK II – đợt 1** (K24): **24/01/2027 – 31/01/2027**; "
                "• **HK II – đợt 2** (K25, K26, K27 và các khóa còn lại): **01/03/2027 – 20/03/2027**; "
                "• **Học kỳ phụ HK II**: **12/04/2027 – 25/04/2027**; **Học kỳ phụ (Hè 2027)**: **19/07/2027 – 01/08/2027**. "
                "(3) **Lớp học lại / cải thiện / kỳ phụ dưới 05 sinh viên (TB 3465/TB-ĐHHP):** 1 SV nhân **3**, 2 SV nhân **2**, 3 SV nhân **1,5**, 4 SV nhân **1,2** lần đơn giá tín chỉ. "
                "(4) **Hình thức nộp, phí hoạt động & xử lý nợ (TB 4382 & 3465/TB-ĐHHP):** Thanh toán **trực tuyến** trên Cổng eHPUni tại https://sv.dhhp.edu.vn (kèm **phí hỗ trợ hoạt động sinh viên 100.000đ/Học kỳ/SV**). "
                "Giao dịch hoàn thành khi báo **“Thanh toán thành công”**; nợ học phí quá hạn sẽ **không có tên trong danh sách thi kết thúc học phần** (và thuộc diện rà soát thôi học theo TB 5961/TB-ĐHHP). "
                "Lỗi giao dịch/chưa gạch nợ liên hệ **Phòng Kế hoạch – Tài chính (ĐT: 0225.3.591.136)** hoặc nộp OneGate `KHTC02` (https://onegate.dhhp.edu.vn/ticket/center/1018)."
            ),
            "confidence_tier": "B",
            "source_title": "Quyết định 3457/QĐ-ĐHHP (13/08/2026 — Mức thu học phí 2026–2027), TB 3465/TB-ĐHHP (14/08/2026) & TB 4382/TB-ĐHHP (07/10/2026) — Trường Đại học Hải Phòng",
            "source_url": "https://sv.dhhp.edu.vn/",
            "source_urls": [
                "https://sv.dhhp.edu.vn/",
                "https://onegate.dhhp.edu.vn/ticket/center/1018",
            ],
            "sources": [
                {"title": "Quyết định số 3457/QĐ-ĐHHP ngày 13/08/2026 — Phụ lục Mức thu học phí năm học 2026–2027 (3/3 trang đóng dấu đỏ)", "url": "https://sv.dhhp.edu.vn/", "published_date": "2026-08-13"},
                {"title": "Thông báo số 3465/TB-ĐHHP ngày 14/08/2026 — Thời gian thu học phí 05 đợt 2026–2027 & hệ số lớp dưới 5 SV (2/2 trang ký ThS. Đặng Thị Ngọc Dung)", "url": "https://sv.dhhp.edu.vn/", "published_date": "2026-08-14"},
                {"title": "Thông báo số 4382/TB-ĐHHP ngày 07/10/2026 (ký ThS. Đặng Thị Ngọc Dung, 2/2 trang)", "url": "https://sv.dhhp.edu.vn/", "published_date": "2026-10-07"},
            ],
            "source_published_date": "2026-08-13",
            "valid_from": "2026-08-13",
            "valid_until": "2027-08-31",
            "verified_date": "2026-12-25",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-036",
            "category": "Học bổng & hỗ trợ",
            "canonical_target": "Sinh viên thuộc diện chính sách, hộ nghèo, cận nghèo, vùng khó khăn được hưởng trợ cấp xã hội, hỗ trợ chi phí học tập, miễn giảm học phí thế nào, hồ sơ nộp ở đâu và mỗi kỳ có phải nộp lại không?",
            "match_questions": [
                "Sinh viên thuộc diện chính sách, hộ nghèo, cận nghèo, vùng khó khăn được hưởng trợ cấp xã hội, hỗ trợ chi phí học tập, miễn giảm học phí thế nào, hồ sơ nộp ở đâu và mỗi kỳ có phải nộp lại không?",
                "Sinh viên thuộc diện chính sách (hộ nghèo, con thương binh, dân tộc thiểu số...) xin miễn, giảm học phí cần hồ sơ gì, nộp mỗi kỳ hay mỗi năm học?",
            ],
            "required_anchor_groups": [
                ["miễn, giảm học phí", "miễn giảm học phí", "hỗ trợ chi phí học tập", "trợ cấp xã hội"],
                ["hồ sơ", "nộp ở đâu", "mỗi kỳ", "nộp lại", "hộ nghèo", "chính sách"],
            ],
            "forbidden_terms": ["khuyết tật nặng", "sư phạm"],
            "answer": (
                "Theo Thông báo số 4438/TB-ĐHHP ngày 09/10/2026 (miễn, giảm học phí theo Nghị định 238/2025/NĐ-CP) và Thông báo số 4643/TB-ĐHHP ngày 18/10/2026 "
                "(hỗ trợ chi phí học tập theo QĐ 66/2013/QĐ-TTg & hỗ trợ học tập theo NĐ 57/2017/NĐ-CP) của Trường Đại học Hải Phòng: "
                "(1) **Mức hưởng chính sách:** Miễn 100%, giảm 70% hoặc giảm 50% học phí theo các nhóm đối tượng Mã ĐT 01–07 của Nghị định 238/2025/NĐ-CP; "
                "**Hỗ trợ chi phí học tập** (Mã ĐT 08, SV dân tộc thiểu số hộ nghèo/cận nghèo) bằng **60% mức lương cơ sở** (tối đa 10 tháng/năm học); "
                "**Hỗ trợ học tập** (Mã ĐT 09, SV dân tộc thiểu số rất ít người) bằng **100% mức lương cơ sở** (12 tháng/năm). "
                "(2) **Có phải nộp lại hồ sơ mỗi kỳ không?** Sinh viên đã nộp hồ sơ lần đầu thuộc Mã ĐT 01, 02, 03, 07 và 09 **không phải nộp lại hồ sơ** cho cả khóa học; "
                "riêng Mã ĐT 04 và 08 (hộ nghèo/cận nghèo) phải nộp bổ sung bản sao Giấy xác nhận hộ nghèo/cận nghèo còn hạn do UBND xã/phường/đặc khu cấp; "
                "Mã ĐT 05, 06 phải nộp bản chính hoặc bản in có mã QR Giấy xác nhận thông tin cư trú (Mẫu CT07). "
                "(3) **Quy trình & nơi nộp:** Thực hiện theo 4 bước: Sinh viên nộp cho Lớp trưởng (Mẫu `01-MGHP` / `01-HTCPHT` / `01-HTHT`) → Cố vấn học tập → Khoa tổng hợp → nộp về **Phòng Chính trị – Công tác sinh viên (Phòng 107, Nhà A6; chuyên viên Hà Lê Vân, ĐT: 0989.244.711; Email: phongctcthssv@dhhp.edu.vn)**."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 4438/TB-ĐHHP ngày 09/10/2026 (Miễn giảm học phí NĐ 238/2025) & Thông báo số 4643/TB-ĐHHP ngày 18/10/2026 (HTCPHT, HTHT) — ĐHHP",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo số 4438/TB-ĐHHP ngày 09/10/2026 (ký PHT Trần Quốc Tuấn)", "url": "https://dhhp.edu.vn/", "published_date": "2026-10-09"},
                {"title": "Thông báo số 4643/TB-ĐHHP ngày 18/10/2026 (ký PHT Trần Quốc Tuấn)", "url": "https://dhhp.edu.vn/", "published_date": "2026-10-18"},
            ],
            "source_published_date": "2026-10-09",
            "valid_from": "2026-10-09",
            "valid_until": "2027-08-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-037",
            "category": "Học bổng & hỗ trợ",
            "canonical_target": "Điều kiện xét học bổng khuyến khích học tập gồm những gì (điểm trung bình học kỳ, điểm rèn luyện, số tín chỉ tối thiểu, không nợ môn, không bị kỷ luật...)?",
            "match_questions": [
                "Điều kiện xét học bổng khuyến khích học tập gồm những gì (điểm trung bình học kỳ, điểm rèn luyện, số tín chỉ tối thiểu, không nợ môn, không bị kỷ luật...)?",
                "Xét học bổng khuyến khích học tập sinh viên có phải tự nộp đơn, hồ sơ minh chứng không hay trường tự xét theo điểm, nếu phải nộp thì nộp ở đâu và hạn cuối khi nào?",
                "Sinh viên có thể tiếp cận những loại học bổng nào của trường và doanh nghiệp?",
            ],
            "required_anchor_groups": [
                ["học bổng khuyến khích học tập", "hbkkht", "loại học bổng"],
                ["điều kiện", "tín chỉ", "điểm rèn luyện", "nộp đơn", "tự xét", "mức học bổng", "tiếp cận"],
            ],
            "forbidden_terms": ["đầu vào", "duy trì học bổng toàn phần", "du học", "liteon"],
            "answer": (
                "Theo Kế hoạch số 1779/KH-ĐHHP ngày 08/05/2026 (căn cứ Quyết định số 2550/QĐ-ĐHHP ngày 09/07/2025), Quyết định số 3438/QĐ-ĐHHP (481 SV, HK I 2025–2026), "
                "Quyết định số 5428/QĐ-ĐHHP (445 SV, HK II 2025–2026) và Thông báo học bổng Khoa CNTT của Trường Đại học Hải Phòng: "
                "(1) **05 điều kiện bắt buộc để xét HBKKHT** (dành cho SV ĐHCQ văn bằng thứ nhất): "
                "• Đăng ký và học đủ khối lượng quy định tối thiểu **15 tín chỉ/học kỳ** (không tính tín chỉ học lại, cải thiện điểm, chuyển đổi, GDTC, GDQP&AN); "
                "• Kết quả học tập học kỳ đạt từ loại **Khá trở lên** (chỉ tính điểm thi lần thứ nhất, **không có học phần điểm F**); "
                "• Kết quả rèn luyện đạt từ loại **Khá trở lên (ĐRL ≥ 65 điểm)**; "
                "• Hoàn thành nghĩa vụ nộp học phí; "
                "• Không bị kỷ luật từ mức khiển trách trở lên. "
                "(2) **Nguyên tắc & cách xét:** Nhà trường và Hội đồng xét cấp học bổng tự tổng hợp xét duyệt theo **Khoa/Khóa/Ngành** (tách riêng đại trà và chất lượng cao), "
                "xét từ loại **Xuất sắc → Giỏi → Khá** cho đến hết quỹ định mức phân bổ (sinh viên không phải tự nộp đơn xin xét HBKKHT định kỳ). "
                "Tham khảo mức cấp thực tế ngành CNTT (HK I 2025–2026): Xuất sắc **11.880.000đ/kỳ**, Giỏi đại trà **10.890.000đ/kỳ**, Giỏi CLC **16.335.000đ/kỳ**. "
                "(3) **Học bổng ngoài ngân sách/doanh nghiệp:** Ngoài HBKKHT và học bổng đầu vào CLC, sinh viên có thể ứng tuyển các học bổng doanh nghiệp/quỹ tài trợ công bố hằng năm "
                "như Học bổng **Unjung** (20 suất × 9.244.000đ theo TB 1862/TB-ĐHHP cho nhóm ngành CNKT, CNTT, Du lịch, Logistics), Pegatron, USI, LGDVH."
            ),
            "confidence_tier": "B",
            "source_title": "Kế hoạch 1779/KH-ĐHHP (08/05/2026), QĐ 2550/QĐ-ĐHHP, QĐ 3438/QĐ-ĐHHP, QĐ 5428/QĐ-ĐHHP & TB 1862/TB-ĐHHP (Unjung) — ĐHHP",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Kế hoạch 1779/KH-ĐHHP ngày 08/05/2026 về xét cấp HBKKHT (căn cứ QĐ 2550/QĐ-ĐHHP)", "url": "https://dhhp.edu.vn/", "published_date": "2026-05-08"},
                {"title": "Quyết định 3438/QĐ-ĐHHP (13/08/2026) & QĐ 5428/QĐ-ĐHHP (15/11/2026) cấp HBKKHT", "url": "https://dhhp.edu.vn/", "published_date": "2026-11-15"},
                {"title": "Thông báo 1862/TB-ĐHHP hướng dẫn xét Học bổng Unjung 2026 (20 suất × 9.244.000đ)", "url": "https://dhhp.edu.vn/", "published_date": "2026-05-25"},
            ],
            "source_published_date": "2026-05-08",
            "valid_from": "2026-05-08",
            "valid_until": "2027-08-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-038",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Tân sinh viên có điểm đầu vào cao có được xét học bổng đầu vào không, trường tự xét theo điểm trúng tuyển hay phải nộp hồ sơ đăng ký riêng?",
            "match_questions": [
                "Tân sinh viên có điểm đầu vào cao có được xét học bổng đầu vào không, trường tự xét theo điểm trúng tuyển hay phải nộp hồ sơ đăng ký riêng?",
                "Chính sách học bổng và ưu đãi chương trình chất lượng cao (CLC) năm 2026 của trường như thế nào?",
            ],
            "required_anchor_groups": [
                ["học bổng đầu vào", "chất lượng cao", "clc", "điểm đầu vào cao"],
                ["học bổng", "ưu đãi", "miễn phí", "năm thứ nhất", "tân sinh viên"],
            ],
            "forbidden_terms": [],
            "answer": (
                "Theo Mục 3 Thông báo Ngưỡng bảo đảm chất lượng đầu vào và quy tắc quy đổi điểm xét tuyển đại học chính quy năm 2026 của Hội đồng tuyển sinh Trường Đại học Hải Phòng (ký PGS.TS. Bùi Xuân Hải): "
                "Trường áp dụng chính sách học bổng đầu vào và ưu đãi dành riêng cho tân sinh viên trúng tuyển các **chương trình đào tạo Chất lượng cao (CLC)** năm 2026 như sau: "
                "(1) **Học bổng 100% học phí năm thứ nhất** cho sinh viên vào học chương trình CLC có điểm trúng tuyển đạt **từ 27,00 điểm trở lên** theo phương thức xét điểm thi tốt nghiệp THPT năm 2026 (PT1); "
                "(2) **Học bổng 50% học phí năm thứ nhất** cho sinh viên vào học chương trình CLC có điểm trúng tuyển đạt **từ 25,00 đến dưới 27,00 điểm** theo PT1; "
                "(3) **100% sinh viên chương trình CLC** được nhận gói quà tặng ưu đãi gồm: **miễn phí gửi xe** và **miễn phí ở Ký túc xá năm thứ nhất**. "
                "Mọi thắc mắc về danh sách xét hưởng liên hệ Hotline tuyển sinh 0398.171.171 hoặc https://tuyensinh.dhhp.edu.vn/."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo Ngưỡng BĐCL đầu vào, quy tắc quy đổi điểm & Chính sách học bổng chương trình CLC năm 2026 — Hội đồng Tuyển sinh ĐHHP",
            "source_url": "https://tuyensinh.dhhp.edu.vn/",
            "source_urls": [
                "https://tuyensinh.dhhp.edu.vn/",
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo Ngưỡng BĐCL đầu vào và chính sách học bổng CLC 2026 (trang 6/6, ký PGS.TS. Bùi Xuân Hải)", "url": "https://tuyensinh.dhhp.edu.vn/", "published_date": "2026-07-01"},
            ],
            "source_published_date": "2026-07-01",
            "valid_from": "2026-07-01",
            "valid_until": "2027-07-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-07-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-039",
            "category": "Học bổng & hỗ trợ",
            "canonical_target": "Điểm rèn luyện được tính như thế nào, tham gia câu lạc bộ, hoạt động tình nguyện, hiến máu có được cộng điểm không và thắc mắc điểm rèn luyện thì khiếu nại ở đâu?",
            "match_questions": [
                "Điểm rèn luyện được tính như thế nào, tham gia câu lạc bộ, hoạt động tình nguyện, hiến máu có được cộng điểm không và thắc mắc điểm rèn luyện thì khiếu nại ở đâu?",
                "Quy trình đánh giá và thang xếp loại điểm rèn luyện sinh viên ĐH Hải Phòng như thế nào?",
            ],
            "required_anchor_groups": [
                ["điểm rèn luyện", "kết quả rèn luyện"],
                ["tính như thế nào", "xếp loại", "quy trình", "thang điểm", "cộng điểm", "khiếu nại", "thắc mắc"],
            ],
            "forbidden_terms": ["sinh viên 5 tốt"],
            "answer": (
                "Theo Thông báo số 1057/TB-ĐHHP (27/03/2026) và Thông báo số 3977/TB-ĐHHP (09/2026) hướng dẫn đánh giá kết quả rèn luyện sinh viên (căn cứ Thông tư 16/2015/TT-BGDĐT và Quyết định số 58/QĐ-ĐHHP ngày 29/01/2016) của Trường Đại học Hải Phòng: "
                "(1) **Thang điểm & xếp loại (thang 100, làm tròn nguyên, trần tối đa 100 điểm dù có điểm thưởng):** "
                "• **Xuất sắc:** 90 – 100 điểm; • **Tốt:** 80 – dưới 90 điểm; • **Khá:** 65 – dưới 80 điểm; "
                "• **Trung bình:** 50 – dưới 65 điểm; • **Yếu:** 35 – dưới 50 điểm; • **Kém:** dưới 35 điểm. "
                "(2) **Quy trình 4 bước mỗi học kỳ:** Bước 1: Sinh viên tự chấm theo các tiêu chí và mức cộng điểm (gồm học tập, chấp hành nội quy, hoạt động chính trị – xã hội – văn hóa – thể thao – tình nguyện) trong Phiếu đánh giá rèn luyện; "
                "Bước 2: Cố vấn học tập tổ chức họp lớp xem xét, thông qua điểm từng sinh viên; "
                "Bước 3: Hội đồng đánh giá cấp Khoa họp xét và gửi Trường; "
                "Bước 4: Hội đồng cấp Trường họp xét trình Hiệu trưởng ra quyết định công nhận. "
                "(3) **Khiếu nại/vướng mắc điểm rèn luyện:** Sinh viên phản ánh trước qua Cố vấn học tập và Hội đồng đánh giá cấp Khoa; "
                "đầu mối thường trực cấp Trường là **Phòng Chính trị – Công tác sinh viên (Phòng 107, Nhà A6; chuyên viên Phạm Thùy Trang, ĐT: 0962.333.389, Email: phongctcthssv@dhhp.edu.vn)**."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo 1057/TB-ĐHHP (27/03/2026) & Thông báo 3977/TB-ĐHHP (09/2026) hướng dẫn đánh giá điểm rèn luyện theo QĐ 58/QĐ-ĐHHP — ĐHHP",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo 1057/TB-ĐHHP ngày 27/03/2026 hướng dẫn đánh giá điểm rèn luyện HK I 2025–2026", "url": "https://dhhp.edu.vn/", "published_date": "2026-03-27"},
                {"title": "Thông báo 3977/TB-ĐHHP tháng 09/2026 hướng dẫn đánh giá điểm rèn luyện HK II 2025–2026", "url": "https://dhhp.edu.vn/", "published_date": "2026-09-15"},
            ],
            "source_published_date": "2026-03-27",
            "valid_from": "2026-03-27",
            "valid_until": "2027-08-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-040",
            "category": "Học bổng & hỗ trợ",
            "canonical_target": "Tiêu chuẩn xét danh hiệu Sinh viên Xuất sắc, Sinh viên Giỏi, Sinh viên Khá và mức tiền thưởng cuối năm học của trường là bao nhiêu?",
            "match_questions": [
                "Tiêu chuẩn xét danh hiệu Sinh viên Xuất sắc, Sinh viên Giỏi, Sinh viên Khá và mức tiền thưởng cuối năm học của trường là bao nhiêu?",
                "Sinh viên Xuất sắc và Sinh viên Giỏi được thưởng bao nhiêu tiền theo Quyết định 5606?",
                "Tiêu chuẩn xét Lớp sinh viên Xuất sắc và Lớp sinh viên Tiên tiến của trường như thế nào?",
            ],
            "required_anchor_groups": [
                ["danh hiệu sinh viên", "sinh viên xuất sắc", "sinh viên giỏi", "lớp sinh viên xuất sắc", "5606"],
                ["tiêu chuẩn", "điều kiện", "thưởng", "bao nhiêu tiền", "mức thưởng", "xếp loại"],
            ],
            "forbidden_terms": ["sinh viên 5 tốt", "học bổng"],
            "answer": (
                "Theo Kế hoạch số 4927/KH-ĐHHP ngày 30/10/2026 và Quyết định số 5606/QĐ-ĐHHP ngày 30/11/2026 của Hiệu trưởng Trường Đại học Hải Phòng "
                "(áp dụng Quy chế chi tiêu nội bộ QĐ 5500/QĐ-ĐHHP ngày 25/11/2026) về xét khen thưởng và công nhận danh hiệu sinh viên năm học 2025–2026: "
                "(1) **Điều kiện chung:** Học chương trình thứ nhất, hoàn thành đủ tín chỉ năm học, không có học phần điểm F (tính điểm thi lần 1), không bị kỷ luật từ mức khiển trách trở lên. "
                "(2) **Tiêu chuẩn & mức thưởng danh hiệu cá nhân:** "
                "• **Sinh viên Xuất sắc:** TBC năm học **3,60 – 4,00** và ĐRL cả năm **≥ 90 điểm** → thưởng **200.000đ/sinh viên**; "
                "• **Sinh viên Giỏi:** TBC năm học **3,20 – 3,59** và ĐRL cả năm **≥ 80 điểm** → thưởng **100.000đ/sinh viên**; "
                "• **Sinh viên Khá:** TBC năm học **2,50 – 3,19** và ĐRL cả năm **≥ 65 điểm**. "
                "(3) **Danh hiệu & mức thưởng tập thể lớp:** "
                "• **Lớp sinh viên Tiên tiến:** ≥ 25% SV đạt từ Khá trở lên, có SV Giỏi trở lên, không có SV cảnh báo học tập/ĐRL kém/kỷ luật từ khiển trách trở lên → thưởng **200.000đ/lớp**; "
                "• **Lớp sinh viên Xuất sắc:** đạt chuẩn Lớp Tiên tiến, có ≥ 10% SV đạt Giỏi trở lên và có cá nhân đạt SV Xuất sắc → thưởng **500.000đ/lớp**. "
                "(Nếu phát hiện sai thông tin danh sách công nhận, sinh viên phản ánh qua Cố vấn học tập để Khoa tổng hợp gửi Trường rà soát.)"
            ),
            "confidence_tier": "B",
            "source_title": "Kế hoạch 4927/KH-ĐHHP (30/10/2026) & Quyết định 5606/QĐ-ĐHHP (30/11/2026) công nhận danh hiệu sinh viên & mức thưởng — ĐHHP",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Kế hoạch 4927/KH-ĐHHP ngày 30/10/2026 về xét khen thưởng và công nhận danh hiệu SV", "url": "https://dhhp.edu.vn/", "published_date": "2026-10-30"},
                {"title": "Quyết định 5606/QĐ-ĐHHP ngày 30/11/2026 (Điều 1–4 mức thưởng theo QĐ 5500/QĐ-ĐHHP)", "url": "https://dhhp.edu.vn/", "published_date": "2026-11-30"},
            ],
            "source_published_date": "2026-10-30",
            "valid_from": "2026-10-30",
            "valid_until": "2027-11-30",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-11-30",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-041",
            "category": "Ký túc xá & đời sống",
            "canonical_target": "Tiêu chuẩn xét chọn danh hiệu Sinh viên 5 tốt cấp Trường và cách quy đổi, xác nhận ngày tình nguyện như thế nào?",
            "match_questions": [
                "Tiêu chuẩn xét chọn danh hiệu Sinh viên 5 tốt cấp Trường và cách quy đổi, xác nhận ngày tình nguyện như thế nào?",
                "Giấy chứng nhận Sinh viên khỏe nhận/lấy ở đâu cho lớp?",
                "Cần bao nhiêu ngày tình nguyện để đạt Sinh viên 5 tốt và mang đi xác nhận ở tòa nhà nào?",
            ],
            "required_anchor_groups": [
                ["sinh viên 5 tốt", "sv5t", "ngày tình nguyện", "sinh viên khỏe"],
                ["tiêu chuẩn", "điều kiện", "quy đổi", "xác nhận", "ở đâu", "bao nhiêu"],
            ],
            "forbidden_terms": [],
            "answer": (
                "Theo Tiêu chuẩn xét chọn Sinh viên 5 tốt cấp Trường năm học 2025–2026 (Đoàn Thanh niên – Hội Sinh viên & CLB Sinh viên 5 tốt ĐHHP), "
                "Quyết định số 24-QĐ/HSV ngày 14/12/2026 của Hội Sinh viên TP. Hải Phòng, Thông báo số 12-TB/ĐTN (06/10/2025) và Thông báo số 32-TB/ĐTN (18/08/2026): "
                "(1) **05 tiêu chuẩn Sinh viên 5 tốt cấp Trường:** "
                "• **Đạo đức tốt:** Điểm rèn luyện **≥ 80 điểm**, không vi phạm pháp luật/nội quy, duy trì cập nhật ứng dụng *Thanh niên Việt Nam* và đạt thêm 01 tiêu chí thi tìm hiểu Mác–Lênin/Tư tưởng HCM/Đoàn–Hội hoặc cuộc thi đạo đức/pháp luật; "
                "• **Học tập tốt:** Điểm TBC **≥ 3,1/4,0** (khối Sư phạm, Kinh tế, Kế toán, Du lịch, Ngoại ngữ, CTXH...) hoặc **≥ 2,9/4,0** (khối Kỹ thuật, Công nghệ); "
                "• **Thể lực tốt:** Đạt 1 trong 2 tiêu chí: đạt giải thể thao phong trào từ cấp Khoa trở lên HOẶC có **Giấy chứng nhận Sinh viên khỏe** từ cấp Trường trở lên (do Đoàn TN – Hội SV Trường cấp theo đợt kiểm tra thể lực); "
                "• **Tình nguyện tốt:** Tham gia ít nhất **05 ngày tình nguyện/năm** được đánh giá tích cực (quy đổi theo TB 12-TB/ĐTN; **không tính** hoạt động tình nguyện tự phát tại địa phương); "
                "• **Hội nhập tốt:** Đạt chứng chỉ Ngoại ngữ **B1 trở lên** hoặc đạt CĐR Ngoại ngữ của Trường hoặc điểm TBC các học phần Ngoại ngữ cơ sở/Ngoại ngữ 2 **≥ 7,0/10 (3,0/4,0)**, đồng thời hoàn thành khóa kỹ năng thực hành xã hội của Đoàn–Hội hoặc được khen thưởng Đoàn–Hội từ cấp Khoa trở lên. "
                "(2) **Xác nhận ngày tình nguyện:** Sinh viên tự kê khai theo mẫu Giấy xác nhận, chuẩn bị minh chứng bản mềm trên điện thoại/máy tính (không cần in) và mang đến **Văn phòng Đoàn Thanh niên – Hội Sinh viên Trường (Tòa nhà B9)** theo lịch từng Khoa trong thông báo xác nhận hằng năm."
            ),
            "confidence_tier": "B",
            "source_title": "Tiêu chuẩn Sinh viên 5 tốt cấp Trường 2025–2026, QĐ 24-QĐ/HSV (14/12/2026), TB 12-TB/ĐTN & TB 32-TB/ĐTN — Đoàn TN – Hội SV ĐHHP",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Bộ 7 thẻ Tiêu chuẩn xét chọn Sinh viên 5 tốt cấp Trường 2025–2026 (CLB SV5T ĐHHP)", "url": "https://dhhp.edu.vn/", "published_date": "2025-10-01"},
                {"title": "Thông báo 12-TB/ĐTN (06/10/2025) quy đổi ngày tình nguyện & TB 32-TB/ĐTN (18/08/2026) xác nhận tại Nhà B9", "url": "https://dhhp.edu.vn/", "published_date": "2026-08-18"},
                {"title": "Quyết định 24-QĐ/HSV ngày 14/12/2026 ban hành Quy chế Sinh viên 5 tốt TP. Hải Phòng", "url": "https://dhhp.edu.vn/", "published_date": "2026-12-14"},
            ],
            "source_published_date": "2025-10-06",
            "valid_from": "2025-10-06",
            "valid_until": "2027-08-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-042",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Trường có yêu cầu bắt buộc về đồng phục/trang phục, giày dép không, thay đồng phục mới thì mặc đồng phục cũ được không?",
            "match_questions": [
                "Trường có yêu cầu bắt buộc về đồng phục/trang phục, giày dép không, thay đồng phục mới thì mặc đồng phục cũ được không?",
                "Đồng phục tân sinh viên mua/thanh toán cùng lúc nhập học online thế nào, mua lẻ từng món được không, không đăng ký hoặc quên đo/đăng ký size đồng phục thì bổ sung thế nào, chọn size theo chiều cao hay cân nặng?",
                "Đo đồng phục rồi mà chưa nhận/quên lấy đồng phục thì nhận bổ sung như thế nào?",
            ],
            "required_anchor_groups": [
                ["đồng phục"],
                ["bắt buộc", "đồng phục cũ", "giày dép", "thứ hai", "size", "mua", "nhận bổ sung", "quên lấy", "quy định"],
            ],
            "forbidden_terms": ["quốc phòng", "gdqp"],
            "answer": (
                "Theo Thông báo số 3485/TB-ĐHHP tháng 08/2026 của Trường Đại học Hải Phòng về việc thực hiện quy định mặc đồng phục đối với sinh viên (áp dụng từ năm học 2026–2027 cho toàn bộ sinh viên ĐHCQ văn bằng thứ nhất): "
                "(1) **Lộ trình mẫu cũ vs mẫu mới:** Sinh viên từ **Khóa K27 trở đi** thực hiện đồng bộ theo mẫu đồng phục mới; sinh viên các khóa **K24, K25, K26 tiếp tục được sử dụng đồng phục hiện có** (Nhà trường khuyến khích bổ sung mẫu mới khi có nhu cầu). "
                "(2) **Các trường hợp bắt buộc mặc đồng phục:** Vào **Thứ Hai hằng tuần** khi đến Trường học tập/sinh hoạt; khi dự lễ, sự kiện, hội nghị, hội thảo, hoạt động tập thể; khi tham gia kỳ thi, hoạt động đại diện hình ảnh Nhà trường hoặc làm thủ tục hành chính tại Trường; "
                "và khi đi thực tế, thực hành, thực tập (riêng sinh viên sư phạm phải mặc đồng phục sư phạm khi thực hành/thực tập tại cơ sở giáo dục). "
                "(3) **Quy cách, giày dép & 03 nhóm đồng phục:** Trang phục gọn gàng, lịch sự, **đi giày hoặc dép có quai hậu**, không tự ý sửa kiểu dáng/màu sắc/logo; quần hoặc chân váy do sinh viên tự chọn phù hợp môi trường giáo dục. "
                "Gồm 03 nhóm: Nhóm 1 Đồng phục chung (áo sơ mi, áo polo, áo khoác đồng phục); Nhóm 2 Đồng phục thể thao (dùng trong giờ GDTC/thể thao/ngoài trời); Nhóm 3 Đồng phục sư phạm (áo sơ mi, áo polo, áo khoác Blazer). "
                "(4) **Đăng ký, nhận bổ sung hoặc đổi size:** Sinh viên liên hệ **Trung tâm Hỗ trợ, Tư vấn và Dịch vụ sinh viên (SSC — Phòng 101, Nhà A7)** là đơn vị đầu mối hướng dẫn nhận biết, đăng ký và kết nối đơn vị cung cấp đồng phục."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 3485/TB-ĐHHP (08/2026) về quy định mặc đồng phục sinh viên từ năm học 2026–2027 — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
                "https://onegate.dhhp.edu.vn/contact",
            ],
            "sources": [
                {"title": "Thông báo số 3485/TB-ĐHHP tháng 08/2026 (bản chính thức, 3/3 trang)", "url": "https://dhhp.edu.vn/", "published_date": "2026-08-15"},
            ],
            "source_published_date": "2026-08-15",
            "valid_from": "2026-08-15",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-043",
            "category": "Ký túc xá & đời sống",
            "canonical_target": "Nội quy phòng học, giảng đường của Trường Đại học Hải Phòng quy định những gì (có được mang đồ ăn thức uống, dùng điện thoại, mượn phòng học ngoài giờ không)?",
            "match_questions": [
                "Nội quy phòng học, giảng đường của Trường Đại học Hải Phòng quy định những gì (có được mang đồ ăn thức uống, dùng điện thoại, mượn phòng học ngoài giờ không)?",
                "Nội quy phòng học, giảng đường Trường Đại học Hải Phòng gồm những quy định gì?",
                "Sinh viên có được mang đồ ăn, thức uống vào phòng học giảng đường không?",
                "Muốn đăng ký mượn phòng học, giảng đường ngoài thời khóa biểu thì liên hệ đơn vị nào?",
            ],
            "required_anchor_groups": [
                ["nội quy phòng học", "giảng đường", "đồ ăn, thức uống", "mượn phòng học", "1063"],
                ["quy định", "được mang", "ngoài giờ", "đăng ký", "nội quy"],
            ],
            "forbidden_terms": ["ký túc xá", "phòng thi"],
            "answer": (
                "Theo Quyết định số 1063/QĐ-ĐHHP ngày 30/03/2026 của Hiệu trưởng Trường Đại học Hải Phòng (ký PHT PGS.TS. Nguyễn Thị Thanh Nhàn) ban hành Nội quy phòng học, giảng đường (gồm 09 quy định chính): "
                "(1) **Giờ mở/đóng cửa:** Nhân viên quản lý giảng đường mở cửa chậm nhất 10 phút trước giờ học/thi, tắt điện và khóa cửa chậm nhất 01 giờ sau khi kết thúc. "
                "(2) **Trang phục & giờ giấc:** Mặc trang phục gọn gàng, lịch sự, tuân thủ Quy tắc ứng xử QĐ 3693/QĐ-ĐHHP (24/09/2025); có mặt đúng giờ, giữ trật tự, ra ngoài trong giờ học/thi phải được sự đồng ý của giảng viên/cán bộ coi thi. "
                "(3) **Các hành vi bị nghiêm cấm:** **Không được mang và sử dụng đồ ăn, thức uống trong phòng học**; không hút thuốc, không sử dụng rượu bia; "
                "**không sử dụng điện thoại, thiết bị gây mất tập trung** (trừ trường hợp phục vụ học tập theo yêu cầu của giảng viên); không viết vẽ/dán băng dính lên bàn ghế, tường, không ngồi lên bàn hay tự ý di chuyển bàn ghế ra khỏi phòng; nghiêm cấm chất cháy nổ, vũ khí, vật cấm. "
                "(4) **Mượn phòng học ngoài thời khóa biểu:** Tổ chức/cá nhân đăng ký phòng học trên hệ thống hoặc gửi giấy đề nghị tới **Trung tâm Phục vụ và Nội trú** để Nhà trường phê duyệt."
            ),
            "confidence_tier": "B",
            "source_title": "Quyết định số 1063/QĐ-ĐHHP ngày 30/03/2026 ban hành Nội quy phòng học, giảng đường — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Quyết định số 1063/QĐ-ĐHHP ngày 30/03/2026 (toàn văn 2/2 trang, ký PGS.TS. Nguyễn Thị Thanh Nhàn)", "url": "https://dhhp.edu.vn/", "published_date": "2026-03-30"},
            ],
            "source_published_date": "2026-03-30",
            "valid_from": "2026-03-30",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-044",
            "category": "Ký túc xá & đời sống",
            "canonical_target": "Vé/thẻ gửi xe tháng đăng ký, gia hạn hoặc làm lại khi mất ở đâu, chi phí bao nhiêu?",
            "match_questions": [
                "Vé/thẻ gửi xe tháng đăng ký, gia hạn hoặc làm lại khi mất ở đâu, chi phí bao nhiêu?",
                "Bảng giá vé gửi xe tháng (xe máy, xe điện, xe đạp) tại Nhà xe Trường Đại học Hải Phòng là bao nhiêu?",
            ],
            "required_anchor_groups": [
                ["vé xe tháng", "thẻ gửi xe", "gửi xe tháng", "giá vé gửi xe", "nhà xe"],
                ["bao nhiêu", "chi phí", "giá", "đăng ký", "xe máy", "xe đạp", "xe điện"],
            ],
            "forbidden_terms": ["xe buýt", "qua tết", "quanh cổng trường"],
            "answer": (
                "Theo Bảng giá vé xe tháng chính thức của Nhà xe Trường Đại học Hải Phòng (cập nhật 2026): "
                "(1) **Giá vé tháng Xe máy – Xe điện:** "
                "• 01 tháng: **100.000đ**; • 03 tháng: **270.000đ**; • 06 tháng: **500.000đ**; • 12 tháng: **800.000đ**. "
                "(2) **Giá vé tháng Xe đạp (bằng 50% giá xe máy):** "
                "• 01 tháng: **50.000đ**; • 03 tháng: **135.000đ**; • 06 tháng: **250.000đ**; • 12 tháng: **400.000đ**. "
                "(3) **Lưu ý ưu đãi & thủ tục:** Riêng 100% tân sinh viên các chương trình Chất lượng cao (CLC) năm 2026 được **miễn phí gửi xe năm thứ nhất** (theo Thông báo tuyển sinh 2026). "
                "Để đăng ký mới, gia hạn hoặc báo mất làm lại thẻ gửi xe tháng, sinh viên liên hệ trực tiếp quầy quản lý Nhà xe / Trung tâm Phục vụ và Nội trú tại Trường (171 Phan Đăng Lưu)."
            ),
            "confidence_tier": "B",
            "source_title": "Bảng giá vé xe tháng Nhà xe Trường Đại học Hải Phòng (xe máy, xe điện, xe đạp)",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Bảng giá vé xe tháng chính thức — Nhà xe Trường Đại học Hải Phòng", "url": "https://dhhp.edu.vn/", "published_date": "2026-01-01"},
            ],
            "source_published_date": "2026-01-01",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-045",
            "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
            "canonical_target": "Còn nợ học phí, chưa trả sách thư viện hoặc chưa hoàn thành các nghĩa vụ khác với trường thì có được xét tốt nghiệp và nhận bằng không, thanh toán, hoàn trả như thế nào?",
            "match_questions": [
                "Còn nợ học phí, chưa trả sách thư viện hoặc chưa hoàn thành các nghĩa vụ khác với trường thì có được xét tốt nghiệp và nhận bằng không, thanh toán, hoàn trả như thế nào?",
                "Trước khi ra trường có phải làm thủ tục thanh toán, xác nhận không nợ học phí, sách thư viện và tài sản của trường không, làm ở những đâu?",
                "Thư viện trường cơ sở vật chất/dịch vụ như thế nào, đã mở cửa cho mượn sách chưa và giờ mở cửa ra sao?",
            ],
            "required_anchor_groups": [
                ["thư viện", "trả sách", "giáo trình", "sách thư viện"],
                ["giờ mở cửa", "mở cửa", "tốt nghiệp", "hoàn trả", "ra trường", "tài khoản", "mượn sách"],
            ],
            "forbidden_terms": ["chủ nhật"],
            "answer": (
                "Theo Thông báo số 5444/TB-ĐHHP ngày 25/11/2026 (mở cửa ngoài giờ hành chính), Thông báo số 1120/TB-ĐHHP ngày 02/04/2026 (tài khoản KIPOS) "
                "và Thông báo số 2584/TB-ĐHHP ngày 01/07/2026 (hoàn trả giáo trình trước xét tốt nghiệp) của Trường Đại học Hải Phòng: "
                "(1) **Địa điểm & giờ mở cửa Thư viện:** Trung tâm Thông tin – Thư viện đặt tại **Nhà C4** (và quầy hoàn trả giáo trình tại **Nhà A8**). "
                "Trong đợt ôn thi HK I năm học 2026–2027 (từ **30/11/2026 đến hết 27/12/2026**), Thư viện mở cửa phục vụ cả ngoài giờ hành chính từ **07h30 đến 19h00 (Thứ Hai đến Thứ Sáu)**. "
                "(2) **Tài khoản Thư viện điện tử KIPOS:** Truy cập https://lib.dhhp.edu.vn bằng Tên đăng nhập là **Mã sinh viên** và mật khẩu gửi tự động từ `thuvienso@dhhp.edu.vn` về email `@hpuni.edu.vn` của sinh viên. "
                "(3) **Nghĩa vụ hoàn trả sách trước xét tốt nghiệp:** Thông báo 2584/TB-ĐHHP khẳng định: **việc hoàn trả đầy đủ tài liệu, giáo trình là điều kiện BẮT BUỘC để xét tốt nghiệp**; "
                "sinh viên chưa hoàn thành nghĩa vụ sẽ **không đủ điều kiện xét tốt nghiệp**. Cách kiểm tra: đăng nhập https://lib.dhhp.edu.vn → chọn mục *Mượn trả tài liệu in* để đối chiếu và mang trả đầy đủ tại Trung tâm Thông tin – Thư viện "
                "(hỗ trợ: Chuyên viên Phạm Thị Ngọc Lan, ĐT: 0853.015.088). Đồng thời sinh viên cần hoàn tất toàn bộ nghĩa vụ học phí trên https://sv.dhhp.edu.vn."
            ),
            "confidence_tier": "B",
            "source_title": "TB 5444/TB-ĐHHP (25/11/2026), TB 1120/TB-ĐHHP (02/04/2026) & TB 2584/TB-ĐHHP (01/07/2026) — Trung tâm Thông tin – Thư viện ĐHHP",
            "source_url": "https://lib.dhhp.edu.vn/",
            "source_urls": [
                "https://lib.dhhp.edu.vn/",
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo 5444/TB-ĐHHP ngày 25/11/2026 mở cửa ngoài giờ Nhà C4 (30/11–27/12/2026, 07h30–19h00)", "url": "https://lib.dhhp.edu.vn/", "published_date": "2026-11-25"},
                {"title": "Thông báo 1120/TB-ĐHHP ngày 02/04/2026 đồng bộ tài khoản bạn đọc KIPOS (@hpuni.edu.vn)", "url": "https://lib.dhhp.edu.vn/", "published_date": "2026-04-02"},
                {"title": "Thông báo 2584/TB-ĐHHP ngày 01/07/2026 hoàn trả tài liệu, giáo trình trước xét tốt nghiệp", "url": "https://lib.dhhp.edu.vn/", "published_date": "2026-07-01"},
            ],
            "source_published_date": "2026-11-25",
            "valid_from": "2026-11-25",
            "valid_until": "2027-08-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "Mốc mở cửa ngoài giờ hành chính cụ thể đến 27/12/2026; quy trình KIPOS và nghĩa vụ trả sách tốt nghiệp áp dụng thường xuyên.",
        },
        {
            "entry_id": "TB-HPU-046",
            "category": "Giấy tờ, hành chính & tài khoản sinh viên",
            "canonical_target": "Thông tin cá nhân trên hệ thống sinh viên bị sai (họ tên, ngày sinh, số CCCD, số điện thoại) thì xin sửa thế nào, cần giấy tờ minh chứng gì?",
            "match_questions": [
                "Thông tin cá nhân trên hệ thống sinh viên bị sai (họ tên, ngày sinh, số CCCD, số điện thoại) thì xin sửa thế nào, cần giấy tờ minh chứng gì?",
                "Cập nhật thông tin cá nhân, địa chỉ theo VNeID và thông tin in bằng trên Cổng sinh viên eHPUni (HEMIS) làm như thế nào?",
            ],
            "required_anchor_groups": [
                ["thông tin cá nhân", "thông tin in bằng", "hemis", "ctsv04"],
                ["bị sai", "xin sửa", "cập nhật", "ehpuni", "vneid", "cccd"],
            ],
            "forbidden_terms": ["lớp/ngành trên giấy báo", "văn bằng bị sai"],
            "answer": (
                "Theo Thông báo số 2563/TB-ĐHHP (06/2026), Thông báo số 4608/TB-ĐHHP (16/10/2026), Tài liệu Hướng dẫn cập nhật dữ liệu Cổng sinh viên eHPUni "
                "và Thủ tục OneGate `CTSV04` của Trường Đại học Hải Phòng: "
                "(1) **Tự cập nhật trực tuyến trên eHPUni (đồng bộ HEMIS & VNeID):** "
                "• Bước 1: Đăng nhập https://sv.dhhp.edu.vn; "
                "• Bước 2: Vào *THÔNG TIN CÁ NHÂN → Cập nhật thông tin sinh viên* — đối chiếu chính xác với CCCD gắn chip hoặc mục *Thông tin cư trú* trên VNeID theo đơn vị hành chính 2 cấp mới (Tỉnh/TP và Xã/Phường/Đặc khu), "
                "**đính kèm ảnh Mặt trước và Mặt sau CCCD**, cập nhật Thông tin gia đình & Thông tin liên hệ rồi bấm gửi; "
                "• Bước 3: Vào riêng mục *THÔNG TIN CÁ NHÂN → Cập nhật thông tin in bằng* và chọn **Gửi yêu cầu** (mục này độc lập với thông tin sinh viên, bắt buộc cập nhật đầy đủ để tránh sai lệch văn bằng sau này). "
                "Sau đó Cố vấn học tập xác nhận trên https://qtdh.dhhp.edu.vn. "
                "(2) **Sửa thông tin hồ sơ nhập học đã khóa:** Nộp trực tuyến **CTSV04 — Đơn xin sửa thông tin cá nhân trong hồ sơ nhập học** tại https://onegate.dhhp.edu.vn/ticket/center/1031 và liên hệ Bộ phận Một cửa SSC Phòng 101 Nhà A7 nếu cần xuất trình bản gốc CCCD/Giấy khai sinh."
            ),
            "confidence_tier": "B",
            "source_title": "TB 2563/TB-ĐHHP (06/2026), TB 4608/TB-ĐHHP (16/10/2026), Hướng dẫn cập nhật eHPUni/HEMIS & OneGate CTSV04 — ĐHHP",
            "source_url": "https://sv.dhhp.edu.vn/",
            "source_urls": [
                "https://sv.dhhp.edu.vn/",
                "https://onegate.dhhp.edu.vn/ticket/center/1031",
            ],
            "sources": [
                {"title": "Thông báo 4608/TB-ĐHHP ngày 16/10/2026 & Hướng dẫn cập nhật dữ liệu eHPUni/HEMIS (5 trang)", "url": "https://sv.dhhp.edu.vn/", "published_date": "2026-10-16"},
                {"title": "Biểu mẫu OneGate CTSV04 — Đơn xin sửa thông tin cá nhân trong hồ sơ nhập học", "url": "https://onegate.dhhp.edu.vn/ticket/center/1031", "published_date": "2026-12-23"},
            ],
            "source_published_date": "2026-06-01",
            "valid_from": "2026-06-01",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-047",
            "category": "Quân sự (GDQP-AN)",
            "canonical_target": "Hồ sơ nhập học không có giấy đăng ký nghĩa vụ quân sự thì có bắt buộc phải nộp không?",
            "match_questions": [
                "Hồ sơ nhập học không có giấy đăng ký nghĩa vụ quân sự thì có bắt buộc phải nộp không?",
                "Giấy chuyển sinh hoạt Đoàn (và giấy giới thiệu chuyển nghĩa vụ quân sự) là giấy gì, lấy/xin ở đâu?",
                "Nam sinh viên nộp bổ sung giấy chứng nhận đăng ký nghĩa vụ quân sự và giấy di chuyển NVQS ở đâu?",
            ],
            "required_anchor_groups": [
                ["nghĩa vụ quân sự", "nvqs"],
                ["bắt buộc", "nộp bổ sung", "giấy đăng ký", "giấy di chuyển", "giấy giới thiệu chuyển", "không có giấy"],
            ],
            "forbidden_terms": ["tạm hoãn", "quá thời hạn nhận"],
            "answer": (
                "Theo Thông báo số 962/TB-ĐHHP ngày 19/03/2026 của Trường Đại học Hải Phòng về việc nộp bổ sung Giấy chứng nhận đăng ký nghĩa vụ quân sự và Giấy giới thiệu di chuyển nghĩa vụ quân sự của nam sinh viên đại học chính quy: "
                "(1) **Bắt buộc phải nộp:** Mọi nam sinh viên đại học chính quy đều **bắt buộc** hoàn thiện hồ sơ quân sự (xin cấp tại Ban Chỉ huy quân sự xã/phường nơi cư trú). "
                "(2) **Các giấy tờ phải nộp bổ sung:** "
                "• **Giấy chứng nhận đăng ký nghĩa vụ quân sự** (bản công chứng); "
                "• **Giấy giới thiệu di chuyển nghĩa vụ quân sự** do Ban Chỉ huy quân sự địa phương cấp (**bản chính**); "
                "• Trường hợp đã hoàn thành nghĩa vụ quân sự/nghĩa vụ công an: nộp **Quyết định ra quân** (bản công chứng). "
                "(3) **Địa điểm nộp & hệ quả nếu không nộp:** Nộp trực tiếp tại **Phòng Chính trị – Công tác sinh viên (Phòng 107, Nhà A6)** Trường ĐH Hải Phòng. "
                "Thông báo nêu rõ: quá thời hạn quy định nếu nam sinh viên không nộp đầy đủ giấy tờ NVQS, **Nhà trường sẽ không xác nhận các thủ tục hành chính liên quan** và gửi danh sách về địa phương xử lý theo Luật Nghĩa vụ quân sự."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 962/TB-ĐHHP ngày 19/03/2026 về nộp bổ sung hồ sơ Nghĩa vụ quân sự nam sinh viên — Trường ĐH Hải Phòng",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo số 962/TB-ĐHHP ngày 19/03/2026 (bản ký số chính thức, 2/2 trang)", "url": "https://dhhp.edu.vn/", "published_date": "2026-03-19"},
            ],
            "source_published_date": "2026-03-19",
            "valid_from": "2026-03-19",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-048",
            "category": "Đăng kí học phần, tín chỉ & học vượt",
            "canonical_target": "Đăng ký (thêm) tín chỉ/học phần trên web khi nào mở, đăng ký như thế nào (ví dụ tín chỉ Tin học, tiếng Anh)?",
            "match_questions": [
                "Đăng ký (thêm) tín chỉ/học phần trên web khi nào mở, đăng ký như thế nào (ví dụ tín chỉ Tin học, tiếng Anh)?",
                "Khối lượng đăng ký học vượt và rút bớt học phần tối đa trong một học kỳ là bao nhiêu, nộp đơn rút học phần ở đâu?",
            ],
            "required_anchor_groups": [
                ["đăng ký học vượt", "rút bớt học phần", "đơn xin rút học phần", "đăng ký (thêm) tín chỉ", "khối lượng học tập"],
                ["tối đa", "bao nhiêu", "khi nào mở", "như thế nào", "nộp ở đâu", "50%", "1/3"],
            ],
            "forbidden_terms": ["bao nhiêu người", "gom sinh viên", "theo nhu cầu", "năm nhất, học kỳ 2", "đã khóa rút"],
            "answer": (
                "Theo Thông báo số 3216/TB-ĐHHP ngày 30/07/2026 (ban hành TKB HK I 2026–2027, căn cứ Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025) "
                "và Thông báo số 19/TB-ĐHHP ngày 06/01/2026 của Trường Đại học Hải Phòng: "
                "(1) **Đăng ký học vượt, học lại, cải thiện điểm, học chương trình 2:** Thực hiện trực tuyến trên Cổng thông tin sinh viên eHPUni (https://sv.dhhp.edu.vn) theo khung ngày từng học kỳ "
                "(ví dụ HK I 2026–2027 mở từ 03/08 đến 28/08/2026). "
                "• Khối lượng đăng ký **học vượt không quá 50% khối lượng học tập** của sinh viên quy định trong kỳ; "
                "• Khối lượng đăng ký học lại, cải thiện điểm, học chương trình 2 thực hiện theo khả năng của sinh viên. "
                "(2) **Rút bớt học phần trong kỳ:** Sinh viên được rút bớt **tối đa bằng 1/3 khối lượng học tập** quy định trong kỳ, "
                "lập **Đơn xin rút học phần (Mẫu 01)** (có xác nhận của CVHT/Khoa) và nộp trực tiếp trong thời hạn thông báo tại **Phòng Quản lý đào tạo (Phòng 104 và Phòng 106, Nhà A2)** "
                "trong giờ hành chính từ Thứ Hai đến Thứ Sáu (chuyên viên phụ trách TKB: Vũ Thị Lan Phương, ĐT: 0978.419.099)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 3216/TB-ĐHHP ngày 30/07/2026 (kèm Mẫu 01 Đơn xin rút học phần, căn cứ VBHN 5205/VBHN-ĐHHP) & TB 19/TB-ĐHHP — ĐHHP",
            "source_url": "https://sv.dhhp.edu.vn/",
            "source_urls": [
                "https://sv.dhhp.edu.vn/",
                "https://dhhp.edu.vn/category/details/8",
            ],
            "sources": [
                {"title": "Thông báo 3216/TB-ĐHHP ngày 30/07/2026 (ký PHT PGS.TS. Nguyễn Thị Hiên, kèm Mẫu 01 rút học phần)", "url": "https://sv.dhhp.edu.vn/", "published_date": "2026-07-30"},
                {"title": "Thông báo 19/TB-ĐHHP ngày 06/01/2026 về tổ chức học lại, cải thiện điểm trên eHPUni", "url": "https://dhhp.edu.vn/category/details/8", "published_date": "2026-01-06"},
            ],
            "source_published_date": "2026-07-30",
            "valid_from": "2026-07-30",
            "valid_until": "2027-07-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-07-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-049",
            "category": "Học lại, nợ môn & cải thiện điểm",
            "canonical_target": "Những trường hợp nào sinh viên bị rà soát xử lý buộc thôi học theo thông báo của Trường Đại học Hải Phòng?",
            "match_questions": [
                "Những trường hợp nào sinh viên bị rà soát xử lý buộc thôi học theo thông báo của Trường Đại học Hải Phòng?",
                "Nợ học phí hoặc hết hạn bảo lưu không quay lại học có bị xử lý buộc thôi học không?",
                "Điều kiện rà soát cảnh báo học vụ và 3 nhóm xử lý buộc thôi học theo VBHN 5205?",
            ],
            "required_anchor_groups": [
                ["buộc thôi học", "xử lý thôi học", "cảnh báo kết quả học tập", "cảnh báo học vụ"],
                ["trường hợp nào", "điều kiện", "rà soát", "3 nhóm", "nợ học phí", "hết hạn bảo lưu", "đình chỉ", "5961", "3524", "5205", "có bị"],
            ],
            "forbidden_terms": ["bao nhiêu tín chỉ", "tối đa bao nhiêu học kỳ"],
            "answer": (
                "Theo Thông báo số 5961/TB-ĐHHP tháng 12/2026 (căn cứ Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025, Thông tư 40/2026/TT-BGDĐT và Thông tư 56/2026/TT-BGDĐT) "
                "và Quyết định số 3524/QĐ-ĐHHP ngày 18/08/2026 về cảnh báo kết quả học tập, buộc thôi học của Trường Đại học Hải Phòng: "
                "(1) **03 nhóm đối tượng bị rà soát xử lý thôi học theo TB 5961/TB-ĐHHP:** "
                "• Sinh viên **không hoàn thành nghĩa vụ học phí** theo quy định; "
                "• Sinh viên đã **hết thời hạn nghỉ học tạm thời và bảo lưu kết quả học tập** nhưng không quay trở lại trường làm thủ tục tiếp tục học tập (`CTSV01`); "
                "• Sinh viên bị kỷ luật mức **Đình chỉ học tập**, khi hết thời hạn đình chỉ không làm thủ tục tiếp tục học theo quy định. "
                "(2) **Cảnh báo học vụ & buộc thôi học theo kết quả học tập:** Cuối mỗi học kỳ Hội đồng xét cảnh báo kết quả học tập của Trường rà soát và ban hành quyết định cảnh báo lần 1, cảnh báo 2 lần liên tiếp và buộc thôi học theo VBHN 5205/VBHN-ĐHHP "
                "(khi bị buộc thôi học, Phòng Chính trị – Công tác sinh viên gửi thông báo về địa phương nơi đăng ký thường trú). "
                "Sinh viên thuộc diện rà soát cần liên hệ ngay Cố vấn học tập, Khoa và Phòng Chính trị – Công tác sinh viên (P.107 A6) / Phòng Kế hoạch – Tài chính để nộp giải trình và hoàn thiện nghĩa vụ đúng hạn."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 5961/TB-ĐHHP (12/2026) rà soát xử lý thôi học & QĐ 3524/QĐ-ĐHHP (18/08/2026) — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
                "https://onegate.dhhp.edu.vn/ticket/center/1028",
            ],
            "sources": [
                {"title": "Thông báo số 5961/TB-ĐHHP tháng 12/2026 rà soát tình hình học tập và xử lý thôi học", "url": "https://dhhp.edu.vn/", "published_date": "2026-12-15"},
                {"title": "Quyết định 3524/QĐ-ĐHHP ngày 18/08/2026 cảnh báo học vụ và buộc thôi học HK II 2025–2026", "url": "https://dhhp.edu.vn/", "published_date": "2026-08-18"},
            ],
            "source_published_date": "2026-08-18",
            "valid_from": "2026-08-18",
            "valid_until": "2027-08-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-050",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Điểm chuẩn công bố là điểm chung hay điểm riêng từng tổ hợp/khối, có khác nhau giữa tổ hợp gốc và các tổ hợp khác không?",
            "match_questions": [
                "Điểm chuẩn công bố là điểm chung hay điểm riêng từng tổ hợp/khối, có khác nhau giữa tổ hợp gốc và các tổ hợp khác không?",
                "Trường chấp nhận kết quả các kỳ thi đánh giá năng lực/đánh giá tư duy của những đơn vị nào?",
                "Điểm thi đánh giá năng lực được quy đổi về thang điểm xét tuyển như thế nào, khi nào biết điểm quy đổi?",
                "Điểm chuẩn/điểm trúng tuyển ngành Luật của trường có cao không?",
                "Điểm trúng tuyển đại học chính quy năm 2026 của Trường Đại học Hải Phòng là bao nhiêu?",
            ],
            "required_anchor_groups": [
                ["điểm chuẩn", "điểm trúng tuyển", "đánh giá năng lực", "đánh giá tư duy", "hsa", "tsa", "spt"],
                ["chung hay", "tổ hợp", "đơn vị nào", "quy đổi", "ngành luật", "năm 2026", "2026", "bao nhiêu"],
            ],
            "forbidden_terms": ["năm trước", "2024", "2025", "bổ sung", "đợt 2", "ưu tiên khu vực"],
            "answer": (
                "Theo Thông báo Ngưỡng bảo đảm chất lượng đầu vào & quy tắc quy đổi tương đương điểm xét tuyển (6/6 trang) "
                "và Thông báo Điểm trúng tuyển Đại học chính quy năm 2026 (3/3 trang, ký PGS.TS. Bùi Xuân Hải) của Hội đồng tuyển sinh Trường Đại học Hải Phòng: "
                "(1) **Một ngưỡng điểm trúng tuyển chung cho mọi phương thức sau quy đổi:** Mọi điểm xét tuyển từ PT2 (học bạ), PT3 (kết hợp chứng chỉ ngoại ngữ) và PT4 (ĐGNL/ĐGTD) đều được quy đổi tương đương về thang điểm 30 của PT1 (thi tốt nghiệp THPT 2026) bằng công thức nội suy tuyến tính; "
                "mỗi mã xét tuyển chỉ có **01 ngưỡng BĐCL đầu vào và 01 mức điểm trúng tuyển chung** sau quy đổi (tra cứu trực tiếp tại https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026). "
                "(2) **Các kỳ thi ĐGNL/ĐGTD được chấp nhận (PT4):** **HSA** của ĐHQG Hà Nội (thang 150), **TSA** của ĐH Bách khoa Hà Nội (thang 100) và **SPT** của Trường ĐH Sư phạm Hà Nội (thang 30). "
                "(3) **Một số mức điểm trúng tuyển chính thức năm 2026 (thang 30, PT1):** "
                "Sư phạm Tiếng Anh **25,75**; Sư phạm Toán học **25,50**; Sư phạm Ngữ văn **25,50**; Giáo dục Tiểu học **25,00**; Giáo dục Mầm non **21,75**; Giáo dục Thể chất **21,50**; "
                "**Luật 21,75** (ngưỡng đầu vào 20,00 và Toán ≥ 6 hoặc Ngữ văn ≥ 6 hoặc Toán + Văn ≥ 12; xét học bạ đòi hỏi học lực Tốt/Giỏi cả năm lớp 12 và 3 môn thi THPT ≥ 18,00); "
                "Quản trị kinh doanh / Marketing / Marketing số / Truyền thông marketing **22,00**; Thương mại điện tử / Quản trị tài chính kế toán / Kinh tế ngoại thương **22,75**; "
                "Quản lý kinh tế **22,25**; Kế toán – Kiểm toán **21,75**; Kế toán doanh nghiệp **21,25**; Tài chính doanh nghiệp **20,50**; Logistics và vận tải đa phương thức (CLC) **23,25**."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo Ngưỡng BĐCL & Quy đổi điểm 2026 (6 trang) & Thông báo Điểm trúng tuyển ĐHCQ năm 2026 (3 trang) — Hội đồng Tuyển sinh ĐHHP",
            "source_url": "https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026",
            "source_urls": [
                "https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026",
                "https://tuyensinh.dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo Ngưỡng BĐCL đầu vào và quy tắc quy đổi điểm 2026 (ký PGS.TS. Bùi Xuân Hải)", "url": "https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026", "published_date": "2026-07-01"},
                {"title": "Thông báo Điểm trúng tuyển Đại học chính quy năm 2026 (42 ngành, ký PGS.TS. Bùi Xuân Hải)", "url": "https://tuyensinh.dhhp.edu.vn/", "published_date": "2026-08-15"},
            ],
            "source_published_date": "2026-08-15",
            "valid_from": "2026-08-15",
            "valid_until": "2027-07-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-07-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-051",
            "category": "Tuyển sinh & nhập học",
            "canonical_target": "Trường Đại học Hải Phòng tuyển sinh trình độ Thạc sĩ đợt II năm 2026 những ngành nào, điều kiện ngoại ngữ, hồ sơ và lệ phí bao nhiêu?",
            "match_questions": [
                "Trường Đại học Hải Phòng tuyển sinh trình độ Thạc sĩ đợt II năm 2026 những ngành nào, điều kiện ngoại ngữ, hồ sơ và lệ phí bao nhiêu?",
                "Học thạc sĩ tại Trường Đại học Hải Phòng mất mấy năm, có được miễn thi ngoại ngữ đầu vào không?",
            ],
            "required_anchor_groups": [
                ["thạc sĩ", "sau đại học", "cao học"],
                ["ngành nào", "chỉ tiêu", "lệ phí", "ngoại ngữ", "hồ sơ", "mấy năm", "tuyển sinh"],
            ],
            "forbidden_terms": ["trợ giảng", "giảng viên"],
            "answer": (
                "Theo Thông báo Tuyển sinh trình độ Thạc sĩ đợt II năm 2026 của Trường Đại học Hải Phòng (đủ 4/4 trang, ký Hiệu trưởng PGS.TS. Bùi Xuân Hải): "
                "(1) **07 ngành đào tạo (tổng 157 chỉ tiêu Đợt II, chính quy 02 năm):** Quản lý kinh tế (8310110, ứng dụng, 53 CT), Quản trị kinh doanh (8340101, ứng dụng, 27 CT), "
                "Ngôn ngữ Việt Nam (8220102, nghiên cứu, 22 CT), Giáo dục học – GD Tiểu học & GD Mầm non (8140101, nghiên cứu, 10 CT), Kỹ thuật xây dựng (8580201, ứng dụng, 21 CT), Công nghệ thông tin (8480201, ứng dụng, 24 CT). "
                "(2) **Điều kiện ngoại ngữ đầu vào:** Đạt năng lực ngoại ngữ từ **Bậc 3** theo Khung 6 bậc VN trở lên; **được miễn đánh giá đầu vào** nếu có bằng ĐH ngành ngôn ngữ nước ngoài, chương trình dạy bằng ngoại ngữ, "
                "chứng chỉ tương đương Bậc 3 còn hạn, hoặc **bằng ĐH do chính Trường ĐH Hải Phòng cấp trong thời gian không quá 02 năm** có CĐR đáp ứng yêu cầu ngoại ngữ. "
                "(3) **Lệ phí tuyển sinh & học phí bổ sung kiến thức:** Xử lý hồ sơ **60.000đ**, xét tuyển **480.000đ**, đánh giá năng lực ngoại ngữ đầu vào **240.000đ/thí sinh**, ôn tập ngoại ngữ **580.000đ/TC**; "
                "học bổ sung kiến thức từ **545.000đ đến 633.000đ/TC** tùy ngành (CNTT 633k, GD học 595k, KTXD 594k, QLKT/NNVN 580k, QTKD 545k). "
                "(4) **Nộp hồ sơ (12 mục) & liên hệ:** Nộp tại **Phòng 103, Tầng 1, Nhà A2** (Phòng Quản lý đào tạo; ĐT: 0225.3591.464 / 0982.700.135 — ThS. Đỗ Thị Huyền Trang; đợt II/2026 nhận hồ sơ 19/06–09/10/2026)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo Tuyển sinh trình độ Thạc sĩ đợt II năm 2026 (4/4 trang, ký PGS.TS. Bùi Xuân Hải) — Trường Đại học Hải Phòng",
            "source_url": "https://tuyensinh.dhhp.edu.vn/",
            "source_urls": [
                "https://tuyensinh.dhhp.edu.vn/",
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo Tuyển sinh trình độ Thạc sĩ đợt II năm 2026 (đủ 4/4 trang)", "url": "https://tuyensinh.dhhp.edu.vn/", "published_date": "2026-06-15"},
            ],
            "source_published_date": "2026-06-15",
            "valid_from": "2026-06-15",
            "valid_until": "2027-06-30",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-06-30",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-052",
            "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
            "canonical_target": "Quy định hình thức trình bày báo cáo tổng kết đề tài nghiên cứu khoa học sinh viên (NCKH SV) của Trường Đại học Hải Phòng như thế nào?",
            "match_questions": [
                "Quy định hình thức trình bày báo cáo tổng kết đề tài nghiên cứu khoa học sinh viên (NCKH SV) của Trường Đại học Hải Phòng như thế nào?",
                "Đề tài NCKH sinh viên ĐH Hải Phòng yêu cầu font chữ, căn lề, số trang và màu bìa như thế nào?",
            ],
            "required_anchor_groups": [
                ["nghiên cứu khoa học sinh viên", "nckh sinh viên", "nckh sv", "báo cáo tổng kết đề tài"],
                ["hình thức", "trình bày", "font chữ", "căn lề", "số trang", "màu bìa", "quy định"],
            ],
            "forbidden_terms": [],
            "answer": (
                "Theo Mẫu SV5.1–SV5.2 (Quy định hình thức trình bày báo cáo tổng kết đề tài nghiên cứu khoa học sinh viên, căn cứ QĐ 4936/QĐ-ĐHHP ngày 17/12/2025 và TB 3747/TB-ĐHHP ngày 07/09/2026) của Trường Đại học Hải Phòng: "
                "(1) **Quy cách in ấn & định dạng:** Khổ giấy **A4 (210 × 297 mm)**, **đóng bìa mềm màu xanh**; "
                "độ dài **30 – 80 trang** (không tính mục lục, tài liệu tham khảo và phụ lục; tài liệu tham khảo + phụ lục tối đa 40 trang); "
                "font chữ **Times New Roman**, cỡ chữ **13 – 14**, giãn dòng **1,3 – 1,5 line**; "
                "lề trái **3 cm**, lề trên / lề dưới / lề phải **2 cm**; số thứ tự trang đặt ở **chính giữa phía trên trang**. "
                "(2) **Quy định bắt buộc:** Ngôn ngữ tiếng Việt (nếu dùng ngôn ngữ khác phải có bản tóm tắt tiếng Việt); "
                "**không gạch dưới các từ/câu**, **không viết lời cảm ơn** và **không được ký tên** trong báo cáo tổng kết. "
                "(3) **Thứ tự cấu trúc 9 phần:** Bìa báo cáo (Mẫu SV5.1) → Mục lục → Danh mục bảng biểu → Danh mục từ viết tắt (theo thứ tự ABC) → Mở đầu → Kết quả nghiên cứu & phân tích (các Chương 1, 2, 3...) → Kết luận và kiến nghị → Tài liệu tham khảo → Phụ lục."
            ),
            "confidence_tier": "B",
            "source_title": "Quy định hình thức trình bày báo cáo tổng kết đề tài NCKH sinh viên (Mẫu SV5.1–SV5.2, QĐ 4936/QĐ-ĐHHP & TB 3747/TB-ĐHHP) — ĐHHP",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Mẫu SV5.1–SV5.2 Quy định hình thức trình bày báo cáo tổng kết đề tài NCKH SV ĐHHP", "url": "https://dhhp.edu.vn/", "published_date": "2025-12-17"},
                {"title": "Thông báo 3747/TB-ĐHHP ngày 07/09/2026 triển khai hoạt động NCKH sinh viên 2026–2027", "url": "https://dhhp.edu.vn/", "published_date": "2026-09-07"},
            ],
            "source_published_date": "2025-12-17",
            "valid_from": "2025-12-17",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-053",
            "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
            "canonical_target": "Sinh viên tốt nghiệp loại Giỏi, Xuất sắc có chính sách học bổng sau đại học hoặc tuyển dụng trợ giảng, giảng viên tại Trường Đại học Hải Phòng không?",
            "match_questions": [
                "Sinh viên tốt nghiệp loại Giỏi, Xuất sắc có chính sách học bổng sau đại học hoặc tuyển dụng trợ giảng, giảng viên tại Trường Đại học Hải Phòng không?",
                "Chính sách thu hút nhân lực chất lượng cao theo Thông báo 4372/TB-ĐHHP và Nghị quyết 53/2025/NQ-HĐND Hải Phòng như thế nào?",
            ],
            "required_anchor_groups": [
                ["trợ giảng", "giảng viên", "4372", "nhân lực chất lượng cao", "sau đại học"],
                ["chính sách", "tuyển dụng", "hỗ trợ", "học bổng", "điều kiện", "hồ sơ"],
            ],
            "forbidden_terms": [],
            "answer": (
                "Theo Thông báo số 4372/TB-ĐHHP ngày 07/10/2026 của Trường Đại học Hải Phòng (đủ 3/3 trang, căn cứ Nghị quyết 53/2025/NQ-HĐND ngày 11/12/2025 và Kế hoạch 104/KH-UBND ngày 01/04/2026) "
                "về thu hút, tuyển nguồn nhân lực chất lượng cao vào vị trí trợ giảng, giảng viên: "
                "(1) **Đối tượng mở tới sinh viên mới tốt nghiệp:** Sinh viên tốt nghiệp loại Giỏi, Xuất sắc từ cơ sở đào tạo uy tín có ngoại ngữ tương đương **IELTS 6.5 trở lên** (ngoài GS, PGS, Tiến sĩ, NCS, Thạc sĩ). "
                "(2) **Chính sách đãi ngộ đặc thù TP. Hải Phòng:** "
                "• **Học bổng 100% học phí sau đại học** cho SV tốt nghiệp loại Giỏi, Xuất sắc đúng ngành thành phố cần thu hút tiếp tục học sau đại học; "
                "• **Hỗ trợ một lần khi được tuyển dụng (cam kết làm việc ≥ 5 năm):** GS 500 triệu, PGS 400 triệu, Tiến sĩ 300 triệu, Thạc sĩ 200 triệu, **SV tốt nghiệp Xuất sắc 150 triệu đồng**; "
                "• **Hỗ trợ thu nhập trong 5 năm:** 1,5 đến 4 lần mức lương tối thiểu vùng/tháng làm việc thực tế; hỗ trợ đi lại **5 triệu đồng/tháng** nếu đến từ địa phương khác; hỗ trợ **200 triệu đồng** sau khi đạt trình độ Tiến sĩ. "
                "(3) **Nộp hồ sơ:** Phòng Tổ chức, Cán bộ và Pháp chế (171 Phan Đăng Lưu, 08h00–17h00 T2–T6; Email: phongtccb@dhhp.edu.vn)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo số 4372/TB-ĐHHP ngày 07/10/2026 thu hút, tuyển trợ giảng/giảng viên theo NQ 53/2025/NQ-HĐND — Trường ĐH Hải Phòng",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo số 4372/TB-ĐHHP ngày 07/10/2026 (đủ 3/3 trang, ký PHT Trần Quốc Tuấn)", "url": "https://dhhp.edu.vn/", "published_date": "2026-10-07"},
            ],
            "source_published_date": "2026-10-07",
            "valid_from": "2026-10-07",
            "valid_until": "2027-10-31",
            "verified_date": "2026-12-24",
            "review_deadline": "2027-10-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-054",
            "category": "Ký túc xá & đời sống",
            "canonical_target": "Lịch nghỉ Tết Dương lịch 2026 và Tết Nguyên đán Bính Ngọ 2026 của sinh viên Trường Đại học Hải Phòng là khi nào?",
            "match_questions": [
                "Lịch nghỉ Tết Dương lịch 2026 và Tết Nguyên đán Bính Ngọ 2026 của sinh viên Trường Đại học Hải Phòng là khi nào?",
                "Nghỉ Tết Dương lịch 2026 có được nghỉ 4 ngày không?",
            ],
            "required_anchor_groups": [
                ["nghỉ tết", "tết dương lịch", "tết nguyên đán"],
                ["2026", "bính ngọ", "4 ngày", "khi nào", "lịch nghỉ"],
            ],
            "forbidden_terms": ["2027", "gửi xe máy qua tết"],
            "answer": (
                "Theo Thông báo số 5192/TB-ĐHHP ngày 29/12/2025 (nghỉ Tết Dương lịch 2026) và Thông báo số 422/TB-ĐHHP ngày 04/02/2026 (nghỉ Tết Nguyên đán Bính Ngọ 2026) của Trường Đại học Hải Phòng: "
                "(1) **Tết Dương lịch 2026:** Sinh viên, học viên, viên chức được nghỉ **04 ngày liên tục** từ Thứ Năm 01/01/2026 đến hết Chủ nhật 04/01/2026; học tập và làm việc bù vào Thứ Bảy ngày 10/01/2026. "
                "(2) **Tết Nguyên đán Bính Ngọ 2026:** Sinh viên, học viên nghỉ từ Thứ Hai **09/02/2026 đến hết Chủ nhật 01/03/2026** (tức 22 tháng Chạp năm Ất Tỵ đến hết 13 tháng Giêng năm Bính Ngọ). "
                "(Lưu ý: Đây là lịch nghỉ của năm 2026 đã kết thúc; lịch nghỉ Tết năm 2027 chờ thông báo mới của Nhà trường.)"
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo 5192/TB-ĐHHP (29/12/2025) & Thông báo 422/TB-ĐHHP (04/02/2026) về lịch nghỉ Tết năm 2026 — Trường ĐH Hải Phòng",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Thông báo 5192/TB-ĐHHP ngày 29/12/2025 nghỉ Tết Dương lịch 2026", "url": "https://dhhp.edu.vn/", "published_date": "2025-12-29"},
                {"title": "Thông báo 422/TB-ĐHHP ngày 04/02/2026 nghỉ Tết Nguyên đán Bính Ngọ 2026", "url": "https://dhhp.edu.vn/", "published_date": "2026-02-04"},
            ],
            "source_published_date": "2025-12-29",
            "valid_from": "2025-12-29",
            "valid_until": "2026-03-01",
            "verified_date": "2026-12-24",
            "review_deadline": "2026-03-01",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "Lịch nghỉ Tết năm 2026 có valid_until=2026-03-01 để kiểm soát thời hiệu tự động, tránh trả nhầm sang năm 2027.",
        },
        {
            "entry_id": "TB-HPU-055",
            "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
            "canonical_target": "Sau khi tốt nghiệp sinh viên có được trường giới thiệu việc làm không?",
            "match_questions": [
                "Sau khi tốt nghiệp sinh viên có được trường giới thiệu việc làm không?",
                "Tìm thông tin tuyển dụng doanh nghiệp và kết nối việc làm của trường ở bộ phận nào?",
                "Sinh viên muốn tìm việc làm qua Trung tâm Dịch vụ và Hỗ trợ sinh viên SSC thì đăng ký thế nào?",
            ],
            "required_anchor_groups": [
                ["giới thiệu việc làm", "kết nối việc làm", "thông tin việc làm", "tìm việc làm", "2013"],
                ["trường", "tốt nghiệp", "bộ phận nào", "doanh nghiệp", "ssc", "đăng ký", "có được"],
            ],
            "forbidden_terms": ["việc làm thêm", "gia sư"],
            "answer": (
                "Theo Công văn số 2013/ĐHHP-SSC ngày 07/05/2026 của Trường Đại học Hải Phòng về việc triển khai thông tin việc làm cho sinh viên: "
                "Trường Đại học Hải Phòng **CÓ** hoạt động thường xuyên kết nối, giới thiệu cơ hội việc làm và trải nghiệm nghề nghiệp giữa sinh viên với các doanh nghiệp đối tác "
                "(như LG Electronics Việt Nam Hải Phòng, LITEON Việt Nam, Công ty CP Chứng khoán Hải Phòng, K&P Electronics, Premier Việt Nam...). "
                "Đầu mối tiếp nhận, tổng hợp và tư vấn kết nối việc làm là **Trung tâm Hỗ trợ, Tư vấn và Dịch vụ sinh viên (SSC — Phòng 101, Nhà A7)** "
                "(Chuyên viên Nguyễn Quang Thái, ĐT: 0966.985.314, Email: thainq@dhhp.edu.vn), phối hợp cùng Ban Chủ nhiệm các Khoa và Cố vấn học tập thông tin tới sinh viên."
            ),
            "confidence_tier": "B",
            "source_title": "Công văn số 2013/ĐHHP-SSC ngày 07/05/2026 về triển khai thông tin việc làm cho sinh viên — Trung tâm SSC ĐHHP",
            "source_url": "https://onegate.dhhp.edu.vn/contact",
            "source_urls": [
                "https://onegate.dhhp.edu.vn/contact",
                "https://dhhp.edu.vn/",
            ],
            "sources": [
                {"title": "Công văn 2013/ĐHHP-SSC ngày 07/05/2026 (ký PHT Trần Quốc Tuấn)", "url": "https://onegate.dhhp.edu.vn/contact", "published_date": "2026-05-07"},
            ],
            "source_published_date": "2026-05-07",
            "valid_from": "2026-05-07",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "",
            "notes": "",
        },
        {
            "entry_id": "TB-HPU-056",
            "category": "Chứng chỉ & chuẩn đầu ra",
            "canonical_target": "Chuẩn đầu ra Ngoại ngữ, Tin học theo Quyết định 2079/QĐ-ĐHHP quy định thế nào và quy đổi IELTS, TOEIC, HSK, JLPT, MOS, IC3, ICDL hay TBC ≥ 7,0 ra sao?",
            "match_questions": [
                "Chuẩn đầu ra Ngoại ngữ, Tin học theo Quyết định 2079/QĐ-ĐHHP quy định thế nào và IELTS, TOEIC bao nhiêu thì đạt?",
                "Điểm trung bình các học phần Ngoại ngữ hoặc Tin học từ 7,0 trở lên có được công nhận đạt chuẩn đầu ra không?",
                "Quy đổi chứng chỉ IELTS, TOEIC, TOEFL, HSK, JLPT, Topik, IC3, MOS, ICDL để công nhận chuẩn đầu ra của Trường Đại học Hải Phòng như thế nào?",
                "Sinh viên ngành Công nghệ thông tin hoặc học cùng lúc hai chương trình có được miễn chuẩn đầu ra Tin học, Ngoại ngữ không?",
                "Điểm đạt thi chuẩn đầu ra tiếng Anh, tiếng Trung, tiếng Nhật, tiếng Hàn, Tin học và thời gian trả kết quả xét công nhận là bao lâu?",
            ],
            "required_anchor_groups": [
                ["2079", "chuẩn đầu ra", "cdr", "cđr", "chứng chỉ quốc tế", "tbc các học phần ngoại ngữ", "tin học cơ bản", "ielts", "toeic", "mos", "ic3", "icdl"],
                ["quy định", "quy đổi", "bao nhiêu", "7,0", "7.0", "miễn", "điểm đạt", "bảng 1", "bảng 2", "bảng 3", "20 ngày", "công nhận", "đạt chuẩn", "cntt", "công nghệ thông tin", "ngoại ngữ", "tin học"],
            ],
            "forbidden_terms": ["xét tuyển", "tuyển sinh", "học bạ", "thi ở đâu", "ôn thi", "lịch thi", "đề cương", "giá", "lệ phí", "mấy năm"],
            "answer": (
                "Theo Quyết định số 2079/QĐ-ĐHHP ngày 29/06/2022 của Hiệu trưởng Trường Đại học Hải Phòng (ký PGS.TS Nguyễn Hoài Nam, áp dụng từ Khóa 22 trở đi, thay thế QĐ 207/QĐ-ĐHHP ngày 28/03/2019): "
                "(1) **Mức tối thiểu theo ngành (Điều 2 — Bảng 1):** "
                "• Ngôn ngữ Anh / Sư phạm Tiếng Anh: Tiếng Trung **HSK 3** hoặc Tiếng Nhật **JLPT-N4**; "
                "• Ngôn ngữ Trung Quốc: Tiếng Anh **Bậc 3/6** hoặc **JLPT-N4**; "
                "• Sư phạm Anh–Nhật: **JLPT-N3**; Sư phạm Anh–Hàn: **Topik II cấp độ 3**; "
                "• Các ngành trọng điểm: Tiếng Anh **B1 (CEFR)**; Các ngành đào tạo khác: Tiếng Anh **Bậc 3/6** hoặc **HSK 3**; "
                "• **Tin học:** Chuẩn kỹ năng sử dụng CNTT cơ bản theo Thông tư 03/2014/TT-BTTTT (**miễn** cho SV nhóm ngành CNTT; SV học **2 chương trình** chỉ áp dụng CĐR cho CT1 và bảo lưu sang CT2; SV nước ngoài không áp dụng CĐR Ngoại ngữ). "
                "(2) **Điểm đạt kỳ thi CĐR tại Trường (Điều 5):** "
                "• Tiếng Anh (3 bài/4 kỹ năng: Đọc 30 + Viết 30 + Nghe 20 + Nói 20): tổng **≥ 60/100 điểm** và **không kỹ năng nào dưới 30%**; "
                "• Tiếng Trung: **≥ 180/300**; Tiếng Nhật: **≥ 90/180** (không phần nào dưới 19đ; riêng SP Anh–Nhật N3 **≥ 95/180**); Tiếng Hàn: **≥ 120/300**; "
                "• Tin học (Lý thuyết 6 mô-đun IU01–IU06 + Thực hành Word/Excel/PowerPoint): **≥ 5/10 điểm cho từng phần**. "
                "(3) **Quy đổi chứng chỉ quốc tế (Điều 6 — Bảng 2 & Bảng 3):** "
                "• Tiếng Anh Bậc 3: **IELTS 4.0–4.5**, **TOEIC 450**, TOEFL PBT 450–477 / CBT 133–153 / iBT 45–53, Cambridge **PET (pass)** (Bậc 4: IELTS 5.0–5.5 / TOEIC 750; Bậc 5: IELTS 6.0–6.5 / TOEIC 850; Bậc 6: IELTS 7.0–7.5 / TOEIC 910); "
                "• Tin học: **IC3** (650 / 720 / 620), **MOS** (Word/Excel/PowerPoint mỗi môn **≥ 700**), **ICDL** (5 mô-đun mỗi mô-đun **≥ 270**), hoặc có bằng ĐH/CĐ/TC nhóm ngành CNTT (Ngoại ngữ: có bằng ĐH Ngoại ngữ). "
                "(4) **Công nhận theo điểm học phần (Khoản 3 Điều 6):** SV có điểm các học phần Ngoại ngữ đạt và **TBC ≥ 7,0/10** được công nhận đạt CĐR Ngoại ngữ (**không áp dụng** cho ngành trọng điểm, SP Anh–Hàn, SP Anh–Nhật); tương tự, SV đạt các học phần Tin học cơ sở với **TBC ≥ 7,0/10** được công nhận đạt CĐR Tin học. "
                "(5) **Quy trình & thời hạn (Điều 7):** Nộp đơn + bản sao chứng thực + bản gốc về **Phòng Khảo thí & ĐBCL** (chính quy) hoặc **Trung tâm NN-TH&ĐTTX** (VLVH); kết quả công bố sau **20 ngày làm việc** trên cổng thông tin Trường."
            ),
            "confidence_tier": "A",
            "source_title": "Quyết định số 2079/QĐ-ĐHHP ngày 29/06/2022 ban hành Quy định chuẩn đầu ra Ngoại ngữ, Tin học trình độ đại học — Trường ĐH Hải Phòng",
            "source_url": "https://dhhp.edu.vn/",
            "source_urls": [
                "https://dhhp.edu.vn/",
                "https://onegate.dhhp.edu.vn/ticket/center/1025",
            ],
            "sources": [
                {"title": "Quyết định số 2079/QĐ-ĐHHP ngày 29/06/2022 (toàn văn dấu đỏ 8/8 trang, ký Hiệu trưởng PGS.TS Nguyễn Hoài Nam)", "url": "https://dhhp.edu.vn/", "published_date": "2022-06-29"},
            ],
            "source_published_date": "2022-06-29",
            "valid_from": "2022-06-29",
            "valid_until": None,
            "verified_date": "2026-12-24",
            "review_deadline": "2027-08-31",
            "is_mock": False,
            "status": "verified",
            "statutory_clause": "Điều 1–9 (Bảng 1–3)",
            "notes": "Văn bản pháp quy chính thức thay thế QĐ 207/QĐ-ĐHHP ngày 28/03/2019, áp dụng từ Khóa 22 trở đi.",
        },
    ]


def infer_needed_document(category: str, question: str, *, is_mock_only: bool = False) -> str:
    """Specify the exact official HPU document needed to ground (or replace MOCK grounding for) a question."""
    q = question.lower()
    prefix = "Cần thay thế căn cứ [MOCK] bằng: " if is_mock_only else ""
    if category == "Tuyển sinh & nhập học":
        if any(k in q for k in ("nhập học", "giấy báo", "hồ sơ nhập học", "đồng phục", "khám sức khỏe", "thẻ sinh viên")):
            return prefix + "Hướng dẫn nhập học ĐHCQ hằng năm (tệp đính kèm bài đăng 75926) và Thông báo số 3535/TB-ĐHHP của Trường ĐH Hải Phòng"
        if "năng khiếu" in q:
            return prefix + "Thông báo tổ chức thi năng khiếu tuyển sinh ĐHCQ hằng năm của Trường ĐH Hải Phòng (tệp đính kèm bài đăng 63616)"
        if "điểm chuẩn" in q or "điểm trúng tuyển" in q:
            return prefix + "Quyết định công bố điểm trúng tuyển ĐHCQ hằng năm của Hội đồng tuyển sinh Trường ĐH Hải Phòng (tệp đính kèm bài đăng 75916)"
        if "liên thông" in q or "vừa làm vừa học" in q or "cao đẳng" in q:
            return prefix + "Thông báo tuyển sinh liên thông / hệ vừa làm vừa học của Phòng Quản lý đào tạo & Trung tâm Ngoại ngữ, Tin học và ĐTBD ĐHHP"
        if "tuần công dân" in q or "sinh hoạt công dân" in q:
            return prefix + "Kế hoạch tổ chức Tuần sinh hoạt công dân – sinh viên đầu khóa của Phòng Chính trị – Công tác sinh viên ĐHHP"
        return prefix + "Đề án / Thông tin tuyển sinh đại học chính quy hằng năm của Hội đồng tuyển sinh Trường ĐH Hải Phòng (tuyensinh.dhhp.edu.vn)"
    if category == "Ngành, chuyển ngành & song ngành":
        if "văn bằng 2" in q or "văn bằng thứ hai" in q:
            return prefix + "Thông báo tuyển sinh và đào tạo đại học văn bằng thứ hai của Phòng Quản lý đào tạo Trường ĐH Hải Phòng"
        if "chuyển ngành" in q or "song ngành" in q or "hai chương trình" in q:
            return prefix + "Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025 về Quy chế đào tạo trình độ đại học của Trường ĐH Hải Phòng"
        return prefix + "Bản mô tả chương trình đào tạo và chuẩn đầu ra các ngành của Khoa chuyên môn trên Cổng ĐHHP (dhhp.edu.vn/category/details/4)"
    if category == "Chứng chỉ & chuẩn đầu ra":
        return prefix + (
            "Quyết định số 4046/QĐ-ĐHHP ngày 01/08/2024 về công nhận kết quả học tập và chuyển đổi tín chỉ, "
            "kèm Quy định chuẩn đầu ra Ngoại ngữ – Tin học hiện hành của Trường ĐH Hải Phòng (tệp đính kèm bài đăng 75935)"
        )
    if category in {"Đăng kí học phần, tín chỉ & học vượt", "Học lại, nợ môn & cải thiện điểm"}:
        return prefix + (
            "Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025 về Quy chế đào tạo trình độ đại học "
            "(quy định đăng ký tín chỉ, học vượt, sĩ số tối thiểu mở lớp học phần theo nhu cầu) của Trường ĐH Hải Phòng"
        )
    if category == "Ký túc xá & đời sống":
        if "gửi xe" in q:
            return prefix + "Nội quy quản lý phương tiện, nhà xe sinh viên (kèm Thông báo ngày 23/09/2026 bài đăng 75994) của Trường ĐH Hải Phòng"
        return prefix + "Thông báo tiếp nhận sinh viên nội trú, biểu phí phòng ở K1/K2 và Nội quy Ký túc xá của Trung tâm Phục vụ và Nội trú ĐHHP"
    if category == "Giấy tờ, hành chính & tài khoản sinh viên":
        if "bảo lưu" in q or "thôi học" in q or "cảnh báo" in q:
            return prefix + "Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025 về Quy chế đào tạo trình độ đại học của Trường ĐH Hải Phòng"
        return prefix + "Hướng dẫn thủ tục hành chính một cửa sinh viên của Phòng Chính trị – Công tác sinh viên & Phòng Quản lý đào tạo ĐHHP"
    if category == "Học phí":
        return prefix + "Nghị quyết Hội đồng trường và Thông báo mức thu học phí, lệ phí theo tín chỉ năm học hiện hành của Phòng Kế hoạch – Tài chính ĐHHP"
    if category == "Thi & phúc khảo":
        return prefix + "Quyết định số 3189/QĐ-ĐHHP ngày 12/08/2025 về Quy định đánh giá kết quả học tập và Quy định khảo thí, phúc khảo của Phòng KT&ĐBCL ĐHHP"
    if category == "Quân sự (GDQP-AN)":
        return prefix + "Kế hoạch giảng dạy, lịch học tập trung và nội quy của Trung tâm Giáo dục Quốc phòng và An ninh Trường ĐH Hải Phòng"
    if category == "Tốt nghiệp, bằng cấp & nghề nghiệp":
        return prefix + "Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025 về Quy chế đào tạo trình độ đại học (điều kiện xét tốt nghiệp, xếp loại và cấp phát văn bằng) của Trường ĐH Hải Phòng"
    if category == "Học bổng & hỗ trợ":
        return prefix + "Quy định xét, cấp học bổng khuyến khích học tập, miễn giảm học phí và trợ cấp xã hội của Phòng Chính trị – Công tác sinh viên ĐHHP"
    return prefix + "Văn bản quy định / thông báo chính thức hiện hành của Trường Đại học Hải Phòng"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    raw_items = json.loads(SURVEY_500_PATH.read_text(encoding="utf-8"))
    assert len(raw_items) == 500, f"Expected 500 survey questions, found {len(raw_items)}"

    # 1. Build Library 1 — Demand Library (Questions ONLY, strict provenance)
    questions_lib1: list[dict] = []
    prov_counts = collections.Counter()
    prov_posts = collections.Counter()
    cat_summary: dict[str, dict] = {}

    email_re = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    phone_re = re.compile(r"\b0\d{9}\b")

    for idx, item in enumerate(raw_items, 1):
        qid = f"Q{idx:04d}"
        prov = item["provenance"]
        freq = int(item.get("frequency", 0))
        if prov != "dhhp_real":
            assert freq == 0, f"Non-HPU item {qid} ({prov}) must have frequency=0, got {freq}"
        row = {
            "question_id": qid,
            "category": item["category"],
            "canonical_question": item["canonical_question"],
            "frequency": freq,
            "provenance": prov,
            "first_seen": item.get("first_seen"),
            "last_seen": item.get("last_seen"),
            "source_links": list(item.get("source_links") or []),
            "comment_sources": list(item.get("comment_sources") or []),
            "comment_count_max": item.get("comment_count_max"),
            "external_sources": list(item.get("external_sources") or []),
            "external_source_type": item.get("external_source_type"),
            "generated_basis": item.get("generated_basis"),
        }
        serialized = json.dumps(row, ensure_ascii=False)
        assert not email_re.search(serialized) and not phone_re.search(serialized), f"PII detected in {qid}"
        assert "answer" not in row, "Library 1 must never contain answers"

        questions_lib1.append(row)
        prov_counts[prov] += 1
        prov_posts[prov] += freq
        cb = cat_summary.setdefault(item["category"], {
            "category": item["category"],
            "total_questions": 0,
            "dhhp_real_questions": 0,
            "other_university_real_questions": 0,
            "synthetic_questions": 0,
            "dhhp_real_posts": 0,
        })
        cb["total_questions"] += 1
        cb[f"{prov}_questions"] += 1
        if prov == "dhhp_real":
            cb["dhhp_real_posts"] += freq

    assert prov_counts == {"dhhp_real": 314, "other_university_real": 71, "synthetic": 115}
    assert prov_posts["dhhp_real"] == 832
    assert prov_posts["other_university_real"] == 0 and prov_posts["synthetic"] == 0

    library_1_payload = {
        "schema_version": "1.0",
        "library_name": "Thư viện 1 — Nhu cầu câu hỏi sinh viên (Demand Library)",
        "contains_answers": False,
        "source_description": (
            "Quét toàn bộ lịch sử nhóm Facebook công khai sinhvien.dhhp (~49.000 thành viên, 2019-02-18 → 2026-12-15, "
            "832 bài hỏi thật ĐHHP quy về 314 câu hỏi chuẩn dhhp_real), kết hợp 71 câu hỏi FAQ công khai từ các trường đại học khác "
            "(other_university_real, frequency=0) và 115 câu hỏi tổng hợp mở rộng góc hỏi (synthetic, frequency=0)."
        ),
        "privacy_policy": (
            "Giữ nguyên liên kết công khai (permalink) tới bài đăng gốc trên nhóm Facebook sinhvien.dhhp để phục vụ truy vết nguồn; "
            "không trích xuất hay lưu họ tên, tên tài khoản, mã sinh viên, CCCD, số điện thoại hoặc email cá nhân vào các trường dữ liệu. "
            "Lưu ý trung thực về ranh giới riêng tư: permalink là liên kết dẫn tới bài đăng gốc công khai (nơi người truy cập Facebook vẫn có thể thấy tài khoản đăng bài nếu bài chưa xóa), "
            "do đó dự án không tuyên bố '0 PII' tuyệt đối mà áp dụng chính sách tối thiểu hóa trường dữ liệu định danh và gỡ liên kết khi có yêu cầu."
        ),
        "provenance_summary": {
            "total_canonical_questions": 500,
            "dhhp_real": {"questions": 314, "hpu_posts": 832},
            "other_university_real": {"questions": 71, "hpu_posts": 0},
            "synthetic": {"questions": 115, "hpu_posts": 0},
        },
        "by_category": sorted(cat_summary.values(), key=lambda x: (-x["dhhp_real_posts"], x["category"])),
        "questions": questions_lib1,
    }
    OUT_LIB1.write_text(json.dumps(library_1_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Build Library 2 — Grounding Library (Tier A Official Regulations + Tier B Compiled Official Q&A)
    tmp_dir = Path(tempfile.mkdtemp(prefix="hocvu-libbuild-"))
    os.environ.update({
        "HV_DATA_DIR": str(tmp_dir),
        "HV_STORAGE_BACKEND": "local",
        "HV_LLM": "local",
        "HV_SEMANTIC": "0",
    })
    from core.official_corpus import build_official_corpus
    from core.engine import HocVuEngine
    from core.knowledge_library import KnowledgeLibrary
    from core.searcher import HybridSearcher
    from core.settings import AppConfig
    from core.splitter import split_regulation

    config = AppConfig(semantic_enabled=False, include_official_corpus=True, include_mock_corpus=False)
    corpus = build_official_corpus()
    tier_a_regulations = []
    for reg in corpus:
        active = reg.valid_until is None or reg.valid_until >= VERIFIED_DATE
        tier_a_regulations.append({
            "rid": reg.rid,
            "title": reg.title,
            "category": reg.category,
            "version": reg.version,
            "issuer": reg.issuer,
            "issued_date": reg.valid_from,
            "valid_from": reg.valid_from,
            "valid_until": reg.valid_until,
            "status": "active" if active else "expired",
            "is_mock": False,
            "source_authenticity_label": "OFFICIAL",
            "articles": [art.to_dict() for art in reg.articles],
        })

    from core.nlp import fold_vi
    tier_b_entries = build_tier_b_entries()
    for ent in tier_b_entries:
        canonical_q = ent.get("canonical_target", "")
        match_qs = list(ent.get("match_questions") or [])
        ent["folded_questions"] = [fold_vi(q) for q in [canonical_q, *match_qs] if q]
        ent["folded_text"] = fold_vi(
            f"{ent.get('entry_id', '')} {canonical_q} {' '.join(match_qs)} "
            f"{ent.get('source_title', '')} {ent.get('statutory_clause', '')} {ent.get('answer', '')}"
        )
    library_2_payload = {
        "schema_version": "1.0",
        "library_name": "Thư viện 2 — Căn cứ trả lời (Grounding Library: Tầng A Văn bản chính thức ĐHHP + Tầng B Câu hỏi thực tế đã kiểm chứng)",
        "generated_date": VERIFIED_DATE,
        "confidence_tiers_definition": {
            "A": "Văn bản pháp quy / quy định / thông báo chính thức có Điều, Mục cụ thể của Trường Đại học Hải Phòng.",
            "B": "Thông báo, đề án, hướng dẫn chính thức công khai của Trường Đại học Hải Phòng (trình bày rõ 'Theo thông báo X ngày Y...').",
            "C": "Câu trả lời cộng đồng chưa kiểm chứng chính thức — Engine chặn không dùng để trả lời trực tiếp.",
        },
        "tier_a_regulations": tier_a_regulations,
        "tier_b_compiled_answers": tier_b_entries,
    }
    OUT_LIB2.write_text(json.dumps(library_2_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. Build Bridge — Question <-> Grounding Mapping Table (500 rows) + Seed Authoring Queue
    chunks = [
        chunk
        for reg in corpus
        for chunk in split_regulation(reg, config.max_chunk_chars, config.overlap_sents)
    ]
    searcher = HybridSearcher(config)
    searcher.build(chunks)
    tier_a_only_engine = HocVuEngine(config, searcher, enable_tier_b=False)

    # Temporarily initialize KnowledgeLibrary with Library 1 + Library 2 to match Tier B deterministically
    OUT_BRIDGE.write_text(json.dumps({"mappings": []}, ensure_ascii=False), encoding="utf-8")
    kb = KnowledgeLibrary(library_1_path=OUT_LIB1, library_2_path=OUT_LIB2, bridge_path=OUT_BRIDGE)

    # Keep one SQLite WAL read handle open during the 500-query loop so Windows NTFS does not churn -wal/-shm files
    keepalive_conn = tier_a_only_engine.session._connect()
    mappings: list[dict] = []
    for q_row in questions_lib1:
        qid = q_row["question_id"]
        q_text = q_row["canonical_question"]
        cat = q_row["category"]
        prov = q_row["provenance"]
        freq = q_row["frequency"]

        tb_res = kb.match_tier_b(q_text, ref_date=VERIFIED_DATE)
        ta_resp = tier_a_only_engine.ask(
            q_text, session_id=f"bridge-{qid}", ref_date=VERIFIED_DATE, use_context=False, record_session=False,
        )
        ta_cites = [
            {
                "rid": ref.rid,
                "reg_title": ref.reg_title,
                "aid": ref.aid,
                "clauses": list(ref.clause_ids),
                "is_mock": bool(getattr(ref, "is_mock", False)),
            }
            for ref in (ta_resp.references if not ta_resp.refused else [])
        ]

        tb_ids = [tb_res.entry.entry_id] if tb_res.entry is not None else []
        if tb_res.outcome == "matched" and tb_res.entry is not None:
            status = "grounded_tier_b"
            conf_tier = tb_res.entry.confidence_tier
            is_mock_grounding = False
            verified_d = tb_res.entry.verified_date
            review_dl = tb_res.entry.review_deadline
            valid_u = tb_res.entry.valid_until
            src_url = tb_res.entry.source_url
            src_urls = list(tb_res.entry.source_urls or ([src_url] if src_url else []))
            src_title = tb_res.entry.source_title
            needed_doc = ""
        elif tb_res.outcome == "expired" and tb_res.entry is not None:
            status = "qua_han_ra_soat"
            conf_tier = "UNVERIFIED_EXPIRED"
            is_mock_grounding = False
            verified_d = tb_res.entry.verified_date
            review_dl = tb_res.entry.review_deadline
            valid_u = tb_res.entry.valid_until
            src_url = tb_res.entry.source_url
            src_urls = list(tb_res.entry.source_urls or ([src_url] if src_url else []))
            src_title = tb_res.entry.source_title
            eff_exp = tb_res.entry.effective_expiry_date() or tb_res.entry.review_deadline
            needed_doc = f"Cần cập nhật thông báo mới thay thế nguồn đã hết hạn ({eff_exp}): {tb_res.entry.source_title}"
        elif tb_res.outcome == "blocked_tier_c" and tb_res.entry is not None:
            status = "unverified_tier_c"
            conf_tier = "C"
            is_mock_grounding = False
            verified_d = tb_res.entry.verified_date
            review_dl = tb_res.entry.review_deadline
            valid_u = tb_res.entry.valid_until
            src_url = tb_res.entry.source_url
            src_urls = list(tb_res.entry.source_urls or ([src_url] if src_url else []))
            src_title = tb_res.entry.source_title
            needed_doc = infer_needed_document(cat, q_text, is_mock_only=False)
        elif ta_cites:
            ta_is_mock = all(bool(c.get("is_mock", False)) for c in ta_cites)
            status = "grounded_tier_a_mock" if ta_is_mock else "grounded_tier_a"
            conf_tier = "MOCK" if ta_is_mock else "A"
            is_mock_grounding = ta_is_mock
            verified_d = None if ta_is_mock else "2026-12-24"
            review_dl = None if ta_is_mock else "2027-08-31"
            valid_u = None
            src_url = None if ta_is_mock else "https://dhhp.edu.vn/"
            src_urls = [] if ta_is_mock else ["https://dhhp.edu.vn/"]
            src_title = (
                f"[MOCK] {ta_cites[0]['reg_title']} ({ta_cites[0]['rid']})"
                if ta_is_mock
                else f"{ta_cites[0]['reg_title']} ({ta_cites[0]['rid']})"
            )
            needed_doc = infer_needed_document(cat, q_text, is_mock_only=True) if ta_is_mock else ""
        else:
            status = "chua_co_du_lieu"
            conf_tier = None
            is_mock_grounding = False
            verified_d = None
            review_dl = None
            valid_u = None
            src_url = None
            src_urls = []
            src_title = None
            needed_doc = infer_needed_document(cat, q_text, is_mock_only=False)

        mappings.append({
            "question_id": qid,
            "category": cat,
            "canonical_question": q_text,
            "provenance": prov,
            "frequency": freq,
            "status": status,
            "confidence_tier": conf_tier,
            "is_mock_grounding": is_mock_grounding,
            "tier_b_entry_ids": tb_ids,
            "tier_a_citations": ta_cites,
            "source_title": src_title,
            "source_url": src_url,
            "source_urls": src_urls,
            "verified_date": verified_d,
            "review_deadline": review_dl,
            "valid_until": valid_u,
            "needed_document": needed_doc,
            "last_seen": q_row["last_seen"],
            "source_links": q_row["source_links"],
        })

    keepalive_conn.close()
    bridge_payload = {
        "schema_version": "1.0",
        "bridge_name": "Cầu nối — Bảng ánh xạ Câu hỏi (Thư viện 1) ↔ Căn cứ (Thư viện 2)",
        "ref_date": VERIFIED_DATE,
        "engine_config": {
            "retrieval": "BM25 + Answer-Relevance Confidence Gate (HV_SEMANTIC=0, HV_LLM=local)",
            "two_tier_flow": "Tier B (verified official A/B, active review_deadline) -> Tier A (regulation clauses, MOCK labeled) -> Honest refusal + Authoring Queue",
        },
        "mappings": mappings,
    }
    OUT_BRIDGE.write_text(json.dumps(bridge_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Reload full KnowledgeLibrary to attach coverage summary & ranked authoring queue
    kb_full = KnowledgeLibrary(library_1_path=OUT_LIB1, library_2_path=OUT_LIB2, bridge_path=OUT_BRIDGE)
    summary = kb_full.coverage_summary(ref_date=VERIFIED_DATE)
    bridge_payload["coverage_summary"] = summary
    OUT_BRIDGE.write_text(json.dumps(bridge_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    queue_payload = kb_full.authoring_queue(ref_date=VERIFIED_DATE, include_mock_only=True)
    OUT_QUEUE.write_text(json.dumps(queue_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== Dual-Library + Bridge Build Complete ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Authoring queue items: {queue_payload['total_queue_items']} (dhhp_real ungrounded: {queue_payload['dhhp_real_ungrounded_questions']} questions / {queue_payload['dhhp_real_ungrounded_posts']} posts)")


if __name__ == "__main__":
    main()
