# HocVu AI

HocVu AI is a Vietnamese, grounded voice assistant for looking up academic regulations (**Trợ lý ảo hội thoại tư vấn quy chế đào tạo cho sinh viên, ứng dụng kiến trúc RAG kết hợp Speech-to-Text/Text-to-Speech — Trường Đại học Hải Phòng**).

## Tính năng nổi bật (Bản nộp sản phẩm)

- **Kiến trúc Tri thức Hướng nhu cầu (Hai thư viện + Cầu nối — Demand-Driven Dual-Library + Bridge):**
  - **Thư viện 1 — Nhu cầu (`data/library_1_demand.json`):** `500` câu hỏi chuẩn hóa thuộc 12 chủ đề, tách bạch nhất quán nhãn nguồn gốc `provenance`: **`314` câu `dhhp_real`** (`832` bài hỏi thật trên nhóm Facebook công khai `sinhvien.dhhp` giai đoạn 2019–2026), **`71` câu `other_university_real`** (`frequency = 0`), **`115` câu `synthetic`** (`frequency = 0`); chỉ lưu câu hỏi và liên kết bài gốc công khai (`permalink`) để đối chiếu truy vết nguồn, không chứa câu trả lời (`contains_answers: false`), không trích xuất hay lưu trường họ tên, tên tài khoản, mã sinh viên, CCCD, số điện thoại hoặc email (xem thêm phân tách giấy phép mã nguồn MIT và dữ liệu nghiên cứu tại [`DATA_LICENSE.md`](./DATA_LICENSE.md)).
  - **Thư viện 2 — Căn cứ (`data/library_2_grounding.json`):** Gồm **Tầng A (`tier_a_regulations`)** cắt theo Điều/Khoản có gắn nhãn tường minh `is_mock: true` (`[MOCK]`) ở cả tiêu đề lẫn `issuer` cho 7 văn bản mô phỏng mặc định, và **Tầng B (`tier_b_compiled_answers` — kho FAQ tra cứu có kiểm chứng)** biên soạn đối chiếu từ các thông báo/văn bản chính thức công khai của Trường ĐH Hải Phòng & Bộ GD&ĐT (`dhhp.edu.vn`, `tuyensinh.dhhp.edu.vn`, `sv.dhhp.edu.vn`, `exam.dhhp.edu.vn`, `Luật NVQS 2015`, `NĐ 116/2020/NĐ-CP`, `TT 08/2021/TT-BGDĐT`, `TT 08/2022/TT-BGDĐT`) kèm mức tin cậy (`A` / `B` / `C`), danh sách đầy đủ `sources` / `source_urls`, `verified_date`, khoảng hiệu lực riêng `[valid_from, valid_until]` và hạn rà soát `review_deadline`.
  - **Cầu nối & Hàng chờ biên soạn (`data/library_bridge_mapping.json`, `data/authoring_queue_seed.json`, SQLite/PostgreSQL `runtime_authoring_queue`):** Ánh xạ 500 câu hỏi tới căn cứ Tầng B / Tầng A, tự động hạ câu trả lời quá `valid_until` hoặc `review_deadline` xuống `qua_han_ra_soat` theo cơ chế fail-closed (ví dụ `Thông báo 3650/TB-ĐHHP` tự động hạ nhãn sau hạn nộp `2026-09-15`), chặn nguồn cộng đồng mức `C`, ghi câu hỏi bị từ chối (đã lọc thông tin cá nhân qua `redact_student_pii`) vào hàng chờ biên soạn xếp giảm dần theo tần suất (`GET /api/knowledge/stats`, `GET /api/admin/authoring-queue`).
