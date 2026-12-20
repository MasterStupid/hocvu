# Giấy phép Dữ liệu & Chính sách Truy vết Nguồn (Data License & Provenance Notice)

Kho lưu trữ **HocVu AI** tách biệt rõ chế độ bản quyền giữa **phần mềm mã nguồn** và **các tệp dữ liệu tri thức / khảo sát** trong thư mục `data/`:

## 1. Mã nguồn phần mềm — Giấy phép MIT (`LICENSE`)
Toàn bộ mã nguồn Python (`core/`, `server/`, `scripts/`, `tests/`), TypeScript/React (`artifacts/hocvu/`), giao diện dự phòng (`ui/`), tệp cấu hình và **7 văn bản quy chế mô phỏng `[MOCK]` tự biên soạn** trong `core/corpus.py` được phát hành theo giấy phép **MIT License** (xem tệp `LICENSE`).

## 2. Dữ liệu khảo sát câu hỏi sinh viên (`data/survey_500_canonical_questions.json`, `data/library_1_demand.json`, `data/fanpage_sinhvien_dhhp.json`) — Chỉ phục vụ nghiên cứu học thuật phi thương mại
- **Nguồn gốc & quyền đối với nội dung gốc:** Các câu hỏi có nhãn `dhhp_real` (`314` câu chuẩn hóa từ `832` bài đăng công khai trên nhóm Facebook `sinhvien.dhhp` giai đoạn `2019–2026`) và `other_university_real` (`71` câu từ trang FAQ công khai của 12 cơ sở giáo dục đại học) là bản **tóm tắt, chuẩn hóa khái niệm phục vụ nghiên cứu học thuật**, **không nằm dưới giấy phép thương mại MIT**. Quyền đối với bài đăng gốc thuộc về người đăng và nền tảng lưu trữ tương ứng.
- **Chính sách riêng tư & giới hạn của `permalink`:**
  - Các tệp dữ liệu **không trích xuất và không lưu** các trường thông tin định danh cá nhân (họ tên, tên tài khoản, mã sinh viên, số CCCD, số điện thoại, địa chỉ email) trong nội dung JSON.
  - Tuy nhiên, trường `source_links` **có giữ lại liên kết công khai (`permalink`)** dẫn tới bài đăng gốc trên nhóm Facebook công khai `sinhvien.dhhp` để phục vụ đối chiếu và kiểm chứng nguồn khảo sát. Vì người truy cập vào liên kết trên Facebook vẫn có thể nhìn thấy tài khoản đăng bài gốc (nếu bài đăng còn tồn tại công khai), dự án **không tuyên bố dữ liệu ẩn danh tuyệt đối ("0 PII")**, mà áp dụng nguyên tắc tối thiểu hóa trường dữ liệu và chỉ sử dụng cho mục đích nghiên cứu học thuật phi thương mại.
- **Cơ chế gỡ bỏ (Takedown):** Cá nhân là tác giả bài đăng gốc có yêu cầu gỡ liên kết `permalink` khỏi bộ dữ liệu nghiên cứu có thể mở Issue trên kho lưu trữ GitHub để nhóm tác giả loại bỏ liên kết tương ứng.

## 3. Dữ liệu căn cứ chính thức Tầng B (`data/library_2_grounding.json` → `tier_b_compiled_answers`)
- Các văn bản quy phạm pháp luật của Quốc hội, Chính phủ, Bộ Giáo dục và Đào tạo (`Luật Nghĩa vụ quân sự 2015`, `Nghị định 116/2020/NĐ-CP`, `Thông tư 16/2015/TT-BGDĐT`, `Thông tư 08/2021/TT-BGDĐT`, `Thông tư 08/2022/TT-BGDĐT`) và các thông báo hành chính công khai của **Trường Đại học Hải Phòng** (`dhhp.edu.vn`, `tuyensinh.dhhp.edu.vn`, `sv.dhhp.edu.vn`, `exam.dhhp.edu.vn`) thuộc quyền ban hành và công bố của cơ quan nhà nước / cơ sở đào tạo tương ứng (**không thuộc phạm vi cấp phép MIT của nhóm sinh viên**).
- Các đoạn tóm tắt biên soạn trong `tier_b_compiled_answers` chỉ phục vụ dẫn chiếu thông tin công khai kèm liên kết tới nguồn gốc (`sources` / `source_urls`), ngày kiểm chứng (`verified_date`) và thời hạn hiệu lực / rà soát (`valid_until`, `review_deadline`); văn bản gốc tại cổng thông tin của cơ quan ban hành luôn là căn cứ pháp lý duy nhất.
