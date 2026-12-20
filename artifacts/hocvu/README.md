# Phân hệ Giao diện HocVu AI (React 19 / TypeScript / Vite)

Phân hệ này chứa mã nguồn giao diện web đơn trang (SPA) và xử lý hội thoại giọng nói của **HocVu AI** (`src/`), biên dịch ra gói tĩnh `dist/public/` để máy chủ FastAPI ở thư mục gốc (`../../server/app.py`) phục vụ trực tiếp trên cùng một cổng HTTP.

> Lưu ý: Thư mục `../../ui/` ở gốc dự án chỉ giữ lại bộ tệp giao diện HTML/JS cơ sở phục vụ các bài kiểm thử hồi quy phân tích lỗi API và xác thực trình duyệt cũ (`test_frontend_errors.py`, `test_server_auth.py`), không phải giao diện mặc định khi khởi chạy hệ thống.

## Các tuyến chức năng
- `/` — Hỏi đáp quy chế văn bản & giọng nói (`Live Voice Mode`, `AnswerCard`, `RAG Trace`)
- `/library` — Thư viện văn bản quy chế công khai
- `/insights` — Kiến trúc đường ống RAG 6 tầng & bảng đánh giá trực tuyến
- `/documents` — Cổng quản trị tải lên tài liệu PDF/DOCX/ảnh kèm Tesseract OCR cục bộ
- `/settings` — Cấu hình giọng đọc, tốc độ đọc, cỡ chữ và chế độ diễn đạt AI

## Kiểm thử và biên dịch

```powershell
pnpm.cmd --dir artifacts/hocvu test
pnpm.cmd --dir artifacts/hocvu run typecheck
pnpm.cmd --dir artifacts/hocvu run build
```