- **Hội thoại giọng nói rảnh tay (Live Voice Mode & VoiceStageModal):** Chu trình liên tục *STT (`vi-VN`) → RAG có trích dẫn → Edge-TTS Neural (cache đĩa HMAC-SHA-256 32 ký tự có giới hạn LRU, dự phòng giọng trình duyệt) → Bộ lọc dội âm loa (Echo Guard) → Tự mở micro lượt tiếp theo*, hỗ trợ ngắt lời (Barge-in), chọn giọng Hoài My / Nam Minh, tốc độ đọc và tự chuẩn hóa lỗi đồng âm thuật ngữ học vụ (`TOEIC`, `IELTS`, `VSTEP`, `MOS`, `VNeID`, `GPA`, `ĐRL`, `tín chỉ`, `bảo lưu`).
- **RAG bảo thủ & Cổng kiểm chứng liên quan câu trả lời (`Answer-Relevance Gate`):** Truy xuất *BM25 kép (có dấu + không dấu) kết hợp tùy chọn Multilingual-E5*, đặc trưng tiền tính toán `ChunkFeatures`, cổng kiểm chứng liên quan câu trả lời (`_off_topic_guard_violated` + `has_specific_evidence` — giảm tỷ lệ trả lời sai chủ đề xuống `0/59` trên tập 314 câu chuẩn đã xem và giảm từ `11/30 [36,7%]` xuống `2/30 [6,7%]` trên tập bẫy Hold-out mới), hiển thị huy hiệu mức tin cậy (`Tin cậy A`, `Tin cậy B`, `[MOCK] Quy chế mô phỏng`), toàn bộ danh sách liên kết nguồn, ngày kiểm chứng, ngày hết hiệu lực `valid_until`, bảng truy vết RAG Trace và tô sáng từ khóa.
- **Trang Kiến trúc & Đánh giá (`/insights`):** Trực quan hóa đường ống RAG + Kiến trúc 2 thư viện, biểu đồ phân bố kho văn bản và bảng điểm đánh giá tự động trực tiếp từ động cơ đang chạy (`/api/system-overview`, `/api/knowledge/stats`, `/api/evaluation`).
- **2 chế độ LLM diễn đạt theo nguồn (chọn trực tiếp trên giao diện Hỏi đáp / Cài đặt hoặc `.env`):**
  1. **Cách 1 — API (`llm_mode="api"` / `HV_LLM=api`):** Hỗ trợ tự động **Gemini** (`gemini-2.5-flash`), **OpenAI** (`gpt-4o-mini`) và mọi cổng **OpenAI-compatible `/chat/completions`** (`LLM_API_KEY`, `LLM_API_BASE_URL`, `LLM_API_MODEL` — như Qwen DashScope, DeepSeek, Groq, OpenRouter, vLLM, LM Studio).
  2. **Cách 2 — Local Qwen (`llm_mode="local_qwen"` / `HV_LLM=local_qwen`):** Tự ưu tiên **Ollama cục bộ** (`qwen2.5:3b` 4-bit GGUF) khi đang chạy, hoặc chạy trực tiếp bằng **Python `transformers`** với **`Qwen/Qwen2.5-1.5B-Instruct`** (phù hợp máy CPU/GPU 8–32 GB RAM; tải trước bằng `python manage.py download-qwen`, kiểm tra bằng `python manage.py llm-status`). Cả hai chế độ đều qua hậu kiểm chống bịa số liệu/URL `verify_grounded_rewrite()`.
- **Thư viện kiến thức song song (`/library` & `GET /api/knowledge/qa-library`):** Kết hợp song song **(1) Văn bản quy định** và **(2) Thư viện 500 câu hỏi & câu trả lời mẫu** (`data/library_sample_qa_500.json` — phân tách rõ 39 câu nguồn chính thức Tầng B, 28 câu quy chế `[MOCK]` Tầng A và 433 câu trả lời mẫu tham khảo/chờ cập nhật), giao diện sử dụng đồng nhất bộ font **`Be Vietnam Pro`** tự đóng gói ngoại tuyến (`@fontsource/be-vietnam-pro`).
- **Mật khẩu quản trị mặc định (`/documents`):** `hocvu@2026` khi chưa thiết lập biến môi trường `HV_API_TOKEN` (khuyến nghị đổi khóa mạnh trong `.env` khi triển khai công khai).

