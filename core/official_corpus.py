"""Official Hai Phong University (HPU) regulation & administrative document corpus.

Replaces the legacy `[MOCK]` sample regulations in runtime production with
100%-verified official HPU regulations, decisions, plans, and notices compiled
from stamped PDFs, Zalo My Documents (`NCKH_ThuVien`), and the live OneGate portal.
Every entry has `is_mock=False` and real `valid_from` / `valid_until` metadata.
"""
from __future__ import annotations

from typing import List

from .models import Article, Clause, Regulation


_OFFICIAL_DOCS: list[dict] = [
    # 1. FULL OFFICIAL REGULATION: 2079/QĐ-ĐHHP (29/06/2022) — 9 Articles
    {
        "rid": "2079/QĐ-ĐHHP",
        "title": "Quy định chuẩn đầu ra Ngoại ngữ, Tin học trình độ đại học của Trường Đại học Hải Phòng",
        "category": "Chứng chỉ & chuẩn đầu ra",
        "version": "2022 (QĐ 2079/QĐ-ĐHHP)",
        "valid_from": "2022-06-29",
        "valid_until": None,
        "issuer": "Hiệu trưởng Trường Đại học Hải Phòng (PGS.TS Nguyễn Hoài Nam)",
        "articles": [
            {
                "aid": "Điều 1",
                "heading": "Phạm vi điều chỉnh và đối tượng áp dụng",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Văn bản này quy định chuẩn đầu ra Ngoại ngữ, chuẩn đầu ra Tin học trình độ đại học "
                            "(ban hành kèm theo Quyết định số 2079/QĐ-ĐHHP ngày 29/06/2022 của Hiệu trưởng Trường Đại học Hải Phòng), "
                            "bao gồm: Chuẩn đầu ra Ngoại ngữ, Tin học; Tổ chức học tập chuẩn đầu ra; Công nhận đạt chuẩn đầu ra "
                            "của các chương trình đào tạo do Trường Đại học Hải Phòng cấp bằng."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Quy định 2079/QĐ-ĐHHP được áp dụng khi xét công nhận tốt nghiệp và cấp bằng tốt nghiệp "
                            "cho sinh viên đối với các khóa tuyển sinh sau ngày 03/05/2021 và sinh viên chính quy từ Khóa 22 trở đi, "
                            "thay thế Quyết định số 207/QĐ-ĐHHP ngày 28/03/2019. Sinh viên Khóa 21 trở về trước tiếp tục áp dụng theo QĐ 207/QĐ-ĐHHP."
                        ),
                    },
                    {
                        "cid": "3",
                        "content": (
                            "Quy định về chuẩn đầu ra Ngoại ngữ không áp dụng đối với sinh viên là người nước ngoài học tập tại Trường. "
                            "Quy định về chuẩn đầu ra Tin học không áp dụng đối với sinh viên thuộc nhóm ngành Công nghệ thông tin."
                        ),
                    },
                    {
                        "cid": "4",
                        "content": (
                            "Sinh viên học cùng lúc hai chương trình (song ngành) chỉ áp dụng chuẩn đầu ra Ngoại ngữ, Tin học "
                            "cho chương trình thứ nhất và được bảo lưu cho chương trình thứ hai mà sinh viên theo học tại Trường."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 2",
                "heading": "Chuẩn đầu ra Ngoại ngữ và Chuẩn đầu ra Tin học (Bảng 1)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Chuẩn đầu ra Ngoại ngữ tối thiểu theo Bảng 1 của Quyết định 2079/QĐ-ĐHHP: "
                            "Ngành Ngôn ngữ Anh và Sư phạm Tiếng Anh đạt Tiếng Trung HSK cấp độ 3 hoặc Tiếng Nhật JLPT-N4; "
                            "Ngành Ngôn ngữ Trung Quốc đạt Tiếng Anh Bậc 3/6 (Khung NLNN Việt Nam) hoặc Tiếng Nhật JLPT-N4; "
                            "Ngành Sư phạm Anh – Nhật đạt Tiếng Nhật JLPT-N3; "
                            "Ngành Sư phạm Anh – Hàn đạt Tiếng Hàn Topik II cấp độ 3; "
                            "Các ngành trọng điểm đạt Tiếng Anh B1 theo Khung tham chiếu châu Âu CEFR; "
                            "Các ngành đào tạo khác đạt Tiếng Anh Bậc 3/6 (Khung NLNN Việt Nam) hoặc Tiếng Trung HSK cấp độ 3."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Chuẩn đầu ra Tin học: Sinh viên tốt nghiệp các ngành, chuyên ngành đào tạo trình độ đại học của Trường "
                            "phải đạt Chuẩn kỹ năng sử dụng Công nghệ thông tin cơ bản theo Thông tư số 03/2014/TT-BTTTT ngày 11/03/2014 "
                            "của Bộ trưởng Bộ Thông tin và Truyền thông (trừ sinh viên nhóm ngành Công nghệ thông tin)."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 3",
                "heading": "Ngôn ngữ, chứng chỉ được chấp nhận và nguyên tắc quy đổi chuẩn đầu ra",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Sinh viên có thể lựa chọn thi đánh giá năng lực ngoại ngữ, tin học do Trường Đại học Hải Phòng tổ chức "
                            "hoặc nộp văn bằng, chứng chỉ ngoại ngữ quốc tế / chứng chỉ ứng dụng CNTT cơ bản hợp lệ do các tổ chức khảo thí, "
                            "đơn vị được Bộ Giáo dục và Đào tạo hoặc Bộ Thông tin và Truyền thông cấp phép cấp, còn thời hạn sử dụng theo quy định "
                            "để đề nghị xét công nhận đạt chuẩn đầu ra."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 4",
                "heading": "Tổ chức học tập chuẩn đầu ra Ngoại ngữ, Tin học",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Hình thức đào tạo chính quy: Phòng Đào tạo tổ chức đăng ký học tập chuẩn đầu ra Ngoại ngữ, Tin học cho sinh viên; "
                            "số lượng sinh viên để tổ chức lớp học tối thiểu 30 sinh viên/lớp học. Sinh viên sau khi thi chưa đạt chuẩn đầu ra "
                            "có thể đăng ký học bổ sung kiến thức tại Phòng Đào tạo hoặc cơ sở giáo dục đào tạo khác ngoài Trường."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Hình thức đào tạo vừa làm vừa học: Trung tâm Tin học, Ngoại ngữ & Đào tạo thường xuyên tổ chức các lớp học và thi "
                            "chuẩn đầu ra Ngoại ngữ, Tin học cho sinh viên có nhu cầu với quy mô tối thiểu 30 sinh viên/lớp học."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 5",
                "heading": "Nội dung thi, hình thức thi và điểm đạt chuẩn đầu ra",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Chuẩn đầu ra Tiếng Anh: Gồm 03 bài chia làm 4 kỹ năng — Bài 1 gồm Đọc (30 điểm) và Viết (30 điểm), "
                            "Bài 2 Nghe hiểu (20 điểm), Bài 3 Nói (20 điểm). Sinh viên đạt từ 60/100 điểm trở lên theo thang điểm tổng 100 "
                            "và điểm thi mỗi phần thi kỹ năng không dưới 30% được công nhận đạt chuẩn đầu ra Tiếng Anh."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Chuẩn đầu ra Tiếng Trung, Tiếng Nhật, Tiếng Hàn: "
                            "Tiếng Trung gồm 03 kỹ năng Nghe, Đọc, Viết — đạt từ 180/300 điểm trở lên; "
                            "Tiếng Nhật gồm 03 phần kiến thức ngôn ngữ, đọc hiểu, nghe hiểu (60 điểm/phần) — đạt từ 90/180 điểm trở lên và không phần nào dưới 19 điểm "
                            "(riêng Sư phạm Anh – Nhật tương đương JLPT N3 phải đạt từ 95/180 điểm trở lên và không phần nào dưới 19 điểm); "
                            "Tiếng Hàn (Sư phạm Anh – Hàn tương đương Topik II cấp độ 3) gồm 03 kỹ năng Nghe, Viết, Đọc hiểu — đạt từ 120/300 điểm trở lên."
                        ),
                    },
                    {
                        "cid": "3",
                        "content": (
                            "Chuẩn đầu ra Tin học: Gồm 02 phần Lý thuyết và Thực hành; sinh viên đạt từ 5/10 điểm trở lên cho từng phần thi được công nhận đạt chuẩn đầu ra Tin học. "
                            "Phần trắc nghiệm lý thuyết bao gồm 06 mô-đun kỹ năng cơ bản: IU01 (Hiểu biết về CNTT cơ bản), IU02 (Sử dụng máy tính cơ bản), "
                            "IU03 (Xử lý văn bản cơ bản), IU04 (Sử dụng bảng tính cơ bản), IU05 (Sử dụng trình chiếu cơ bản) và IU06 (Sử dụng Internet cơ bản). "
                            "Phần thực hành gồm 01 bài thực hành Microsoft Word, 01 bài thực hành Microsoft Excel và 01 bài thực hành Microsoft PowerPoint."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 6",
                "heading": "Điều kiện công nhận đạt Chuẩn đầu ra Ngoại ngữ, Tin học (Bảng 2 & Bảng 3)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Quy đổi chứng chỉ quốc tế Ngoại ngữ theo Bảng 2 (QĐ 2079/QĐ-ĐHHP): "
                            "Tiếng Anh Bậc 3/6 tương đương IELTS 4.0–4.5, TOEIC 450, TOEFL PBT 450–477, TOEFL CBT 133–153, TOEFL iBT 45–53 hoặc Cambridge PET (pass); "
                            "Bậc 4/6 tương đương IELTS 5.0–5.5, TOEIC 750, TOEFL PBT 527–550, CBT 173–197, iBT 61–71, Cambridge FCE (pass); "
                            "Bậc 5/6 tương đương IELTS 6.0–6.5, TOEIC 850, Cambridge CAE (pass); Bậc 6/6 tương đương IELTS 7.0–7.5, TOEIC 910, Cambridge CPE (pass). "
                            "Tiếng Trung: Bậc 3 = HSK cấp độ 3, Bậc 4 = HSK 4, Bậc 5 = HSK 5. "
                            "Tiếng Nhật: Bậc 3 = JLPT N4, Bậc 4 = JLPT N3, Bậc 5 = JLPT N2. "
                            "Tiếng Hàn: Bậc 3 = Topik II cấp độ 3, Bậc 4 = Topik II cấp độ 4, Bậc 5 = Topik II cấp độ 5. "
                            "Sinh viên có bằng tốt nghiệp đại học Ngoại ngữ được công nhận đạt chuẩn đầu ra Ngoại ngữ."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Quy đổi chứng chỉ Tin học theo Bảng 3 (QĐ 2079/QĐ-ĐHHP): "
                            "Chứng chỉ ứng dụng CNTT cơ bản theo Thông tư 03/2014/TT-BTTTT; "
                            "IC3 (Certiport Hoa Kỳ): Máy tính căn bản ≥ 650, Phần mềm máy tính ≥ 720, Kết nối trực tuyến ≥ 620; "
                            "MOS (Microsoft Office Specialist — Certiport): MOS Word ≥ 700, MOS Excel ≥ 700, MOS PowerPoint ≥ 700; "
                            "ICDL (ICDL Asia / ICDL Việt Nam): 05 mô-đun mỗi mô-đun ≥ 270 điểm (ICT, Mạng trực tuyến, Xử lý văn bản, Bảng tính, Trình chiếu). "
                            "Sinh viên có bằng tốt nghiệp đại học, cao đẳng, trung cấp thuộc nhóm ngành Công nghệ thông tin được công nhận đạt chuẩn đầu ra Tin học."
                        ),
                    },
                    {
                        "cid": "3",
                        "content": (
                            "Công nhận đạt chuẩn đầu ra theo điểm trung bình chung (TBC) học phần trong chương trình đào tạo: "
                            "Sinh viên có điểm các học phần Ngoại ngữ đạt và điểm TBC các học phần Ngoại ngữ từ 7,0 trở lên (thang điểm 10) "
                            "được công nhận đạt chuẩn đầu ra Ngoại ngữ (áp dụng cho Ngoại ngữ 2 của Ngôn ngữ Anh/Trung/SP Tiếng Anh và Ngoại ngữ cơ sở của các ngành còn lại; "
                            "KHÔNG áp dụng đối với sinh viên ngành trọng điểm, Sư phạm Anh – Hàn và Sư phạm Anh – Nhật). "
                            "Sinh viên có điểm học phần Tin học đạt và điểm TBC các học phần Tin học cơ sở từ 7,0 trở lên (thang điểm 10) được công nhận đạt chuẩn đầu ra Tin học."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 7",
                "heading": "Quy trình và thời hạn xét công nhận đạt chuẩn đầu ra",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Sinh viên đủ điều kiện công nhận chuẩn đầu ra bằng văn bằng, chứng chỉ nộp đơn kèm bản sao có chứng thực và bản gốc văn bằng, chứng chỉ "
                            "về Phòng Khảo thí & Đảm bảo chất lượng (đối với hệ chính quy; kết hợp thủ tục OneGate KTDB02/KTDB05) "
                            "hoặc Trung tâm Ngoại ngữ, Tin học & Đào tạo thường xuyên (đối với hệ vừa làm vừa học) để kiểm tra, đối chiếu xác nhận."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Phòng Khảo thí & Đảm bảo chất lượng (hệ chính quy) hoặc Trung tâm Ngoại ngữ, Tin học & ĐTTX (hệ VLVH) "
                            "thông báo kết quả xét công nhận đạt chuẩn đầu ra cho sinh viên trên Cổng thông tin điện tử Trường Đại học Hải Phòng "
                            "sau 20 ngày làm việc kể từ ngày tiếp nhận đủ hồ sơ."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 8–9",
                "heading": "Tổ chức thực hiện, trách nhiệm của sinh viên và hiệu lực thi hành (QĐ 2079/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Phòng Đào tạo chủ trì tổ chức học tập CĐR cho hệ chính quy; Phòng Khảo thí & Đảm bảo chất lượng chủ trì tổ chức thi, "
                            "kiểm tra chứng chỉ và xét công nhận đạt CĐR hệ chính quy; các Khoa phổ biến quy định đến sinh viên; "
                            "sinh viên chịu trách nhiệm hoàn thành CĐR Ngoại ngữ và Tin học trước khi xét công nhận tốt nghiệp và hoàn toàn chịu trách nhiệm về tính xác thực của chứng chỉ nộp."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Quyết định 2079/QĐ-ĐHHP ngày 29/06/2022 có hiệu lực thi hành kể từ ngày ký, áp dụng cho các khóa tuyển sinh sau ngày 03/05/2021 "
                            "và sinh viên chính quy từ Khóa 22 trở đi, thay thế Quyết định số 207/QĐ-ĐHHP ngày 28/03/2019."
                        ),
                    },
                ],
            },
        ],
    },
    # 2. 1063/QĐ-ĐHHP — Nội quy phòng học, giảng đường (đầy đủ 09 quy định gốc)
    {
        "rid": "1063/QĐ-ĐHHP",
        "title": "Nội quy phòng học, giảng đường Trường Đại học Hải Phòng (QĐ 1063/QĐ-ĐHHP)",
        "category": "Ký túc xá & đời sống",
        "version": "2026 (QĐ 1063/QĐ-ĐHHP)",
        "valid_from": "2026-03-30",
        "valid_until": None,
        "issuer": "Hiệu trưởng Trường Đại học Hải Phòng (PGS.TS Nguyễn Thị Thanh Nhàn)",
        "articles": [
            {
                "aid": "Mục 1 (Khoản 1–3)",
                "heading": "Giờ mở, đóng cửa phòng học, trang phục, đúng giờ và tiết kiệm điện nước",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Khoản 1 (QĐ 1063/QĐ-ĐHHP ngày 30/03/2026): Nhân viên quản lý giảng đường thực hiện mở cửa phòng học theo lịch học, lịch thi "
                            "chậm nhất 10 phút trước khi bắt đầu giờ học/thi; kiểm tra tài sản, tắt các thiết bị điện và khóa cửa chậm nhất 01 giờ sau khi kết thúc buổi học/thi."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Khoản 2 (QĐ 1063/QĐ-ĐHHP): Giảng viên, sinh viên, học viên khi đến giảng đường mặc trang phục gọn gàng, lịch sự; "
                            "thực hiện nghiêm túc văn hóa học đường và Quy tắc ứng xử tại Quyết định 3693/QĐ-ĐHHP ngày 24/09/2025 (người học) và Quyết định 3889/QĐ-ĐHHP ngày 06/10/2025 (viên chức)."
                        ),
                    },
                    {
                        "cid": "3",
                        "content": (
                            "Khoản 3 (QĐ 1063/QĐ-ĐHHP): Giảng viên, người học phải có mặt tại phòng học đúng giờ theo quy định; "
                            "sử dụng, khai thác các thiết bị dạy học đúng mục đích; thực hiện tiết kiệm điện, nước, tận dụng tối đa ánh sáng tự nhiên."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2 (Khoản 4–5)",
                "heading": "Trật tự lớp học, xin phép ra ngoài và quy định cấm ăn uống, hút thuốc, điện thoại",
                "clauses": [
                    {
                        "cid": "4",
                        "content": (
                            "Khoản 4 (QĐ 1063/QĐ-ĐHHP): Trong giờ học/giờ thi, sinh viên, học viên phải giữ trật tự, chấp hành các yêu cầu chuyên môn của giảng viên, cán bộ coi thi; "
                            "không làm việc riêng, không gây ảnh hưởng đến lớp học; trường hợp cần thiết ra ngoài phải được sự đồng ý của giảng viên hoặc cán bộ coi thi."
                        ),
                    },
                    {
                        "cid": "5",
                        "content": (
                            "Khoản 5 (QĐ 1063/QĐ-ĐHHP): Không được mang và sử dụng đồ ăn, thức uống trong phòng học; không hút thuốc, không sử dụng rượu bia trong giảng đường; "
                            "không sử dụng điện thoại, thiết bị gây mất tập trung trong giờ học (trừ trường hợp phục vụ học tập theo yêu cầu của giảng viên); không gây ồn ào ảnh hưởng đến các lớp học khác."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 3 (Khoản 6–7)",
                "heading": "Giữ gìn vệ sinh, bảo vệ tài sản bàn ghế và nghiêm cấm vật cháy nổ, vũ khí",
                "clauses": [
                    {
                        "cid": "6",
                        "content": (
                            "Khoản 6 (QĐ 1063/QĐ-ĐHHP): Giữ gìn vệ sinh môi trường, bỏ rác đúng nơi quy định; không dán băng dính, viết, vẽ lên bàn ghế, tường, thiết bị; "
                            "không chạy, nhảy hoặc ngồi lên bàn; không đạp chân lên tường, lan can, hành lang lớp học; không tự ý di chuyển bàn ghế, tài sản ra khỏi phòng học; "
                            "trường hợp thay đổi bố trí để phục vụ học tập phải sắp xếp lại như ban đầu sau khi kết thúc."
                        ),
                    },
                    {
                        "cid": "7",
                        "content": (
                            "Khoản 7 (QĐ 1063/QĐ-ĐHHP): Nghiêm cấm mang chất dễ cháy, nổ, chất độc hại, vũ khí, hung khí và các vật dụng bị cấm theo quy định của pháp luật vào giảng đường."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 4 (Khoản 8–9)",
                "heading": "Thủ tục đăng ký mượn phòng học ngoài thời khóa biểu và xử lý vi phạm",
                "clauses": [
                    {
                        "cid": "8",
                        "content": (
                            "Khoản 8 (QĐ 1063/QĐ-ĐHHP): Các tổ chức, cá nhân có nhu cầu sử dụng phòng học, giảng đường ngoài thời khóa biểu "
                            "phải đăng ký phòng học trên hệ thống hoặc làm giấy đề nghị gửi Trung tâm Phục vụ Nội trú và được Nhà trường phê duyệt, "
                            "đồng thời phải chấp hành đầy đủ các quy định của Nhà trường khi sử dụng phòng học, giảng đường."
                        ),
                    },
                    {
                        "cid": "9",
                        "content": (
                            "Khoản 9 (QĐ 1063/QĐ-ĐHHP): Giảng viên, sinh viên, học viên và các tổ chức, cá nhân có liên quan có trách nhiệm thực hiện nghiêm túc Nội quy này. "
                            "Mọi trường hợp vi phạm tùy theo mức độ sẽ bị xử lý theo quy định của Nhà trường và pháp luật hiện hành."
                        ),
                    },
                ],
            },
        ],
    },
    # 3. 3485/TB-ĐHHP — Quy định mặc đồng phục sinh viên
    {
        "rid": "3485/TB-ĐHHP",
        "title": "Thông báo thực hiện quy định mặc đồng phục đối với sinh viên từ năm học 2026–2027",
        "category": "Ký túc xá & đời sống",
        "version": "2026 (TB 3485/TB-ĐHHP)",
        "valid_from": "2026-08-15",
        "valid_until": None,
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Đối tượng áp dụng và lộ trình chuyển đổi mẫu đồng phục cũ – mới",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Áp dụng từ năm học 2026–2027 cho toàn bộ sinh viên đại học chính quy văn bằng thứ nhất. "
                            "Sinh viên từ Khóa K27 trở đi thực hiện đồng bộ theo mẫu đồng phục mới; "
                            "sinh viên các khóa K24, K25, K26 tiếp tục được sử dụng đồng phục hiện có (khuyến khích bổ sung mẫu mới khi có nhu cầu)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Các trường hợp bắt buộc mặc đồng phục, quy cách giày dép và đầu mối hỗ trợ SSC",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Sinh viên bắt buộc mặc đồng phục vào Thứ Hai hằng tuần khi đến Trường học tập, sinh hoạt; "
                            "khi dự lễ, sự kiện, hội nghị, hội thảo, hoạt động tập thể; khi tham gia kỳ thi, làm thủ tục hành chính tại Trường "
                            "và khi đi thực tế, thực hành, thực tập (riêng sinh viên Sư phạm mặc đồng phục sư phạm khi thực hành, thực tập tại cơ sở giáo dục)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Quy cách gồm 03 nhóm: Đồng phục chung (áo sơ mi, áo polo, áo khoác đồng phục), Đồng phục thể thao (giờ GDTC/thể thao), "
                            "và Đồng phục sư phạm (áo sơ mi, áo polo, áo khoác Blazer). Trang phục gọn gàng, đi giày hoặc dép có quai hậu, không tự ý sửa kiểu dáng, màu sắc, logo. "
                            "Đầu mối hướng dẫn đăng ký, nhận bổ sung hoặc đổi size: Trung tâm Hỗ trợ, Tư vấn và Dịch vụ sinh viên (SSC — Phòng 101, Nhà A7)."
                        ),
                    },
                ],
            },
        ],
    },
    # 4. 4382/TB-ĐHHP — Thu học phí, phí & Lịch thu học phí năm học 2026–2027
    {
        "rid": "4382/TB-ĐHHP",
        "title": "Thông báo thu học phí, phí và Lịch thu học phí năm học 2026–2027 (HK I & HK II)",
        "category": "Học phí",
        "version": "2026–2027 (TB 4382/TB-ĐHHP)",
        "valid_from": "2026-10-07",
        "valid_until": "2027-08-31",
        "issuer": "Trường Đại học Hải Phòng (Phòng Kế hoạch – Tài chính)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Lịch thu học phí chính thức năm học 2026–2027 (phối hợp TB 3465/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Đợt Học kỳ I và học kỳ phụ học kỳ I (sinh viên hệ chính quy K24, K25, K26, các khóa còn nghĩa vụ học phí và K27 theo kế hoạch nhập học): "
                            "thời gian thu từ 08/10/2026 đến 25/10/2026."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Đợt Học kỳ II – đợt 1 (áp dụng cho sinh viên Khóa K24): thời gian thu dự kiến từ 24/01/2027 đến 31/01/2027. "
                            "Đợt Học kỳ II – đợt 2 (áp dụng cho sinh viên các khóa K25, K26, K27 và các khóa còn lại): thời gian thu dự kiến từ 01/03/2027 đến 20/03/2027. "
                            "Các đợt học kỳ phụ tiếp theo theo Thông báo 3465/TB-ĐHHP: học kỳ phụ HK II từ 12/04/2027 đến 25/04/2027; học kỳ phụ (Hè 2027) từ 19/07/2027 đến 01/08/2027."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Hình thức thanh toán trực tuyến, phí hoạt động 100.000đ và xử lý nợ học phí",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Căn cứ Quyết định số 3457/QĐ-ĐHHP ngày 13/08/2026 về mức thu học phí năm học 2026–2027, sinh viên thanh toán trực tuyến học phí (chính khóa, học lại, cải thiện điểm, chương trình 2) "
                            "và phí hỗ trợ hoạt động sinh viên 100.000đ/Học kỳ/Sinh viên trên Cổng thông tin sinh viên eHPUni (https://sv.dhhp.edu.vn). "
                            "Giao dịch chỉ hoàn thành khi hệ thống báo “Thanh toán thành công”."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Sau thời gian thu học phí, sinh viên chưa hoàn thành nghĩa vụ học phí sẽ không có tên trong danh sách thi kết thúc học phần "
                            "và thuộc diện rà soát xử lý thôi học theo Thông báo 5961/TB-ĐHHP. Nếu chuyển khoản lỗi hoặc chưa gạch nợ, liên hệ Phòng Kế hoạch – Tài chính "
                            "(ĐT: 0225.3.591.136) hoặc nộp thủ tục OneGate KHTC02 (Xác nhận đã nộp học phí)."
                        ),
                    },
                ],
            },
        ],
    },
    # 5. 5680/TB-ĐHHP — BHYT bắt buộc năm 2027
    {
        "rid": "5680/TB-ĐHHP",
        "title": "Thông báo triển khai Bảo hiểm y tế bắt buộc sinh viên K24, K25, K26 năm 2027",
        "category": "Học phí",
        "version": "2027 (TB 5680/TB-ĐHHP)",
        "valid_from": "2026-12-07",
        "valid_until": "2027-12-31",
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Mức đóng Bảo hiểm y tế bắt buộc năm 2027 theo từng khóa học",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo số 5680/TB-ĐHHP ngày 07/12/2026 (căn cứ NĐ 188/2025/NĐ-CP, NĐ 233/2025/NĐ-CP, TT 116/2025/TT-BTC và QĐ 366/QĐ-BHXH): "
                            "Áp dụng đối với sinh viên đại học chính quy K24, K25, K26 có thẻ BHYT hết hạn ngày 31/12/2026. "
                            "Sinh viên Đại học Khóa K25, K26 có mức đóng 683.100 đồng cho thời hạn thẻ 12 tháng (từ 01/01/2027 đến hết 31/12/2027); "
                            "sinh viên Đại học Khóa K24 có mức đóng 398.475 đồng cho thời hạn thẻ 07 tháng (từ 01/01/2027 đến hết 31/07/2027)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Hướng dẫn thanh toán qua HPUni's Onboard và miễn trừ khi đã có thẻ BHYT",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Sinh viên đăng nhập https://onboard.dhhp.edu.vn bằng tài khoản eHPUni, chọn mục Bảo hiểm y tế, kiểm tra thông tin và quét mã QR thanh toán "
                            "(thời hạn nộp đợt chính từ 08/12/2026 đến 18/12/2026). Hỗ trợ kỹ thuật thanh toán QR: Phòng Kế hoạch – Tài chính hoặc CITADT."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Sinh viên đã có thẻ BHYT còn giá trị theo đối tượng thân nhân lực lượng vũ trang, hộ nghèo, cận nghèo, bảo trợ xã hội hoặc thẻ BHYT tại địa phương "
                            "không phải đóng qua Trường mà thực hiện khai báo thông tin mã thẻ và nộp bản photo thẻ tại Phòng Chính trị – Công tác sinh viên (Phòng 107, Nhà A6) trước 25/12/2026."
                        ),
                    },
                ],
            },
        ],
    },
    # 6. 4671/TB-ĐHHP — Email @hpuni.edu.vn & Office 365 200GB
    {
        "rid": "4671/TB-ĐHHP",
        "title": "Thông báo cấp tài khoản Email (@hpuni.edu.vn) và dịch vụ Microsoft Office 365 miễn phí",
        "category": "Giấy tờ, hành chính & tài khoản sinh viên",
        "version": "2026 (TB 4671/TB-ĐHHP)",
        "valid_from": "2026-10-20",
        "valid_until": None,
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Cấp Email đuôi @hpuni.edu.vn, dung lượng 200 GB và cách lấy tài khoản",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Trường Đại học Hải Phòng cấp miễn phí cho sinh viên tài khoản Email định danh đuôi @hpuni.edu.vn kèm Microsoft Office 365 "
                            "(tổng 200 GB lưu trữ: 100 GB Email + 100 GB OneDrive, cùng Teams, Office web/mobile, Forms, SharePoint, Sway). "
                            "Sinh viên truy cập https://onboard.dhhp.edu.vn (bằng tài khoản eHPUni) để nhận Email và mật khẩu lần đầu, sau đó đăng nhập tại http://mail.hpuni.edu.vn hoặc https://outlook.office.com/mail/."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Hỗ trợ quên mật khẩu và quy định thu hồi tài khoản",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Khi quên mật khẩu hoặc gặp lỗi đăng nhập hộp thư, sinh viên gửi yêu cầu tới Email Support@hpuni.edu.vn "
                            "hoặc liên hệ Trung tâm Ứng dụng CNTT và Chuyển đổi số (CITADT — Chuyên viên Nguyễn Duy Đức, ĐT: 0376.762.034). "
                            "Thời hạn dùng theo chính sách Microsoft; tài khoản bị thu hồi nếu có quyết định buộc thôi học, vượt dung lượng quá 03 lần cảnh báo hoặc vi phạm pháp luật."
                        ),
                    },
                ],
            },
        ],
    },
    # 7. 4438/TB-ĐHHP & 4643/TB-ĐHHP — Miễn giảm học phí NĐ 238/2025 & HTCPHT
    {
        "rid": "4438/TB-ĐHHP",
        "title": "Thông báo chế độ Miễn, giảm học phí (NĐ 238/2025/NĐ-CP), Hỗ trợ chi phí học tập & Trợ cấp xã hội",
        "category": "Học bổng & hỗ trợ",
        "version": "2026–2027 (TB 4438 & 4643/TB-ĐHHP)",
        "valid_from": "2026-10-09",
        "valid_until": "2027-08-31",
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Miễn, giảm học phí theo Nghị định 238/2025/NĐ-CP (TB 4438/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 4438/TB-ĐHHP (09/10/2026): Sinh viên thuộc diện miễn 100%, giảm 70% hoặc giảm 50% học phí theo Nghị định số 238/2025/NĐ-CP "
                            "(các nhóm Mã ĐT 01–07: người có công và thân nhân, sinh viên khuyết tật, hộ nghèo/cận nghèo, dân tộc thiểu số ít người/vùng đặc biệt khó khăn, "
                            "mồ côi cả cha lẫn mẹ không nơi nương tựa...) nộp đơn Mẫu 01-MGHP theo quy trình 4 bước: Lớp trưởng → Cố vấn học tập → Khoa → Phòng Chính trị – Công tác sinh viên (P.107 Nhà A6)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Quy định nộp lại hồ sơ theo từng nhóm (TB 4438/TB-ĐHHP): Sinh viên đã nộp hồ sơ lần đầu thuộc Mã ĐT 01, 02, 03, 07 và 09 "
                            "KHÔNG phải nộp lại hồ sơ cho cả khóa học; riêng Mã ĐT 04 và 08 (hộ nghèo/cận nghèo) phải nộp bổ sung bản sao Giấy xác nhận hộ nghèo/cận nghèo còn hạn "
                            "do UBND xã/phường/đặc khu cấp; Mã ĐT 05, 06 nộp bản chính hoặc bản in có mã QR Giấy xác nhận thông tin cư trú (Mẫu CT07). "
                            "Đầu mối giải đáp: Phòng CT-CTSV (P.107 Nhà A6; chuyên viên Hà Lê Vân, ĐT: 0989.244.711; Email: phongctcthssv@dhhp.edu.vn)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Hỗ trợ chi phí học tập (60% lương cơ sở), Hỗ trợ học tập (100% lương cơ sở) và Trợ cấp xã hội (TB 4643/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo số 4643/TB-ĐHHP ngày 15–18/10/2026 (căn cứ QĐ 66/2013/QĐ-TTg và NĐ 57/2017/NĐ-CP): "
                            "Hỗ trợ chi phí học tập (Mã ĐT 08, sinh viên dân tộc thiểu số thuộc hộ nghèo/cận nghèo) bằng 60% mức lương cơ sở (tối đa 10 tháng/năm học); "
                            "Hỗ trợ học tập (Mã ĐT 09, sinh viên dân tộc thiểu số rất ít người) bằng 100% mức lương cơ sở (12 tháng/năm). "
                            "Sinh viên nộp Mẫu 01-HTCPHT / 01-HTHT qua Lớp trưởng → CVHT → Khoa → Phòng CT-CTSV (P.107 Nhà A6) để tổng hợp chi trả trực tiếp qua tài khoản ngân hàng."
                        ),
                    },
                ],
            },
        ],
    },
    # 8. 1779/KH-ĐHHP — Học bổng khuyến khích học tập & Học bổng Unjung
    {
        "rid": "1779/KH-ĐHHP",
        "title": "Kế hoạch xét, cấp Học bổng khuyến khích học tập (HBKKHT) và Học bổng Unjung năm 2026",
        "category": "Học bổng & hỗ trợ",
        "version": "2026 (KH 1779/KH-ĐHHP, QĐ 2550 & TB 1862)",
        "valid_from": "2026-05-08",
        "valid_until": "2027-08-31",
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "05 điều kiện bắt buộc xét Học bổng khuyến khích học tập (Điều 5 QĐ 2550 & KH 1779/KH-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Căn cứ Kế hoạch 1779/KH-ĐHHP ngày 08/05/2026 và Điều 5 Quy định 2550/QĐ-ĐHHP ngày 09/07/2025, sinh viên đại học chính quy văn bằng thứ nhất "
                            "được xét cấp HBKKHT phải đồng thời đáp ứng 05 điều kiện: "
                            "(1) Đăng ký và học đủ khối lượng tối thiểu 15 tín chỉ/học kỳ theo khung CTĐT (không tính tín chỉ học lại, cải thiện điểm, chuyển đổi, GDTC, GDQP&AN); "
                            "(2) Kết quả học tập học kỳ đạt từ loại Khá trở lên (chỉ tính điểm thi lần thứ nhất, không có học phần bị điểm F); "
                            "(3) Kết quả rèn luyện học kỳ đạt từ loại Khá trở lên (ĐRL ≥ 65 điểm); "
                            "(4) Hoàn thành nghĩa vụ nộp học phí; "
                            "(5) Không bị kỷ luật từ mức khiển trách trở lên."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Nguyên tắc xét và mức cấp HBKKHT (KH 1779/KH-ĐHHP, QĐ 3438/QĐ-ĐHHP ngày 13/08/2026 và QĐ 5428/QĐ-ĐHHP ngày 15/11/2026): "
                            "Xét theo Khoa/Khóa/Ngành (tách riêng chương trình đại trà và chất lượng cao), xét từ cao xuống thấp (Xuất sắc → Giỏi → Khá) đến hết quỹ định mức phân bổ. "
                            "Nhà trường, Khoa và Lớp (CVHT chủ trì họp lớp lập Mẫu 01a/01b-HBKKHT) tự tổng hợp dữ liệu điểm, ĐRL và học phí để xét duyệt (sinh viên không phải nộp đơn xin riêng). "
                            "Tham khảo mức cấp thực tế ngành CNTT (HK I 2025–2026): Xuất sắc 11.880.000đ/kỳ, Giỏi đại trà 10.890.000đ/kỳ, Giỏi CLC 16.335.000đ/kỳ."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Học bổng Unjung năm 2026 (TB 1862/TB-ĐHHP — 20 suất × 9.244.000đ) và học bổng doanh nghiệp",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 1862/TB-ĐHHP ngày 21/05/2026 (dự án Quỹ Giáo dục Quốc tế Unjung phê duyệt theo QĐ 187/QĐ-UBND): "
                            "Năm 2026 cấp 20 suất học bổng Unjung, trị giá dự kiến 9.244.000đ/suất/sinh viên, phân bổ cho 04 nhóm ngành mũi nhọn: "
                            "Công nghệ kỹ thuật (Cơ điện tử, Chế tạo máy, Điện–Điện tử, Điều khiển & TĐH, Xây dựng): 09 suất (5 vượt khó, 4 thành tích tốt); "
                            "Công nghệ thông tin (Thiết kế game & Multimedia, AI & KHDL, CNTT): 05 suất (3 vượt khó, 2 thành tích tốt); "
                            "Du lịch (Quản trị dịch vụ du lịch & lữ hành): 04 suất (2 vượt khó, 2 thành tích tốt); "
                            "Kinh tế (Logistics & Vận tải đa phương thức): 02 suất (1 vượt khó, 1 thành tích tốt)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Điều kiện xét Học bổng Unjung (Mục 4 TB 1862/TB-ĐHHP): Sinh viên chính quy thuộc 04 nhóm ngành trên, không vi phạm kỷ luật từ mức khiển trách trở lên trong năm 2026, "
                            "có hồ sơ đăng ký đúng hạn. Trong đó tỷ lệ 60% dành cho nhóm hoàn cảnh khó khăn vượt khó (TBC tích lũy từ 2,3 trở lên) và 40% dành cho nhóm thành tích học tập, rèn luyện tốt. "
                            "Ngoài ra sinh viên có thể tiếp cận các học bổng doanh nghiệp khác (Pegatron, USI, LGDVH) qua thông báo của Phòng CT-CTSV và các Khoa."
                        ),
                    },
                ],
            },
        ],
    },
    # 9. 1057/TB-ĐHHP & 3977/TB-ĐHHP — Đánh giá điểm rèn luyện (4 bước)
    {
        "rid": "1057/TB-ĐHHP",
        "title": "Hướng dẫn đánh giá Kết quả rèn luyện sinh viên (Quy trình 4 bước & Thang 100 điểm)",
        "category": "Học bổng & hỗ trợ",
        "version": "2026 (TB 1057 & 3977/TB-ĐHHP)",
        "valid_from": "2026-03-27",
        "valid_until": "2027-08-31",
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Quy trình đánh giá điểm rèn luyện gồm 04 bước",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 1057/TB-ĐHHP (27/03/2026) và 3977/TB-ĐHHP (09/2026) thực hiện QĐ 58/QĐ-ĐHHP: "
                            "Quy trình đánh giá kết quả rèn luyện cuối mỗi học kỳ gồm 04 bước: "
                            "Bước 1 — Sinh viên tự đánh giá trực tuyến và đính kèm minh chứng trên eHPUni (sv.dhhp.edu.vn); "
                            "Bước 2 — Lớp sinh viên họp đánh giá dưới sự chủ trì của Cố vấn học tập và Ban cán sự lớp; "
                            "Bước 3 — Hội đồng đánh giá cấp Khoa rà soát, công khai và giải quyết thắc mắc; "
                            "Bước 4 — Hội đồng đánh giá cấp Trường thẩm định và trình Hiệu trưởng ký quyết định công nhận."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Thang điểm 100 và 06 mức xếp loại kết quả rèn luyện",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Thang điểm rèn luyện tối đa 100 điểm, xếp thành 06 loại: "
                            "90 đến 100 điểm: Xuất sắc; 80 đến 89 điểm: Tốt; 65 đến 79 điểm: Khá; "
                            "50 đến 64 điểm: Trung bình; 35 đến 49 điểm: Yếu; dưới 35 điểm: Kém. "
                            "Tham gia câu lạc bộ, hiến máu nhân đạo, hoạt động tình nguyện, Đoàn – Hội có minh chứng được cộng điểm theo khung tiêu chí của QĐ 58/QĐ-ĐHHP."
                        ),
                    },
                ],
            },
        ],
    },
    # 10. 5606/QĐ-ĐHHP — Danh hiệu sinh viên & mức tiền thưởng
    {
        "rid": "5606/QĐ-ĐHHP",
        "title": "Quyết định công nhận danh hiệu sinh viên, tập thể lớp sinh viên năm học 2025–2026 và mức thưởng",
        "category": "Học bổng & hỗ trợ",
        "version": "2026 (QĐ 5606/QĐ-ĐHHP & KH 4927)",
        "valid_from": "2026-11-30",
        "valid_until": "2027-11-30",
        "issuer": "Hiệu trưởng Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Điều 1–2",
                "heading": "Tiêu chuẩn công nhận danh hiệu Sinh viên Xuất sắc, Giỏi, Khá và Tập thể lớp (KH 4927/KH-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Kế hoạch 4927/KH-ĐHHP ngày 30/10/2026 (áp dụng SV ĐHCQ K24, K25, K26 chương trình thứ nhất): "
                            "Điều kiện chung để xét danh hiệu cá nhân là hoàn thành đủ số tín chỉ quy định trong năm học, không có học phần bị điểm F (tính điểm thi lần thứ nhất) "
                            "và không bị kỷ luật từ mức khiển trách trở lên. Xét theo thứ tự từ cao xuống thấp (Xuất sắc, Giỏi, Khá)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Tiêu chuẩn xếp loại danh hiệu cá nhân cả năm học (Mục 2.3 KH 4927/KH-ĐHHP): "
                            "Sinh viên Xuất sắc: điểm TBC học tập cả năm đạt 3,60–4,00 và ĐRL cả năm ≥ 90 điểm (Xuất sắc); "
                            "Sinh viên Giỏi: điểm TBC học tập cả năm đạt 3,20–3,59 và ĐRL cả năm ≥ 80 điểm (Tốt trở lên); "
                            "Sinh viên Khá: điểm TBC học tập cả năm đạt 2,50–3,19 và ĐRL cả năm ≥ 65 điểm (Khá trở lên)."
                        ),
                    },
                    {
                        "cid": "3",
                        "content": (
                            "Tiêu chuẩn danh hiệu tập thể lớp sinh viên (Mục 3.2 KH 4927/KH-ĐHHP): "
                            "Lớp sinh viên Tiên tiến: có từ 25% sinh viên đạt danh hiệu Khá trở lên, có sinh viên đạt Giỏi trở lên, "
                            "không có sinh viên thuộc diện cảnh báo học tập, xếp loại ĐRL Kém hoặc bị kỷ luật từ mức Khiển trách trở lên; "
                            "Lớp sinh viên Xuất sắc: đạt chuẩn Lớp Tiên tiến, có từ 10% sinh viên trở lên đạt Giỏi và có cá nhân đạt Xuất sắc."
                        ),
                    },
                ],
            },
            {
                "aid": "Điều 3–4",
                "heading": "Mức tiền thưởng danh hiệu sinh viên theo Quy chế chi tiêu nội bộ (QĐ 5500/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Mức tiền thưởng kèm Giấy khen theo Quyết định 5606/QĐ-ĐHHP (áp dụng QĐ 5500/QĐ-ĐHHP): "
                            "Sinh viên Xuất sắc: 200.000 đồng/sinh viên; Sinh viên Giỏi: 100.000 đồng/sinh viên; "
                            "Tập thể lớp sinh viên Xuất sắc: 500.000 đồng/lớp; Tập thể lớp sinh viên Tiên tiến: 200.000 đồng/lớp. "
                            "Mọi thắc mắc về danh sách phản hồi qua Cố vấn học tập và Văn phòng Khoa (như TB 30/TB-KTQTKD)."
                        ),
                    },
                ],
            },
        ],
    },
    # 11. 24-QĐ/HSV — Sinh viên 5 tốt & xác nhận ngày tình nguyện
    {
        "rid": "24-QĐ/HSV",
        "title": "Tiêu chuẩn xét chọn Danh hiệu Sinh viên 5 tốt cấp Trường & Quy đổi, xác nhận ngày tình nguyện",
        "category": "Ký túc xá & đời sống",
        "version": "2025–2026 (QĐ 24-QĐ/HSV & TB 12/32-ĐTN)",
        "valid_from": "2025-10-06",
        "valid_until": "2027-08-31",
        "issuer": "Đoàn Thanh niên – Hội Sinh viên Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "05 tiêu chuẩn Danh hiệu Sinh viên 5 tốt cấp Trường",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Đạo đức tốt (ĐRL ≥ 80, không vi phạm nội quy, cập nhật app Thanh niên Việt Nam, đạt 01 tiêu chí thi tìm hiểu lý luận/đạo đức/pháp luật); "
                            "Học tập tốt (TBC ≥ 3,1/4,0 đối với khối Sư phạm, Kinh tế, Kế toán, Du lịch, Ngoại ngữ, CTXH... hoặc ≥ 2,9/4,0 đối với khối Kỹ thuật, Công nghệ); "
                            "Thể lực tốt (đạt giải thể thao cấp Khoa trở lên hoặc có Giấy chứng nhận Sinh viên khỏe cấp Trường trở lên); "
                            "Tình nguyện tốt (≥ 05 ngày tình nguyện/năm quy đổi theo TB 12-TB/ĐTN, không tính tình nguyện tự phát); "
                            "Hội nhập tốt (chứng chỉ Ngoại ngữ B1/CĐR Ngoại ngữ hoặc TBC Ngoại ngữ ≥ 7,0/10, kèm kỹ năng thực hành xã hội hoặc khen thưởng Đoàn–Hội)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Thủ tục xác nhận ngày tình nguyện tại Tòa nhà B9 (TB 32-TB/ĐTN)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Sinh viên kê khai theo mẫu Giấy xác nhận ngày tình nguyện, chuẩn bị minh chứng bản mềm trên điện thoại/máy tính (không cần in giấy) "
                            "và đến xác nhận trực tiếp tại Văn phòng Đoàn Thanh niên – Hội Sinh viên Trường (Tòa nhà B9) theo lịch của từng Khoa."
                        ),
                    },
                ],
            },
        ],
    },
    # 12. 3216/TB-ĐHHP — Thời khóa biểu, Học vượt, rút bớt học phần (Mẫu 01) & học lại/cải thiện
    {
        "rid": "3216/TB-ĐHHP",
        "title": "Thông báo Thời khóa biểu HK I 2026–2027, đăng ký học vượt, rút bớt học phần (Mẫu 01) và học lại, cải thiện điểm",
        "category": "Đăng kí học phần, tín chỉ & học vượt",
        "version": "2026 (TB 3216/TB-ĐHHP & TB 19/TB-ĐHHP)",
        "valid_from": "2026-01-06",
        "valid_until": "2027-07-31",
        "issuer": "Trường Đại học Hải Phòng (Phòng Quản lý Đào tạo)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Thời khóa biểu, lịch học HK I 2026–2027 và quy định điểm danh trong 24 giờ",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 3216/TB-ĐHHP ngày 30/07/2026 (căn cứ VBHN 5205/VBHN-ĐHHP ngày 30/12/2025 và TB 2169/TB-ĐHHP): "
                            "Thời khóa biểu và lịch học Học kỳ I năm học 2026–2027 áp dụng cho sinh viên đại học chính quy các khóa K24, K25 và K26, "
                            "thời gian giảng dạy và học tập bắt đầu từ ngày 17/08/2026. Sinh viên xem thời khóa biểu và lịch học chi tiết trên Cổng thông tin sinh viên eHPUni (https://sv.dhhp.edu.vn)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Giảng viên thực hiện giảng dạy theo đúng Thời khóa biểu đã ban hành; sử dụng danh sách sinh viên và thực hiện điểm danh sinh viên "
                            "trên Hệ thống Quản trị đại học HPUni chậm nhất 24 giờ sau mỗi buổi học. "
                            "Mọi vướng mắc về thời khóa biểu và lịch học liên hệ Phòng Quản lý đào tạo (chuyên viên phụ trách Thời khóa biểu Vũ Thị Lan Phương, ĐT: 0978.419.099)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Đăng ký học vượt (≤ 50% khối lượng kỳ), học lại, học cải thiện điểm và học chương trình 2",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Mục 3 Thông báo 3216/TB-ĐHHP ngày 30/07/2026: Sinh viên đăng ký học vượt, học lại, học cải thiện điểm và học chương trình 2 "
                            "trực tuyến trên Cổng thông tin sinh viên eHPUni (https://sv.dhhp.edu.vn) trong thời gian quy định (đợt HK I 2026–2027: từ 03/08/2026 đến hết 28/08/2026). "
                            "Khối lượng học tập được đăng ký học vượt tối đa không quá 50% khối lượng học tập quy định trong kỳ; "
                            "khối lượng đăng ký học lại, học cải thiện điểm, học chương trình 2 theo khả năng của sinh viên."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Theo Thông báo 19/TB-ĐHHP ngày 06/01/2026: Sinh viên đăng ký học lại (học phần điểm F) và học cải thiện điểm trực tuyến trên eHPUni "
                            "(https://sv.dhhp.edu.vn) hoặc lập Danh sách đăng ký theo Mẫu 01 nộp về Khoa quản lý học phần để tổng hợp mở lớp theo thời khóa biểu dự kiến (Mẫu 02)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 3",
                "heading": "Thủ tục rút bớt học phần tối đa 1/3 khối lượng kỳ (Mẫu 01 nộp tại Phòng 104 & 106 Nhà A2)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Mục 4 Thông báo 3216/TB-ĐHHP ngày 30/07/2026: Sinh viên có nhu cầu rút bớt học phần được rút tối đa bằng 1/3 khối lượng học tập quy định trong kỳ "
                            "(đảm bảo không vi phạm khối lượng học tập tối thiểu). Sinh viên viết Đơn xin rút học phần theo Mẫu 01 (ghi rõ mã học phần, tên học phần, số tín chỉ, mã lớp HP, tổng tín chỉ còn lại) "
                            "và nộp trực tiếp tại Phòng Quản lý đào tạo (Phòng 104 và Phòng 106, Nhà A2) trong giờ hành chính Thứ Hai đến Thứ Sáu (đợt HK I 2026–2027: từ 03/08 đến 17h00 ngày 28/08/2026)."
                        ),
                    },
                ],
            },
        ],
    },
    # 13. 5961/TB-ĐHHP & 3524/QĐ-ĐHHP — Cảnh báo học vụ & buộc thôi học (quy trình 7 bước)
    {
        "rid": "5961/TB-ĐHHP",
        "title": "Thông báo rà soát cảnh báo kết quả học tập và 03 nhóm xử lý buộc thôi học (dẫn chiếu VBHN 5205)",
        "category": "Học lại, nợ môn & cải thiện điểm",
        "version": "TB 5961/TB-ĐHHP & QĐ 3524/QĐ-ĐHHP (dẫn chiếu VBHN 5205)",
        "valid_from": "2026-08-18",
        "valid_until": "2027-08-31",
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "03 nhóm đối tượng bị rà soát xử lý thôi học theo TB 5961/TB-ĐHHP",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Căn cứ VBHN 5205/VBHN-ĐHHP ngày 30/12/2025, Thông tư 40/2026/TT-BGDĐT (15/05/2026) và Thông tư 56/2026/TT-BGDĐT (22/05/2026): "
                            "03 nhóm đối tượng bị rà soát xử lý thôi học gồm: (1) Sinh viên không hoàn thành nghĩa vụ học phí theo quy định; "
                            "(2) Sinh viên hết thời hạn nghỉ học tạm thời và bảo lưu kết quả đã học nhưng không quay trở lại trường làm thủ tục tiếp tục học tập (CTSV01); "
                            "(3) Sinh viên bị kỷ luật mức Đình chỉ học tập đã hết thời hạn nhưng không làm thủ tục tiếp tục học theo quy định."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Quy trình 07 bước rà soát, quyền nộp đơn giải trình về Khoa và cập nhật HEMIS (TB 5961/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Quy trình rà soát xử lý thôi học theo Mục 2 TB 5961/TB-ĐHHP (16/12/2026) gồm 07 bước: "
                            "Bước 1: P.CT-CTSV gửi danh sách dự kiến; Bước 2: P.KH-TC (mẫu 01 học phí), P.QLĐT (mẫu 02 đăng ký HP), P.KT&ĐBCL (mẫu 03 dự thi), TT.CITADT (mẫu 04 điểm danh) rà soát đồng thời; "
                            "sinh viên chủ động theo dõi thông báo, kiểm tra học phí/kết quả học tập và nộp đơn giải trình kèm minh chứng về Khoa đúng hạn (đợt 12/2026: trước 21/12/2026) để Hội đồng Khoa họp xét đề xuất buộc thôi học hoặc giữ lại (mẫu 06a–06e); "
                            "Bước 3–7: P.CT-CTSV thẩm định, Hội đồng cấp Trường họp xét, Hiệu trưởng ban hành Quyết định và cập nhật trạng thái lên hệ thống nội bộ cùng HEMIS."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 3",
                "heading": "Cảnh báo kết quả học tập lần 1, 2 lần liên tiếp và thông báo về địa phương (QĐ 3524/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Quyết định số 3524/QĐ-ĐHHP ngày 18/08/2026 (căn cứ Thông tư 08/2021/TT-BGDĐT và VBHN 5205/VBHN-ĐHHP ngày 30/12/2025): "
                            "Cuối mỗi học kỳ, Hội đồng xét cảnh báo kết quả học tập và buộc thôi học xem xét dữ liệu điểm TBC học kỳ, TBC tích lũy và số tín chỉ điểm F để ban hành quyết định "
                            "cảnh báo lần 1 (đợt HK II 2025–2026: 370 SV), cảnh báo 2 lần liên tiếp (123 SV) và buộc thôi học (242 SV). "
                            "Khi có quyết định buộc thôi học, Phòng Chính trị – Công tác sinh viên (P.107 Nhà A6) gửi thông báo về địa phương nơi sinh viên đăng ký hộ khẩu thường trú."
                        ),
                    },
                ],
            },
        ],
    },
    # 14. 5444/TB-ĐHHP, 1120/TB-ĐHHP & 2584/TB-ĐHHP — Thư viện C4, KIPOS & trả sách tốt nghiệp
    {
        "rid": "5444/TB-ĐHHP",
        "title": "Quy định phục vụ Trung tâm Thông tin – Thư viện (Nhà C4, A8), KIPOS và hoàn trả sách xét tốt nghiệp",
        "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
        "version": "2026 (TB 5444, 1120 & 2584/TB-ĐHHP)",
        "valid_from": "2026-04-02",
        "valid_until": "2027-08-31",
        "issuer": "Trường Đại học Hải Phòng (Trung tâm Thông tin – Thư viện)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Giờ mở cửa Nhà C4 (07h30–19h00) và dịch vụ Thư viện số KIPOS lib.dhhp.edu.vn",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 5444/TB-ĐHHP (25/11/2026): Trung tâm Thông tin – Thư viện (Nhà C4) mở cửa phục vụ ngoài giờ hành chính "
                            "từ 07h30 đến 19h00 các ngày Thứ Hai đến Thứ Sáu trong đợt ôn thi HK I (30/11–27/12/2026). "
                            "Trên phần mềm Thư viện điện tử KIPOS (https://lib.dhhp.edu.vn), bạn đọc có thể quản lý lịch sử mượn/trả, đặt mượn tài liệu trực tuyến, "
                            "nhận email nhắc hạn tự động và tự gia hạn thời gian mượn trực tuyến mà không cần đến trực tiếp thư viện."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Kích hoạt tài khoản KIPOS bằng email @hpuni.edu.vn và đầu mối hỗ trợ (TB 1120/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 1120/TB-ĐHHP ngày 02/04/2026: 100% sinh viên sử dụng email định danh @hpuni.edu.vn trong mọi giao dịch với Trung tâm Thông tin – Thư viện. "
                            "Bước 1: Mở email @hpuni.edu.vn để nhận Tên đăng nhập (Mã sinh viên) và Mật khẩu gửi tự động từ thuvienso@dhhp.edu.vn; "
                            "Bước 2: Đăng nhập https://lib.dhhp.edu.vn và đổi mật khẩu ngay lần đầu; Bước 3: Kiểm tra mục Hồ sơ bạn đọc. "
                            "Hỗ trợ sai lệch thông tin/đăng nhập: Trung tâm Thông tin – Thư viện (Nhà A8), Hotline/Zalo 0945.591.924, Email thuvienso@dhhp.edu.vn, chuyên viên ThS. Hoàng Thị Minh Hạnh (ĐT: 0936.007.767)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 3",
                "heading": "Nghĩa vụ hoàn trả sách, giáo trình bắt buộc trước khi xét tốt nghiệp (TB 2584/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 2584/TB-ĐHHP (01/07/2026): Sinh viên thuộc diện xét tốt nghiệp bắt buộc kiểm tra tài khoản bạn đọc trên https://lib.dhhp.edu.vn "
                            "và hoàn trả đầy đủ giáo trình, tài liệu mượn tại Thư viện (Nhà A8 / Nhà C4) trước thời hạn chốt danh sách xét công nhận tốt nghiệp."
                        ),
                    },
                ],
            },
        ],
    },
    # 15. 962/TB-ĐHHP — Nộp bổ sung hồ sơ Nghĩa vụ quân sự
    {
        "rid": "962/TB-ĐHHP",
        "title": "Thông báo nộp bổ sung hồ sơ Nghĩa vụ quân sự đối với nam sinh viên",
        "category": "Quân sự (GDQP-AN)",
        "version": "2026 (TB 962/TB-ĐHHP)",
        "valid_from": "2026-03-19",
        "valid_until": None,
        "issuer": "Trường Đại học Hải Phòng (Phòng Chính trị – Công tác sinh viên)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Giấy tờ Nghĩa vụ quân sự bắt buộc đối với nam sinh viên và địa điểm nộp",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo số 962/TB-ĐHHP ngày 19/03/2026: Toàn bộ nam sinh viên chưa nộp hoặc nộp thiếu khi nhập học bắt buộc nộp bổ sung "
                            "Giấy chứng nhận đăng ký nghĩa vụ quân sự và Giấy giới thiệu di chuyển nghĩa vụ quân sự (do Ban Chỉ huy Quân sự địa phương cấp) "
                            "tại Phòng Chính trị – Công tác sinh viên (Phòng 107, Nhà A6) để quản lý quân số và cấp giấy xác nhận tạm hoãn NVQS theo quy định."
                        ),
                    },
                ],
            },
        ],
    },
    # 16. 4936/QĐ-ĐHHP — Quy định NCKH sinh viên & hình thức báo cáo tổng kết
    {
        "rid": "4936/QĐ-ĐHHP",
        "title": "Quy định hoạt động Nghiên cứu khoa học sinh viên và hình thức báo cáo tổng kết (Mẫu SV5.1–SV5.2)",
        "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
        "version": "2026 (QĐ 4936/QĐ-ĐHHP & TB 3747)",
        "valid_from": "2026-01-01",
        "valid_until": None,
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Yêu cầu hình thức trình bày Báo cáo tổng kết đề tài NCKH sinh viên",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Khổ giấy A4 (210 × 297 mm), đóng bìa mềm màu xanh theo Mẫu SV5.1; độ dài nội dung chính từ 30 đến 80 trang "
                            "(không tính mục lục, tài liệu tham khảo và phụ lục; tài liệu tham khảo và phụ lục tối đa 40 trang). "
                            "Phông chữ Times New Roman cỡ 13–14, giãn dòng 1,3–1,5 line; lề trái 3 cm; lề trên, lề dưới, lề phải 2 cm; "
                            "đánh số trang chính giữa phía trên. Không gạch dưới từ/câu, không viết lời cảm ơn và không ký tên trong báo cáo tổng kết."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Kế hoạch triển khai NCKH, Đổi mới sáng tạo sinh viên năm học 2026–2027 (TB 3747/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 3747/TB-ĐHHP tháng 09/2026 (căn cứ QĐ 4936/QĐ-ĐHHP ngày 17/12/2025 và TT 26/2021/TT-BGDĐT): "
                            "Các mốc triển khai đề tài NCKH & dự án ĐMST sinh viên năm học 2026–2027 gồm: "
                            "trước 25/09/2026 các Khoa hướng dẫn xây dựng đề cương (Mẫu SV1.1, SV1.2) và lập danh sách đề nghị phê duyệt (Mẫu SV2); "
                            "trước 15/10/2026 Phòng KHCN&HTQT trình ban hành Quyết định giao nhiệm vụ; "
                            "từ 10/2026 đến 31/03/2027 triển khai thực hiện, kiểm tra tiến độ báo cáo trước 15/12/2026 (Mẫu SV04) và tiếp nhận đề xuất điều chỉnh đề tài/nhóm trước 31/12/2026; "
                            "trước 30/04/2027 tổ chức Hội nghị SV NCKH cấp Khoa và tháng 05/2027 tổ chức Hội nghị cấp Trường."
                        ),
                    },
                ],
            },
        ],
    },
    # 17. TB-HDTS-2026 — Ngưỡng BĐCL, Quy đổi điểm, Học bổng CLC & Điểm trúng tuyển 2026
    {
        "rid": "TB-HDTS-2026",
        "title": "Thông báo Ngưỡng BĐCL đầu vào, Quy đổi điểm (HSA/TSA/SPT), Học bổng CLC và Điểm trúng tuyển ĐHCQ 2026",
        "category": "Tuyển sinh & nhập học",
        "version": "2026 (TB Hội đồng Tuyển sinh)",
        "valid_from": "2026-07-01",
        "valid_until": "2027-07-31",
        "issuer": "Hội đồng Tuyển sinh Trường Đại học Hải Phòng (PGS.TS Bùi Xuân Hải)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Quy tắc quy đổi tương đương các phương thức PT2, PT3, PT4 (HSA, TSA, SPT)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Mọi điểm xét tuyển từ PT2 (học bạ), PT3 (kết hợp chứng chỉ ngoại ngữ) và PT4 (ĐGNL/ĐGTD: HSA ĐHQG Hà Nội thang 150, "
                            "TSA ĐH Bách khoa Hà Nội thang 100, SPT ĐH Sư phạm Hà Nội thang 30) đều được quy đổi tương đương về thang điểm 30 của PT1 "
                            "tại công cụ https://tuyensinh.dhhp.edu.vn/tool/conversion/score/2026; mỗi mã xét tuyển có 01 ngưỡng điểm trúng tuyển chung."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Điểm trúng tuyển đại học chính quy năm 2026 (42 mã xét tuyển tiêu biểu)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Một số mức điểm trúng tuyển ĐHCQ 2026 (thang 30, PT1): Sư phạm Tiếng Anh 25,75; Sư phạm Toán học 25,50; Sư phạm Ngữ văn 25,50; "
                            "Giáo dục Tiểu học 25,00; Logistics và vận tải đa phương thức (CLC) 23,25; Thương mại điện tử / Quản trị TCKT / Kinh tế ngoại thương 22,75; "
                            "Quản lý kinh tế 22,25; Quản trị kinh doanh / Marketing / Marketing số / Truyền thông marketing 22,00; "
                            "Luật 21,75 (ngưỡng đầu vào 20,00 và Toán ≥ 6 hoặc Văn ≥ 6 hoặc Toán + Văn ≥ 12); Kế toán – Kiểm toán 21,75; Giáo dục Mầm non 21,75; "
                            "Giáo dục Thể chất 21,50; Kế toán doanh nghiệp 21,25; Tài chính doanh nghiệp 20,50."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 3",
                "heading": "Chính sách Học bổng đầu vào và Ưu đãi chương trình Chất lượng cao (CLC) 2026",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Tân sinh viên trúng tuyển chương trình Chất lượng cao (CLC) năm 2026: "
                            "đạt từ 27,00 điểm trở lên (PT1) nhận Học bổng 100% học phí năm thứ nhất; "
                            "đạt từ 25,00 đến dưới 27,00 điểm (PT1) nhận Học bổng 50% học phí năm thứ nhất; "
                            "100% sinh viên CLC được miễn phí gửi xe và miễn phí ở Ký túc xá năm thứ nhất. Hotline tuyển sinh: 0398.171.171."
                        ),
                    },
                ],
            },
        ],
    },
    # 18. TB-TS-THACSI-2026 — Tuyển sinh Thạc sĩ Đợt II/2026
    {
        "rid": "TB-TS-THACSI-2026",
        "title": "Thông báo Tuyển sinh trình độ Thạc sĩ đợt II năm 2026 (7 ngành, 157 chỉ tiêu)",
        "category": "Tuyển sinh & nhập học",
        "version": "Đợt II/2026",
        "valid_from": "2026-06-01",
        "valid_until": "2026-12-31",
        "issuer": "Trường Đại học Hải Phòng (PGS.TS Bùi Xuân Hải)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Chỉ tiêu 07 ngành đào tạo Thạc sĩ, điều kiện miễn ngoại ngữ và lệ phí",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Tổng 157 chỉ tiêu cho 07 ngành (Quản lý giáo dục, Quản lý kinh tế, Kế toán, Ngôn ngữ Việt Nam, Toán giải tích, Lịch sử Việt Nam, Khoa học máy tính). "
                            "Ngoại ngữ đầu vào đạt Bậc 3/6 trở lên (miễn thi đánh giá ngoại ngữ đối với cựu sinh viên tốt nghiệp ĐH Hải Phòng không quá 02 năm đã đạt CĐR Ngoại ngữ bậc 3/6 theo quy định). "
                            "Lệ phí hồ sơ 60.000đ, lệ phí xét tuyển 480.000đ, đánh giá ngoại ngữ 240.000đ; học phí học bổ sung kiến thức 545.000đ – 633.000đ/tín chỉ; nhận hồ sơ 19/06–09/10/2026."
                        ),
                    },
                ],
            },
        ],
    },
    # 19. 4372/TB-ĐHHP — Thu hút nhân lực chất lượng cao NQ 53/2025/NQ-HĐND
    {
        "rid": "4372/TB-ĐHHP",
        "title": "Thông báo thu hút, tuyển nguồn nhân lực chất lượng cao (trợ giảng, giảng viên) & Học bổng sau ĐH",
        "category": "Tốt nghiệp, bằng cấp & nghề nghiệp",
        "version": "2026 (TB 4372/TB-ĐHHP & NQ 53/2025)",
        "valid_from": "2026-10-07",
        "valid_until": "2027-10-31",
        "issuer": "Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Chính sách đãi ngộ đặc thù TP. Hải Phòng theo Nghị quyết 53/2025/NQ-HĐND",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Áp dụng cho GS, PGS, Tiến sĩ, NCS, Thạc sĩ và sinh viên tốt nghiệp loại Giỏi, Xuất sắc có ngoại ngữ từ IELTS 6.5 trở lên: "
                            "học bổng 100% học phí sau đại học đúng ngành cần thu hút; hỗ trợ một lần khi tuyển dụng (cam kết làm việc ≥ 5 năm): "
                            "GS 500 triệu, PGS 400 triệu, Tiến sĩ 300 triệu, Thạc sĩ 200 triệu, sinh viên tốt nghiệp Xuất sắc 150 triệu đồng; "
                            "hỗ trợ thu nhập 1,5–4 lần lương tối thiểu vùng trong 5 năm, đi lại 5 triệu/tháng nếu từ địa phương khác. Nộp hồ sơ tại Phòng TCCB&PC (phongtccb@dhhp.edu.vn)."
                        ),
                    },
                ],
            },
        ],
    },
    # 20. ONEGATE-HPU-2026 — 28 Thủ tục Cổng Một cửa OneGate, SSC Việc làm & Vé xe tháng
    {
        "rid": "ONEGATE-HPU-2026",
        "title": "Danh mục 28 thủ tục Cổng Một cửa điện tử OneGate ĐHHP, Dịch vụ sinh viên SSC & Nhà xe",
        "category": "Giấy tờ, hành chính & tài khoản sinh viên",
        "version": "2026 (OneGate & SSC P.101 A7)",
        "valid_from": "2026-01-01",
        "valid_until": None,
        "issuer": "Trung tâm Hỗ trợ, Tư vấn và Dịch vụ sinh viên (SSC) — Trường ĐH Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Đầu mối tiếp nhận trực tuyến OneGate và trực tiếp tại Phòng 101 Nhà A7",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Cổng dịch vụ công Một cửa điện tử OneGate (https://onegate.dhhp.edu.vn, tra cứu tiến độ tại /search) tiếp nhận 28 thủ tục hành chính sinh viên "
                            "thuộc 05 nhóm: 09 thủ tục CTSV (CTSV01–09), 08 thủ tục QLĐT (QLDT01–08), 04 thủ tục KH-TC (KHTC01–04), 02 thủ tục GDQP (GDQP01–02) và 05 thủ tục KT&ĐBCL (KTDB01–05). "
                            "Tiếp nhận trực tiếp tại Trung tâm Dịch vụ và Hỗ trợ sinh viên (SSC) — Phòng 101, Nhà A7, từ 08:00–17:00 Thứ Hai đến Thứ Sáu (Email: ssc@dhhp.edu.vn)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2 (CTSV01–09)",
                "heading": "09 thủ tục Phòng Chính trị – Công tác sinh viên trên OneGate (Bảo lưu, Xác nhận SV, Vay vốn, Thẻ SV)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Nhóm 09 thủ tục CTSV nộp trực tuyến trên OneGate: "
                            "CTSV01 — Đơn xin tiếp tục học tập (sau bảo lưu/đình chỉ): https://onegate.dhhp.edu.vn/ticket/center/1028; "
                            "CTSV02 — Đơn xin thôi học: https://onegate.dhhp.edu.vn/ticket/center/1029; "
                            "CTSV03 — Đơn xin nghỉ học tạm thời và bảo lưu kết quả học tập: https://onegate.dhhp.edu.vn/ticket/center/1030; "
                            "CTSV04 — Đơn xin sửa thông tin cá nhân trong hồ sơ nhập học: https://onegate.dhhp.edu.vn/ticket/center/1031; "
                            "CTSV05 — Đơn xin xác nhận sinh viên: https://onegate.dhhp.edu.vn/ticket/center/1009."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Các thủ tục CTSV tiếp theo trên OneGate: "
                            "CTSV06 — Đơn xin mượn giấy tờ trong hồ sơ nhập học (học bạ/bằng gốc): https://onegate.dhhp.edu.vn/ticket/center/1032; "
                            "CTSV07 — Đơn xin vay vốn tín dụng sinh viên: https://onegate.dhhp.edu.vn/ticket/center/1033; "
                            "CTSV08 — Đơn xin xác nhận ưu đãi giáo dục: https://onegate.dhhp.edu.vn/ticket/center/1034; "
                            "CTSV09 — Đơn xin làm lại thẻ sinh viên (khi mất/hỏng): https://onegate.dhhp.edu.vn/ticket/center/1035. "
                            "Tra cứu tiến độ hồ sơ tại https://onegate.dhhp.edu.vn/search và nhận kết quả tại SSC Phòng 101 Nhà A7."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 3 (QLDT01–08)",
                "heading": "08 thủ tục Phòng Quản lý Đào tạo trên OneGate (Bảng điểm, Chuyển ngành/trường, Bản sao bằng, Tốt nghiệp)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Nhóm 08 thủ tục QLĐT nộp trực tuyến trên OneGate: "
                            "QLDT01 — Đơn xin cấp bản sao Văn bằng, Chứng chỉ, Phụ lục văn bằng: https://onegate.dhhp.edu.vn/ticket/center/1016; "
                            "QLDT02 — Đơn xin chuyển trường đi: https://onegate.dhhp.edu.vn/ticket/center/1015; "
                            "QLDT03 — Đơn xin xét chuyển trường đến ĐH Hải Phòng: https://onegate.dhhp.edu.vn/ticket/center/1036; "
                            "QLDT04 — Đơn xin cấp bảng sao trích kết quả học tập (bảng điểm): https://onegate.dhhp.edu.vn/ticket/center/1014."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Các thủ tục QLĐT tiếp theo trên OneGate: "
                            "QLDT05 — Đơn xin chuyển ngành: https://onegate.dhhp.edu.vn/ticket/center/1013; "
                            "QLDT06 — Đơn xin xác nhận hoàn thành CTĐT / Xác nhận tốt nghiệp: https://onegate.dhhp.edu.vn/ticket/center/1012; "
                            "QLDT07 — Đơn xin chỉnh sửa nội dung văn bằng, chứng chỉ: https://onegate.dhhp.edu.vn/ticket/center/1011; "
                            "QLDT08 — Đơn xin hoãn xét tốt nghiệp: https://onegate.dhhp.edu.vn/ticket/center/1010."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 4 (KHTC01–04 & GDQP01–02)",
                "heading": "04 thủ tục Tài chính (KHTC01–04) và 02 thủ tục GDQP&AN (GDQP01–02) trên OneGate",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Nhóm 04 thủ tục Phòng Kế hoạch – Tài chính trên OneGate: "
                            "KHTC01 — Đơn xin hoàn tiền dư trong tài khoản HPUni: https://onegate.dhhp.edu.vn/ticket/center/1017; "
                            "KHTC02 — Đơn xin xác nhận đã nộp học phí: https://onegate.dhhp.edu.vn/ticket/center/1018; "
                            "KHTC03 — Đơn xin rút học phí, các khoản kinh phí: https://onegate.dhhp.edu.vn/ticket/center/1019; "
                            "KHTC04 — Đơn xin bổ sung (chỉnh sửa) thông tin chuyển khoản: https://onegate.dhhp.edu.vn/ticket/center/1020."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Nhóm 02 thủ tục Giáo dục Quốc phòng và An ninh trên OneGate: "
                            "GDQP01 — Đơn đăng ký học GDQP&AN: https://onegate.dhhp.edu.vn/ticket/center/1021; "
                            "GDQP02 — Đơn xin cấp bản sao chứng chỉ GDQP&AN: https://onegate.dhhp.edu.vn/ticket/center/1022."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 5 (KTDB01–05)",
                "heading": "05 thủ tục Phòng Khảo thí & ĐBCL trên OneGate (Bổ sung danh sách thi, Hoãn thi, Thi bổ sung, Miễn CĐR)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Nhóm 05 thủ tục KT&ĐBCL trên OneGate: "
                            "KTDB01 — Đơn xin bổ sung vào danh sách dự thi học phần: https://onegate.dhhp.edu.vn/ticket/center/1023; "
                            "KTDB02 — Đơn xin công nhận điểm học phần: https://onegate.dhhp.edu.vn/ticket/center/1024; "
                            "KTDB03 — Đơn xin hoãn thi (có tải lên minh chứng): https://onegate.dhhp.edu.vn/ticket/center/1025; "
                            "KTDB04 — Đơn xin thi bổ sung: https://onegate.dhhp.edu.vn/ticket/center/1026; "
                            "KTDB05 — Đơn xin miễn thi, công nhận chuẩn đầu ra Tin học, Ngoại ngữ: https://onegate.dhhp.edu.vn/ticket/center/1027."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 6",
                "heading": "Kết nối việc làm SSC (CV 2013/ĐHHP-SSC) và Bảng giá vé gửi xe tháng Nhà xe ĐHHP",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Công văn 2013/ĐHHP-SSC (07/05/2026), SSC (P.101 A7; chuyên viên Nguyễn Quang Thái, ĐT 0966.985.314, thainq@dhhp.edu.vn) "
                            "kết nối cơ hội việc làm, thực tập với các doanh nghiệp đối tác (LG Electronics, LITEON, Premier Việt Nam...). "
                            "Bảng giá vé gửi xe tháng Nhà xe ĐHHP: Xe máy/xe điện — 1 tháng 100.000đ, 3 tháng 270.000đ, 6 tháng 500.000đ, 12 tháng 800.000đ; "
                            "Xe đạp — 1 tháng 50.000đ, 3 tháng 135.000đ, 6 tháng 250.000đ, 12 tháng 400.000đ."
                        ),
                    },
                ],
            },
        ],
    },
    # 21. 422/TB-ĐHHP — Lịch nghỉ Tết 2026 (văn bản thật đã hết thời hạn áp dụng, dùng kiểm chứng lọc thời hiệu)
    {
        "rid": "422/TB-ĐHHP",
        "title": "Thông báo nghỉ Tết Dương lịch (5192/TB-ĐHHP) và Tết Nguyên đán Bính Ngọ 2026",
        "category": "Ký túc xá & đời sống",
        "version": "2026 (TB 5192 & 422/TB-ĐHHP — đã qua đợt)",
        "valid_from": "2025-12-29",
        "valid_until": "2026-03-01",
        "issuer": "Trường Đại học Hải Phòng (TS. Trần Quốc Tuấn)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Thời gian nghỉ Tết Dương lịch và Tết Nguyên đán năm 2026 (lưu trữ lịch sử)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Tết Dương lịch 2026 (TB 5192/TB-ĐHHP ngày 29/12/2025): nghỉ từ 01/01/2026 đến 04/01/2026, học bù Thứ Bảy 10/01/2026. "
                            "Tết Nguyên đán Bính Ngọ 2026 (TB 422/TB-ĐHHP ngày 04/02/2026): sinh viên nghỉ từ 09/02/2026 đến hết 01/03/2026; "
                            "cán bộ viên chức nghỉ từ 16/02/2026 đến hết 22/02/2026."
                        ),
                    },
                ],
            },
        ],
    },
    # 22. 2563/TB-ĐHHP & 4063/TB-ĐHHP — Cập nhật thông tin sinh viên eHPUni, thông tin in bằng & dữ liệu HEMIS
    {
        "rid": "2563/TB-ĐHHP",
        "title": "Thông báo rà soát, cập nhật thông tin sinh viên trên eHPUni, thông tin in bằng và dữ liệu HEMIS (TB 2563, 4063 & 4608)",
        "category": "Giấy tờ, hành chính & tài khoản sinh viên",
        "version": "2026 (TB 2563, 858, 4063 & 4608/TB-ĐHHP)",
        "valid_from": "2026-03-11",
        "valid_until": None,
        "issuer": "Trường Đại học Hải Phòng (Phòng CT-CTSV & Trung tâm CITADT)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Quy trình 03 bước cập nhật thông tin cá nhân, CCCD và thông tin in bằng trên eHPUni (TB 2563/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 2563/TB-ĐHHP ngày 29/06/2026 (cùng TB 858/TB-ĐHHP và TB 4608/TB-ĐHHP): Sinh viên đại học chính quy đối chiếu tuyệt đối thông tin "
                            "với CCCD gắn chip hoặc ứng dụng VNeID (mục Thông tin cư trú) để cập nhật chính xác địa giới hành chính 2 cấp (tỉnh/thành phố và xã/phường/đặc khu) trên Cổng eHPUni (https://sv.dhhp.edu.vn)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Quy trình 03 bước dành cho sinh viên: Bước 1 — Đăng nhập https://sv.dhhp.edu.vn (tích 'Tôi không phải là người máy'); "
                            "Bước 2 — Chọn 'THÔNG TIN CÁ NHÂN' → 'Cập nhật thông tin sinh viên', nhập hộ khẩu thường trú theo địa chỉ 2 cấp, đính kèm ảnh mặt trước và mặt sau CCCD, cập nhật thông tin gia đình và liên hệ; "
                            "Bước 3 — Chọn 'THÔNG TIN CÁ NHÂN' → 'Cập nhật thông tin in bằng' và bấm 'Gửi yêu cầu' (lưu ý mục thông tin in bằng độc lập với thông tin sinh viên nên bắt buộc cập nhật riêng). "
                            "Sau khi sinh viên gửi, Cố vấn học tập đăng nhập https://qtdh.dhhp.edu.vn (Quản lý sinh viên → Hồ sơ sinh viên → Cập nhật chính quyền 2 cấp) để bấm Xác nhận thông tin."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Bổ sung số CCCD 12 số lên Hệ thống Cơ sở dữ liệu Giáo dục đại học HEMIS (TB 4063/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 4063/TB-ĐHHP tháng 09/2026 (thực hiện Công văn 5478 & 5819/BGDĐT-GDDH): Người học các hệ đại học chính quy, vừa làm vừa học và sau đại học "
                            "(sinh từ năm 1970, bao gồm đang học, đã tốt nghiệp, thôi học, bảo lưu) cung cấp bổ sung họ tên, ngày sinh, mã SV (hoặc số hiệu văn bằng), số CCCD 12 số, ngày cấp, nơi cấp "
                            "qua biểu mẫu trực tuyến của Trung tâm CITADT để đồng bộ ký số dữ liệu lên Hệ thống HEMIS. Đầu mối rà soát: Phòng CT-CTSV (hệ ĐHCQ), Phòng QLĐT (sau ĐH), Trung tâm NN-TH & ĐTBD (hệ VLVH)."
                        ),
                    },
                ],
            },
        ],
    },
    # 23. 3385/TB-ĐHHP — Thời khóa biểu học phần Ngoại ngữ cơ sở 3 (K26)
    {
        "rid": "3385/TB-ĐHHP",
        "title": "Thông báo ban hành Thời khóa biểu học phần Ngoại ngữ cơ sở 3 (HK I năm học 2026–2027)",
        "category": "Đăng kí học phần, tín chỉ & học vượt",
        "version": "2026 (TB 3385/TB-ĐHHP)",
        "valid_from": "2026-08-07",
        "valid_until": "2027-07-31",
        "issuer": "Trường Đại học Hải Phòng (Phòng Quản lý Đào tạo)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Lịch học Ngoại ngữ cơ sở 3 trên eHPUni và thủ tục rút học phần NNCS 3 (TB 3385/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo 3385/TB-ĐHHP ngày 07/08/2026 (căn cứ VBHN 5205/VBHN-ĐHHP): Ban hành Thời khóa biểu các lớp học phần Ngoại ngữ cơ sở 3 (mã HP FOR759, 02 tín chỉ) "
                            "Học kỳ I năm học 2026–2027 cho sinh viên đại học chính quy Khóa 26, bắt đầu học từ ngày 17/08/2026. "
                            "Sinh viên kiểm tra lịch học cụ thể (phòng học Nhà C6, C7, B10, thứ, tiết) trên Cổng thông tin sinh viên eHPUni (https://sv.dhhp.edu.vn); giảng viên điểm danh trong vòng 24 giờ sau mỗi buổi học."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Sinh viên có nhu cầu rút bớt học phần Ngoại ngữ cơ sở 3 thực hiện theo Mục 4 Thông báo 3216/TB-ĐHHP ngày 30/07/2026 "
                            "(lập Mẫu 01 Đơn xin rút học phần nộp trực tiếp tại Phòng Quản lý đào tạo — Phòng 104 và 106 Nhà A2). "
                            "Đầu mối giải đáp vướng mắc Thời khóa biểu: Phòng Quản lý đào tạo (chuyên viên Vũ Thị Lan Phương, ĐT: 0978.419.099)."
                        ),
                    },
                ],
            },
        ],
    },
    # 24. 3457/QĐ-ĐHHP — Phụ lục Mức thu học phí năm học 2026–2027 (toàn văn 03 trang đóng dấu đỏ)
    {
        "rid": "3457/QĐ-ĐHHP",
        "title": "Quyết định số 3457/QĐ-ĐHHP ngày 13/08/2026 ban hành Phụ lục Mức thu học phí năm học 2026–2027 của Trường Đại học Hải Phòng",
        "category": "Học phí",
        "version": "2026–2027 (QĐ 3457/QĐ-ĐHHP)",
        "valid_from": "2026-08-13",
        "valid_until": "2027-08-31",
        "issuer": "Hiệu trưởng Trường Đại học Hải Phòng",
        "articles": [
            {
                "aid": "Mục 1.1",
                "heading": "Mức thu học phí Đào tạo đại học — Chương trình đào tạo chuẩn năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Phụ lục Mức thu học phí năm học 2026–2027 ban hành kèm theo Quyết định số 3457/QĐ-ĐHHP ngày 13/08/2026 (đơn vị bảng gốc: 1.000 đồng/người học): "
                            "Khối ngành I — Khoa học giáo dục và đào tạo giáo viên (gồm: Sư phạm Toán học, Sư phạm Ngữ văn, Giáo dục Tiểu học, Giáo dục Thể chất, Giáo dục Mầm non, Sư phạm Tiếng Anh, Giáo dục chính trị): "
                            "mức học phí theo tháng là 2.045.000 đồng/tháng; mức học phí theo tín chỉ là 654.000 đồng/tín chỉ. "
                            "Ghi chú đối với Khối ngành I: Chỉ áp dụng thu học phí với đối tượng sinh viên sư phạm theo hình thức đào tạo chính quy đăng ký không hưởng chế độ theo Nghị định số 116/2020/NĐ-CP (được sửa đổi, bổ sung bởi Nghị định số 65/2025/NĐ-CP)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Khối ngành III — Kinh doanh và quản lý, pháp luật (gồm: Quản trị kinh doanh, Tài chính ngân hàng, Marketing, Thương mại điện tử, Kế toán, Luật) — Chương trình đào tạo chuẩn năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP): "
                            "mức học phí theo tháng là 1.876.000 đồng/tháng; mức học phí theo tín chỉ là 600.000 đồng/tín chỉ."
                        ),
                    },
                    {
                        "cid": "3",
                        "content": (
                            "Khối ngành V — Công nghệ thông tin, Công nghệ kỹ thuật, kiến trúc và xây dựng — Chương trình đào tạo chuẩn năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP): "
                            "mức học phí theo tháng là 2.178.000 đồng/tháng. "
                            "Mức học phí theo tín chỉ: ngành Công nghệ thông tin (CNTT) là 697.000 đồng/tín chỉ; "
                            "các ngành Công nghệ kỹ thuật xây dựng, Công nghệ kỹ thuật Điện – điện tử, Công nghệ chế tạo máy, Công nghệ kỹ thuật Cơ điện tử, Công nghệ kỹ thuật điều khiển và tự động hóa, Kiến trúc là 653.000 đồng/tín chỉ."
                        ),
                    },
                    {
                        "cid": "4",
                        "content": (
                            "Khối ngành VII — Nhân văn, Khoa học xã hội và hành vi, dịch vụ xã hội, du lịch (gồm: Ngôn ngữ Anh, Ngôn ngữ Trung Quốc, Văn học, Kinh tế, Tâm lý học, Đông phương học, Việt Nam học, Quản trị dịch vụ du lịch và lữ hành, Công tác xã hội) — Chương trình đào tạo chuẩn năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP): "
                            "mức học phí theo tháng là 1.997.000 đồng/tháng; mức học phí theo tín chỉ là 639.000 đồng/tín chỉ."
                        ),
                    },
                    {
                        "cid": "5",
                        "content": (
                            "Phạm vi áp dụng đơn giá học phí theo tín chỉ (QĐ 3457/QĐ-ĐHHP): Mức thu học phí theo tín chỉ (Khối I: 654.000 đồng/tín chỉ; Khối III: 600.000 đồng/tín chỉ; Khối V CNTT: 697.000 đồng/tín chỉ; Khối V Kỹ thuật/Kiến trúc: 653.000 đồng/tín chỉ; Khối VII: 639.000 đồng/tín chỉ) "
                            "áp dụng đối với học lại (kể cả học lại môn điểm F), học cải thiện điểm, học phần ngoài khung chương trình đào tạo và các trường hợp khác theo quy định của Trường "
                            "(trường hợp lớp học lại, học cải thiện điểm, học kỳ phụ dưới 05 sinh viên áp dụng thêm hệ số theo Thông báo 3465/TB-ĐHHP: 1 SV nhân 3; 2 SV nhân 2; 3 SV nhân 1,5; 4 SV nhân 1,2)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 1.2",
                "heading": "Mức thu học phí Chương trình đào tạo chất lượng cao (CLC) năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Mức thu học phí Chương trình đào tạo chất lượng cao (CLC) năm học 2026–2027 theo QĐ 3457/QĐ-ĐHHP: "
                            "Khối ngành III CLC (Kinh doanh số và đổi mới sáng tạo, Quản trị kinh doanh quốc tế, Kế toán doanh nghiệp theo định hướng ACCA): 2.814.000 đồng/tháng và 900.000 đồng/tín chỉ. "
                            "Khối ngành V CLC: 3.267.000 đồng/tháng; mức học phí theo tín chỉ đối với ngành Thiết kế game và multimedia là 1.045.000 đồng/tín chỉ, đối với ngành Công nghệ điện tử, vi mạch và bán dẫn là 980.000 đồng/tín chỉ. "
                            "Khối ngành VII CLC (Logistic và vận tải đa phương thức): 2.995.500 đồng/tháng và 958.000 đồng/tín chỉ."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 1.3",
                "heading": "Mức thu học phí Chương trình đào tạo thứ 2 (song ngành) theo tín chỉ năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Mức thu học phí theo tín chỉ đối với Chương trình đào tạo thứ 2 (học cùng lúc hai chương trình / song ngành) năm học 2026–2027 theo QĐ 3457/QĐ-ĐHHP: "
                            "Khối ngành I: 589.000 đồng/tín chỉ. "
                            "Khối ngành III: Chương trình đào tạo chuẩn 540.000 đồng/tín chỉ; Chương trình đào tạo chất lượng cao 810.000 đồng/tín chỉ. "
                            "Khối ngành V — Công nghệ thông tin: Chương trình chuẩn 627.000 đồng/tín chỉ; Chương trình CLC 940.000 đồng/tín chỉ. "
                            "Khối ngành V — Công nghệ kỹ thuật xây dựng, Điện–điện tử, Chế tạo máy, Cơ điện tử, Điều khiển và tự động hóa, Kiến trúc: Chương trình chuẩn 588.000 đồng/tín chỉ; Chương trình CLC 882.000 đồng/tín chỉ. "
                            "Khối ngành VII: Chương trình chuẩn 575.000 đồng/tín chỉ; Chương trình CLC 862.000 đồng/tín chỉ."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 1.4",
                "heading": "Học phí văn bằng thứ hai (VB2), đào tạo thường xuyên (VLVH), từ xa và sinh viên nước ngoài (QĐ 3457/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Mục 1.4 Phụ lục QĐ 3457/QĐ-ĐHHP: Chương trình đào tạo văn bằng thứ hai, đào tạo trình độ đại học theo hình thức đào tạo thường xuyên (vừa làm vừa học), "
                            "hình thức đào tạo từ xa và đào tạo sinh viên nước ngoài áp dụng hệ số học phí không vượt quá 1,5 so với mức thu ở Mục 1.1 (Chương trình đào tạo chuẩn; mức thu cụ thể theo thông báo thu học phí từng đợt)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2–3",
                "heading": "Mức thu học phí Đào tạo sau đại học (Thạc sĩ, Tiến sĩ) và học riêng theo nhu cầu (QĐ 3457/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Mức thu học phí Đào tạo sau đại học năm học 2026–2027 theo Mục 2 Phụ lục QĐ 3457/QĐ-ĐHHP (đơn vị theo tháng): "
                            "Khối ngành I (Lý luận và phương pháp dạy học bộ môn, Giáo dục học) — Thạc sĩ: 3.067.500 đồng/tháng. "
                            "Khối ngành III (Quản trị kinh doanh) — Thạc sĩ: 2.814.000 đồng/tháng. "
                            "Khối ngành V (Công nghệ thông tin, Kỹ thuật xây dựng) — Thạc sĩ: 3.267.000 đồng/tháng. "
                            "Khối ngành VII (Ngôn ngữ Việt Nam, Quản lý kinh tế) — Thạc sĩ: 2.995.500 đồng/tháng; Tiến sĩ: 4.992.500 đồng/tháng."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Mục 3 Phụ lục QĐ 3457/QĐ-ĐHHP: Trường hợp tổ chức học riêng theo nhu cầu người học thì mức học phí thu theo thỏa thuận giữa người học "
                            "và Trường Đại học Hải Phòng trên cơ sở bù đắp chi phí, đảm bảo đúng các quy định tài chính hiện hành."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 4",
                "heading": "Mức thu học phí Học phần Giáo dục Quốc phòng (GDQP-AN) năm học 2026–2027 (QĐ 3457/QĐ-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Mức thu học phí Học phần Giáo dục Quốc phòng và An ninh (GDQP-AN) theo Mục 4 Phụ lục QĐ 3457/QĐ-ĐHHP (đơn vị theo khóa học): "
                            "Đại học, Cao đẳng sư phạm, Trung cấp sư phạm (186 tiết): 2.178.000 đồng/khóa học; "
                            "Cao đẳng (96 tiết): 1.124.000 đồng/khóa học; "
                            "Trung cấp (45 tiết): 527.000 đồng/khóa học; "
                            "Liên thông từ trung cấp lên cao đẳng (30 tiết): 351.000 đồng/khóa học; "
                            "Liên thông từ trung cấp lên đại học (141 tiết): 1.651.000 đồng/khóa học; "
                            "Liên thông từ cao đẳng lên đại học (111 tiết): 1.300.000 đồng/khóa học."
                        ),
                    },
                ],
            },
        ],
    },
    # 25. 3465/TB-ĐHHP — Thời gian thu học phí 05 đợt 2026–2027 & Hệ số lớp học lại dưới 5 sinh viên
    {
        "rid": "3465/TB-ĐHHP",
        "title": "Thông báo số 3465/TB-ĐHHP ngày 14/08/2026 về Thời gian thu học phí hệ chính quy năm học 2026–2027 và hệ số học phí lớp dưới 5 sinh viên",
        "category": "Học phí",
        "version": "2026–2027 (TB 3465/TB-ĐHHP)",
        "valid_from": "2026-08-14",
        "valid_until": "2027-08-31",
        "issuer": "Trường Đại học Hải Phòng (Phòng Kế hoạch – Tài chính, ThS. Đặng Thị Ngọc Dung)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Lịch thu học phí dự kiến 05 đợt năm học 2026–2027 (TB 3465/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Mục 1 Thông báo số 3465/TB-ĐHHP ngày 14/08/2026, kế hoạch thời gian thu học phí hệ chính quy năm học 2026–2027 gồm 05 đợt dự kiến: "
                            "(1) Học phí học kỳ I và học phí học kỳ phụ học kỳ I (SV hệ chính quy K24, K25, K26 và các khóa còn nghĩa vụ học phí; K27 thu theo kế hoạch nhập học): 08/10/2026 – 25/10/2026; "
                            "(2) Học phí học kỳ II – đợt 1 (SV K24): 24/01/2027 – 31/01/2027; "
                            "(3) Học phí học kỳ II – đợt 2 (SV K25, K26, K27 và các khóa còn lại): 01/03/2027 – 20/03/2027; "
                            "(4) Học phí học kỳ phụ học kỳ II (SV đăng ký học kỳ phụ theo thông báo của Phòng QLĐT): 12/04/2027 – 25/04/2027; "
                            "(5) Học phí học kỳ phụ (Hè 2027, SV đăng ký học kỳ hè/học kỳ phụ): 19/07/2027 – 01/08/2027. "
                            "Số tiền học phí phải nộp được cập nhật, hiển thị trên Cổng thông tin sinh viên e-HPUni (https://sv.dhhp.edu.vn)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Học phí học lại, học cải thiện điểm, học kỳ phụ đối với lớp học phần dưới 5 sinh viên (TB 3465/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Mục 2 Thông báo số 3465/TB-ĐHHP ngày 14/08/2026, mức học phí học lại, học cải thiện điểm, học kỳ phụ đối với lớp học phần có dưới 05 sinh viên được tính theo hệ số sĩ số lớp như sau: "
                            "Lớp 01 sinh viên: Học phí = Số tín chỉ × 3 × Mức học phí/tín chỉ của khối ngành đào tạo; "
                            "Lớp 02 sinh viên: Học phí = Số tín chỉ × 2 × Mức học phí/tín chỉ của khối ngành đào tạo; "
                            "Lớp 03 sinh viên: Học phí = Số tín chỉ × 1,5 × Mức học phí/tín chỉ của khối ngành đào tạo; "
                            "Lớp 04 sinh viên: Học phí = Số tín chỉ × 1,2 × Mức học phí/tín chỉ của khối ngành đào tạo "
                            "(mức học phí/tín chỉ áp dụng theo Phụ lục Quyết định 3457/QĐ-ĐHHP: Khối I 654.000 đồng/tín chỉ, Khối III 600.000 đồng/tín chỉ, Khối V CNTT 697.000 đồng/tín chỉ, Khối V Kỹ thuật/Kiến trúc 653.000 đồng/tín chỉ, Khối VII 639.000 đồng/tín chỉ)."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 3",
                "heading": "Xử lý sau thời hạn thu học phí và đầu mối liên hệ Phòng Kế hoạch – Tài chính (TB 3465/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Mục 3 Thông báo số 3465/TB-ĐHHP: Sau khi kết thúc từng đợt thu, Phòng Kế hoạch – Tài chính đối soát và chuyển danh sách sinh viên chưa hoàn thành nghĩa vụ học phí "
                            "đến Phòng KT&ĐBCL, Phòng QLĐT, Phòng CT-CTSV, các Khoa và Cố vấn học tập để đôn đốc, xử lý. "
                            "Sinh viên chưa hoàn thành nghĩa vụ học phí sau thời gian thu sẽ không có tên trong danh sách thi kết thúc học phần. "
                            "Mọi vướng mắc về công nợ và thanh toán học phí phản ánh kịp thời về Phòng Kế hoạch – Tài chính (Điện thoại: 0225.3591136)."
                        ),
                    },
                ],
            },
        ],
    },
    # 26. 6008/TB-ĐHHP — Tổ chức học lại, học cải thiện điểm HK II 2026–2027 (K24 trở về trước) + Mẫu 01/02
    {
        "rid": "6008/TB-ĐHHP",
        "title": "Thông báo số 6008/TB-ĐHHP ngày 21/12/2026 về việc tổ chức học lại, học cải thiện điểm cho sinh viên ĐHCQ từ khóa 24 trở về trước, Học kỳ II năm học 2026–2027 (kèm Mẫu 01 & Mẫu 02)",
        "category": "Học lại, nợ môn & cải thiện điểm",
        "version": "2026–2027 (TB 6008/TB-ĐHHP)",
        "valid_from": "2026-12-21",
        "valid_until": "2027-07-31",
        "issuer": "Trường Đại học Hải Phòng (Phó Hiệu trưởng PGS.TS. Nguyễn Thị Hiên)",
        "articles": [
            {
                "aid": "Mục 1",
                "heading": "Đối tượng đăng ký học lại, học cải thiện điểm Học kỳ II năm học 2026–2027 (TB 6008/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Theo Thông báo số 6008/TB-ĐHHP ngày 21/12/2026 (căn cứ Kế hoạch đào tạo hệ chính quy năm học 2026–2027 ban hành ngày 02/06/2026): "
                            "Đối tượng đăng ký học lại, học cải thiện điểm Học kỳ II năm học 2026–2027 gồm: "
                            "(1) Sinh viên đại học chính quy khóa 24 (K24); và "
                            "(2) Sinh viên đại học chính quy từ khóa 23 trở về trước còn trong thời gian đào tạo tại Trường."
                        ),
                    },
                ],
            },
            {
                "aid": "Mục 2",
                "heading": "Kế hoạch 07 bước tổ chức đăng ký, lịch học, lịch thi và biểu mẫu Mẫu 01, Mẫu 02 (TB 6008/TB-ĐHHP)",
                "clauses": [
                    {
                        "cid": "1",
                        "content": (
                            "Lộ trình tổ chức học lại, học cải thiện điểm Học kỳ II (học kỳ 2) năm học 2026–2027 cho sinh viên đại học chính quy từ khóa 24 (K24) trở về trước (TB 6008/TB-ĐHHP): "
                            "Bước 1 (Trước ngày 10/01/2027): Khoa chuyên môn tổng hợp số lượng sinh viên có nhu cầu học lại, học cải thiện điểm theo Mẫu 01 "
                            "(Danh sách SV gồm Họ và tên, Mã sinh viên, Lớp, SĐT, Tên học phần, Mã học phần, Số TC) và lập Thời khóa biểu dự kiến theo Mẫu 02; "
                            "Bước 2 (Trước ngày 17/01/2027): Phòng Quản lý đào tạo tạo lớp học phần và lập Thời khóa biểu; "
                            "Bước 3 (Từ 18/01/2027 đến 31/01/2027): Sinh viên thuộc đối tượng đăng ký trực tiếp trên Cổng thông tin sinh viên eHPUni (https://sv.dhhp.edu.vn)."
                        ),
                    },
                    {
                        "cid": "2",
                        "content": (
                            "Lịch ban hành thời khóa biểu, học tập và thi kết thúc học phần đợt học lại/cải thiện HK II năm học 2026–2027 (TB 6008/TB-ĐHHP & Mẫu 02): "
                            "Bước 4 (Trước ngày 26/02/2027): Phòng QLĐT ban hành thời khóa biểu chính thức; "
                            "Bước 5 (Từ 01/03/2027 đến 13/06/2027): Phòng QLĐT tổ chức và theo dõi học tập (theo Mẫu 02, thời gian học bố trí các ngày trong tuần, kể cả Thứ 7 và Chủ nhật); "
                            "Bước 6 (Từ 14/06/2027 đến 04/07/2027): Phòng KT&ĐBCL tổ chức thi; "
                            "Bước 7: Trung tâm CITADT đảm bảo hệ thống vận hành thông suốt. "
                            "Mọi vướng mắc liên hệ Phòng Quản lý đào tạo — chuyên viên phụ trách Vũ Thị Lan Phương (ĐT: 0978.419.099)."
                        ),
                    },
                ],
            },
        ],
    },
]


