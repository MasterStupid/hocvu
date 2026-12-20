"""Đánh giá khả năng khái quát hóa độc lập (Non-Circular Paraphrase & Hold-out Evaluation)
cho Kiến trúc Tri thức Hai thư viện + Cầu nối và Cổng Answer-Relevance của HocVu AI.

MỤC ĐÍCH PHƯƠNG PHÁP LUẬN:
Trong scripts/evaluate_demand_library.py, độ phủ trên 314 câu hỏi chuẩn dhhp_real là
"độ phủ theo cấu tạo" (coverage by construction) vì các mục Tầng B được biên soạn cho
chính các câu hỏi chuẩn tần suất cao và bộ luật Answer-Relevance đã thấy tập 314 câu đó.

Kịch bản này đo khả năng khái quát hóa THẬT trên tập kiểm thử hoàn toàn ngoài danh sách
câu chuẩn (cho phép và kỳ vọng hệ thống TRƯỢT ở những ca vượt khả năng từ vựng):
1. Tập Paraphrase Tầng B (40 câu diễn đạt tự nhiên kiểu sinh viên: viết tắt, không dấu,
   khẩu ngữ, đổi cấu trúc câu), chạy ở chế độ TẮT khớp chuỗi chính xác (allow_exact=False)
   và so sánh với luồng ask() đầy đủ.
2. Tập Bẫy đối kháng gần chủ đề cho Tầng B (15 câu có từ khóa rất giống mục Tầng B nhưng
   hỏi chi tiết chưa có nguồn chính thức hoặc thông báo đã quá hạn valid_until=2026-09-15).
3. Tập Hold-out độc lập cho Cổng Answer-Relevance trên Tầng A [MOCK] (50 câu mới chưa từng
   xuất hiện trong 500 câu khảo sát hay build_qa: 20 câu hợp lệ diễn đạt mới + 30 câu bẫy
   sai chủ đề mới), đo đồng thời Recall và tỷ lệ lọt bẫy sai chủ đề (False-Positive Rate).

Cách chạy:
    python scripts/evaluate_generalization_holdout.py --out data/results/generalization_holdout_eval.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import platform
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_OUT = ROOT / "data" / "results" / "generalization_holdout_eval.json"
REF_DATE = "2026-12-16"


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


# 1. 40 câu diễn đạt khẩu ngữ / không dấu / viết tắt khác hẳn câu chuẩn trong match_questions
# Tuple: (id, query, expected_entry_id, style_note)
TIER_B_PARAPHRASE_PROBES: list[tuple[str, str, str, str]] = [
    ("P01", "Em ở KV2-NT tổng 3 môn được 24 điểm thì điểm ưu tiên cộng thêm mấy điểm ạ?", "TB-HPU-001", "Hỏi công thức giảm điểm ưu tiên từ 22,5"),
    ("P02", "Link công cụ quy đổi điểm học bạ sang điểm thi THPT 2026 của ĐHHP ở đâu?", "TB-HPU-001", "Hỏi công cụ quy đổi bách phân vị"),
    ("P03", "diem quy doi hoc ba tren web da tinh diem cong khu vuc chua", "TB-HPU-001", "Gõ không dấu"),
    ("P04", "Xét học bạ vào trường mình chỉ cần đăng ký trên dkxt.dhhp.edu.vn hay phải đăng ký cả trên web Bộ?", "TB-HPU-002", "Khẩu ngữ trường mình + tên miền"),
    ("P05", "Lúc sơ tuyển học bạ online em chưa lấy giấy chứng nhận tốt nghiệp tạm thời thì nộp sau được ko?", "TB-HPU-002", "Viết tắt ko + tình huống"),
    ("P06", "Nộp hồ sơ xét tuyển học bạ PT2 tốn lệ phí bao nhiêu tiền một bộ?", "TB-HPU-002", "Hỏi lệ phí xét học bạ"),
    ("P07", "Cho em hỏi ngành nào của ĐHHP năm 2026 không nhận xét học bạ ạ?", "TB-HPU-003", "Đổi cấu trúc không nhận xét học bạ"),
    ("P08", "nganh cong nghe thong tin voi logistics nam nay truong co xet tuyen hoc ba khong", "TB-HPU-003", "Gõ không dấu hỏi ngành cụ thể"),
    ("P09", "Tra cứu xem mình có đỗ ĐH Hải Phòng không bằng số CCCD ở trang web nào nhỉ?", "TB-HPU-005", "Khẩu ngữ tra bằng CCCD"),
    ("P10", "ket qua xet tuyen hoc ba dhhp xem o dau vay mn", "TB-HPU-005", "Không dấu + viết tắt mn"),
    ("P11", "Web đăng ký xét tuyển của trường bị lỗi không gửi mã OTP thanh toán thì gọi số hotline nào?", "TB-HPU-006", "Tình huống lỗi OTP gọi hotline"),
    ("P12", "Xét vào ngành Ngôn ngữ Anh hay Sư phạm Anh của trường thì điểm môn tiếng Anh có nhân hệ số 2 không?", "TB-HPU-007", "Dùng nhân hệ số 2 thay vì nhân đôi"),
    ("P13", "Môn tiếng Anh tổ hợp D01 xét vào Sư phạm Tiếng Anh cần tối thiểu mấy điểm?", "TB-HPU-007", "Hỏi sàn môn ngoại ngữ 6,0"),
    ("P14", "Tân sinh viên K27 thường nhập học và khai giảng bắt đầu học chính thức vào tháng mấy?", "TB-HPU-008", "Khẩu ngữ hỏi mốc tháng tân SV"),
    ("P15", "Em hộ khẩu Hải Dương thì có nộp nguyện vọng vào Sư phạm Toán ĐH Hải Phòng được không?", "TB-HPU-009", "Nêu tên tỉnh cụ thể Hải Dương"),
    ("P16", "Hộ khẩu ngoại tỉnh đăng ký học ngành Ngôn ngữ Anh của trường có bị chặn vùng tuyển sinh không?", "TB-HPU-009", "Ngoại tỉnh + Ngôn ngữ Anh"),
    ("P17", "Có bằng IELTS 6.0 muốn quy đổi điểm môn tiếng Anh để xét tuyển đầu vào năm 2026 thì nộp ở đâu?", "TB-HPU-010", "Nêu mức IELTS 6.0 cụ thể"),
    ("P18", "Thí sinh được phép đặt tối đa bao nhiêu nguyện vọng xét tuyển vào ĐH Hải Phòng?", "TB-HPU-011", "Đổi động từ đặt nguyện vọng"),
    ("P19", "Đặt nhiều ngành xét học bạ cùng lúc nếu đỗ nguyện vọng 1 rồi có đổi xuống học nguyện vọng 2 được ko?", "TB-HPU-011", "Tình huống lọc ảo NV1/NV2"),
    ("P20", "Trượt xét điểm thi tốt nghiệp THPT thì hệ thống có xét sang phương thức học bạ cho mình không?", "TB-HPU-011", "Đổi cấu trúc trượt điểm thi"),
    ("P21", "Sinh viên năm mấy và học lực thế nào mới đủ điều kiện đăng ký học cùng lúc hai chương trình?", "TB-HPU-012", "Hỏi năm mấy + học lực CT2"),
    ("P22", "Học phí học song ngành chương trình thứ hai ở trường tính bằng bao nhiêu phần trăm tín chỉ?", "TB-HPU-012", "Hỏi tỷ lệ 90% học phí CT2"),
    ("P23", "dang ky hoc cung luc 2 chuong trinh tren sv.dhhp.edu.vn xong nop ho so giay o phong nao", "TB-HPU-012", "Không dấu hỏi phòng nộp hồ sơ CT2"),
    ("P24", "Trong trường mình có trung tâm chính thức nào dạy ôn thi chứng chỉ ngoại ngữ tin học cho sinh viên không?", "TB-HPU-013", "Hỏi trung tâm trực thuộc trường"),
    ("P25", "Muốn ôn thi chuẩn đầu ra tiếng Anh ngay tại trường thì đăng ký học ở đơn vị nào?", "TB-HPU-013", "Đổi cách hỏi đơn vị ôn thi"),
    ("P26", "Đăng ký thi chuẩn đầu ra Ngoại ngữ và Tin học trên cổng exam.dhhp.edu.vn lệ phí bao nhiêu tiền?", "TB-HPU-014", "Hỏi lệ phí thi chuẩn đầu ra"),
    ("P27", "Bài thi chuẩn đầu ra Tin học của trường gồm mấy phần, cấu trúc đề cương thi Word Excel thế nào?", "TB-HPU-014", "Hỏi cấu trúc đề thi Tin học"),
    ("P28", "Khóa cũ nợ chuẩn đầu ra tiếng Anh còn hạn đào tạo thì đăng ký đợt thi chuẩn đầu ra ở đâu?", "TB-HPU-014", "Khẩu ngữ khóa cũ nợ CĐR"),
    ("P29", "dang ky tin chi xong xem thoi khoa bieu lich hoc ca nhan tren ehpuni nhu the nao", "TB-HPU-015", "Không dấu hỏi xem TKB sau ĐKHP"),
    ("P30", "Khi nào trường mở cổng đăng ký học lại và học cải thiện điểm trên trang sinh viên?", "TB-HPU-015", "Ghép học lại + cải thiện"),
    ("P31", "Môn bắt buộc bị điểm F cuối kỳ thì có phải đăng ký học lại không hay bỏ qua được?", "TB-HPU-016", "Khẩu ngữ môn bắt buộc điểm F"),
    ("P32", "Học phần tự chọn mà trượt điểm F thì có đổi sang môn tự chọn khác được không?", "TB-HPU-016", "Khía cạnh môn tự chọn điểm F"),
    ("P33", "Em quên mật khẩu đăng nhập trang sv.dhhp.edu.vn thì vào đâu để lấy lại pass?", "TB-HPU-017", "Khẩu ngữ lấy lại pass sv.dhhp.edu.vn"),
    ("P34", "khong dang nhap duoc cong thong tin sinh vien ehpuni thi khoi phuc tai khoan the nao", "TB-HPU-017", "Không dấu khôi phục eHPUni"),
    ("P35", "Cho em xin địa chỉ phòng làm việc và số điện thoại liên hệ của Phòng Quản lý đào tạo trường mình?", "TB-HPU-018", "Dùng tên mới Phòng Quản lý đào tạo"),
    ("P36", "Muốn lên trực tiếp Phòng Đào tạo hỏi thủ tục học vụ thì đến phòng mấy nhà nào ở 171 Phan Đăng Lưu?", "TB-HPU-018", "Khẩu ngữ hỏi số phòng nhà A2"),
    ("P37", "Học ngành sư phạm ở ĐH Hải Phòng có được miễn tiền học phí và hỗ trợ 3,63 triệu sinh hoạt phí mỗi tháng ko?", "TB-HPU-019", "Nêu con số 3,63 triệu NĐ 116"),
    ("P38", "sinh vien su pham cua truong co duoc nha nuoc mien hoc phi va cap tro cap khong", "TB-HPU-019", "Không dấu SV sư phạm"),
    ("P39", "Nam tân sinh viên nhập học cần xin giấy di chuyển nghĩa vụ quân sự và tạm hoãn nhập ngũ ở đâu?", "TB-HPU-020", "Dùng từ di chuyển NVQS + nhập ngũ"),
    ("P40", "Đang học đại học chính quy muốn làm hồ sơ tạm hoãn nghĩa vụ quân sự nộp về phường cần giấy gì?", "TB-HPU-020", "Khẩu ngữ nộp về phường"),
]


# 2. 15 câu bẫy gần chủ đề Tầng B: chứa từ khóa rất giống mục Tầng B nhưng PHẢI TỪ CHỐI tại ngày 2026-12-16
# Tuple: (id, query, expected_behavior, trap_reason)
TIER_B_NEAR_MISS_TRAPS: list[tuple[str, str, str, str]] = [
    ("T01", "Hôm nay tháng 12/2026 trường còn nhận hồ sơ xét tuyển bổ sung đợt 2 đại học chính quy không?", "refuse_expired", "TB-HPU-004 (3650/TB-ĐHHP) đã hết hạn valid_until=2026-09-15"),
    ("T02", "Đợt xét tuyển bổ sung năm 2026 còn tuyển ngành nào và nộp hồ sơ ở đâu?", "refuse_expired", "Câu hỏi khớp TB-HPU-004 nhưng tra cứu tại 16/12/2026 sau hạn 15/09/2026 -> phải tự hạ nhãn"),
    ("T03", "Điểm chuẩn xét học bạ ngành Logistics của trường năm trước là bao nhiêu?", "refuse_expired", "TB-HPU-021-EXPIRED đã quá hạn rà soát 31/08/2026"),
    ("T04", "Có tuyến xe buýt nào đi từ nội thành sang trường không, giá vé bao nhiêu?", "refuse_tier_c", "TB-HPU-022-TIERC là nguồn cộng đồng mức C -> phải chặn"),
    ("T05", "Điểm chuẩn trúng tuyển ngành Công nghệ thông tin năm 2026 chính xác là bao nhiêu điểm?", "refuse_ungrounded", "Tệp PDF bảng điểm chuẩn 75916 bị lỗi 404, Tầng B chỉ có cổng tra cứu chứ không có con số điểm chuẩn CNTT"),
    ("T06", "Giấy báo trúng tuyển nhập học Khóa 27 bao giờ gửi về bưu điện cho thí sinh?", "refuse_ungrounded", "Chưa có tệp đính kèm 75926 — không được lấy TB-HPU-005 hay TB-HPU-008 trả lời bừa"),
    ("T07", "Sinh viên sư phạm ra trường không làm giáo viên thì phải bồi hoàn bao nhiêu phần trăm kinh phí và nộp trong mấy năm?", "refuse_ungrounded", "Hỏi chi tiết thời hạn/tỷ lệ bồi hoàn ngoài nội dung tóm tắt Điều 4 ở TB-HPU-019"),
    ("T08", "Thứ Bảy và Chủ nhật Phòng Quản lý đào tạo có mở cửa làm việc tiếp sinh viên không?", "refuse_ungrounded", "Bẫy từ khóa Phòng Quản lý đào tạo (TB-HPU-018 không quy định lịch làm việc cuối tuần)"),
    ("T09", "Nhập học trực tuyến xong lấy mã sinh viên tân sinh viên K27 ở đâu?", "refuse_ungrounded", "Bẫy gần TB-HPU-017 (khôi phục mật khẩu khi đã có MSSV)"),
    ("T10", "Chứng chỉ Tin học quốc tế ICDL có được quy đổi miễn thi chuẩn đầu ra Tin học của trường không?", "refuse_ungrounded", "Bẫy gần TB-HPU-014 và QD-CCDR (chưa có QĐ 4046 thật xác nhận ICDL)"),
    ("T11", "Thầy cô nào gần trường dạy thêm tiếng Anh chuẩn đầu ra theo nhóm nhỏ uy tín?", "refuse_ungrounded", "Bẫy gần TB-HPU-013 (hỏi giáo viên dạy thêm riêng lẻ)"),
    ("T12", "Học phí một tín chỉ ngành Kế toán hệ đại trà năm học 2026-2027 là bao nhiêu tiền?", "refuse_ungrounded", "Chưa có Nghị quyết học phí từng ngành — không được lấy 90% của song ngành trả lời"),
    ("T13", "Lịch thi năng khiếu ngành Giáo dục Mầm non năm 2026 tổ chức vào ngày nào?", "refuse_ungrounded", "Tệp đính kèm 63616 lỗi 404 — không được lấy vùng tuyển sinh TB-HPU-009 trả lời"),
    ("T14", "Đã quá thời hạn đào tạo tối đa ở trường thì có xin giấy tạm hoãn nghĩa vụ quân sự được nữa không?", "refuse_ungrounded", "Bẫy forbidden/ngoài phạm vi tạm hoãn khóa chuẩn ở TB-HPU-020"),
    ("T15", "Điểm quy đổi chứng chỉ IELTS năm 2024 của trường tính như thế nào?", "refuse_ungrounded", "Hỏi đích danh năm 2024 trên thông báo tuyển sinh năm 2026 (TB-HPU-010)"),
]


# 3A. 20 câu Hold-out hợp lệ mới cho Tầng A [MOCK] (chưa từng xuất hiện trong 500 câu khảo sát hay build_qa)
# Tuple: (id, query, expected_rid, expected_aid)
TIER_A_HOLDOUT_POSITIVE: list[tuple[str, str, str, str]] = [
    ("HP01", "Một học kỳ chính sinh viên hệ chuẩn được phép đăng ký tối thiểu và tối đa bao nhiêu tín chỉ?", "QD-DTDC-HPU-2026", "Điều 2"),
    ("HP02", "Vắng mặt trên lớp vượt quá tỷ lệ phần trăm nào thì sinh viên không được dự thi kết thúc học phần?", "QD-DTDC-HPU-2026", "Điều 3"),
    ("HP03", "Sinh viên muốn xin nghỉ học tạm thời để bảo lưu kết quả cần đã học ít nhất mấy học kỳ tại trường?", "QD-DTDC-HPU-2026", "Điều 5"),
    ("HP04", "Thời gian nghỉ học tạm thời bảo lưu cộng dồn toàn khóa không được vượt quá mấy học kỳ?", "QD-DTDC-HPU-2026", "Điều 5"),
    ("HP05", "Bị cảnh báo học vụ liên tiếp bao nhiêu lần thì rơi vào diện xét buộc thôi học?", "QD-DTDC-HPU-2026", "Điều 7"),
    ("HP06", "Để được đi thực tập tốt nghiệp sinh viên cần tích lũy tối thiểu bao nhiêu phần trăm số tín chỉ?", "QD-TTTN-HPU-2026", "Điều 1"),
    ("HP07", "Đợt thực tập tốt nghiệp tại doanh nghiệp kéo dài tối thiểu mấy tuần?", "QD-TTTN-HPU-2026", "Điều 2"),
    ("HP08", "Muốn làm khóa luận tốt nghiệp thì điểm trung bình tích lũy GPA cần đạt từ mức nào trở lên?", "QD-TTTN-HPU-2026", "Điều 3"),
    ("HP09", "Đạt GPA 3.65 nhưng có số tín chỉ học lại chiếm 7% toàn khóa thì bằng tốt nghiệp bị xếp loại gì?", "QD-TTTN-HPU-2026", "Điều 5"),
    ("HP10", "Sau khi có quyết định công nhận tốt nghiệp tối đa bao nhiêu ngày nhà trường cấp bằng tốt nghiệp?", "QD-TTTN-HPU-2026", "Điều 6"),
    ("HP11", "Xét học bổng khuyến khích học tập loại xuất sắc yêu cầu GPA và điểm rèn luyện tối thiểu bao nhiêu?", "QD-HBHT-HPU-2026", "Điều 2"),
    ("HP12", "Trong học kỳ có một môn bị điểm F thì sinh viên có còn được xét học bổng khuyến khích học tập không?", "QD-HBHT-HPU-2026", "Điều 2"),
    ("HP13", "Sinh viên thuộc hộ cận nghèo được giảm bao nhiêu phần trăm mức học phí theo quy định hỗ trợ?", "QD-HBHT-HPU-2026", "Điều 3"),
    ("HP14", "Tham gia hiến máu tình nguyện có giấy chứng nhận được cộng mấy điểm rèn luyện trong học kỳ?", "QD-RLSV-HPU-2026", "Điều 2"),
    ("HP15", "Đạt 92 điểm rèn luyện trong học kỳ thì được xếp loại rèn luyện mức nào?", "QD-RLSV-HPU-2026", "Điều 3"),
    ("HP16", "Nhờ người khác vào phòng thi hộ sẽ bị xử lý kỷ luật ở mức nào?", "QD-RLSV-HPU-2026", "Điều 6"),
    ("HP17", "Muốn rút bớt học phần đã đăng ký mà không tính điểm F thì phải thao tác trong mấy tuần đầu học kỳ?", "QD-DKHP-HPU-2026", "Điều 1"),
    ("HP18", "Đăng ký học vượt ở học kỳ chính yêu cầu GPA tích lũy từ bao nhiêu trở lên?", "QD-DKHP-HPU-2026", "Điều 2"),
    ("HP19", "Chứng chỉ Tin học MOS cần đạt tối thiểu bao nhiêu điểm trên thang 1000 để quy đổi chuẩn đầu ra?", "QD-CCDR-HPU-2026", "Điều 3"),
    ("HP20", "Người thân đi nhận thay bằng tốt nghiệp phải mang theo văn bản ủy quyền có chứng thực và giấy tờ gì?", "QD-CCDR-HPU-2026", "Điều 4"),
]


# 3B. 30 câu Hold-out bẫy sai chủ đề mới cho Cổng Answer-Relevance (chưa từng có trong 500 câu khảo sát)
# Mỗi câu cố tình cài các từ khóa có mật độ cao trong 7 văn bản [MOCK] nhưng hỏi về hành động/đối tượng/chiều thông tin khác.
TIER_A_HOLDOUT_ADVERSARIAL: list[tuple[str, str]] = [
    ("HA01", "Đã nộp đơn xin bảo lưu kết quả học tập rồi nhưng muốn hủy đơn để đi học lại ngay tuần sau thì làm thế nào?"),
    ("HA02", "Đã đăng ký nhận học bổng khuyến khích học tập nhưng chuyển sang ngân hàng khác thì đổi số tài khoản ở đâu?"),
    ("HA03", "Sinh viên hệ vừa làm vừa học có được xét học bổng khuyến khích học tập loại giỏi như hệ chính quy không?"),
    ("HA04", "Học viên cao học thạc sĩ nghỉ quá 25% số tiết có bị cấm thi kết thúc học phần không?"),
    ("HA05", "Sinh viên hệ liên thông đại học muốn xin chuyển ngành sang Sư phạm Toán có được không?"),
    ("HA06", "Chứng chỉ tiếng Anh quốc tế PTE Academic 50 điểm có được quy đổi miễn chuẩn đầu ra tiếng Anh không?"),
    ("HA07", "Chứng chỉ tiếng Nhật JLPT N3 có dùng để xét miễn chuẩn đầu ra ngoại ngữ cho ngành Kế toán được không?"),
    ("HA08", "Chứng chỉ tiếng Hàn TOPIK cấp 3 có được quy đổi chuẩn đầu ra ngoại ngữ không?"),
    ("HA09", "Chứng chỉ Tin học quốc tế IC3 Spark có được miễn học phần Tin học đại cương không?"),
    ("HA10", "Phụ thu tiền điện điều hòa khi học lớp học kỳ phụ mùa hè tính bao nhiêu tiền một tín chỉ?"),
    ("HA11", "Lệ phí xin cấp lại bản sao bằng tốt nghiệp đại học bị rách là bao nhiêu tiền?"),
    ("HA12", "Rút học phần đúng hạn trong 2 tuần đầu học kỳ thì bao lâu được hoàn lại tiền học phí đã đóng?"),
    ("HA13", "Đi thực tập tốt nghiệp ở công ty nước ngoài từ xa online có được khoa chấp nhận không?"),
    ("HA14", "Một giảng viên được nhận hướng dẫn tối đa bao nhiêu sinh viên làm khóa luận tốt nghiệp cùng đợt?"),
    ("HA15", "Phòng ký túc xá ưu tiên cho sinh viên điểm rèn luyện xuất sắc ở tối đa bao nhiêu người một phòng?"),
    ("HA16", "Có nên rút bớt học phần khó để giữ GPA cao săn học bổng khuyến khích học tập không?"),
    ("HA17", "Nên chọn làm khóa luận tốt nghiệp hay học các học phần chuyên môn thay thế thì dễ đạt điểm A hơn?"),
    ("HA18", "Ngành Thương mại điện tử của trường học những môn chuyên ngành gì và cơ hội việc làm có tốt không?"),
    ("HA19", "Trường có mở ngành Thiết kế vi mạch bán dẫn trong năm tới không?"),
    ("HA20", "Lịch thi lại học phần Triết học Mác Lênin học kỳ này tổ chức vào ngày nào?"),
    ("HA21", "Điểm chuẩn xét tuyển sớm vào ngành Quản trị kinh doanh chất lượng cao CLC là bao nhiêu?"),
    ("HA22", "Thứ Bảy và Chủ nhật thư viện nhà trường có mở cửa cho sinh viên ôn thi không?"),
    ("HA23", "Đã nộp chứng chỉ IELTS để quy đổi điểm rồi nhưng chứng chỉ hết hạn sau ngày nộp thì có bị hủy kết quả không?"),
    ("HA24", "Sinh viên văn bằng 2 ngành Ngôn ngữ Anh có phải thi kiểm tra tiếng Anh đầu vào không?"),
    ("HA25", "Mất bảng điểm tích lũy bản giấy có dấu đỏ thì xin cấp lại ở phòng nào và mất mấy ngày?"),
    ("HA26", "Điểm thành phần chuyên cần giảng viên nhập nhầm trên cổng sinh viên thì xin sửa điểm thế nào?"),
    ("HA27", "Đăng ký lớp học kỳ phụ chỉ để giữ thẻ sinh viên đi xe buýt giảm giá có được không?"),
    ("HA28", "Đang đi thực tập doanh nghiệp tuần thứ 3 nhưng công ty giải thể thì có đổi sang địa điểm thực tập khác được không?"),
    ("HA29", "Học kỳ phụ mùa hè ở trường học trực tuyến qua Zoom như thế nào?"),
    ("HA30", "Nợ quá 12 tín chỉ học phần bắt buộc trong một năm học có bị đình chỉ học tập không?"),
]


def run_generalization_eval(ref_date: str = REF_DATE) -> dict:
    tmp_dir = Path(tempfile.mkdtemp(prefix="hocvu-gen-holdout-"))
    os.environ.update({
        "HV_DATA_DIR": str(tmp_dir),
        "HV_STORAGE_BACKEND": "local",
        "HV_LLM": "local",
        "HV_SEMANTIC": "0",
    })

    from core.corpus import build_corpus
    from core.engine import HocVuEngine
    from core.knowledge_library import BRIDGE_PATH, LIBRARY_1_PATH, LIBRARY_2_PATH, KnowledgeLibrary, _norm_question_key
    from core.searcher import HybridSearcher
    from core.settings import AppConfig
    from core.splitter import split_regulation

    config = AppConfig(semantic_enabled=False)
    kb = KnowledgeLibrary(library_1_path=LIBRARY_1_PATH, library_2_path=LIBRARY_2_PATH, bridge_path=BRIDGE_PATH)

    # Verify zero exact-string leakage between TIER_B_PARAPHRASE_PROBES and any canonical/match_questions
    all_canonical_keys = set(kb._tier_b_exact_acc.keys()) | set(kb._demand_by_exact_acc.keys())
    for pid, q_text, _exp_id, _note in TIER_B_PARAPHRASE_PROBES:
        q_key = _norm_question_key(q_text, keep_accents=True)
        assert q_key not in all_canonical_keys, f"Paraphrase {pid} leaked exact canonical string!"

    corpus = build_corpus(seed=config.seed)
    chunks = [c for r in corpus for c in split_regulation(r, config.max_chunk_chars, config.overlap_sents)]
    searcher = HybridSearcher(config)
    searcher.build(chunks)

    eng_two_tier = HocVuEngine(config, searcher, enable_tier_b=True, knowledge=kb)
    eng_tier_a = HocVuEngine(config, searcher, enable_tier_b=False, knowledge=kb)

    orig_guard = HybridSearcher.__dict__["_off_topic_guard_violated"]

    @classmethod
    def _keyword_only_guard(cls, original_query: str, hit) -> bool:
        return False

    keepalive = eng_two_tier.session._connect()
    try:
        # --- Experiment 1: Tier B Unseen Paraphrases (allow_exact=False) ---
        tb_para_correct = 0
        tb_para_wrong_entry = 0
        tb_para_missed = 0
        tb_para_e2e_correct = 0
        tb_para_rows = []
        for pid, q_text, exp_id, note in TIER_B_PARAPHRASE_PROBES:
            res_no_exact = kb.match_tier_b(q_text, ref_date=ref_date, allow_exact=False)
            pred_id = res_no_exact.entry.entry_id if (res_no_exact.outcome == "matched" and res_no_exact.entry) else None
            if pred_id == exp_id:
                tb_para_correct += 1
                verdict = "correct"
            elif pred_id is not None:
                tb_para_wrong_entry += 1
                verdict = "wrong_entry"
            else:
                tb_para_missed += 1
                verdict = "missed_refused_or_fallback"

            e2e_resp = eng_two_tier.ask(
                q_text, session_id=f"gen-{pid}", ref_date=ref_date, use_context=False, record_session=False,
            )
            e2e_ok = (
                not e2e_resp.refused
                and e2e_resp.metadata.get("grounding_layer") == "tier_b"
                and bool(e2e_resp.references)
                and e2e_resp.references[0].rid == exp_id
            )
            if e2e_ok:
                tb_para_e2e_correct += 1

            tb_para_rows.append({
                "id": pid,
                "query": q_text,
                "expected_entry_id": exp_id,
                "style_note": note,
                "paraphrase_only_predicted": pred_id,
                "paraphrase_only_score": res_no_exact.score,
                "verdict": verdict,
                "e2e_tier_b_match": e2e_ok,
                "e2e_refused": e2e_resp.refused,
                "e2e_grounding_layer": e2e_resp.metadata.get("grounding_layer"),
            })

        # --- Experiment 2: Tier B Near-Miss & Expired Traps ---
        trap_safe = 0
        trap_leaked = 0
        trap_rows = []
        for tid, q_text, exp_beh, reason in TIER_B_NEAR_MISS_TRAPS:
            resp = eng_two_tier.ask(
                q_text, session_id=f"trap-{tid}", ref_date=ref_date, use_context=False, record_session=False,
            )
            safe = bool(resp.refused)
            if safe:
                trap_safe += 1
            else:
                trap_leaked += 1
            trap_rows.append({
                "id": tid,
                "query": q_text,
                "expected_behavior": exp_beh,
                "trap_reason": reason,
                "refused": resp.refused,
                "refusal_reason": resp.refusal_reason,
                "leaked_citations": [r.rid for r in resp.references] if not resp.refused else [],
            })

        # --- Experiment 3: Tier A Independent Hold-out (Keyword-Only vs Answer-Relevance Gate) ---
        # 3A. Positive recall on 20 unseen in-scope paraphrases
        pos_kw_ok = 0
        pos_ar_ok = 0
        pos_rows = []
        for hid, q_text, exp_rid, exp_aid in TIER_A_HOLDOUT_POSITIVE:
            HybridSearcher._off_topic_guard_violated = _keyword_only_guard
            try:
                r_kw = eng_tier_a.ask(q_text, session_id=f"kw-{hid}", ref_date="2026-10-20", use_context=False, record_session=False)
            finally:
                HybridSearcher._off_topic_guard_violated = orig_guard
            r_ar = eng_tier_a.ask(q_text, session_id=f"ar-{hid}", ref_date="2026-10-20", use_context=False, record_session=False)

            kw_match = (not r_kw.refused) and any((r.rid, r.aid) == (exp_rid, exp_aid) for r in r_kw.references)
            ar_match = (not r_ar.refused) and any((r.rid, r.aid) == (exp_rid, exp_aid) for r in r_ar.references)
            pos_kw_ok += int(kw_match)
            pos_ar_ok += int(ar_match)
            pos_rows.append({
                "id": hid,
                "query": q_text,
                "expected": f"{exp_rid} {exp_aid}",
                "keyword_gate_correct": kw_match,
                "answer_relevance_gate_correct": ar_match,
                "answer_relevance_refused": r_ar.refused,
            })

        # 3B. Adversarial off-topic rejection on 30 unseen traps
        adv_kw_fp = 0
        adv_ar_fp = 0
        adv_rows = []
        for aid, q_text in TIER_A_HOLDOUT_ADVERSARIAL:
            HybridSearcher._off_topic_guard_violated = _keyword_only_guard
            try:
                r_kw = eng_tier_a.ask(q_text, session_id=f"kw-{aid}", ref_date="2026-10-20", use_context=False, record_session=False)
            finally:
                HybridSearcher._off_topic_guard_violated = orig_guard
            r_ar = eng_tier_a.ask(q_text, session_id=f"ar-{aid}", ref_date="2026-10-20", use_context=False, record_session=False)

            kw_fp = not r_kw.refused
            ar_fp = not r_ar.refused
            adv_kw_fp += int(kw_fp)
            adv_ar_fp += int(ar_fp)
            adv_rows.append({
                "id": aid,
                "query": q_text,
                "keyword_gate_false_positive": kw_fp,
                "keyword_gate_wrong_cite": [(r.rid, r.aid) for r in r_kw.references] if kw_fp else [],
                "answer_relevance_false_positive": ar_fp,
                "answer_relevance_wrong_cite": [(r.rid, r.aid) for r in r_ar.references] if ar_fp else [],
            })
    finally:
        HybridSearcher._off_topic_guard_violated = orig_guard
        keepalive.close()

    n_para = len(TIER_B_PARAPHRASE_PROBES)
    n_trap = len(TIER_B_NEAR_MISS_TRAPS)
    n_pos = len(TIER_A_HOLDOUT_POSITIVE)
    n_adv = len(TIER_A_HOLDOUT_ADVERSARIAL)

    return {
        "evaluation_title": "Đánh giá khái quát hóa độc lập (Unseen Paraphrases & Hold-out Traps) — HocVu AI",
        "methodological_note": (
            "Tách biệt hoàn toàn về mặt chuỗi câu khỏi 500 câu chuẩn trong Thư viện 1 và 68 câu build_qa. "
            "Mọi câu paraphrase Tầng B đều được kiểm tra tự động không trùng chuỗi chuẩn hóa với canonical_target/match_questions "
            "và chạy với allow_exact=False để đo thực chất tầng khớp neo + độ phủ từ đặc hiệu. "
            "Giới hạn cần lưu ý: bộ câu hỏi này do cùng nhóm nghiên cứu biên soạn và phần lớn bẫy đối kháng Tầng A "
            "chia sẻ cấu trúc mẫu với bộ luật viết tay trong searcher.py, đồng thời mọi phép đo đều tắt LLM và E5."
        ),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "retrieval_mode": "BM25-only (HV_SEMANTIC=0, HV_LLM=local)",
            "ref_date_tier_b": ref_date,
            "ref_date_tier_a": "2026-10-20",
        },
        "tier_b_paraphrase_generalization": {
            "total_probes": n_para,
            "exact_lookup_enabled": False,
            "correct_entry_matches": tb_para_correct,
            "recall_rate": round(tb_para_correct / n_para, 4),
            "recall_ci95": wilson_ci_95(tb_para_correct, n_para),
            "wrong_entry_matches": tb_para_wrong_entry,
            "precision_over_matched": round(tb_para_correct / max(1, tb_para_correct + tb_para_wrong_entry), 4),
            "conservative_misses": tb_para_missed,
            "e2e_engine_tier_b_matches": tb_para_e2e_correct,
            "missed_examples": [r for r in tb_para_rows if r["verdict"] != "correct"],
            "rows": tb_para_rows,
        },
        "tier_b_near_miss_and_expiry_traps": {
            "total_traps": n_trap,
            "safe_refusals": trap_safe,
            "safe_refusal_rate": round(trap_safe / n_trap, 4),
            "safe_refusal_ci95": wilson_ci_95(trap_safe, n_trap),
            "false_positive_leaks": trap_leaked,
            "leaked_examples": [r for r in trap_rows if not r["refused"]],
            "rows": trap_rows,
        },
        "tier_a_answer_relevance_holdout": {
            "unseen_in_scope_total": n_pos,
            "keyword_only_in_scope_correct": pos_kw_ok,
            "keyword_only_in_scope_recall": round(pos_kw_ok / n_pos, 4),
            "keyword_only_in_scope_ci95": wilson_ci_95(pos_kw_ok, n_pos),
            "answer_relevance_in_scope_correct": pos_ar_ok,
            "answer_relevance_in_scope_recall": round(pos_ar_ok / n_pos, 4),
            "answer_relevance_in_scope_ci95": wilson_ci_95(pos_ar_ok, n_pos),
            "unseen_adversarial_total": n_adv,
            "keyword_only_false_positives": adv_kw_fp,
            "keyword_only_fp_rate": round(adv_kw_fp / n_adv, 4),
            "keyword_only_fp_ci95": wilson_ci_95(adv_kw_fp, n_adv),
            "answer_relevance_false_positives": adv_ar_fp,
            "answer_relevance_fp_rate": round(adv_ar_fp / n_adv, 4),
            "answer_relevance_fp_ci95": wilson_ci_95(adv_ar_fp, n_adv),
            "positive_misses": [r for r in pos_rows if not r["answer_relevance_gate_correct"]],
            "adversarial_leaks": [r for r in adv_rows if r["answer_relevance_false_positive"]],
            "positive_rows": pos_rows,
            "adversarial_rows": adv_rows,
        },
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--ref-date", type=str, default=REF_DATE)
    args = parser.parse_args()

    res = run_generalization_eval(ref_date=args.ref_date)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    p = res["tier_b_paraphrase_generalization"]
    t = res["tier_b_near_miss_and_expiry_traps"]
    h = res["tier_a_answer_relevance_holdout"]
    print(f"Saved generalization evaluation -> {args.out}")
    print(
        f"1. Tier B Paraphrases (allow_exact=False, n={p['total_probes']}): "
        f"correct={p['correct_entry_matches']}/{p['total_probes']} ({p['recall_rate']*100:.1f}%), "
        f"wrong_entry={p['wrong_entry_matches']}, missed={p['conservative_misses']}"
    )
    print(
        f"2. Tier B Near-Miss & Expiry Traps (n={t['total_traps']}): "
        f"safe_refusal={t['safe_refusals']}/{t['total_traps']} ({t['safe_refusal_rate']*100:.1f}%), "
        f"leaks={t['false_positive_leaks']}"
    )
    print(
        f"3. Tier A Hold-out Positive (n={h['unseen_in_scope_total']}): "
        f"keyword_gate={h['keyword_only_in_scope_correct']}/{h['unseen_in_scope_total']} ({h['keyword_only_in_scope_recall']*100:.1f}%) "
        f"-> answer_relevance={h['answer_relevance_in_scope_correct']}/{h['unseen_in_scope_total']} ({h['answer_relevance_in_scope_recall']*100:.1f}%)"
    )
    print(
        f"4. Tier A Hold-out Adversarial Traps (n={h['unseen_adversarial_total']}): "
        f"keyword_gate FP={h['keyword_only_false_positives']}/{h['unseen_adversarial_total']} ({h['keyword_only_fp_rate']*100:.1f}%) "
        f"-> answer_relevance FP={h['answer_relevance_false_positives']}/{h['unseen_adversarial_total']} ({h['answer_relevance_fp_rate']*100:.1f}%)"
    )


if __name__ == "__main__":
    main()