## Tái lập Kiến trúc Hai thư viện + Cầu nối, Đo độ phủ & Đánh giá Khái quát hóa (Clone mới)

Toàn bộ dữ liệu hai thư viện, bảng cầu nối, hàng chờ biên soạn, phép đo **độ phủ theo cấu tạo** trên **314 câu `dhhp_real` (832 bài hỏi thật, chế độ `BM25-only` + trích xuất tất định + FAQ Tầng B, tắt LLM & E5: `HV_SEMANTIC=0`, `HV_LLM=local`, `ref_date=2026-12-16`)** và phép đo **khái quát hóa Paraphrase & Hold-out ngoài tập chuẩn (`105` câu viết mới, kèm Wilson 95% CI)** được tái lập bằng các lệnh sau:

```powershell
$env:HV_SEMANTIC = "0"

# 1. Tái tạo Thư viện 1 (Nhu cầu), Thư viện 2 (Căn cứ Tầng A [MOCK] + Tầng B FAQ nguồn thật), Cầu nối & Hàng chờ
python scripts/build_knowledge_libraries.py

# 2. Đánh giá khái quát hóa Paraphrase Tầng B (allow_exact=False) & Hold-out cho cổng Answer-Relevance (105 câu ngoài tập chuẩn)
python scripts/evaluate_generalization_holdout.py --out data/results/generalization_holdout_eval.json

# 3. Đánh giá độ phủ trước/sau trên 314 câu chuẩn dhhp_real -> xuất JSON thô & báo cáo Markdown
python scripts/evaluate_demand_library.py --out-json data/results/demand_library_eval.json --out-md docs/demand_coverage_report.md

# 4. Chạy bộ kiểm thử tự động: 668 đạt + 17 skipped / 685 bài kiểm thử khai báo (595 Python unittest + 90 Vitest, 0 lỗi)
python -m unittest discover -s tests -p "test_*.py"
npm.cmd --prefix artifacts/hocvu run test
```

Tệp kết quả và quản trị dữ liệu đi kèm:
- [`LICENSE`](./LICENSE) & [`DATA_LICENSE.md`](./DATA_LICENSE.md) — Tách riêng giấy phép MIT cho mã nguồn phần mềm và điều khoản nghiên cứu phi thương mại cho bộ dữ liệu câu hỏi / trích đoạn thông báo chính thức.
- `data/library_1_demand.json` — Thư viện 1 (500 câu hỏi chuẩn, `contains_answers: false`, tách bạch `dhhp_real` / `other_university_real` / `synthetic`, giữ `permalink` công khai để truy vết, không lưu trường họ tên/MSSV/SĐT/email).
- `data/library_2_grounding.json` — Thư viện 2 (Tầng A: 7 văn bản `[MOCK]` gắn `[MOCK]` cả ở `issuer`; Tầng B: các câu trả lời biên soạn từ nguồn chính thức công khai kèm `confidence_tier`, danh sách `sources`/`source_urls`, `verified_date`, `valid_until`, `review_deadline`).
- `data/library_bridge_mapping.json` & `data/authoring_queue_seed.json` — Bảng ánh xạ câu hỏi ↔ căn cứ và hàng chờ biên soạn 461 mục (tách rõ 252 câu trắng dữ liệu, 3 câu hết hạn/mức C, 23 câu dùng tạm `[MOCK]` và 183 câu trường khác/tổng hợp).
- `data/results/generalization_holdout_eval.json`, `data/results/demand_library_eval.json`, `data/results/baseline_6f91184_snapshot.json` & `docs/demand_coverage_report.md` — Tách riêng kết quả khái quát hóa ngoài tập chuẩn, độ phủ theo cấu tạo, snapshot đối chứng `6f91184` và danh sách tự kiểm định kỹ thuật nội bộ (có trừ điểm trung thực cho các hạn chế còn tồn tại).

