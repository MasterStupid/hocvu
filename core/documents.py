"""Local PDF/DOCX ingestion and metadata management for the knowledge base."""
from __future__ import annotations

import json
import io
import hashlib
import logging
import re
import shutil
import tempfile
import uuid
import zipfile
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

from .index_storage import atomic_write
from .models import Article, Clause, Regulation


class DocumentError(ValueError):
    pass


class DocumentNotFoundError(DocumentError):
    pass


class DocumentRepository:
    allowed_extensions = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"}
    image_extensions = {".png", ".jpg", ".jpeg", ".webp"}
    docx_ocr_media_extensions = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
    max_bytes = 25 * 1024 * 1024
    max_batch_files = 20
    max_batch_bytes = 50 * 1024 * 1024
    max_docx_uncompressed_bytes = 100 * 1024 * 1024
    max_docx_xml_bytes = 32 * 1024 * 1024
    max_docx_media_files = 40
    max_ocr_pages = 50
    ocr_page_timeout_seconds = 15
    max_ocr_image_pixels = 25_000_000
    max_ocr_render_dim = 4096
    extraction_version = 5
    pdf_text_min_chars = 40
    # Bump whenever _make_articles (or anything else that changes article
    # headings/clauses of uploaded documents) changes its output. The saved
    # search index records this, and the server rebuilds a stale index at
    # startup so earlier uploads pick up the new citations automatically.
    article_version = 3

    @classmethod
    def article_build_version(cls) -> str:
        """Identifies how uploaded documents are turned into articles.

        Extraction changes alter the text articles are built from, so both
        versions are part of the identifier stored in the search index.
        """
        return f"extraction-{cls.extraction_version}.articles-{cls.article_version}"

    def __init__(self, root: Path, *, create_dirs: bool = True):
        self.root = root
        self.extracted_root = self.root / "extracted"
        if create_dirs:
            self.root.mkdir(parents=True, exist_ok=True)
            self.extracted_root.mkdir(parents=True, exist_ok=True)
        self.manifest = self.root / "manifest.json"
        self.manifest_backup = self.root / "manifest.json.bak"

    def _extracted_path(self, item_id: str) -> Path:
        """Location of the plain-text representation used for indexing."""
        return self.extracted_root / f"{item_id}.txt"

    def _read_manifest(self) -> list[dict]:
        if not self.manifest.exists():
            return []
        try:
            entries = json.loads(self.manifest.read_text(encoding="utf-8"))
            if not isinstance(entries, list):
                raise json.JSONDecodeError("Manifest must be a list", "", 0)
            return entries
        except json.JSONDecodeError as exc:
            if self.manifest_backup.exists():
                try:
                    entries = json.loads(self.manifest_backup.read_text(encoding="utf-8"))
                    if not isinstance(entries, list):
                        raise json.JSONDecodeError("Manifest backup must be a list", "", 0)
                except json.JSONDecodeError:
                    entries = None
                if entries is not None:
                    # Repair the active copy from the last known-good atomic backup.
                    atomic_write(self.manifest, json.dumps(entries, ensure_ascii=False, indent=2).encode("utf-8"))
                    return entries
            raise DocumentError("Danh mục tài liệu bị lỗi và không có bản sao lưu hợp lệ.") from exc

    def _write_manifest(self, entries: list[dict]) -> None:
        encoded = json.dumps(entries, ensure_ascii=False, indent=2).encode("utf-8")
        if self.manifest.exists():
            shutil.copy2(self.manifest, self.manifest_backup)
        atomic_write(self.manifest, encoded)

    def _content_hash(self, entry: dict) -> str:
        existing = entry.get("sha256")
        if existing:
            return str(existing)
        stored = self.root / str(entry.get("stored_name", ""))
        if not stored.is_file():
            return ""
        digest = hashlib.sha256(stored.read_bytes()).hexdigest()
        entry["sha256"] = digest
        return digest

    @staticmethod
    def _safe_name(name: str) -> str:
        cleaned = re.sub(r"[^\w.() -]", "_", Path(name).name, flags=re.UNICODE).strip(" .")
        return cleaned[:120] or "tai_lieu"

    @staticmethod
    def _ordered_entries(entries: list[dict]) -> list[dict]:
        def key(item: dict):
            try:
                return int(item.get("order", 999999))
            except (TypeError, ValueError):
                return 999999
        return sorted(entries, key=key)

    def list(self) -> list[dict]:
        return self._ordered_entries(self._read_manifest())

    @staticmethod
    def _metadata(raw: dict | None) -> dict:
        raw = raw or {}
        try:
            order = int(str(raw.get("order", "") or 0))
        except ValueError as exc:
            raise DocumentError("Số thứ tự phải là số nguyên dương.") from exc
        if order < 0:
            raise DocumentError("Số thứ tự không được âm.")
        document_date = str(raw.get("document_date", "") or "").strip()
        if document_date:
            try:
                document_date = date.fromisoformat(document_date).isoformat()
            except ValueError as exc:
                raise DocumentError("Ngày áp dụng phải là ngày hợp lệ theo định dạng YYYY-MM-DD.") from exc
        return {
            "order": order or None,
            "decision_number": str(raw.get("decision_number", "") or "").strip()[:100],
            "article_clause": str(raw.get("article_clause", "") or "").strip()[:100],
            "document_date": document_date or None,
        }

    @contextmanager
    def _manifest_transaction(self):
        """Stage rollback copies before any writes, including the backup.

        Restore by rename rather than rewriting JSON: a failed index build may
        have exhausted disk space. Document writers must remain serialized.
        """
        with tempfile.TemporaryDirectory(prefix=".manifest-", dir=self.root) as temporary:
            snapshots = {}
            for path in (self.manifest, self.manifest_backup):
                snapshot = Path(temporary) / path.name
                if path.exists():
                    shutil.copy2(path, snapshot)
                    snapshots[path] = snapshot
                else:
                    snapshots[path] = None
            try:
                yield
            except BaseException:
                for path, snapshot in snapshots.items():
                    if snapshot is None:
                        path.unlink(missing_ok=True)
                    else:
                        snapshot.replace(path)
                self.manifest.with_suffix(".tmp").unlink(missing_ok=True)
                raise

    def add(self, filename: str, content: bytes, use_ocr: bool = False, metadata: dict | None = None) -> dict:
        with self.adding(filename, content, use_ocr=use_ocr, metadata=metadata) as item:
            return item

    @contextmanager
    def adding(self, filename: str, content: bytes, use_ocr: bool = False, metadata: dict | None = None):
        with self.adding_many([{
            "filename": filename, "content": content, "use_ocr": use_ocr, "metadata": metadata,
        }]) as items:
            yield items[0]

    @classmethod
    def validate_batch_count(cls, count: int) -> None:
        if not 1 <= count <= cls.max_batch_files:
            raise DocumentError(f"Mỗi lô phải có từ 1 đến {cls.max_batch_files} tài liệu.")

    @contextmanager
    def adding_many(self, uploads: list[dict]):
        """Publish one manifest, rolling back every new file if indexing fails."""
        self.validate_batch_count(len(uploads))
        if sum(len(upload["content"]) for upload in uploads) > self.max_batch_bytes:
            raise DocumentError("Tổng dung lượng mỗi lô không được vượt quá 50 MB.")
        paths = []
        try:
            with self._manifest_transaction():
                entries = self._read_manifest()
                added = []
                for upload in uploads:
                    item_id = uuid.uuid4().hex
                    filename = upload["filename"]
                    paths.extend((
                        self.root / f"{item_id}{Path(filename).suffix.lower()}",
                        self._extracted_path(item_id),
                    ))
                    try:
                        added.append(self._add(
                            filename, upload["content"], upload.get("use_ocr", False),
                            upload.get("metadata"), item_id, entries,
                        ))
                    except DocumentError as exc:
                        raise DocumentError(f"{filename}: {exc}") from exc
                self._write_manifest(entries)
                yield added
        except BaseException:
            for path in paths:
                path.unlink(missing_ok=True)
            raise

    def _add(self, filename: str, content: bytes, use_ocr: bool, metadata: dict | None, item_id: str, entries: list[dict]) -> dict:
        suffix = Path(filename).suffix.lower()
        if suffix not in self.allowed_extensions:
            raise DocumentError("Chỉ hỗ trợ PDF, DOCX hoặc ảnh PNG/JPG/WEBP khi bật OCR.")
        if suffix in self.image_extensions and not use_ocr:
            raise DocumentError("Tệp ảnh cần bật tùy chọn OCR trước khi tải lên.")
        if not content or len(content) > self.max_bytes:
            raise DocumentError("Tệp phải có dung lượng từ 1 byte đến 25 MB.")
        if suffix == ".pdf" and not content.lstrip().startswith(b"%PDF-"):
            raise DocumentError("Tệp không phải PDF hợp lệ.")
        if suffix == ".docx" and content[:2] != b"PK":
            raise DocumentError("Tệp không phải DOCX hợp lệ.")
        content_hash = hashlib.sha256(content).hexdigest()
        for existing in entries:
            if self._content_hash(existing) == content_hash:
                raise DocumentError(f"Tệp trùng với tài liệu đã tải lên: {existing.get('filename', 'không rõ tên')}.")
        metadata = self._metadata(metadata)
        safe_name = self._safe_name(filename)
        path = self.root / f"{item_id}{suffix}"
        path.write_bytes(content)
        try:
            text, pages = self.extract(path, use_ocr=use_ocr)
            if len(text.strip()) < 20:
                raise DocumentError("Không trích xuất được đủ nội dung văn bản từ tệp.")
            if not metadata.get("document_date"):
                date_m = re.search(
                    r"\bngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})",
                    text, re.IGNORECASE,
                )
                if date_m:
                    day, month, year = map(int, date_m.groups())
                    try:
                        metadata["document_date"] = date(year, month, day).isoformat()
                    except ValueError as exc:
                        raise DocumentError(
                            f"Ngày tự nhận diện {day:02d}/{month:02d}/{year:04d} không hợp lệ. "
                            "Hãy nhập ngày áp dụng chính xác (YYYY-MM-DD) khi tải lên."
                        ) from exc
            # Keep an extracted Unicode text copy. The search index is built
            # from this representation, never directly from a page layout.
            self._extracted_path(item_id).write_text(text, encoding="utf-8")
        except Exception:
            path.unlink(missing_ok=True)
            self._extracted_path(item_id).unlink(missing_ok=True)
            raise
        title = Path(safe_name).stem
        if not metadata.get("decision_number"):
            # Unicode-aware: Vietnamese decision numbers use letters such as
            # "Đ" (12/QĐ-ĐH, 05/2026/TT-BGDĐT) that an ASCII class truncates.
            num_m = re.search(r"\b(?:Số hiệu|Số)\s*:\s*([0-9]+(?:/[\w-]+)+)", text, re.IGNORECASE)
            if num_m:
                metadata["decision_number"] = num_m.group(1).strip()
        explicit_subject = self._explicit_subject(text)
        if metadata.get("decision_number") and explicit_subject:
            title = f"Thông báo {metadata['decision_number']} - {explicit_subject}"[:150]
        elif metadata.get("decision_number"):
            # Without an explicit subject line, still name the topic: use the
            # first meaningful heading, else the filename. The decision number
            # stays in the title prefix and in metadata (used for version).
            subject = self._subject_from_text(text, metadata["decision_number"]) or self._subject_from_filename(safe_name)
            title = f"Văn bản {metadata['decision_number']}"
            if subject:
                title = f"{title} - {subject}"[:150]

        entry = {
            "id": item_id,
            "rid": f"UPL-{item_id[:8].upper()}",
            "filename": safe_name,
            "stored_name": path.name,
            "title": title,
            "format": suffix[1:].upper(),
            "size": len(content),
            "pages": pages,
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "status": "ready",
            "ocr": bool(use_ocr),
            "extraction_version": self.extraction_version,
            "sha256": content_hash,
            **metadata,
        }
        entries.append(entry)
        return entry

    @staticmethod
    def document_date_issue(value) -> str | None:
        """Missing dates use the upload day; malformed dates must be repaired."""
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            return "invalid_date_type"
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return "invalid_date_format"
        try:
            date.fromisoformat(value)
        except ValueError:
            return "invalid_calendar_date"
        return None

    def audit_document_dates(self) -> dict:
        """Read only: never extract text, restore backups, or guess dates."""
        content, entries = self._date_manifest_snapshot()
        affected = []
        for entry in entries:
            issue = self.document_date_issue(entry.get("document_date"))
            if issue:
                # Deliberately omit titles, filenames, text and arbitrary fields.
                affected.append({"id": entry.get("id"), "rid": entry.get("rid"), "issue": issue})
        return {
            "total": len(entries), "affected_count": len(affected),
            "affected": affected, "manifest_sha256": hashlib.sha256(content).hexdigest(),
        }

    def _date_manifest_snapshot(self) -> tuple[bytes, list[dict]]:
        exists = self.manifest.exists()
        content = self.manifest.read_bytes() if exists else b""
        try:
            entries = json.loads(content) if exists else []
        except (ValueError, UnicodeError):
            raise DocumentError("Danh mục bị lỗi. Hãy kiểm tra bản sao lưu; rà soát không tự khôi phục tệp.") from None
        if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
            raise DocumentError("Danh mục tài liệu phải chứa các bản ghi metadata.")
        return content, entries

    def prepare_date_repairs(self, plan: dict) -> tuple[list[dict], list[dict]]:
        """Validate an administrator's selection without changing any files."""
        content, entries = self._date_manifest_snapshot()
        if not isinstance(plan, dict) or plan.get("manifest_sha256") != hashlib.sha256(content).hexdigest():
            raise DocumentError("Danh mục đã thay đổi hoặc thiếu mã kiểm tra. Hãy rà soát và xác nhận lại.")
        changes = plan.get("corrections")
        if not isinstance(changes, list) or not changes:
            raise DocumentError("Cần chọn ít nhất một tài liệu trong corrections.")
        if any(not isinstance(entry.get("id"), str) or not entry["id"] for entry in entries):
            raise DocumentError("Mã tài liệu trong danh mục bị thiếu hoặc sai định dạng.")
        by_id = {entry.get("id"): entry for entry in entries}
        if None in by_id or len(by_id) != len(entries):
            raise DocumentError("Mã tài liệu trong danh mục bị thiếu hoặc trùng.")
        selected, seen = [], set()
        for change in changes:
            if not isinstance(change, dict) or set(change) != {"id", "document_date"}:
                raise DocumentError("Mỗi lựa chọn chỉ được chứa id và document_date.")
            item_id, new_date = change["id"], change["document_date"]
            if not isinstance(item_id, str) or item_id not in by_id or item_id in seen:
                raise DocumentError("Mã tài liệu được chọn không tồn tại hoặc bị lặp.")
            entry = by_id[item_id]
            if not self.document_date_issue(entry.get("document_date")):
                raise DocumentError("Chỉ phục hồi tài liệu có ngày sai; không sửa tài liệu không bị ảnh hưởng.")
            if not isinstance(new_date, str) or not new_date or self.document_date_issue(new_date):
                raise DocumentError("Ngày được xác nhận phải là ngày lịch hợp lệ theo YYYY-MM-DD.")
            selected.append({"id": item_id, "rid": entry["rid"], "document_date": new_date})
            entry["document_date"] = new_date
            seen.add(item_id)
        return entries, selected

    @staticmethod
    def _explicit_subject(text: str) -> str:
        """Join likely soft wraps, not the following administrative body.

        Continuations must be adjacent lowercase fragments. Blank lines,
        capitalized text, markup, lists, section labels and common body/preamble
        openings end the subject. Sentence-ending punctuation ends it too.
        Ambiguous capitalized wraps are deliberately left alone rather than
        risking pulling a body paragraph into a single-line subject.
        """
        match = re.search(
            r"(?:\b(?:Tiêu đề|Về việc):[ \t]*"
            # DOCX heading styles become Markdown during extraction. Allow
            # that marker only at line start, not before subject words in body.
            r"|^[ \t]*(?:#{1,6}[ \t]+)?(?:V/v|Về việc)(?:[ \t]*:[ \t]*|[ \t]+))([^\r\n]+)",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
        if not match:
            return ""
        subject = match.group(1).strip()
        # Do not skip a blank line (or a page break) while looking for wraps.
        remainder = text[match.end():]
        remainder = re.sub(r"^(?:\r\n|\r|\n)", "", remainder, count=1)
        body_start = re.compile(
            r"^(?:(?:điều|chương|mục|phần|khoản)\s+(?:\d+|[ivxlcdm]+)\b"
            r"|(?:căn cứ|xét đề nghị|quyết định|kính gửi|nơi nhận|nội dung"
            r"|sinh viên|nhà trường|đề nghị|yêu cầu|thực hiện|hiệu trưởng"
            r"|trường|phòng|các đơn vị|đối tượng|thời gian|số|tiêu đề|về việc)\b"
            r"|v/v\b)",
            re.IGNORECASE,
        )
        for raw_line in remainder.splitlines():
            line = raw_line.strip()
            if (
                not line
                or subject.endswith((".", ";", "!", "?", ":"))
                or not line[0].islower()
                or re.match(r"^[a-zđ][.)]\s", line)
                or body_start.match(line)
            ):
                break
            subject += " " + line
            # add() already caps the complete title at 150 characters.
            if len(subject) >= 150:
                break
        return subject

    # Headings that appear at the top of most Vietnamese administrative
    # documents but say nothing about the document's subject.
    _boilerplate_heading = re.compile(
        r"^(?:cộng hòa xã hội chủ nghĩa việt nam|độc lập\s*-\s*tự do\s*-\s*hạnh phúc"
        r"|quyết định|thông báo|công văn|thông tư|nghị định|hướng dẫn|kế hoạch|tờ trình"
        r"|mục lục|mở đầu|căn cứ\b.*)$",
        re.IGNORECASE,
    )

    @classmethod
    def _subject_from_text(cls, text: str, decision_number: str) -> str:
        """First markdown heading that names the document's subject."""
        for line in text.splitlines():
            match = re.match(r"^#{1,6}\s+(.+)$", line.strip())
            if not match:
                continue
            heading = re.sub(r"^[\*\s]+|[\*\s:]+$", "", match.group(1))
            heading = re.sub(r"\s+", " ", heading).strip()
            if len(heading) < 3 or cls._is_table_of_contents_line(heading):
                continue
            if decision_number and decision_number.lower() in heading.lower():
                continue
            if cls._boilerplate_heading.match(heading):
                continue
            return heading[:120]
        return ""

    @staticmethod
    def _subject_from_filename(safe_name: str) -> str:
        """Readable subject from a filename stem, ignoring meaningless names."""
        stem = re.sub(r"[_\s]+", " ", Path(safe_name).stem).strip(" -.")
        if len(stem) < 3 or not re.search(r"[^\W\d_]", stem):
            return ""
        if re.fullmatch(r"[0-9a-f]{16,}", stem, re.IGNORECASE):
            return ""
        # Scanner/camera/default names ("scan_001", "IMG_2041", "Document (3)",
        # "tai_lieu") describe the file, not the document's subject.
        generic = (r"(?:scan(?:ned)?|img|image|photo|picture|dsc|pxl|cam|camera|document|doc|file|untitled"
                   r"|new document|tai lieu|van ban|tài liệu|văn bản|ảnh|anh)")
        if re.fullmatch(rf"{generic}(?:[\s\-.()]*\d+)*[\s\-.()]*", stem, re.IGNORECASE):
            return ""
        return stem[:120]

    @contextmanager
    def change_date(self, item_id: str, document_date: str):
        """Persist a date-only edit; undo it if the caller's reindex fails."""
        value = self._metadata({"document_date": document_date})["document_date"]
        if not value:
            raise DocumentError("Hãy nhập ngày áp dụng hợp lệ (YYYY-MM-DD).")
        entries = self._read_manifest()
        selected = next((item for item in entries if item["id"] == item_id), None)
        if selected is None:
            raise DocumentNotFoundError("Không tìm thấy tài liệu.")
        had_date = "document_date" in selected
        previous = selected.get("document_date")
        selected["document_date"] = value
        self._write_manifest(entries)
        try:
            yield dict(selected)
        except BaseException:
            # Restore only this field, preserving any unrelated metadata edits.
            current = self._read_manifest()
            entry = next((item for item in current if item["id"] == item_id), None)
            if entry is not None and entry.get("document_date") == value:
                if had_date:
                    entry["document_date"] = previous
                else:
                    entry.pop("document_date", None)
                self._write_manifest(current)
            raise

    def remove(self, item_id: str) -> None:
        with self.removing(item_id):
            pass

    @contextmanager
    def removing(self, item_id: str):
        with self.removing_many([item_id]):
            yield

    @contextmanager
    def removing_many(self, item_ids: list[str]):
        """Retain all originals until the caller commits the new index."""
        self.validate_batch_count(len(item_ids))
        if len(set(item_ids)) != len(item_ids):
            raise DocumentError("Danh sách xóa có mã tài liệu trùng nhau.")
        entries = self._read_manifest()
        selected = [item for item in entries if item["id"] in item_ids]
        if len(selected) != len(item_ids):
            raise DocumentNotFoundError("Không tìm thấy một hoặc nhiều tài liệu; chưa xóa tài liệu nào.")
        result = {"deleted": list(item_ids), "cleanup_pending": []}
        with self._manifest_transaction():
            self._write_manifest([item for item in entries if item["id"] not in item_ids])
            yield result
        # Index commit is irreversible here. Report cleanup separately rather
        # than telling the client a committed deletion failed (and to retry it).
        for item in selected:
            for path in (self.root / item["stored_name"], self._extracted_path(item["id"])):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    if item["id"] not in result["cleanup_pending"]:
                        result["cleanup_pending"].append(item["id"])
                    logging.getLogger(__name__).warning("Document cleanup pending: %s", item["id"], exc_info=True)

    def get_text(self, item_id: str) -> dict:
        entry = next((item for item in self._read_manifest() if item["id"] == item_id), None)
        if not entry:
            raise DocumentError("Không tìm thấy tài liệu.")
        extracted_path = self._extracted_path(item_id)
        if extracted_path.exists():
            text = extracted_path.read_text(encoding="utf-8")
        else:
            text, _ = self.extract(self.root / entry["stored_name"], use_ocr=entry.get("ocr", False))
            atomic_write(extracted_path, text.encode("utf-8"))
        return {"id": item_id, "title": entry["title"], "text": text, "chunk_count": None}

    def extract(self, path: Path, use_ocr: bool = False) -> tuple[str, int]:
        if path.suffix.lower() == ".pdf":
            return self._extract_pdf(path, use_ocr)
        if path.suffix.lower() in self.image_extensions:
            if not use_ocr:
                raise DocumentError("Hãy bật OCR để đọc nội dung từ tệp ảnh.")
            return self._extract_image_ocr(path), 1
        return self._extract_docx(path, use_ocr), 1

    @staticmethod
    def _pdf_reader(path: Path):
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise DocumentError("Để đọc PDF, hãy cài pypdf bằng lệnh: python -m pip install -r requirements.txt") from exc
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise DocumentError("PDF được mã hóa nên chưa thể lập chỉ mục.")
        return reader

    def _extract_pdf(self, path: Path, use_ocr: bool) -> tuple[str, int]:
        """Keep native PDF text; fill scan pages with local OCR, never an LLM."""
        reader = self._pdf_reader(path)
        pages = [page.extract_text() or "" for page in reader.pages]
        total_text_len = sum(len(p.strip()) for p in pages)
        # Preserve scanned-only auto detection. The checkbox additionally
        # enables OCR of scan pages in otherwise text-based, mixed PDFs.
        is_scanned = total_text_len < 100 or use_ocr
        if is_scanned and any(len(text.strip()) < self.pdf_text_min_chars for text in pages):
            ocr_text = self._extract_pdf_ocr(path, pages)
            for index, text in enumerate(ocr_text):
                if text:
                    pages[index] = f"{pages[index]}\n{text}".strip()
        return "\n".join(pages), len(pages)

    def _extract_pdf_ocr(self, path: Path, page_texts: list[str]) -> list[str]:
        """OCR only pages without a usable PDF text layer, with strict page count and timeout bounds."""
        try:
            import pymupdf
        except ImportError as exc:
            raise DocumentError("OCR PDF cần PyMuPDF. Hãy cài lại requirements.txt.") from exc
        document = pymupdf.open(str(path))
        results = ["" for _ in page_texts]
        ocr_pages_done = 0
        try:
            limit = min(len(document), len(page_texts))
            for index in range(limit):
                if len(page_texts[index].strip()) >= self.pdf_text_min_chars:
                    continue
                if ocr_pages_done >= self.max_ocr_pages:
                    raise DocumentError(
                        f"Tài liệu PDF quét vượt quá giới hạn {self.max_ocr_pages} trang OCR mỗi tệp. Hãy tách nhỏ tài liệu."
                    )
                page = document[index]
                max_side = max(1.0, float(page.rect.width), float(page.rect.height))
                scale = min(2.0, float(self.max_ocr_render_dim) / max_side)
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                if pixmap.width * pixmap.height > self.max_ocr_image_pixels:
                    raise DocumentError("Trang PDF có kích thước ảnh quá lớn để OCR an toàn.")
                results[index] = self._ocr_pil_image_from_bytes(pixmap.tobytes("png"))
                ocr_pages_done += 1
        finally:
            document.close()
        return results

    @staticmethod
    def _configure_ocr():
        try:
            import pytesseract
        except ImportError as exc:
            raise DocumentError("OCR chưa được cài. Hãy cài các phụ thuộc OCR theo hướng dẫn quản trị.") from exc
        executable = shutil.which("tesseract")
        if not executable:
            for candidate in (Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"), Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe")):
                if candidate.exists():
                    executable = str(candidate)
                    break
        if not executable:
            raise DocumentError("Không tìm thấy Tesseract OCR trên máy chủ.")
        pytesseract.pytesseract.tesseract_cmd = executable
        if "vie" not in pytesseract.get_languages(config=""):
            raise DocumentError("Tesseract chưa có gói tiếng Việt (vie).")
        return pytesseract

    def _ocr_pil_image_from_bytes(self, content: bytes) -> str:
        try:
            from PIL import Image
            Image.MAX_IMAGE_PIXELS = self.max_ocr_image_pixels
            with Image.open(io.BytesIO(content)) as image:
                if image.width * image.height > self.max_ocr_image_pixels:
                    raise DocumentError("Ảnh vượt quá giới hạn số điểm ảnh an toàn cho OCR (tối đa 25 MP).")
                return self._ocr_pil_image(image)
        except DocumentError:
            raise
        except Exception as exc:
            raise DocumentError("Không thể mở ảnh để OCR.") from exc

    def _ocr_pil_image(self, image) -> str:
        try:
            from PIL import Image, ImageOps
            if image.width * image.height > self.max_ocr_image_pixels:
                raise DocumentError("Ảnh vượt quá giới hạn số điểm ảnh an toàn cho OCR (tối đa 25 MP).")
            pytesseract = self._configure_ocr()
            prepared = ImageOps.autocontrast(ImageOps.grayscale(image))
            if max(prepared.size) < 2400 and (prepared.width * 2) * (prepared.height * 2) <= self.max_ocr_image_pixels:
                prepared = prepared.resize((prepared.width * 2, prepared.height * 2), Image.Resampling.LANCZOS)
            return pytesseract.image_to_string(
                prepared,
                lang="vie+eng",
                config="--oem 1 --psm 6",
                timeout=self.ocr_page_timeout_seconds,
            )
        except DocumentError:
            raise
        except Exception as exc:
            raise DocumentError("Không thể OCR ảnh này. Hãy dùng ảnh rõ nét, đúng chiều và không bị mờ.") from exc

    def _extract_image_ocr(self, path: Path) -> str:
        """Read a Vietnamese/English image locally through Tesseract OCR."""
        return self._ocr_pil_image_from_bytes(path.read_bytes())

    @classmethod
    def _read_zip_member_bounded(
        cls,
        archive: zipfile.ZipFile,
        member: str,
        *,
        max_member_bytes: int,
        total_counter: list[int],
    ) -> bytes:
        chunks: list[bytes] = []
        member_bytes = 0
        with archive.open(member) as stream:
            while True:
                buf = stream.read(65536)
                if not buf:
                    break
                member_bytes += len(buf)
                total_counter[0] += len(buf)
                if member_bytes > max_member_bytes or total_counter[0] > cls.max_docx_uncompressed_bytes:
                    raise DocumentError("Tệp DOCX vượt quá giới hạn giải nén an toàn.")
                chunks.append(buf)
        return b"".join(chunks)

    @staticmethod
    def _parse_docx_xml_safe(xml_bytes: bytes):
        # Reject XML DTD / entity expansion definitions (Billion Laughs / XXE) before parsing.
        header_probe = xml_bytes[:65536].upper()
        if b"<!DOCTYPE" in header_probe or b"<!ENTITY" in header_probe:
            raise DocumentError("Tệp DOCX chứa khai báo thực thể XML không được phép.")
        if b"<!DOCTYPE" in xml_bytes.upper() or b"<!ENTITY" in xml_bytes.upper():
            raise DocumentError("Tệp DOCX chứa khai báo thực thể XML không được phép.")
        try:
            return ElementTree.fromstring(xml_bytes)
        except ElementTree.ParseError as exc:
            raise DocumentError("Cấu trúc XML của tệp DOCX không hợp lệ.") from exc

    def _extract_docx(self, path: Path, use_ocr: bool = False) -> str:
        """Extract DOCX text and, optionally, OCR embedded raster images with Zip/XML-Bomb guards."""
        total_uncompressed = [0]
        embedded_images: list[bytes] = []
        try:
            with zipfile.ZipFile(path) as archive:
                if len(archive.infolist()) > 5000:
                    raise DocumentError("Tệp DOCX có quá nhiều thành phần nén bất thường.")
                xml = self._read_zip_member_bounded(
                    archive,
                    "word/document.xml",
                    max_member_bytes=self.max_docx_xml_bytes,
                    total_counter=total_uncompressed,
                )
                if use_ocr:
                    media_names = [
                        name for name in archive.namelist()
                        if name.startswith("word/media/")
                        and Path(name).suffix.lower() in self.docx_ocr_media_extensions
                    ][:self.max_docx_media_files]
                    for name in media_names:
                        embedded_images.append(
                            self._read_zip_member_bounded(
                                archive,
                                name,
                                max_member_bytes=self.max_bytes,
                                total_counter=total_uncompressed,
                            )
                        )
        except DocumentError:
            raise
        except (KeyError, zipfile.BadZipFile, OSError) as exc:
            raise DocumentError("Tệp DOCX không hợp lệ hoặc bị hỏng.") from exc
        root = self._parse_docx_xml_safe(xml)
        namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        value_attr = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
        blocks = []
        for paragraph in root.findall(".//w:p", namespace):
            text = "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace)).strip()
            style_node = paragraph.find("./w:pPr/w:pStyle", namespace)
            style = (style_node.get(value_attr, "") if style_node is not None else "").lower()
            if not text or style.startswith("toc"):
                continue
            heading = re.fullmatch(r"heading([1-6])", style)
            blocks.append(f"{'#' * int(heading.group(1))} {text}" if heading else text)
        for number, image in enumerate(embedded_images, start=1):
            try:
                recognized = self._ocr_pil_image_from_bytes(image).strip()
            except DocumentError:
                # Non-fatal for corrupt/unsupported embedded media inside an otherwise valid DOCX;
                # still surface missing Tesseract configuration errors immediately.
                if not shutil.which("tesseract") and not any(
                    p.exists() for p in (
                        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
                        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
                    )
                ):
                    raise
                continue
            if recognized:
                blocks.append(f"## Nội dung ảnh OCR {number}\n{recognized}")
        return "\n".join(blocks)

    def regulations(
        self, entries: list[dict] | None = None, *, refresh_extraction: bool = True,
    ) -> list[Regulation]:
        regulations = []
        entries = self.list() if entries is None else self._ordered_entries(entries)
        upgraded = False
        for entry in entries:
            extracted_path = self._extracted_path(entry["id"])
            if extracted_path.exists() and (
                not refresh_extraction or entry.get("extraction_version") == self.extraction_version
            ):
                text = extracted_path.read_text(encoding="utf-8")
            else:
                # Documents uploaded before a parser improvement are upgraded
                # automatically on their next reindex.
                text, _ = self.extract(self.root / entry["stored_name"], use_ocr=entry.get("ocr", False))
                if refresh_extraction:
                    atomic_write(extracted_path, text.encode("utf-8"))
                    entry["extraction_version"] = self.extraction_version
                    upgraded = True
            articles = self._make_articles(text, entry["title"], entry.get("article_clause", ""))
            decision = entry.get("decision_number")
            regulations.append(Regulation(
                rid=entry["rid"], title=entry["title"], category="Tài liệu tải lên",
                version=f"Quyết định {decision}" if decision else "Tải lên",
                # Preserve a stable fallback for documents without an entered
                # effective date; reindexing must not change their validity.
                valid_from=entry.get("document_date") or entry["uploaded_at"][:10], valid_until=None,
                issuer="Người quản lý hệ thống", articles=articles,
            ))
        if upgraded:
            self._write_manifest(entries)
        return regulations

    @staticmethod
    def _is_heading(text: str, *, in_legal_article: bool = False) -> bool:
        compact = re.sub(r"\s+", " ", text).strip()
        if re.match(r"^#{1,6}\s+", compact):
            return True
        if re.match(r"^(CHƯƠNG|PHẦN|MỞ ĐẦU|KẾT LUẬN|TÀI LIỆU THAM KHẢO|PHỤ LỤC)\b", compact, re.IGNORECASE):
            return True
        if re.match(r"^Điều\s+\d+[a-z]?[\.:\s]", compact, re.IGNORECASE):
            return True
        if re.match(r"^\*\*(?:[IVXLCDM]+\.|\d+\.)\s+", compact):
            return True
        # Roman sections ("I. Quy định chung") or multi-level decimal headings ("1.1. Mục tiêu")
        m_hier = re.match(r"^(?:[IVXLCDM]+\.|\d+(?:\.\d{1,2}){1,3}\.?)\s+(\S)", compact)
        if m_hier and m_hier.group(1)[0].isupper() and not re.match(r"^\d+\.\d{3}\b", compact):
            if len(compact) <= 110 and not compact.endswith((".", ";", ",")):
                return True
        # Single-level "1. ..." is a clause inside a legal "Điều X", never a new article heading.
        if not in_legal_article:
            m_single = re.match(r"^\d+\.\s+(\S)", compact)
            if (
                m_single
                and m_single.group(1)[0].isupper()
                and len(compact) <= 65
                and "," not in compact
                and not compact.endswith((".", ";", ":"))
            ):
                return True
        return False

    @staticmethod
    def _is_table_of_contents_line(text: str) -> bool:
        compact = re.sub(r"\s+", " ", text).strip()
        # Do not discard an ordinary numbered line just because it ends in a
        # number. Only dot leaders are reliable evidence of a generated TOC.
        return bool(len(compact) < 240 and re.search(r"\.{3,}\s*\d{1,3}$", compact))

    @classmethod
    def _make_articles(cls, text: str, document_title: str, article_clause: str = "") -> list[Article]:
        paragraphs = [re.sub(r"\s+", " ", part).strip() for part in text.splitlines()]
        paragraphs = [part for part in paragraphs if part and not cls._is_table_of_contents_line(part)]
        articles: list[Article] = []
        heading = document_title
        current_aid: str | None = None
        explicit_heading_pending = False
        buffer: list[str] = []

        def _append_clause_chunks(clauses_out: list[Clause], cid_base: str, body_text: str) -> None:
            if len(body_text) <= 700:
                clauses_out.append(Clause(cid_base, body_text))
                return
            parts = re.split(r"(?<=[.;!?])\s+", body_text)
            cur = ""
            sub_idx = 0
            for part in parts:
                if len(cur) + len(part) + 1 > 700 and cur:
                    sub_idx += 1
                    clauses_out.append(Clause(cid_base if sub_idx == 1 else f"{cid_base}.{sub_idx}", cur))
                    cur = part
                else:
                    cur = f"{cur} {part}".strip()
            if cur:
                sub_idx += 1
                clauses_out.append(Clause(cid_base if sub_idx == 1 else f"{cid_base}.{sub_idx}", cur))

        def flush() -> None:
            nonlocal explicit_heading_pending
            if not buffer:
                if explicit_heading_pending:
                    clean_h = re.sub(r"^[\*#\s]+|\*+$", "", heading).strip() or document_title
                    aid_val = current_aid or f"Mục {len(articles) + 1}"
                    articles.append(Article(aid_val, clean_h, [Clause("1", clean_h)]))
                    explicit_heading_pending = False
                return
            clauses: list[Clause] = []
            # Inside a legal "Điều X", group soft-wrapped PDF lines into numbered clauses ("1. ...", "2. ...")
            if current_aid and any(re.match(r"^\d+\.\s+\S", p) for p in buffer):
                grouped: list[tuple[str | None, str]] = []
                for p in buffer:
                    m_cl = re.match(r"^(\d+)\.\s+(.+)$", p)
                    if m_cl:
                        grouped.append((m_cl.group(1), m_cl.group(2).strip()))
                    elif grouped:
                        prev_cid, prev_txt = grouped[-1]
                        grouped[-1] = (prev_cid, f"{prev_txt} {p}".strip())
                    else:
                        grouped.append((None, p))
                auto_seq = 0
                for cid_opt, ctext in grouped:
                    if cid_opt is None:
                        auto_seq += 1
                        cid_use = str(auto_seq)
                    else:
                        cid_use = cid_opt
                        auto_seq = max(auto_seq, int(cid_opt))
                    _append_clause_chunks(clauses, cid_use, ctext)
            else:
                current = ""
                for paragraph in buffer:
                    if len(current) + len(paragraph) + 1 > 700 and current:
                        clauses.append(Clause(str(len(clauses) + 1), current))
                        current = paragraph
                    else:
                        current = f"{current} {paragraph}".strip()
                if current:
                    clauses.append(Clause(str(len(clauses) + 1), current))
            if clauses:
                clean_heading = re.sub(r"^[\*#\s]+|\*+$", "", heading).strip() or document_title
                aid_val = current_aid or f"Mục {len(articles) + 1}"
                articles.append(Article(aid_val, clean_heading, clauses))
            buffer.clear()
            explicit_heading_pending = False

        for paragraph in paragraphs:
            if cls._is_heading(paragraph, in_legal_article=bool(current_aid)):
                flush()
                raw_clean = re.sub(r"^#{1,6}\s+", "", paragraph).strip()
                m_dieu = re.match(r"^\*{0,2}Điều\s+(\d+[a-z]?)\*{0,2}[\.:\s]+(.*)$", raw_clean, re.IGNORECASE)
                inline_bold = re.match(r"^\*\*([^*]+)\*\*[:\s]*(.*)$", paragraph)
                if m_dieu:
                    current_aid = f"Điều {m_dieu.group(1).lower()}"
                    rest_title = re.sub(r"^\*+|\*+$", "", m_dieu.group(2)).strip(" .:-")
                    heading = (rest_title or current_aid)[:120]
                    explicit_heading_pending = True
                elif inline_bold:
                    current_aid = None
                    heading = inline_bold.group(1).strip()
                    remainder = inline_bold.group(2).strip()
                    if remainder:
                        buffer.append(f"**{heading}:** {remainder}")
                    else:
                        explicit_heading_pending = True
                else:
                    if re.match(r"^(CHƯƠNG|PHẦN|PHỤ LỤC)\b", raw_clean, re.IGNORECASE):
                        current_aid = None
                        # Structural chapter banner: do not emit empty pseudo-article if followed immediately by Điều
                        heading = re.sub(r"^\*\s+", "", raw_clean)[:120].strip()
                        explicit_heading_pending = False
                    else:
                        current_aid = None
                        heading = re.sub(r"^\*\s+", "", raw_clean)[:120].strip()
                        explicit_heading_pending = not re.match(r"^#{1,6}\s+", paragraph)
            else:
                buffer.append(paragraph)
        flush()
        articles = articles or [Article("Nội dung", document_title, [Clause("1", text[:6000])])]
        locator = (article_clause or "").strip()
        if not locator:
            return articles
        # This document-level locator describes the uploaded excerpt, not a
        # starting number for inventing new legal clauses at each chunk boundary.
        article_ids = re.findall(r"\bĐiều\s*(\d+[a-z]?)\b", locator, re.IGNORECASE)
        clause_ids = re.findall(r"\bKhoản\s*(\d+[a-z]?)\b", locator, re.IGNORECASE)
        remainder = re.sub(r"\b(?:Điều|Khoản)\s*\d+[a-z]?\b", "", locator, flags=re.IGNORECASE)
        structured = (
            len(article_ids) <= 1 and len(clause_ids) <= 1
            and (article_ids or clause_ids) and not remainder.strip(" \t,;:/-")
        )
        aid = f"Điều {article_ids[0].lower()}" if structured and article_ids else (
            "Nội dung" if structured else locator
        )
        heading = articles[0].heading if len(articles) == 1 else document_title
        contents = []
        for article in articles:
            for index, clause in enumerate(article.clauses):
                prefix = f"{article.heading}\n" if len(articles) > 1 and index == 0 else ""
                contents.append(prefix + clause.content)
        if structured and clause_ids:
            clauses = [Clause(clause_ids[0].lower(), "\n\n".join(contents))]
        else:
            clauses = [Clause(str(index), content) for index, content in enumerate(contents, 1)]
        return [Article(aid, heading, clauses)]
