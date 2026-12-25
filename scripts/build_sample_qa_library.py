"""Build the parallel 500-question Knowledge QA Library (`data/library_sample_qa_500.json`).

Combines:
- All 500 canonical questions from Library 1 (`data/library_1_demand.json`)
- Verified official Tier B answers (`data/library_2_grounding.json`) where available (39 questions)
- Bundled Tier A `[MOCK]` regulation clause excerpts where mapped (28 questions)
- Structured, sub-topic-tailored sample draft answers (`[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]`)
  for every remaining question so students and administrators can browse a complete 500-QA
  parallel library alongside the regulation catalog in `/library`, while keeping the RAG engine's
  `/api/ask` grounding strictly conservative (verified Tier B / Tier A only).

Run:
    python scripts/build_sample_qa_library.py
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.nlp import fold_vi
from core.official_corpus import build_official_corpus

L1_PATH = ROOT / "data" / "library_1_demand.json"
L2_PATH = ROOT / "data" / "library_2_grounding.json"
BRIDGE_PATH = ROOT / "data" / "library_bridge_mapping.json"
OUT_PATH = ROOT / "data" / "library_sample_qa_500.json"


# Specific Vietnamese academic sub-topic templates (matched before category fallback)
SUBTOPIC_TEMPLATES: list[tuple[str, str, str, list[str]]] = [
    (
        r"(?:học phí|lệ phí|đóng tiền|khoản thu).*(?:nhập học|đầu khóa|trực tuyến|online)|(?:nhập học|đầu khóa).*(?:học phí|lệ phí|đóng tiền|khoản thu)",
        "Phòng Kế hoạch – Tài chính & Ban Tuyển sinh ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Hạn đóng học phí và các khoản thu đầu khóa (tạm thu học phí học kỳ I, BHYT, khám sức khỏe, đồng phục...) được ghi cụ thể trong Thông báo nhập học hằng năm trên cổng `tuyensinh.dhhp.edu.vn`.\n"
            "• Thông thường tân sinh viên nên hoàn tất nộp các khoản đầu khóa trên cổng nhập học trực tuyến chính thức của Trường (hoặc đúng số tài khoản/mã QR định danh của Trường) trước hoặc trong đợt tiếp nhận hồ sơ trực tiếp để hệ thống kịp xác nhận gạch nợ; nếu gặp sự cố chuyển khoản có thể mang biên lai/đóng bổ sung theo hướng dẫn tại bàn tài chính khi nhập học trực tiếp.\n"
            "• Để đảm bảo an toàn khi đóng trực tuyến: chỉ thanh toán trực tiếp qua tên miền chính thức `*.dhhp.edu.vn`, kiểm tra đúng tên đơn vị thụ hưởng là Trường Đại học Hải Phòng và lưu lại biên lai/ảnh chụp màn hình giao dịch để đối soát."
        ),
        ["https://tuyensinh.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"giấy báo trúng tuyển|email nhập học|nhận giấy báo",
        "Hội đồng Tuyển sinh & Phòng Đào tạo ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Sau khi công bố điểm chuẩn trúng tuyển chính thức, thí sinh tra cứu kết quả trên cổng `tuyensinh.dhhp.edu.vn` và xác nhận nhập học trực tuyến trên hệ thống của Bộ GD&ĐT đúng thời hạn.\n"
            "• Giấy báo trúng tuyển bản điện tử/email thường được gửi qua địa chỉ email đã đăng ký hoặc tải trực tiếp trên cổng nhập học trực tuyến; bản giấy (nếu cần) được phát tại bàn đón tiếp khi làm thủ tục nhập học trực tiếp hoặc gửi theo đường bưu điện.\n"
            "• Mốc ngày phát giấy báo cụ thể từng năm xem tại Thông báo nhập học chính thức của Hội đồng Tuyển sinh ĐHHP."
        ),
        ["https://tuyensinh.dhhp.edu.vn/"],
    ),
    (
        r"hồ sơ nhập học|giấy tờ.*nhập học|bổ sung hồ sơ|nhập học trực tuyến|nhập học online|nhập học trực tiếp",
        "Phòng Quản lý Đào tạo & Phòng Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Quy trình nhập học gồm 2 bước phối hợp: (1) Khai báo hồ sơ và đóng các khoản đầu khóa trên cổng nhập học trực tuyến của trường; (2) Nộp bản giấy hồ sơ nhập học theo lịch tiếp nhận của từng Khoa/Ngành.\n"
            "• Bộ hồ sơ nhập học thông thường gồm: Giấy báo trúng tuyển, Bản sao công chứng học bạ THPT, Giấy chứng nhận tốt nghiệp THPT tạm thời (hoặc bằng tốt nghiệp), CCCD bản sao, Giấy khai sinh, ảnh thẻ 3×4/4×6, Giấy chuyển sinh hoạt Đoàn/Đảng và giấy tờ ưu tiên (nếu có).\n"
            "• Nếu cổng trực tuyến bị lỗi/kẹt bước hoặc thiếu một giấy tờ, thí sinh giữ lại biên lai/ảnh chụp màn hình và liên hệ bộ phận tiếp nhận tân sinh viên để bổ sung trong thời hạn quy định."
        ),
        ["https://tuyensinh.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"thi năng khiếu|mầm non|thể chất.*năng khiếu|kiến trúc.*năng khiếu",
        "Hội đồng Tuyển sinh ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Thí sinh đăng ký xét tuyển các ngành có môn năng khiếu (Giáo dục Mầm non, Giáo dục Thể chất, Kiến trúc...) cần theo dõi Thông báo tổ chức thi năng khiếu hằng năm trên `tuyensinh.dhhp.edu.vn` để biết số đợt thi, hạn nộp hồ sơ, lệ phí và nội dung ôn thi.\n"
            "• Một số năm Trường có thể chấp nhận quy đổi điểm thi năng khiếu từ các trường đại học khác theo quy định cụ thể trong Đề án tuyển sinh năm đó; nếu lỡ đợt chính, thí sinh kiểm tra thông báo đợt bổ sung (nếu có)."
        ),
        ["https://tuyensinh.dhhp.edu.vn/"],
    ),
    (
        r"tuần công dân|sinh hoạt công dân|đầu khóa",
        "Phòng Chính trị – Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Tuần sinh hoạt công dân – sinh viên đầu khóa là hoạt động bắt buộc giúp sinh viên nắm quy chế đào tạo tín chỉ, nội quy học đường, công tác Đoàn – Hội, quyền lợi học bổng và sử dụng cổng thông tin `sv.dhhp.edu.vn`.\n"
            "• Lịch học theo từng Khoa/Lớp và đường dẫn làm bài thu hoạch cuối khóa được thông báo trực tiếp trên website Trường, fanpage Phòng Công tác Sinh viên và qua cố vấn học tập; kết quả đánh giá là căn cứ tính điểm rèn luyện học kỳ I."
        ),
        ["https://dhhp.edu.vn/", "https://sv.dhhp.edu.vn/"],
    ),
    (
        r"đồng phục|trang phục|giày dép|size đồng phục",
        "Phòng Công tác Sinh viên & Trung tâm Phục vụ ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Khi nhập học, tân sinh viên đăng ký bộ đồng phục thể chất / đồng phục trường theo hướng dẫn trên cổng nhập học trực tuyến và chọn cỡ theo bảng chiều cao – cân nặng kèm theo.\n"
            "• Trường hợp quên đăng ký, muốn mua bổ sung lẻ từng món hoặc đổi size, sinh viên liên hệ trực tiếp bộ phận phát đồng phục tại trường trong tuần đầu nhập học.\n"
            "• Quy định trang phục đi học hằng ngày yêu cầu lịch sự, phù hợp môi trường sư phạm – đại học; đồng phục thể chất bắt buộc trong giờ học Giáo dục thể chất."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    (
        r"khám sức khỏe|giấy khám sức khỏe",
        "Trạm Y tế & Phòng Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Tân sinh viên thực hiện khám sức khỏe đầu khóa theo lịch tổ chức tập trung tại trường (đã bao gồm trong danh mục khoản thu đầu khóa) để lập hồ sơ sức khỏe sinh viên.\n"
            "• Nếu quên chọn khoản khám sức khỏe khi nộp trực tuyến hoặc có giấy khám sức khỏe hợp lệ theo mẫu Thông tư Bộ Y tế tại cơ sở y tế đủ điều kiện, sinh viên mang trực tiếp tới Trạm Y tế trường trong đợt tiếp nhận để được hướng dẫn bổ sung hoặc đối chiếu."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    (
        r"thẻ sinh viên|cấp lại thẻ|làm thẻ",
        "Phòng Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Thẻ sinh viên (thường tích hợp thẻ ngân hàng liên kết) được làm theo dữ liệu ảnh/CCCD sau khi hoàn tất nhập học và trả về theo từng Khoa/Lớp (thông thường sau 1–2 tháng đầu khóa).\n"
            "• Khi chưa nhận thẻ cứng hoặc bị mất thẻ, sinh viên có thể dùng CCCD gắn chip / tài khoản VNeID mức 2 kết hợp xác nhận thông tin trên cổng `sv.dhhp.edu.vn` khi dự thi, và làm đơn xin cấp lại thẻ tại Phòng Công tác Sinh viên."
        ),
        ["https://sv.dhhp.edu.vn/"],
    ),
    (
        r"liên thông|vừa làm vừa học|vlvh|văn bằng 2|đào tạo từ xa|buổi tối",
        "Phòng Quản lý Đào tạo & Trung tâm Đào tạo Bồi dưỡng ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Trường ĐH Hải Phòng tổ chức tuyển sinh các hệ Liên thông, Vừa làm vừa học (VLVH) và Văn bằng 2 theo từng đợt trong năm (lịch học thường bố trí cuối tuần hoặc buổi tối tùy ngành và số lượng đăng ký).\n"
            "• Danh mục ngành mở lớp từng đợt, điều kiện bằng tốt nghiệp đầu vào, hình thức xét tuyển/thi tuyển và hồ sơ đăng ký được công bố tại mục Tuyển sinh trên `dhhp.edu.vn` và `tuyensinh.dhhp.edu.vn`."
        ),
        ["https://tuyensinh.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"điểm chuẩn|xét học bạ|nguyện vọng|điểm ưu tiên|quy đổi điểm|hsa|tsa|đánh giá năng lực|xét tuyển",
        "Hội đồng Tuyển sinh ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Trường ĐH Hải Phòng xét tuyển đa phương thức theo Đề án tuyển sinh từng năm: kết quả thi tốt nghiệp THPT, học bạ THPT, kết quả thi đánh giá năng lực/tư duy (nếu áp dụng trong năm đó) và xét tuyển thẳng theo quy chế Bộ GD&ĐT.\n"
            "• Điểm ưu tiên khu vực, đối tượng áp dụng quy tắc giảm tuyến tính từ mức 22,5 điểm trở lên theo Thông tư 08/2022/TT-BGDĐT; ngưỡng đảm bảo chất lượng đầu vào (nhất là khối ngành Sư phạm) và bảng điểm chuẩn từng ngành được công bố chính thức trên `tuyensinh.dhhp.edu.vn`."
        ),
        ["https://tuyensinh.dhhp.edu.vn/"],
    ),
    (
        r"mở lớp.*nhu cầu|gom.*sinh viên|học kỳ phụ|lớp học lại|học cải thiện|rớt môn|nợ môn|trượt môn",
        "Phòng Quản lý Đào tạo ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Sinh viên có học phần điểm F (học lại) hoặc muốn cải thiện điểm D/C đăng ký học ghép cùng các lớp khóa sau đang mở trên cổng `sv.dhhp.edu.vn` hoặc đăng ký nguyện vọng mở lớp học lại/học kỳ phụ theo nhu cầu tại Khoa quản lý học phần và Phòng Đào tạo.\n"
            "• Lớp mở theo nhu cầu cần đủ sĩ số tối thiểu theo quy định hiện hành của Nhà trường (nếu không đủ sĩ số, sinh viên có thể ghép sang học kỳ chính kế tiếp hoặc làm đơn xin mở lớp theo mức học phí tự nguyện nếu được phê duyệt).\n"
            "• Lưu ý kiểm tra Văn bản hợp nhất Quy chế đào tạo ĐHHP và thông báo đăng ký học lại từng học kỳ để biết sĩ số và hạn nộp đơn chính xác."
        ),
        ["https://sv.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"chuyển ngành|đổi ngành|song ngành|hai chương trình|chuyển trường|chuyển hệ",
        "Phòng Quản lý Đào tạo ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Việc chuyển ngành hoặc đăng ký học cùng lúc hai chương trình (song ngành) thực hiện theo Điều 16–18 Thông tư 08/2021/TT-BGDĐT và Quy chế đào tạo hiện hành của Trường ĐH Hải Phòng.\n"
            "• Điều kiện nền tảng: không phải sinh viên năm thứ nhất hoặc năm cuối (với chuyển ngành), đáp ứng điều kiện trúng tuyển của ngành chuyển đến trong cùng năm tuyển sinh, không đang trong thời gian bị kỷ luật/cảnh báo học vụ, và đạt ngưỡng học lực theo quy định (với song ngành cần từ loại Khá trở lên hoặc đáp ứng chuẩn điểm trung bình tích lũy).\n"
            "• Hồ sơ nộp tại Phòng Quản lý Đào tạo vào đầu học kỳ để Hội đồng xem xét chuyển điểm các học phần tương đương."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    (
        r"ngành.*học.*gì|ngành.*có khó|ngành.*việc làm|review ngành|chuyên ngành|nên chọn ngành|chương trình đào tạo",
        "Khoa chuyên môn & Ban Tư vấn Tuyển sinh ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Đây là câu hỏi tìm hiểu nội dung đào tạo và định hướng nghề nghiệp của từng ngành/chuyên ngành. Sinh viên và thí sinh nên xem trực tiếp **Khung chương trình đào tạo và Chuẩn đầu ra** từng ngành được đăng công khai trên website Khoa chuyên môn và cổng `tuyensinh.dhhp.edu.vn`.\n"
            "• Khi chọn ngành hoặc chuyên ngành, nên đối chiếu: (1) danh mục học phần cốt lõi & số tín chỉ thực hành/thực tập; (2) chuẩn đầu ra Ngoại ngữ – Tin học; và (3) thế mạnh cá nhân cùng nhu cầu tuyển dụng tại Hải Phòng và khu vực."
        ),
        ["https://tuyensinh.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"chuẩn đầu ra|chứng chỉ|toeic|ielts|vstep|mos|icdl|tin học|ngoại ngữ|tiếng anh đầu vào|miễn học phần|b1|b2|hsk",
        "Trung tâm Ngoại ngữ, Tin học và ĐTBD (`exam.dhhp.edu.vn`) & Phòng Đào tạo",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Sinh viên cần đạt chuẩn đầu ra Ngoại ngữ (theo Khung năng lực 6 bậc Việt Nam — thường bậc 3/6 VSTEP hoặc tương đương TOEIC/IELTS tùy ngành không chuyên/chuyên ngữ) và chuẩn đầu ra Tin học (Ứng dụng CNTT cơ bản / MOS theo quy định từng khóa) trước khi xét tốt nghiệp.\n"
            "• Các đợt kiểm tra đánh giá năng lực đầu vào, thi chuẩn đầu ra và nộp chứng chỉ quốc tế xét quy đổi/miễn học phần được công bố định kỳ tại cổng `exam.dhhp.edu.vn` và văn bản quy định chuẩn đầu ra của Trường.\n"
            "• Chứng chỉ nộp xét quy đổi phải còn thời hạn hiệu lực tại thời điểm nộp hồ sơ và do đơn vị được Bộ GD&ĐT công nhận cấp."
        ),
        ["https://exam.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"đăng k[ýí] học phần|đkhp|rút học phần|hủy học phần|học vượt|tín chỉ|thời khóa biểu|tkb|bảo lưu|nghỉ học tạm thời",
        "Phòng Quản lý Đào tạo & Cố vấn học tập",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Sinh viên thực hiện đăng ký, điều chỉnh hoặc rút bớt học phần trực tuyến trên cổng `sv.dhhp.edu.vn` đúng khung thời gian từng đợt (đợt chính và đợt điều chỉnh đầu học kỳ); quá hạn rút học phần, học phần giữ nguyên kết quả và học phí.\n"
            "• Khối lượng tín chỉ mỗi học kỳ chính (tối thiểu/tối đa, điều kiện học vượt) và điều kiện xin nghỉ học tạm thời (bảo lưu kết quả) thực hiện theo Quy chế đào tạo tín chỉ hiện hành của Trường (theo khung Thông tư 08/2021/TT-BGDĐT).\n"
            "• Khi gặp lỗi trùng lịch, hết chỗ hoặc cần mở rộng tín chỉ, sinh viên liên hệ Cố vấn học tập và Phòng Quản lý Đào tạo trong tuần điều chỉnh."
        ),
        ["https://sv.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"ký túc xá|ktx|nội trú|phòng ở|điện nước|trọ|xe buýt|gửi xe|căng tin",
        "Trung tâm Phục vụ & Nội trú (Ban Quản lý Ký túc xá ĐHHP)",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Đăng ký ở Ký túc xá (K1/K2), chọn loại phòng, mức phí nội trú – điện nước và danh sách đối tượng ưu tiên được Ban Quản lý Ký túc xá thông báo vào đầu mỗi năm học/học kỳ.\n"
            "• Trường hợp đã đăng ký nhưng muốn chuyển phòng hoặc làm thủ tục hủy/trả phòng KTX, sinh viên cần báo trực tiếp Ban Quản lý KTX để thanh lý phòng, chốt chỉ số điện nước và xác nhận hoàn/quyết toán khoản thu (nếu đủ điều kiện theo nội quy).\n"
            "• Với nhu cầu ở trọ ngoài trường hoặc di chuyển xe buýt, sinh viên nên kiểm tra thực tế khu vực Kiến An và đối chiếu tuyến xe buýt công cộng thành phố Hải Phòng."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    (
        r"học phí|lệ phí|gạch nợ|mã qr|chuyển khoản|miễn giảm|nghị định 116|sư phạm|nợ học phí|hoàn.*tiền",
        "Phòng Kế hoạch – Tài chính ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Mức thu học phí được tính theo số tín chỉ đăng ký nhân với đơn giá tín chỉ của từng nhóm ngành/chương trình theo Nghị định 81/2021/NĐ-CP (sửa đổi bởi NĐ 97/2023/NĐ-CP) và thông báo thu học phí từng học kỳ của Trường.\n"
            "• Sinh viên nộp học phí qua cổng thanh toán trực tuyến/mã QR ngân hàng đúng cú pháp mã sinh viên; nếu đã trừ tiền nhưng cổng `sv.dhhp.edu.vn` chưa gạch nợ sau 1–3 ngày làm việc, mang sao kê/biên lai tới Phòng Kế hoạch – Tài chính để đối soát.\n"
            "• Sinh viên sư phạm hưởng hỗ trợ theo Nghị định 116/2020/NĐ-CP và sinh viên thuộc diện miễn, giảm học phí nộp hồ sơ minh chứng đầu học kỳ tại Phòng Công tác Sinh viên & Phòng Kế hoạch – Tài chính."
        ),
        ["https://sv.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"phúc khảo|lịch thi|hoãn thi|vắng thi|cấm thi|chuyên cần|vneid|tài liệu.*phòng thi|điểm quá trình|thi lại|kỷ luật thi",
        "Phòng Khảo thí & Đảm bảo Chất lượng ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Lịch thi, phòng thi và danh sách đủ điều kiện dự thi được công bố trên cổng `sv.dhhp.edu.vn` trước kỳ thi; sinh viên vắng quá tỷ lệ tiết quy định không đủ điều kiện dự thi kết thúc học phần.\n"
            "• Khi đi thi cần mang Thẻ sinh viên hoặc CCCD/VNeID mức 2 để đối chiếu; chỉ mang tài liệu được ghi rõ trên đề thi.\n"
            "• Đơn xin hoãn thi (có minh chứng lý do chính đáng như giấy xác nhận viện) hoặc đơn xin phúc khảo bài thi nộp tại Phòng Khảo thí & ĐBCL trong đúng thời hạn sau khi công bố điểm thi."
        ),
        ["https://sv.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
    (
        r"học bổng|điểm rèn luyện|đrl|vay vốn|hỗ trợ sinh viên|trợ cấp",
        "Phòng Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Học bổng khuyến khích học tập được xét theo từng học kỳ dựa trên điểm trung bình học kỳ, điểm rèn luyện (từ Khá trở lên), số tín chỉ tối thiểu đạt trong kỳ và không có học phần dưới điểm chuẩn/thi lại, xếp từ cao xuống thấp theo quỹ học bổng của từng ngành/khóa.\n"
            "• Các chế độ trợ cấp xã hội, miễn giảm học phí và giấy xác nhận vay vốn Ngân hàng Chính sách Xã hội được tiếp nhận đầu học kỳ tại Phòng Công tác Sinh viên."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    (
        r"tốt nghiệp|lấy bằng|bằng tốt nghiệp|xét tốt nghiệp|khóa luận|thực tập|bảng điểm|xếp loại bằng|bằng giỏi|bằng xuất sắc",
        "Phòng Quản lý Đào tạo & Khoa chuyên môn ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Điều kiện xét công nhận tốt nghiệp gồm: tích lũy đủ số tín chỉ của chương trình đào tạo, GPA tích lũy ≥ 2,00/4,00, hoàn thành chứng chỉ GDQP-AN, GDTC, đạt chuẩn đầu ra Ngoại ngữ – Tin học và không bị kỷ luật/truy cứu trách nhiệm hình sự.\n"
            "• Lịch xét tốt nghiệp theo đợt (thường 2–4 đợt/năm), hướng dẫn đăng ký khóa luận/học phần thay thế và lịch phát bằng gốc/giấy chứng nhận tốt nghiệp tạm thời được công bố trên website Trường và cổng sinh viên; trường hợp nhờ người thân nhận hộ bằng cần giấy ủy quyền công chứng kèm bản sao CCCD hai bên."
        ),
        ["https://dhhp.edu.vn/", "https://sv.dhhp.edu.vn/"],
    ),
    (
        r"quân sự|gdqp|quốc phòng|nghĩa vụ quân sự|nvqs|tạm hoãn",
        "Trung tâm Giáo dục Quốc phòng và An ninh & Phòng Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Học phần Giáo dục Quốc phòng và An ninh (GDQP-AN) được tổ chức học tập trung theo đợt tại Trung tâm GDQP-AN Trường ĐH Hải Phòng; sinh viên chuẩn bị quân phục theo cấp phát, đồ dùng cá nhân và tuân thủ nội quy ăn ở tập trung.\n"
            "• Sinh viên thuộc diện được miễn hoặc tạm hoãn học GDQP-AN (sức khỏe, đã có chứng chỉ tương đương, hoàn thành NVQS) nộp đơn kèm minh chứng về Trung tâm GDQP-AN trước đợt học.\n"
            "• Giấy xác nhận đang theo học để tạm hoãn nghĩa vụ quân sự (theo Luật NVQS 2015) được xin tại bộ phận Một cửa / Phòng Công tác Sinh viên vào đầu năm học."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    (
        r"mật khẩu|tài khoản|email sinh viên|sv\.dhhp|giấy xác nhận|bhyt|bảo hiểm y tế|đoàn|đảng|một cửa|phòng đào tạo",
        "Trung tâm CNTT & Bộ phận Một cửa (Phòng Công tác Sinh viên ĐHHP)",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Quên mật khẩu cổng `sv.dhhp.edu.vn` hoặc email sinh viên: sử dụng chức năng khôi phục mật khẩu trên cổng hoặc liên hệ trực tiếp bộ phận hỗ trợ kỹ thuật/Quản trị hệ thống CNTT kèm ảnh thẻ sinh viên/CCCD để cấp lại.\n"
            "• Các thủ tục hành chính sinh viên (giấy xác nhận sinh viên, xác nhận vay vốn, tạm hoãn NVQS, cấp bản sao bảng điểm, đăng ký BHYT, chuyển sinh hoạt Đoàn) thực hiện tại Bộ phận Một cửa / Phòng Công tác Sinh viên trong giờ hành chính (thứ Hai đến thứ Sáu)."
        ),
        ["https://sv.dhhp.edu.vn/", "https://dhhp.edu.vn/"],
    ),
]

CATEGORY_DEFAULTS: dict[str, tuple[str, str, list[str]]] = {
    "Tuyển sinh & nhập học": (
        "Hội đồng Tuyển sinh ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Các thông tin về chỉ tiêu, phương thức xét tuyển, điểm chuẩn, lịch thi năng khiếu và thủ tục nhập học thay đổi theo Đề án tuyển sinh từng năm của Trường Đại học Hải Phòng.\n"
            "• Thí sinh tra cứu thông báo chính thức tại `tuyensinh.dhhp.edu.vn` hoặc liên hệ Hotline Ban Tuyển sinh để xác nhận mốc thời gian mới nhất."
        ),
        ["https://tuyensinh.dhhp.edu.vn/"],
    ),
    "Ngành, chuyển ngành & song ngành": (
        "Phòng Quản lý Đào tạo & Khoa chuyên môn",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Thủ tục chuyển ngành, học song ngành và nội dung chương trình đào tạo được quy định trong Quy chế đào tạo đại học của Trường và khung chương trình từng Khoa.\n"
            "• Sinh viên cần đối chiếu điều kiện điểm trúng tuyển, GPA tích lũy và lịch tiếp nhận đơn đầu học kỳ tại Phòng Quản lý Đào tạo."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    "Chứng chỉ & chuẩn đầu ra": (
        "Trung tâm Ngoại ngữ, Tin học & ĐTBD (`exam.dhhp.edu.vn`)",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Quy định đánh giá năng lực đầu vào, thi chuẩn đầu ra và bảng quy đổi chứng chỉ Ngoại ngữ – Tin học được công bố tại `exam.dhhp.edu.vn`.\n"
            "• Sinh viên kiểm tra danh mục chứng chỉ được chấp nhận và thời hạn hiệu lực của chứng chỉ trước khi nộp hồ sơ xét quy đổi."
        ),
        ["https://exam.dhhp.edu.vn/"],
    ),
    "Đăng kí học phần, tín chỉ & học vượt": (
        "Phòng Quản lý Đào tạo ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Đăng ký học phần, điều chỉnh, rút môn và học vượt được thực hiện trực tuyến trên `sv.dhhp.edu.vn` theo kế hoạch từng học kỳ.\n"
            "• Trường hợp phát sinh lỗi hệ thống hoặc cần điều chỉnh ngoài khung mặc định, liên hệ Cố vấn học tập và Phòng Quản lý Đào tạo trong tuần điều chỉnh."
        ),
        ["https://sv.dhhp.edu.vn/"],
    ),
    "Học lại, nợ môn & cải thiện điểm": (
        "Phòng Quản lý Đào tạo & Khoa quản lý học phần",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Sinh viên đăng ký học lại/học cải thiện bằng cách đăng ký ghép lớp trên `sv.dhhp.edu.vn` hoặc đăng ký nguyện vọng mở lớp theo nhu cầu tại Khoa/Phòng Đào tạo.\n"
            "• Điểm học cải thiện thường lấy điểm cao hơn giữa các lần học theo quy chế tín chỉ hiện hành."
        ),
        ["https://sv.dhhp.edu.vn/"],
    ),
    "Ký túc xá & đời sống": (
        "Ban Quản lý Ký túc xá ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Thủ tục đăng ký nội trú, mức phí phòng/điện nước, nội quy sinh hoạt và thủ tục trả phòng KTX thực hiện trực tiếp tại Ban Quản lý Ký túc xá Trường ĐH Hải Phòng."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    "Giấy tờ, hành chính & tài khoản sinh viên": (
        "Bộ phận Một cửa & Phòng Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Các thủ tục cấp giấy xác nhận sinh viên, BHYT, thẻ sinh viên và hỗ trợ tài khoản `sv.dhhp.edu.vn` được tiếp nhận tại Bộ phận Một cửa / Phòng Công tác Sinh viên trong giờ hành chính."
        ),
        ["https://sv.dhhp.edu.vn/"],
    ),
    "Học phí": (
        "Phòng Kế hoạch – Tài chính ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Biểu mức học phí theo tín chỉ từng ngành, hướng dẫn thanh toán không dùng tiền mặt và chính sách miễn giảm/hỗ trợ học phí thực hiện theo thông báo từng học kỳ của Phòng Kế hoạch – Tài chính."
        ),
        ["https://sv.dhhp.edu.vn/"],
    ),
    "Thi & phúc khảo": (
        "Phòng Khảo thí & Đảm bảo Chất lượng ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Quy định điều kiện dự thi, giấy tờ vào phòng thi, hoãn thi và phúc khảo điểm thi được thực hiện theo lịch công bố trên `sv.dhhp.edu.vn` và hướng dẫn của Phòng Khảo thí & ĐBCL."
        ),
        ["https://sv.dhhp.edu.vn/"],
    ),
    "Tốt nghiệp, bằng cấp & nghề nghiệp": (
        "Phòng Quản lý Đào tạo & Khoa chuyên môn",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Thủ tục thực tập, làm khóa luận, xét công nhận tốt nghiệp và nhận bằng tốt nghiệp tuân theo Quy chế đào tạo hiện hành và thông báo từng đợt xét tốt nghiệp của Trường."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    "Quân sự (GDQP-AN)": (
        "Trung tâm Giáo dục Quốc phòng và An ninh ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Lịch học tập trung GDQP-AN, danh sách miễn/hoãn học phần và thủ tục cấp chứng chỉ GDQP-AN do Trung tâm GDQP-AN Trường ĐH Hải Phòng thông báo theo từng đợt."
        ),
        ["https://dhhp.edu.vn/"],
    ),
    "Học bổng & hỗ trợ": (
        "Phòng Công tác Sinh viên ĐHHP",
        (
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n"
            "• Điều kiện xét học bổng khuyến khích học tập, học bổng tài trợ doanh nghiệp và các chính sách hỗ trợ sinh viên được thông báo theo từng học kỳ bởi Phòng Công tác Sinh viên."
        ),
        ["https://dhhp.edu.vn/"],
    ),
}


def _build_tier_a_excerpt_map() -> dict[tuple[str, str], tuple[str, str, str]]:
    """Map (rid, aid) -> (reg_title, art_heading, full_article_text) from official corpus."""
    out: dict[tuple[str, str], tuple[str, str, str]] = {}
    for reg in build_official_corpus():
        for art in reg.articles:
            clauses_txt = "\n".join(f"• Khoản {c.cid}: {c.content}" for c in art.clauses)
            out[(reg.rid, art.aid)] = (reg.title, art.heading, clauses_txt)
    return out


def _compose_sample_draft(question: str, category: str, needed_doc: str) -> tuple[str, str, list[str]]:
    q_low = (question or "").lower()
    for pattern, office, body, urls in SUBTOPIC_TEMPLATES:
        if re.search(pattern, q_low):
            tail = f"\n• Tài liệu gốc cần đối chiếu bổ sung: {needed_doc}." if needed_doc else ""
            return office, body + tail, urls
    office, body, urls = CATEGORY_DEFAULTS.get(
        category,
        (
            "Phòng Quản lý Đào tạo ĐHHP",
            "[CÂU TRẢ LỜI MẪU THAM KHẢO — CHỜ XÁC MINH]\n• Câu hỏi này đang chờ đối chiếu văn bản quy định chính thức của Trường Đại học Hải Phòng. Sinh viên vui lòng kiểm tra thông báo trên cổng `dhhp.edu.vn` / `sv.dhhp.edu.vn` hoặc liên hệ trực tiếp bộ phận chuyên môn.",
            ["https://dhhp.edu.vn/"],
        ),
    )
    tail = f"\n• Tài liệu gốc cần đối chiếu bổ sung: {needed_doc}." if needed_doc else ""
    return office, body + tail, urls


def build_sample_qa_library() -> dict:
    l1 = json.loads(L1_PATH.read_text(encoding="utf-8"))
    l2 = json.loads(L2_PATH.read_text(encoding="utf-8"))
    bridge = json.loads(BRIDGE_PATH.read_text(encoding="utf-8"))

    tier_b_by_id = {e["entry_id"]: e for e in l2.get("tier_b_compiled_answers", [])}
    bridge_by_qid = {m["question_id"]: m for m in bridge.get("mappings", [])}
    tier_a_map = _build_tier_a_excerpt_map()

    items: list[dict] = []
    origin_counts = {
        "verified_tier_b": 0,
        "tier_a_official": 0,
        "tier_a_mock": 0,
        "expired_or_unverified": 0,
        "sample_draft": 0,
    }
    cat_counts: dict[str, int] = {}
    prov_counts: dict[str, int] = {}

    for q in l1["questions"]:
        qid = q["question_id"]
        category = q["category"]
        provenance = q["provenance"]
        freq = int(q.get("frequency", 0) or 0)
        q_text = q["canonical_question"]
        bm = bridge_by_qid.get(qid, {})
        status = bm.get("status", "chua_co_du_lieu")
        needed_doc = bm.get("needed_document", "")

        cat_counts[category] = cat_counts.get(category, 0) + 1
        prov_counts[provenance] = prov_counts.get(provenance, 0) + 1

        if status == "grounded_tier_b" and bm.get("tier_b_entry_ids"):
            entry = tier_b_by_id[bm["tier_b_entry_ids"][0]]
            origin_counts["verified_tier_b"] += 1
            items.append({
                "question_id": qid,
                "category": category,
                "provenance": provenance,
                "frequency": freq,
                "question": q_text,
                "answer_origin": "verified_tier_b",
                "confidence_tier": entry.get("confidence_tier", "B"),
                "is_sample_draft": False,
                "sample_answer": entry["answer"],
                "office_contact": entry.get("source_title", "Nguồn chính thức ĐHHP / Bộ GD&ĐT"),
                "source_title": entry.get("source_title", ""),
                "source_urls": list(entry.get("source_urls") or ([entry["source_url"]] if entry.get("source_url") else [])),
                "verified_date": entry.get("verified_date", ""),
                "valid_until": entry.get("valid_until") or "",
                "citations": [],
                "needed_document": "",
            })
        elif status == "grounded_tier_a" and bm.get("tier_a_citations"):
            origin_counts["tier_a_official"] += 1
            cites = bm["tier_a_citations"]
            parts: list[str] = []
            for c in cites[:2]:
                rid, aid = c["rid"], c["aid"]
                if (rid, aid) in tier_a_map:
                    reg_title, art_heading, clauses_txt = tier_a_map[(rid, aid)]
                    parts.append(f"Theo {reg_title} ({rid}) — {aid} ({art_heading}):\n{clauses_txt}")
            sample_ans = "\n\n".join(parts) if parts else f"Theo văn bản chính thức {', '.join(c['rid'] + ' ' + c['aid'] for c in cites)}."
            items.append({
                "question_id": qid,
                "category": category,
                "provenance": provenance,
                "frequency": freq,
                "question": q_text,
                "answer_origin": "tier_a_official",
                "confidence_tier": "A",
                "is_sample_draft": False,
                "sample_answer": sample_ans,
                "office_contact": "Văn bản quy định chính thức Trường Đại học Hải Phòng (Tầng A)",
                "source_title": f"{cites[0]['rid']} · {cites[0]['aid']}",
                "source_urls": ["https://dhhp.edu.vn/"],
                "verified_date": "2026-12-24",
                "valid_until": "",
                "citations": cites,
                "needed_document": "",
            })
        elif status == "grounded_tier_a_mock" and bm.get("tier_a_citations"):
            origin_counts["tier_a_mock"] += 1
            cites = bm["tier_a_citations"]
            parts: list[str] = []
            for c in cites[:2]:
                rid, aid = c["rid"], c["aid"]
                if (rid, aid) in tier_a_map:
                    reg_title, art_heading, clauses_txt = tier_a_map[(rid, aid)]
                    parts.append(f"[QUY CHẾ MÔ PHỎNG MOCK] {reg_title} — {aid} ({art_heading}):\n{clauses_txt}")
            sample_ans = "\n\n".join(parts) if parts else f"[QUY CHẾ MÔ PHỎNG MOCK] Tham chiếu {', '.join(c['rid'] + ' ' + c['aid'] for c in cites)}."
            items.append({
                "question_id": qid,
                "category": category,
                "provenance": provenance,
                "frequency": freq,
                "question": q_text,
                "answer_origin": "tier_a_mock",
                "confidence_tier": "MOCK",
                "is_sample_draft": False,
                "sample_answer": sample_ans,
                "office_contact": "Kho quy chế mô phỏng Tầng A (chờ thay văn bản chính thức ĐHHP)",
                "source_title": f"{cites[0]['rid']} · {cites[0]['aid']}",
                "source_urls": [],
                "verified_date": "",
                "valid_until": "",
                "citations": cites,
                "needed_document": needed_doc,
            })
        elif status in {"qua_han_ra_soat", "unverified_tier_c"}:
            origin_counts["expired_or_unverified"] += 1
            tb_ids = bm.get("tier_b_entry_ids") or []
            entry = tier_b_by_id.get(tb_ids[0]) if tb_ids else None
            office, draft_ans, urls = _compose_sample_draft(q_text, category, needed_doc)
            if entry and status == "qua_han_ra_soat":
                prefix = (
                    f"[LƯU Ý HẾT HIỆU LỰC — CHỜ CẬP NHẬT ĐỢT MỚI]\n"
                    f"Thông báo gần nhất ({entry.get('source_title')}) đã hết hiệu lực từ {entry.get('valid_until') or entry.get('review_deadline')}. "
                    f"Nội dung tham khảo trước đây:\n{entry['answer']}\n\n"
                )
                sample_ans = prefix + f"• Văn bản cần cập nhật: {needed_doc}"
                urls = list(entry.get("source_urls") or urls)
            else:
                sample_ans = draft_ans
            items.append({
                "question_id": qid,
                "category": category,
                "provenance": provenance,
                "frequency": freq,
                "question": q_text,
                "answer_origin": "expired_or_unverified",
                "confidence_tier": "SAMPLE",
                "is_sample_draft": True,
                "sample_answer": sample_ans,
                "office_contact": office,
                "source_title": entry.get("source_title", "") if entry else "",
                "source_urls": urls,
                "verified_date": entry.get("verified_date", "") if entry else "",
                "valid_until": entry.get("valid_until", "") if entry else "",
                "citations": [],
                "needed_document": needed_doc,
            })
        else:
            origin_counts["sample_draft"] += 1
            office, draft_ans, urls = _compose_sample_draft(q_text, category, needed_doc)
            items.append({
                "question_id": qid,
                "category": category,
                "provenance": provenance,
                "frequency": freq,
                "question": q_text,
                "answer_origin": "sample_draft",
                "confidence_tier": "SAMPLE",
                "is_sample_draft": True,
                "sample_answer": draft_ans,
                "office_contact": office,
                "source_title": "",
                "source_urls": urls,
                "verified_date": "",
                "valid_until": "",
                "citations": [],
                "needed_document": needed_doc,
            })

    # Attach symmetric folded_question and folded_text fields to every item (internal search only)
    for it in items:
        it["folded_question"] = fold_vi(it.get("question", ""))
        it["folded_text"] = fold_vi(
            f"{it.get('question_id', '')} {it.get('question', '')} "
            f"{it.get('sample_answer', '')} {it.get('category', '')} "
            f"{it.get('office_contact', '')} {it.get('needed_document', '')}"
        )

    # Sort primarily by frequency descending (most asked real HPU questions first), then question_id
    items.sort(key=lambda x: (-x["frequency"], x["question_id"]))

    return {
        "schema_version": "1.0",
        "library_name": "Thư viện Câu hỏi & Câu trả lời mẫu (500 câu song song với Văn bản quy định)",
        "description": (
            "Thư viện song song bổ sung vào Thư viện kiến thức (/library): hợp nhất toàn bộ 500 câu hỏi "
            "từ Thư viện 1 kèm câu trả lời từ văn bản chính thức ĐHHP (Tầng A & Tầng B) và câu "
            "trả lời mẫu tham khảo có gắn nhãn chờ đối chiếu văn bản gốc."
        ),
        "grounding_policy": (
            "Chỉ các mục `verified_tier_b` (Tin cậy A/B còn hiệu lực) và văn bản Tầng A mới được hệ thống "
            "trả lời trực tiếp trong `/api/ask`; các mục `sample_draft` chỉ hiển thị làm tài liệu tham khảo "
            "và khung biên soạn trong Thư viện kiến thức để giữ an toàn chống ảo giác."
        ),
        "summary": {
            "total_questions": len(items),
            "by_origin": origin_counts,
            "by_provenance": prov_counts,
            "by_category": [
                {"category": k, "count": v}
                for k, v in sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
            ],
        },
        "items": items,
    }


def main() -> None:
    payload = build_sample_qa_library()
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")
    print("Summary:", json.dumps(payload["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