## Run locally

On Windows, the quickest option is to double-click `run.bat` (or run `python manage.py serve --open`). Both automatically serve the compiled React 19 Voice Assistant UI (`artifacts/hocvu/dist/public`), enable `HV_SEMANTIC=1` when `intfloat/multilingual-e5-small` weights are cached locally (falling back instantly to local BM25 when offline), and generate a temporary local-only admin password if `HV_API_TOKEN` is not configured in `.env`. Keep its terminal window open while using the project; press `Ctrl+C` there to stop it.

```powershell
python manage.py ingest
python manage.py serve --open
```

Open `http://127.0.0.1:8000`. Use Chrome or Edge for Vietnamese browser speech recognition; text-to-speech uses the browser's Vietnamese voice when available.

The date field below the chat box is optional: choose it only when you need to
look up the regulation effective on a historical date. Leaving it blank always
uses the current date. Set a strong `HV_API_TOKEN` before starting the server.
The Q&A page is public: no password is needed to ask questions, load suggestions
or view the public regulation catalog (`/api/catalog`). Conversation history still
requires the browser's separate `X-HocVu-Owner` capability.
Document API authentication is enabled for every launch mode, including direct
ASGI imports and local binds. Management API clients send `X-HocVu-Token`; with
`HV_BROWSER_AUTH=1`, browsers can use the native Basic login on `/documents.html`.
All `/api/documents` routes remain protected, including upload, delete, reindex,
date edits and extracted text. Opening chat does not grant administration rights.

### Export the bundled demo data

```bash
python manage.py generate
```

This creates UTF-8 `corpus.json`, `corpus.md`, and `qa_testset.json` in
`data/raw/` (or `HV_DATA_DIR/raw/` when configured), and prints their paths and
document/question counts. `HV_SEED` controls the repeatable QA ordering.
Rerunning the command replaces only these three demo exports. It does not
open the chat database, modify uploaded documents or the search index, download
models, or call an AI provider.

These are demonstration data, not newly generated official regulations.
Retrieval still uses the bundled source plus uploaded documents; editing an
export does not change the active corpus. Run `python manage.py ingest` separately
when you want to rebuild the search index.

### Reverse proxies and request limits

The request limit (`HV_RATE_LIMIT_PER_MINUTE`, default 120) runs before
authentication, including invalid Basic/token attempts (bucketing non-loopback IPv6 clients by `/64`). HTTP 429 includes
`Retry-After`. Non-upload mutating endpoints enforce a global `256 KiB` body limit (HTTP `413`). Corpus upload/OCR locks are separated from the short search swap lock so `/api/ask` and `/api/health` remain responsive during large uploads. Protected UI assets also count when browser login is enabled.

`HV_TRUSTED_PROXIES` is a comma-separated list of immediate/internal proxy IPs
or CIDRs. Only loopback (`127.0.0.1,::1`) is trusted by default; an empty value
trusts no proxy. Add the real proxy networks when hosting behind another
reverse proxy. The proxy must append the actual connecting client to
`X-Forwarded-For`. The app walks the chain from right to left, stopping at the
first untrusted hop. Never trust Internet-wide ranges or arbitrary forwarded
headers: direct clients cannot select their own rate-limit identity.

The bundled launcher disables Uvicorn's automatic proxy rewriting. For direct
ASGI launches, preserve the original transport peer the same way:

```bash
uvicorn server.app:app --host 0.0.0.0 --port 5000 --no-proxy-headers
```

Do not combine this app's proxy policy with upstream ASGI middleware/server
options that already replace `scope["client"]`. Limits are per process, not
shared between workers or replicas. Expired client buckets are reclaimed;
the bounded in-memory table rejects new clients at capacity instead of
evicting active buckets and resetting their quotas.

## AI-assisted answers (2 modes: API & Local Qwen) and Live conversation

