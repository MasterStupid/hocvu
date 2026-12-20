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
            ],
            "required_anchor_groups": [
                ["quy đổi", "điểm ưu tiên", "ưu tiên khu vực", "điểm trúng tuyển được tính"],
                ["học bạ", "điểm chuẩn", "khu vực", "thang điểm 30"],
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
                "Theo Thông báo tổ chức học lại, học cải thiện điểm Học kỳ I năm học 2026–2027 ngày 12/09/2026 (bài đăng 75979), "
                "Thông báo Thời khóa biểu và kế hoạch đăng ký học bổ sung học kỳ phụ ngày 24/06/2026 (bài đăng 73769, căn cứ Thông báo số 1748/TB-ĐHHP ngày 14/05/2026) "
                "và chuyên mục Thời khóa biểu của Trường Đại học Hải Phòng: "
                "(1) Xem lịch học sau khi đăng ký học phần: sinh viên đăng nhập Cổng thông tin sinh viên eHPUni tại địa chỉ https://sv.dhhp.edu.vn để kiểm tra thời khóa biểu cá nhân, "
                "đồng thời theo dõi văn bản Thời khóa biểu chính thức từng khóa/đợt học do Phòng Quản lý đào tạo ban hành tại chuyên mục Đào tạo - Khảo thí → Thời khóa biểu (https://dhhp.edu.vn/category/details/8). "
                "(2) Về đợt đăng ký học lại, học cải thiện điểm và học kỳ phụ: Phòng Quản lý đào tạo mở cổng đăng ký trực tuyến trên https://sv.dhhp.edu.vn theo thông báo kế hoạch từng học kỳ chính và học kỳ phụ "
                "(quy trình gồm: Khoa chuyên môn tổng hợp nhu cầu học phần → Phòng Quản lý đào tạo mở lớp và lập thời khóa biểu dự kiến → Sinh viên đăng ký trực tuyến trên Cổng eHPUni đúng khung ngày thông báo, "
                "ví dụ đợt học kỳ phụ 2025–2026 đăng ký trên eHPUni từ 08/06/2026 đến 21/06/2026 và bổ sung ngày 24/06/2026; đợt học lại/cải thiện HK I 2026–2027 cho SV từ K24 trở về trước đăng ký trên eHPUni từ 23/09/2026 đến 30/09/2026)."
            ),
            "confidence_tier": "B",
            "source_title": "Thông báo tổ chức học lại, cải thiện điểm HK I 2026-2027 ngày 12/09/2026 (75979), Thông báo học kỳ phụ ngày 24/06/2026 (73769) & Chuyên mục Thời khóa biểu / Cổng eHPUni — Trường Đại học Hải Phòng",
            "source_url": "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html",
            "source_urls": [
                "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html",
                "https://dhhp.edu.vn/post/p-73769.html",
                "https://dhhp.edu.vn/category/details/8",
                "https://sv.dhhp.edu.vn",
            ],
            "sources": [
                {"title": "Thông báo tổ chức học lại, học cải thiện điểm HK I năm học 2026-2027 ngày 12/09/2026 (bài đăng 75979)", "url": "https://dhhp.edu.vn/post/to-chuc-hoc-lai-hoc-cai-thien-diem-cho-sinh-vien-dai-hoc-chinh-quy-tu-khoa-24-tro-ve-truoc-hoc-ky-i-nam-hoc-2026-2027-75979.html", "published_date": "2026-09-12"},
                {"title": "Thông báo Thời khóa biểu và kế hoạch đăng ký học bổ sung học kỳ phụ ngày 24/06/2026 (bài đăng 73769)", "url": "https://dhhp.edu.vn/post/p-73769.html", "published_date": "2026-06-24"},
                {"title": "Chuyên mục Đào tạo - Khảo thí → Thời khóa biểu — Cổng ĐHHP", "url": "https://dhhp.edu.vn/category/details/8", "published_date": "2026-09-05"},
                {"title": "Cổng thông tin sinh viên trực tuyến eHPUni — ĐHHP", "url": "https://sv.dhhp.edu.vn", "published_date": "2026-09-12"},
            ],
            "source_published_date": "2026-09-12",
            "valid_from": "2026-06-24",
            "valid_until": "2027-01-31",
            "verified_date": VERIFIED_DATE,
            "review_deadline": "2027-01-31",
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
            ],
            "required_anchor_groups": [
                ["điểm f"],
                ["học lại", "bắt buộc"],
            ],
            "forbidden_terms": ["điểm d", "học phí"],
            "answer": (
                "Căn cứ Điều 9 và Điều 10 Quy chế đào tạo trình độ đại học ban hành kèm theo Thông tư số 08/2021/TT-BGDĐT ngày 18/03/2021 của Bộ Giáo dục và Đào tạo "
                "(được Trường Đại học Hải Phòng triển khai tại Văn bản hợp nhất số 5205/VBHN-ĐHHP ngày 30/12/2025 và các thông báo tổ chức học lại trên Cổng eHPUni https://sv.dhhp.edu.vn): "
                "Học phần bị điểm F là học phần không đạt và không được tính tích lũy tín chỉ. Sinh viên BẮT BUỘC phải đăng ký học lại đối với học phần bắt buộc bị điểm F "
                "cho đến khi đạt điểm tích lũy theo quy định; đối với học phần tự chọn bị điểm F, sinh viên phải đăng ký học lại học phần đó hoặc đổi sang học một học phần tự chọn khác tương đương theo quy định của chương trình đào tạo."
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

    # 2. Build Library 2 — Grounding Library (Tier A Regulations [MOCK] + Tier B Compiled Official Q&A)
    tmp_dir = Path(tempfile.mkdtemp(prefix="hocvu-libbuild-"))
    os.environ.update({
        "HV_DATA_DIR": str(tmp_dir),
        "HV_STORAGE_BACKEND": "local",
        "HV_LLM": "local",
        "HV_SEMANTIC": "0",
    })
    from core.corpus import build_corpus
    from core.engine import HocVuEngine
    from core.knowledge_library import KnowledgeLibrary
    from core.searcher import HybridSearcher
    from core.settings import AppConfig
    from core.splitter import split_regulation

    config = AppConfig(semantic_enabled=False)
    corpus = build_corpus(seed=config.seed)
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
            "is_mock": True,
            "source_authenticity_label": "MOCK",
            "mock_disclaimer": (
                "Văn bản quy chế mô phỏng [MOCK] tự biên soạn để kiểm thử kiến trúc RAG theo Điều/Khoản — "
                "không phải quy chế pháp lý thật của Trường ĐH Hải Phòng; chờ thay thế bằng văn bản chính thức."
            ),
            "articles": [art.to_dict() for art in reg.articles],
        })

    tier_b_entries = build_tier_b_entries()
    library_2_payload = {
        "schema_version": "1.0",
        "library_name": "Thư viện 2 — Căn cứ trả lời (Grounding Library: Tầng A Quy định + Tầng B Câu hỏi thực tế đã biên soạn)",
        "generated_date": VERIFIED_DATE,
        "confidence_tiers_definition": {
            "A": "Văn bản pháp quy / quy chế chính thức có Điều, Khoản cụ thể.",
            "B": "Thông báo, đề án, hướng dẫn chính thức công khai của Trường Đại học Hải Phòng (trình bày rõ 'Theo thông báo X ngày Y...').",
            "C": "Câu trả lời cộng đồng chưa kiểm chứng chính thức — Engine chặn không dùng để trả lời trực tiếp.",
            "MOCK": "Văn bản quy chế mô phỏng [MOCK] ở Tầng A phục vụ kiểm thử kiến trúc, luôn gắn nhãn [MOCK] ở mọi nơi xuất hiện.",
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
                "is_mock": True,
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
            status = "grounded_tier_a_mock"
            conf_tier = "MOCK"
            is_mock_grounding = True
            verified_d = None
            review_dl = None
            valid_u = None
            src_url = None
            src_urls = []
            src_title = f"[MOCK] {ta_cites[0]['reg_title']} ({ta_cites[0]['rid']})"
            needed_doc = infer_needed_document(cat, q_text, is_mock_only=True)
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