OFFICIAL_STARTER_TOPICS: list[dict] = [
    {
        "topic": "Chuẩn đầu ra & Học tập",
        "questions": [
            "Chuẩn đầu ra Ngoại ngữ, Tin học theo Quyết định 2079/QĐ-ĐHHP quy định thế nào và IELTS, TOEIC bao nhiêu thì đạt?",
            "Điểm trung bình các học phần Ngoại ngữ hoặc Tin học từ 7,0 trở lên có được công nhận đạt chuẩn đầu ra không?",
            "Đăng ký học vượt tối đa bao nhiêu tín chỉ và thủ tục rút học phần mẫu 01 như thế nào?",
            "Điều kiện rà soát cảnh báo học vụ và 3 nhóm xử lý buộc thôi học theo VBHN 5205?",
        ],
    },
    {
        "topic": "Học phí, BHYT & Học bổng",
        "questions": [
            "Mức thu học phí năm học 2026-2027 theo Quyết định 3457/QĐ-ĐHHP là bao nhiêu một tín chỉ và theo tháng?",
            "Lịch thu học phí năm học 2026-2027 học kỳ 1, học kỳ 2 đợt 1 K24 và đợt 2 K25-K27 như thế nào?",
            "Mức đóng BHYT bắt buộc năm 2027 cho sinh viên K24, K25, K26 là bao nhiêu và đóng qua đâu?",
            "Điều kiện xét học bổng khuyến khích học tập và mức thưởng danh hiệu sinh viên theo QĐ 5606?",
            "Thủ tục nộp hồ sơ miễn giảm học phí theo Nghị định 238/2025 và hỗ trợ chi phí học tập?",
        ],
    },
    {
        "topic": "Thủ tục Một cửa OneGate & Đời sống",
        "questions": [
            "Phòng Một cửa OneGate của trường nằm ở đâu và gồm những thủ tục nào?",
            "Quy định bắt buộc mặc đồng phục sinh viên Trường ĐH Hải Phòng từ năm học 2026-2027 thế nào?",
            "Cách lấy tài khoản email @hpuni.edu.vn và Office 365 200GB cho sinh viên?",
            "Giá vé gửi xe tháng xe máy và xe đạp ở nhà xe Trường ĐH Hải Phòng là bao nhiêu?",
        ],
    },
]


def build_official_corpus() -> List[Regulation]:
    """Return the 26 verified official HPU regulations & notices (`is_mock=False`)."""
    regulations: List[Regulation] = []
    for doc in _OFFICIAL_DOCS:
        articles = [
            Article(
                aid=art["aid"],
                heading=art["heading"],
                clauses=[Clause(cid=cl["cid"], content=cl["content"]) for cl in art["clauses"]],
            )
            for art in doc["articles"]
        ]
        regulations.append(
            Regulation(
                rid=doc["rid"],
                title=doc["title"],
                category=doc["category"],
                version=doc["version"],
                valid_from=doc["valid_from"],
                valid_until=doc["valid_until"],
                issuer=doc["issuer"],
                articles=articles,
                is_mock=False,
            )
        )
    return regulations