The AI selector on the chat bar and `/settings` starts in **Trích xuất (tắt LLM)** by default. You can switch directly between **2 grounded LLM modes**:
1. **Cách 1 — API (`llm_mode="api"` / `HV_LLM=api`):** Supports **Gemini** (`GEMINI_API_KEY`, `gemini-2.5-flash`), **OpenAI** (`OPENAI_API_KEY`, `gpt-4o-mini`), and any **OpenAI-compatible `/chat/completions` gateway** (`LLM_API_KEY` + `LLM_API_BASE_URL` + `LLM_API_MODEL`, e.g., Qwen DashScope, DeepSeek, Groq, OpenRouter).
2. **Cách 2 — Local Qwen (`llm_mode="local_qwen"` / `HV_LLM=local_qwen`):** Runs a suitable local Qwen model with zero cloud transfer — automatically using **Ollama** (`qwen2.5:3b`) if running locally, or direct in-process Python **`transformers`** (`Qwen/Qwen2.5-1.5B-Instruct` by default, ideal for 8–32 GB CPU laptops or GPUs).

```powershell
# Kiểm tra trạng thái cả 2 chế độ LLM (API & Local Qwen)
python manage.py llm-status

# Cách 1 — Bật mặc định bằng API (Gemini, OpenAI hoặc cổng tương thích OpenAI)
$env:HV_LLM = "api"
$env:GEMINI_API_KEY = "your_api_key"
python manage.py serve

# Cách 2 — Tải trước model Qwen phù hợp (Qwen2.5-1.5B-Instruct) và chạy cục bộ không cần API key
python manage.py download-qwen
$env:HV_LLM = "local_qwen"
python manage.py serve
```

In both modes, the system first retrieves grounded excerpts, verifies the rewrite against numbers, URLs and `[n]` citations via `verify_grounded_rewrite()`, and falls back safely to the extractive answer on error or violation.

When the AI switch is on, the user's question and only the retrieved excerpts
for that turn are sent to the configured LLM provider. Do not enable it for
sensitive documents unless that data transfer is approved.

Select **Live** to start a hands-free dialogue: after the first user click and
microphone permission, the browser listens, sends a turn, reads the response,
then opens the microphone for the next turn. This uses the browser's speech
recognition and speech synthesis; browser vendors may process speech according
to their own privacy settings. Audio is not uploaded to this Python server.

**Mới** starts a separate conversation without deleting saved turns.
The **Hội thoại đã lưu** picker shows conversations belonging to this browser
profile, newest activity first, with their first question, saved-turn count and
last update. Select one to reload its recent history and original evidence
snapshots; selection survives page refresh. **Làm mới** retries discovery (and
retries loading the selected history if it previously failed). Only grounded
academic answers are saved; empty sessions, greetings and refusals do not
appear in the list. Restoration does not regenerate answers or play audio.

Conversation authorization is independent of the shared browser password.
The UI creates a cryptographically random capability in localStorage and sends
it only in the `X-HocVu-Owner` header, never in URLs or exports. The server
persists only its SHA-256 digest and atomically binds a new session ID to it.
`GET /api/conversations`, history reads/status, asking follow-ups and deletion
all enforce that scope. Knowing another session ID or using the same shared
browser password does **not** grant access. Foreign sessions return a generic
404; conversation responses use `Cache-Control: no-store`.

This is browser-profile ownership, not individual accounts: people sharing the
same browser profile can access the same saved chats. Clearing localStorage,
using private browsing, another browser/device or a different frontend origin
does not carry access over. Keep the browser capability private like a password.
Existing unowned legacy histories are not automatically claimed from a saved
ID, because the old system did not record who owned them. An unavailable legacy
selection opens a new session with an explanatory message, without deleting
the old data. Explicit `X-HocVu-Token` API clients without an owner header
retain access to unowned legacy/API sessions **only**, not browser-owned chats.
Clients using shared HTTP Basic authentication must also send their own
64-character lowercase hexadecimal `X-HocVu-Owner` capability for conversation
operations. This header does not replace existing network authentication,
origin checks or rate limits.

Conversation discovery uses one read-only SELECT for the aggregate and first
question, regardless of the number of saved conversations. Every SQLite
connection explicitly sets `PRAGMA busy_timeout=5000`. Initialization enables
`PRAGMA journal_mode=WAL` **before** the migration's `BEGIN IMMEDIATE`, allowing
writers to commit while readers retain an older snapshot. Concurrent writers
still serialize; WAL does not eliminate write contention.
For live backups, use SQLite's connection `backup()` API rather than copying
only `sessions.db`: recent commits may still be in `sessions.db-wal`. Do not
delete live `-wal`/`-shm` files. For a filesystem backup, stop all database users
and cleanly close their connections first.
Write transactions remain limited to database operations, never retrieval,
LLM calls or audio generation.

**Xóa lịch sử** asks for confirmation, then permanently removes all saved turns
of the currently selected session only and opens a fresh conversation with an empty source
panel. Canceling or a failed request keeps the current conversation visible.
Deletion is unavailable while that conversation is loading or awaiting an answer.
The `DELETE /api/history?session_id=...` API requires exactly one explicit,
nonempty session ID. Legacy names (including Unicode, spaces and punctuation)
are matched exactly, never trimmed or interpreted as wildcards. It uses the
existing authentication, origin checks and rate limit, and is idempotent for a
session with no saved turns or an already-deleted session. It does not remove
downloaded exports.

Deleted session IDs are permanently closed (including IDs with no saved turns).
An in-flight answer cannot recreate deleted turns: closing the ID and removing
its turns are atomic with respect to saving answers, even across server
processes sharing the SQLite database. A new or interrupted `POST /api/ask`
using a closed ID receives HTTP **410** with `code: "session_closed"` and must
use a fresh ID (or omit `session_id`); the server never silently reuses the old
ID. Reading its history within its owner's scope still returns `[]`, and repeated deletion is safe.
`GET /api/history/status?session_id=...` returns `{session_id, closed}` under
the existing access controls. Do not prune closed IDs independently of clients:
they prevent delayed requests from resurrecting deleted data.

Tabs on the same browser origin notify one another after successful deletion,
clearing only the deleted conversation, stopping its voice playback and ignoring
late answers/history. Starting **Mới** in one tab does not switch another tab.
On startup or returning to a tab, the UI also checks server status to detect
deletions by API clients or missed notifications. Failed checks leave the
current view intact; the server still rejects writes to a closed ID.

DOCX works with the Python standard library. **Python 3.12** is recommended for Docker and optional Replit App Storage (`replit-object-storage` is gated to `python_version < "3.13"`), while local SQLite/PostgreSQL modes are verified on **Python 3.14.8** (`psycopg` is imported lazily). Install the dependencies before the first run:

```powershell
python -m pip install -r requirements.txt
```

The first index build downloads `intfloat/multilingual-e5-small` for local
Vietnamese semantic retrieval (approximately 500 MB for model weights, in
addition to the AI runtime). The application falls back to keyword search if
the model cannot be downloaded. Set `HV_EMBEDDING_MODEL` to use a different
Sentence Transformers model.

Passage embeddings are cached under `HV_DATA_DIR/models/embeddings` (by default
`data/models/embeddings`). Unchanged server starts and CLI commands reuse them;
the model still loads to encode new questions. Changes to passage text/order,
chunking rules/settings, the embedding model, or encoder/runtime versions
produce a new cache. Missing or corrupt caches rebuild automatically. Cache
write failures are reported through the existing semantic status while search
continues with in-memory vectors. These are disposable derived files: stop
semantic-search processes before manually clearing the directory to free disk
space. Old cache generations are retained, not automatically pruned.
`HV_SEMANTIC=0` does not read or write embedding caches or load embedding libraries.

## Add and manage regulations

Open **Quản lý tài liệu** from the top navigation or visit `/documents.html`. Select multiple PDF, DOCX or image files (up to 25 MB each; at most 20 files and 50 MB per batch), set the order number, decision number, article/clause and effective date for each file, then upload the queue. Uploads and selected deletions each use one server transaction and one index build: if any file or the build fails, the entire batch is rolled back, including the manifest backup. Deleted originals remain on disk until the index commits. The page can show normalized extracted text and the number of indexed chunks. Encrypted PDFs are rejected.

Batch API clients can use `POST /api/documents/upload-batch` with repeated multipart `files` fields and a `metadata` JSON array in the same order. Each metadata object accepts boolean `ocr` plus string `order`, `decision_number`, `article_clause`, and `document_date` fields. Success returns `{items, index}`. Use `POST /api/documents/delete-batch` with `{"ids": ["document-id", "..."]}` (1–20 unique IDs); success returns `{deleted, cleanup_pending, index}`. A nonempty `cleanup_pending` means the index deletion committed but some source files could not be removed from disk. Existing single-file endpoints remain supported. No client-side final reindex is needed. If a response is lost, reload the library before retrying: loss of the response does not mean the server rolled back.

Enable **OCR tiếng Việt** for a screenshot/photo, scanned PDF, or DOCX containing scanned images. OCR runs locally with Tesseract: image files are read entirely; PDF OCR runs only on pages without a usable text layer; and DOCX OCR reads images embedded in the file. It works best with clear, upright Vietnamese text. PDFs/DOCX with normal selectable text keep their native extraction.

The upload field **Điều / khoản** supplies the citation locator for the uploaded excerpt, for example `Điều 4, Khoản 2`. Its sections and chunk fragments retain that locator rather than being assigned new legal clause numbers. Leave it empty to keep automatically detected sections; other free-form locators are preserved as entered.

Scanned-only PDFs are also detected automatically; enabling OCR additionally fills scan pages in mixed text/image PDFs. Document extraction never sends PDF page images to Gemini or another cloud model, regardless of `HV_LLM` or `GEMINI_API_KEY`. Those settings apply separately to optional AI answer rewriting, not OCR. OCR does not summarize the source or impose an LLM output-token limit. Older cached extractions are rebuilt from the original files when their extraction version is upgraded.


### Phục hồi ngày sai của tài liệu cũ

Lệnh sau **chỉ đọc metadata**, không OCR, không ghi nội dung tài liệu vào log,
không tự khôi phục manifest từ bản sao lưu, và không đoán ngày thay thế:

```sh
python manage.py audit-document-dates
```

Kết quả JSON cho biết `total`, `affected_count`, các mã `id`/`rid` bị ảnh hưởng
và `manifest_sha256`. Ngày không tồn tại (ví dụ 31/02), sai định dạng hoặc sai
kiểu dữ liệu đều được báo. Ngày trống/không có vẫn dùng ngày tải lên như trước;
ngày hợp lệ trong tương lai không phải là lỗi. Lệnh chỉ kiểm tra thư mục dữ liệu
của môi trường đang chạy (`HV_DATA_DIR`), không kiểm tra một bản cài đặt khác.

Quản trị viên kiểm tra tài liệu gốc và xác nhận ngày áp dụng chính xác.
Tạo `data/date-repairs.json` (không đưa vào Git), chỉ chọn những tài liệu cần sửa:

```json
{
  "manifest_sha256": "chép nguyên mã từ kết quả rà soát",
  "corrections": [
    {"id": "mã id đầy đủ của tài liệu bị ảnh hưởng", "document_date": "2026-02-28"}
  ]
}
```

Xem trước, không ghi dữ liệu:

```sh
python manage.py repair-document-dates --plan data/date-repairs.json
```

Trước khi áp dụng, **dừng máy chủ và mọi tiến trình ghi dữ liệu** (kể cả máy chủ
khởi chạy trực tiếp bằng Uvicorn), sao lưu thư mục dữ liệu. Chạy trên đúng môi
trường chứa tài liệu; chỉ người quản trị có quyền truy cập shell nên chạy lệnh.
`--confirm` xác nhận các ngày đã được quản trị viên kiểm tra, không phải ngày
do công cụ tự chọn:

```sh
python manage.py repair-document-dates --plan data/date-repairs.json --apply --confirm
```

Lệnh luôn báo số bị ảnh hưởng trước. Manifest thay đổi sau khi lập kế hoạch,
mã không tồn tại/trùng, ngày thay thế không hợp lệ và tài liệu vốn không bị lỗi
đều bị từ chối. Công cụ dựng chỉ mục tạm qua engine, kiểm tra tìm kiếm không thấy
tài liệu trước ngày áp dụng và thấy tài liệu đúng/sau ngày đó rồi mới lưu.
Kiểm tra dùng BM25 ngoại tuyến, không cần tải mô hình hoặc gửi câu hỏi đến LLM.
Tệp gốc, bản trích xuất, mã tài liệu và mọi metadata khác giữ nguyên; tài liệu
không được chọn không đổi. Lỗi dựng/kiểm tra không ghi metadata/chỉ mục; lỗi
ghi thông thường được hoàn tác. Các tệp `.bak` giữ manifest và chỉ mục trước khi
phục hồi. Không ngắt tiến trình trong lúc lưu; nếu mất điện/dừng cưỡng bức, giữ
máy chủ dừng, khôi phục cả manifest/chỉ mục từ bản sao lưu đã tạo trước khi chạy
và rà soát lại. **Khởi động lại máy chủ** sau thành công để nạp chỉ mục mới.
Chạy lại lệnh rà soát để biết số tài liệu còn cần xác nhận ngày.

## Single-server hosting

The Python server serves the compiled React SPA (`artifacts/hocvu/dist/public/`, falling back to `ui/` if absent) and `/api/*` routes from the same origin:

```sh
python manage.py serve --host 0.0.0.0 --port 8000
```

There is no separate frontend proxy or token-injecting middleware. Keep `HV_API_TOKEN` on the server; never copy it into browser JavaScript. The UI uses relative API URLs. Leave `HV_TRUSTED_ORIGINS` empty for same-origin hosting; existing authentication, rate limits and cross-site protections still apply.

For multi-instance or container deployments, use the persistent storage backend described in [`docs/persistent-storage.md`](docs/persistent-storage.md): object storage or a mounted volume keeps originals and extracted text, PostgreSQL keeps metadata/history, and local indexes are rebuilt when missing. Local SQLite WAL mode is the default for single-machine deployments.

## Research workflow

```powershell
python manage.py ask "Điều kiện bảo lưu kết quả học tập là gì?"
python manage.py evaluate
```

`evaluate` writes `data/eval_result.json`, reporting citation-grounding accuracy and refusal accuracy. The existing `grounded_retrieval_accuracy` checks regulation IDs only. The additional `article_grounded_retrieval_accuracy` requires one citation to match both the expected regulation and article; `article_grounded_retrieval_total` counts the annotated, non-refusal questions included. Rows retain `correct` for the legacy check and add `expected_aids`, paired `cited_articles`, and `article_correct` (`null` for refusal questions or questions without article annotations). These metrics check for at least one matching citation, not the correctness of every claim or every citation. WER, TTS quality, response latency, and user satisfaction must be recorded with real participant data during the pilot, as stated in the proposal.

## Important data note

The bundled corpus is intentionally labelled demonstration data. It is not an official regulation database and must be replaced and reviewed by the university before real-world use. The system is designed to abstain when it lacks enough relevant evidence rather than invent a rule.

## Architecture

```text
Student text or voice
        | (browser STT)
        v
Intent and safety gate -> Vietnamese tokenization -> Hybrid BM25 + AI embedding retrieval
                                                   -> grounded answer + citations
        ^                                                               |
        +------------------------ SQLite session <---------------------+
                                                                        |
                                                            browser TTS v
```
