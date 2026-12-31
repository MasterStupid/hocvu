"""FastAPI RESTful web service for HocVu AI with Swagger UI and Edge-TTS support."""
from __future__ import annotations

import io
import asyncio
import hashlib
import base64
import binascii
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import uuid
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from urllib.parse import urlsplit

import uvicorn
import anyio
from fastapi import FastAPI, HTTPException, Request, Response, UploadFile, File, Form, Query, status
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError, field_validator
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile as StarletteUploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.engine import HocVuEngine
from core.knowledge_library import KnowledgeLibrary, validate_iso_date_str
from core.session import LEGACY_API_OWNER, MAX_SESSION_ID_LENGTH, SessionAccessError, SessionClosedError, validate_session_id
from core.documents import DocumentError, DocumentNotFoundError, DocumentRepository
from core.settings import AUD, AppConfig, DATA, INDEX_JSON, SERVER_META, UI as _DEFAULT_UI, ROOT, ensure_dirs, load_config
from core.stt import (
    MAX_STT_AUDIO_BYTES,
    STTError,
    STTUnavailable,
    stt_status,
    transcribe_audio_bytes,
)
from core.persistent_db import StorageUnavailable
from core.voice import (
    DEFAULT_RATE,
    DEFAULT_VOICE,
    MALE_VOICE,
    MAX_TTS_TEXT_CHARS,
    RATE_PATTERN,
    SpeechUnavailable,
    VoiceManager,
    clean_text_for_tts,
    validate_voice,
)
from server.security import SlidingWindowLimiter, client_address, is_trusted_peer, parse_trusted_proxies, rate_limit_key


# ── Global Engine & Voice State ──────────────────────────────────────────────
engine: HocVuEngine | None = None
_engine_lock = threading.Lock()
_voice_lock = threading.Lock()
logger = logging.getLogger("hocvu.server")
# Offloaded writers must not race the manifest's read/modify/write cycle.
# Wait asynchronously, before reading upload bytes or occupying a worker.
_document_write_lock = anyio.Lock()
voice_manager: VoiceManager | None = None
requires_api_token = True
config = load_config()
UI = Path(os.environ["HV_UI_DIR"]).expanduser().resolve() if os.environ.get("HV_UI_DIR") else _DEFAULT_UI
browser_auth_enabled = os.environ.get("HV_BROWSER_AUTH", "0") == "1"
trusted_proxies = parse_trusted_proxies(os.environ.get("HV_TRUSTED_PROXIES", "127.0.0.1,::1"))


def parse_trusted_origins(value: str) -> frozenset[str]:
    """Parse exact browser origins allowed to make proxied API changes."""
    origins = set()
    for raw in value.split(","):
        raw = raw.strip()
        if not raw:
            continue
        parts = urlsplit(raw)
        if (
            parts.scheme not in {"http", "https"}
            or not parts.netloc
            or "*" in parts.netloc
            or parts.username
            or parts.password
            or parts.path not in {"", "/"}
            or parts.query
            or parts.fragment
        ):
            raise RuntimeError(
                "HV_TRUSTED_ORIGINS phải là danh sách origin đầy đủ, ví dụ https://frontend.example.test"
            )
        origins.add(f"{parts.scheme}://{parts.netloc}".lower())
    return frozenset(origins)


trusted_origins = parse_trusted_origins(os.environ.get("HV_TRUSTED_ORIGINS", ""))


def valid_browser_credentials(authorization: str) -> bool:
    """Accept a browser's native HTTP Basic login without exposing the API token."""
    if not config.api_token:
        return False
    try:
        scheme, encoded = authorization.split(" ", 1)
        if scheme.lower() != "basic":
            return False
        username, password = base64.b64decode(encoded, validate=True).split(b":", 1)
        return (
            secrets.compare_digest(username, b"hocvu")
            and secrets.compare_digest(password, config.api_token.encode("utf-8"))
        )
    except (ValueError, binascii.Error):
        return False


def get_engine() -> HocVuEngine:
    global engine
    if engine is None:
        with _engine_lock:
            if engine is None:
                ensure_dirs()
                # Refresh the index once, even during concurrent first requests.
                engine = HocVuEngine.load_or_build(config, INDEX_JSON)
    return engine


def get_voice_manager() -> VoiceManager:
    global voice_manager
    if voice_manager is None:
        with _voice_lock:
            if voice_manager is None:
                voice_manager = VoiceManager(audio_dir=AUD)
    return voice_manager


def _call_engine(method: str, *args, **kwargs):
    """Keep lazy model initialization and the entire operation off the loop."""
    return getattr(get_engine(), method)(*args, **kwargs)


async def _mutate_documents(method: str, *args, **kwargs):
    async with _document_write_lock:
        return await _finish_document_write(method, *args, **kwargs)


async def _finish_document_write(method: str, *args, **kwargs):
    """Never release writer admission while its synchronous worker still runs.

    ASGI normally leaves handlers running after disconnect, and AnyIO shields
    its workers. Also handle direct asyncio task cancellation: a Python thread
    cannot be stopped safely in the middle of the manifest/index transaction.
    """
    worker = asyncio.create_task(run_in_threadpool(_call_engine, method, *args, **kwargs))
    cancelled = False
    with anyio.CancelScope(shield=True):
        while True:
            try:
                result = await asyncio.shield(worker)
                break
            except asyncio.CancelledError:
                if worker.cancelled():
                    raise
                cancelled = True
            except Exception:
                if cancelled:
                    raise asyncio.CancelledError() from None
                raise
    if cancelled:
        raise asyncio.CancelledError()
    return result


# ── Pydantic Request / Response Models ───────────────────────────────────────
class AskRequest(BaseModel):
    question: str = Field(..., max_length=4000, description="Câu hỏi quy chế của sinh viên (tối đa 4000 ký tự)")
    session_id: Optional[str] = Field(None, min_length=1, max_length=MAX_SESSION_ID_LENGTH, description="Mã định danh phiên hội thoại")
    ref_date: Optional[str] = Field(None, max_length=32, description="Ngày tra cứu hiệu lực văn bản (YYYY-MM-DD)")
    with_audio: Optional[bool] = Field(False, description="Yêu cầu sinh kèm URL âm thanh phản hồi")
    use_ai: Optional[bool] = Field(False, description="Bật mô hình LLM đã cấu hình diễn đạt lại câu trả lời")
    llm_mode: Optional[Literal["off", "api", "local_qwen"]] = Field(
        None,
        description="Chọn 1 trong 2 chế độ LLM: 'api' (Gemini/OpenAI/tương thích OpenAI), 'local_qwen' (Qwen cục bộ), hoặc 'off' (trích xuất)",
    )
    allow_open_ai: Optional[bool] = Field(
        False,
        description="Bật AI diễn giải mở cho câu hỏi tùy biến ngoài quy chế (kèm thông báo miễn trừ trách nhiệm)",
    )

    @field_validator("ref_date")
    @classmethod
    def _check_ref_date(cls, value: Optional[str]) -> Optional[str]:
        return validate_iso_date_str(value)


class TTSRequest(BaseModel):
    text: str = Field(..., max_length=MAX_TTS_TEXT_CHARS, description="Văn bản cần đọc (tối đa 4000 ký tự)")
    voice: Optional[str] = Field(DEFAULT_VOICE, max_length=64, description="Tên giọng đọc (vi-VN-HoaiMyNeural hoặc vi-VN-NamMinhNeural)")
    rate: Optional[str] = Field(DEFAULT_RATE, pattern=RATE_PATTERN, max_length=12, description="Tốc độ đọc, ví dụ: +0%, +10%, -10%")

    @field_validator("voice")
    @classmethod
    def _check_voice(cls, value: Optional[str]) -> str:
        return validate_voice(value)


class DocumentDateRequest(BaseModel):
    model_config = {"extra": "forbid"}
    document_date: str = Field(..., min_length=1, max_length=32, description="Ngày áp dụng mới, định dạng YYYY-MM-DD")


class DocumentBatchMetadata(BaseModel):
    model_config = {"extra": "forbid", "strict": True}
    ocr: bool = False
    order: str = Field("", max_length=20)
    decision_number: str = Field("", max_length=100)
    article_clause: str = Field("", max_length=100)
    document_date: str = Field("", max_length=32)


class DocumentDeleteBatch(BaseModel):
    model_config = {"extra": "forbid"}
    ids: list[str] = Field(..., min_length=1, max_length=DocumentRepository.max_batch_files)


# ── Khởi tạo Ứng dụng FastAPI ────────────────────────────────────────────────
app = FastAPI(
    title="HocVu AI API",
    description="Hệ thống Trợ lý ảo tư vấn Quy chế Đào tạo Sinh viên (RAG & Voice Assistant) - ĐH Hải Phòng",
    version="1.0.0",
    docs_url="/docs" if os.environ.get("HV_API_DOCS", "0") == "1" else None,
    redoc_url="/redoc" if os.environ.get("HV_API_DOCS", "0") == "1" else None,
    openapi_url="/openapi.json" if os.environ.get("HV_API_DOCS", "0") == "1" else None,
)

# The bundled UI and API are served from the same origin. Do not enable
# credentialed cross-origin browser access to the editable regulation corpus.

request_limiter = SlidingWindowLimiter()
MAX_ADMIN_AUTH_FAILURES_PER_MINUTE = 10
MAX_LLM_REQUESTS_PER_MINUTE = 20
MAX_JSON_BODY_BYTES = 256 * 1024

SECURITY_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "media-src 'self' blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def _effective_request_scheme(request: Request) -> str:
    if is_trusted_peer(request, trusted_proxies):
        forwarded = request.headers.get("X-Forwarded-Proto", "").split(",")[0].strip().lower()
        if forwarded in {"http", "https"}:
            return forwarded
    return request.url.scheme.lower() if request.url.scheme else "http"


def _apply_security_headers(response: Response, *, is_https: bool) -> Response:
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "microphone=(self), camera=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", SECURITY_CSP)
    if is_https:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


def _sanitize_public_semantic_error(raw_error: str | None) -> str | None:
    if not raw_error:
        return None
    low = raw_error.lower()
    if "disabled" in low:
        return "disabled"
    return "unavailable"


# Public chat access does not grant authority over the document repository.
# Keep an explicit allowlist so future API routes are protected by default.
PUBLIC_CHAT_API = {
    ("GET", "/api/health"),
    ("GET", "/api/catalog"),
    ("GET", "/api/suggestions"),
    ("GET", "/api/system-overview"),
    ("GET", "/api/evaluation"),
    ("GET", "/api/knowledge/stats"),
    ("GET", "/api/knowledge/qa-library"),
    ("POST", "/api/ask"),
    ("GET", "/api/history"),
    ("DELETE", "/api/history"),
    ("GET", "/api/history/status"),
    ("GET", "/api/conversations"),
    ("GET", "/api/tts"),
    ("POST", "/api/tts"),
    ("POST", "/api/stt"),
}
PUBLIC_CHAT_PAGES = {
    "/", "/index.html", "/main.js", "/theme.js", "/theme-init.js", "/styles.css",
    "/api-errors.js", "/favicon.ico", "/favicon.svg", "/robots.txt",
    "/manifest.webmanifest", "/icon-512.png", "/icon-192.png",
    "/library", "/insights", "/documents", "/settings",
}


def is_public_chat_request(request: Request) -> bool:
    path = request.url.path.rstrip("/") or "/"
    method = "GET" if request.method == "HEAD" else request.method
    return (
        (method, path) in PUBLIC_CHAT_API
        or (method == "GET" and path in PUBLIC_CHAT_PAGES)
        # Compiled React assets contain no server credentials or private data.
        or (method == "GET" and path.startswith("/assets/"))
        or (method == "GET" and path.startswith("/api/audio/"))
    )


def conversation_owner(request: Request) -> str:
    """Browser capability is separate from the shared document/API password.

    Store only its digest. Never accept a query/body owner or silently fall
    back to server-token authority when an invalid owner header is supplied.
    """
    key = request.headers.get("X-HocVu-Owner")
    if key is not None:
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            raise HTTPException(status_code=401, detail="Khóa truy cập hội thoại không hợp lệ.")
        return hashlib.sha256(key.encode("ascii")).hexdigest()
    token = request.headers.get("X-HocVu-Token", "")
    if config.api_token and secrets.compare_digest(token.encode("utf-8"), config.api_token.encode("utf-8")):
        return LEGACY_API_OWNER
    raise HTTPException(status_code=401, detail="Cần khóa truy cập hội thoại của trình duyệt.")


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and request.method in {"GET", "HEAD"}:
        path = request.url.path or "/"
        protected_prefixes = ("/api/", "/assets/", "/core/", "/server/", "/data/", "/tests/", "/scripts/")
        leaf = Path(path).name
        if (
            not path.startswith(protected_prefixes)
            and path != "/api"
            and "." not in leaf
            and (UI / "index.html").is_file()
        ):
            return FileResponse(
                UI / "index.html",
                status_code=404,
                headers={"Cache-Control": "no-store"},
            )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers,
    )


@app.exception_handler(SessionAccessError)
async def session_access_handler(request: Request, exc: SessionAccessError):
    return JSONResponse(
        status_code=404,
        content={"detail": "Không tìm thấy hội thoại trong phạm vi truy cập của trình duyệt này.",
                 "code": "session_unavailable"},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(SessionClosedError)
async def session_closed_handler(request: Request, exc: SessionClosedError):
    return JSONResponse(
        status_code=410,
        content={"detail": str(exc), "code": "session_closed", "session_id": exc.session_id},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(StorageUnavailable)
async def storage_unavailable_handler(request: Request, exc: StorageUnavailable):
    return JSONResponse(
        status_code=503, content={"detail": str(exc)},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(sqlite3.DatabaseError)
async def sqlite_database_error_handler(request: Request, exc: sqlite3.DatabaseError):
    logger.exception("SQLite session store error")
    return JSONResponse(
        status_code=503,
        content={"detail": "Cơ sở dữ liệu hội thoại bị hỏng hoặc tạm thời không đọc được. Hãy kiểm tra hoặc khôi phục từ bản sao lưu."},
        headers={"Cache-Control": "no-store"},
    )


class _BodyTooLargeError(Exception):
    def __init__(self, detail: str, status_code: int = 413):
        self.detail = detail
        self.status_code = status_code


@app.middleware("http")
async def rate_limit_and_auth_middleware(request: Request, call_next):
    path = request.url.path
    scheme = _effective_request_scheme(request)
    is_https = scheme == "https"
    client_ip = rate_limit_key(client_address(request, trusted_proxies))
    public_chat = is_public_chat_request(request)
    # Count invalid credentials too, including Basic attempts against UI pages.
    # The health probe stays public and does not consume a user's allowance.
    protected_api = path.startswith("/api/") and path != "/api/health"
    if protected_api or (browser_auth_enabled and not public_chat):
        retry_after = request_limiter.consume(
            client_ip, config.rate_limit_per_minute,
        )
        if retry_after:
            return _apply_security_headers(
                JSONResponse(
                    status_code=429,
                    content={"error": "Too many requests; try again later."},
                    headers={"Retry-After": str(retry_after)},
                ),
                is_https=is_https,
            )

    # Basic login is only for document management and other non-public routes.
    # Ignore ambient Basic credentials on chat routes: chat ownership is separate.
    browser_authenticated = False
    if browser_auth_enabled and not public_chat:
        raw_basic = request.headers.get("Authorization", "")
        raw_token = request.headers.get("X-HocVu-Token", "")
        browser_authenticated = valid_browser_credentials(raw_basic)
        api_authenticated = (
            path.startswith("/api/")
            and bool(config.api_token)
            and secrets.compare_digest(
                raw_token.encode("utf-8"),
                config.api_token.encode("utf-8"),
            )
        )
        if not browser_authenticated and not api_authenticated:
            if raw_basic.strip() or raw_token.strip():
                bf_retry = request_limiter.consume(
                    f"auth-fail:{client_ip}",
                    min(config.rate_limit_per_minute, MAX_ADMIN_AUTH_FAILURES_PER_MINUTE),
                )
                if bf_retry:
                    return _apply_security_headers(
                        JSONResponse(
                            status_code=429,
                            content={"error": "Too many failed authentication attempts; try again later."},
                            headers={"Retry-After": str(bf_retry), "Cache-Control": "no-store"},
                        ),
                        is_https=is_https,
                    )
            # React handles API authentication errors in its password form.
            # A Basic challenge on fetch would open a second, native login.
            headers = {"Cache-Control": "no-store"}
            if not path.startswith("/api/"):
                headers["WWW-Authenticate"] = 'Basic realm="HocVu AI - Document management", charset="UTF-8"'
            return _apply_security_headers(
                JSONResponse(
                    status_code=401,
                    content={"error": "Sign in with username hocvu and your access password."},
                    headers=headers,
                ),
                is_https=is_https,
            )

    expected_origin = f"{scheme}://{request.url.netloc}"
    allowed_origins = trusted_origins | {expected_origin.lower()}
    if path.startswith("/api/") and request.method not in {"GET", "HEAD", "OPTIONS"}:
        # HTTP Basic credentials are ambient browser authority, so authentication
        # alone cannot protect uploads/deletes from cross-site form submissions.
        origin = request.headers.get("Origin")
        if (
            request.headers.get("Sec-Fetch-Site") == "cross-site"
            or (origin is not None and origin.lower() not in allowed_origins)
            or (browser_authenticated and origin is None)
        ):
            return _apply_security_headers(
                JSONResponse(status_code=403, content={"error": "Cross-site changes are not allowed."}),
                is_https=is_https,
            )

    # Kiểm tra bảo vệ API nếu mở ra mạng công cộng
    if path.startswith("/api/") and not public_chat:
        if requires_api_token and not browser_authenticated:
            token = request.headers.get("X-HocVu-Token", "")
            if not config.api_token or not secrets.compare_digest(token.encode("utf-8"), config.api_token.encode("utf-8")):
                if token.strip():
                    bf_retry = request_limiter.consume(
                        f"auth-fail:{client_ip}",
                        min(config.rate_limit_per_minute, MAX_ADMIN_AUTH_FAILURES_PER_MINUTE),
                    )
                    if bf_retry:
                        return _apply_security_headers(
                            JSONResponse(
                                status_code=429,
                                content={"error": "Too many failed authentication attempts; try again later."},
                                headers={"Retry-After": str(bf_retry), "Cache-Control": "no-store"},
                            ),
                            is_https=is_https,
                        )
                return _apply_security_headers(
                    JSONResponse(
                        status_code=401,
                        content={"error": "API token is required for network access."},
                        headers={"Cache-Control": "no-store"},
                    ),
                    is_https=is_https,
                )

    # Enforce pre-spool request body ceilings globally across all body-carrying routes:
    # 256 KiB cap (HTTP 413) for JSON/public routes like /api/ask and /api/tts, and
    # 26 MiB / 52 MiB caps (HTTP 400) for single/batch multipart uploads.
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        if path == "/api/documents/upload-batch":
            body_cap = DocumentRepository.max_batch_bytes + 2 * 1024 * 1024
            cap_status = 400
            err_detail = "Tệp vượt quá 25 MB hoặc tổng dung lượng lô vượt quá 50 MB."
        elif path == "/api/documents/upload":
            body_cap = DocumentRepository.max_bytes + 1024 * 1024
            cap_status = 400
            err_detail = "Kích thước tệp vượt quá 25 MB."
        elif path == "/api/stt":
            body_cap = MAX_STT_AUDIO_BYTES + 256 * 1024
            cap_status = 413
            err_detail = "Đoạn ghi âm vượt quá giới hạn cho phép (8 MB)."
        else:
            body_cap = MAX_JSON_BODY_BYTES
            cap_status = 413
            err_detail = "Nội dung yêu cầu vượt quá giới hạn cho phép (256 KB)."
        cl_header = request.headers.get("content-length")
        if cl_header:
            try:
                if int(cl_header) > body_cap:
                    return _apply_security_headers(
                        JSONResponse(status_code=cap_status, content={"detail": err_detail}),
                        is_https=is_https,
                    )
            except ValueError:
                return _apply_security_headers(
                    JSONResponse(status_code=400, content={"detail": "Content-Length không hợp lệ."}),
                    is_https=is_https,
                )
        orig_receive = request._receive
        received_bytes = 0

        async def _bounded_receive():
            nonlocal received_bytes
            msg = await orig_receive()
            if msg.get("type") == "http.request":
                received_bytes += len(msg.get("body", b""))
                if received_bytes > body_cap:
                    raise _BodyTooLargeError(err_detail, status_code=cap_status)
            return msg

        request._receive = _bounded_receive

    try:
        response = await call_next(request)
    except _BodyTooLargeError as exc:
        response = JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    if path == "/api/ask" or path.startswith(("/api/history", "/api/conversations")):
        response.headers["Cache-Control"] = "no-store"
    return _apply_security_headers(response, is_https=is_https)


# ── Các Endpoint Nghiệp vụ (API Routes) ──────────────────────────────────────
@app.get("/api/health", summary="Kiểm tra trạng thái hệ thống")
def health_check():
    eng = get_engine()
    chunks = getattr(eng.searcher, "chunks", None)
    eng_cfg = getattr(eng, "config", None)
    eng_llm = getattr(eng, "llm", None)
    fast_count_fn = getattr(eng, "health_document_count", None)
    doc_count = (
        fast_count_fn()
        if callable(fast_count_fn) and isinstance(eng, HocVuEngine)
        else len(eng.list_documents())
    )
    llm_status_fn = getattr(eng_llm, "status", None)
    llm_modes = llm_status_fn(probe_ollama=True) if callable(llm_status_fn) else None
    kb = getattr(eng, "knowledge", None)
    sample_qa_count = kb.sample_qa_count() if kb is not None and hasattr(kb, "sample_qa_count") else 0
    active_cfg = eng_cfg if isinstance(eng_cfg, AppConfig) else config
    stt_info = stt_status(active_cfg)
    return {
        "status": "ok",
        "documents": doc_count,
        "chunks": len(chunks) if chunks is not None else 0,
        "sample_qa_count": sample_qa_count,
        "voice": "edge-tts+browser",
        "stt_available": bool(stt_info["available"]),
        "stt_provider": stt_info["provider"],
        "retrieval": eng.searcher.provider,
        "semantic_error": _sanitize_public_semantic_error(eng.searcher.semantic_error),
        "llm_backend": getattr(eng_cfg, "llm_backend", config.llm_backend),
        "llm_configured": bool(getattr(eng_llm, "configured", False)),
        "llm_modes": llm_modes,
        "api_framework": "FastAPI/Uvicorn",
        "api_version": "answer-cards-2",
    }


@app.get("/api/system-overview", summary="Thông tin kiến trúc RAG và thống kê kho văn bản công khai")
async def system_overview():
    return await run_in_threadpool(_call_engine, "system_overview")


@app.get("/api/evaluation", summary="Kết quả đánh giá truy xuất RAG lặp lại trên bộ kiểm thử")
async def evaluation_summary():
    return await run_in_threadpool(_call_engine, "evaluation_summary")


@app.post("/api/ask", summary="Đặt câu hỏi tư vấn quy chế")
async def ask_question(payload: AskRequest, request: Request):
    session_id = payload.session_id or str(uuid.uuid4())
    try:
        validate_session_id(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    ai_requested = (
        bool(payload.use_ai)
        or bool(payload.allow_open_ai)
        or (payload.llm_mode is not None and payload.llm_mode != "off")
    )
    if ai_requested:
        ai_retry = request_limiter.consume(
            f"llm-ai:{rate_limit_key(client_address(request, trusted_proxies))}",
            min(config.rate_limit_per_minute, MAX_LLM_REQUESTS_PER_MINUTE),
        )
        if ai_retry:
            return JSONResponse(
                status_code=429,
                content={"error": "Too many AI rewrite requests; try again later."},
                headers={"Retry-After": str(ai_retry), "Cache-Control": "no-store"},
            )
    owner = conversation_owner(request)
    await run_in_threadpool(_call_engine, "authorize_session", session_id, owner, create=True)
    ask_kwargs = {
        "question": payload.question,
        "session_id": session_id,
        "ref_date": payload.ref_date,
        "with_audio": bool(payload.with_audio),
        "use_ai": bool(payload.use_ai),
        "allow_open_ai": bool(payload.allow_open_ai),
    }
    if payload.llm_mode is not None:
        ask_kwargs["llm_mode"] = payload.llm_mode
    response = await run_in_threadpool(_call_engine, "ask", **ask_kwargs)
    result = response.to_dict()

    # Nếu client yêu cầu kèm âm thanh server
    if payload.with_audio and not result.get("audio_url"):
        try:
            vm = await run_in_threadpool(get_voice_manager)
            audio_url, _ = await vm.generate_audio_file(response.answer, prefix="ask")
            result["audio_url"] = audio_url
        except Exception:
            pass
        # Audio generation awaits network I/O after ask has saved its answer.
        # Do not return that answer if DELETE completed in the meantime.
        await run_in_threadpool(_call_engine, "ensure_session_open", session_id)

    return result


@app.get("/api/documents", summary="Danh sách tài liệu đã lập chỉ mục")
def list_documents():
    eng = get_engine()
    return eng.list_documents()


@app.get("/api/catalog", summary="Danh mục quy chế công khai cho trang hỏi đáp")
def public_catalog():
    # The chat sidebar needs identity metadata, not upload filenames, extraction
    # details or repository administration fields.
    return [
        {
            **{key: item.get(key, "") for key in ("rid", "title", "version")},
            **({"is_mock": bool(item["is_mock"])} if "is_mock" in item else {}),
        }
        for item in get_engine().list_documents()
    ]


@app.get("/api/knowledge/stats", summary="Thống kê độ phủ hai thư viện tri thức tách theo nguồn gốc (provenance)")
async def knowledge_stats(ref_date: Optional[str] = Query(None, max_length=32, description="Ngày kiểm tra hạn rà soát (YYYY-MM-DD)")):
    try:
        checked_date = validate_iso_date_str(ref_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        return await run_in_threadpool(_call_engine, "knowledge_stats", checked_date)
    except (StorageUnavailable, sqlite3.DatabaseError):
        # Read-only knowledge stats do not depend on sessions.db; keep available even if session DB is degraded.
        from datetime import date as _date
        return await run_in_threadpool(KnowledgeLibrary().coverage_summary, ref_date=checked_date or _date.today().isoformat())


@app.get("/api/knowledge/qa-library", summary="Thư viện song song 500 câu hỏi & câu trả lời mẫu (công khai)")
async def knowledge_qa_library(
    q: str = Query("", max_length=200, description="Từ khóa tìm kiếm trong 500 câu hỏi & câu trả lời mẫu"),
    category: str = Query("ALL", max_length=120, description="Lọc theo 12 chủ đề học vụ"),
    provenance: str = Query("ALL", max_length=64, description="Lọc theo nguồn gốc (dhhp_real | other_university_real | synthetic)"),
    origin: str = Query("ALL", max_length=64, description="Lọc theo nguồn câu trả lời (verified_tier_b | tier_a_mock | sample_draft | expired_or_unverified)"),
    page: int = Query(1, ge=1, le=500, description="Số trang"),
    page_size: int = Query(24, ge=1, le=100, description="Số câu mỗi trang"),
):
    try:
        return await run_in_threadpool(
            _call_engine,
            "sample_qa_library",
            query=q,
            category=category,
            provenance=provenance,
            origin=origin,
            page=page,
            page_size=page_size,
        )
    except (StorageUnavailable, sqlite3.DatabaseError):
        return await run_in_threadpool(
            KnowledgeLibrary().sample_qa_library,
            query=q,
            category=category,
            provenance=provenance,
            origin=origin,
            page=page,
            page_size=page_size,
        )


@app.get("/api/admin/authoring-queue", summary="Hàng chờ biên soạn xếp ưu tiên theo tần suất hỏi thật (chỉ quản trị)")
async def admin_authoring_queue(
    provenance: Optional[str] = Query(None, max_length=64, description="Lọc theo provenance (dhhp_real | runtime_live | other_university_real | synthetic)"),
    include_mock_only: bool = Query(True, description="Bao gồm cả câu hiện mới chỉ có căn cứ [MOCK] chờ thay văn bản thật"),
    ref_date: Optional[str] = Query(None, max_length=32, description="Ngày kiểm tra hạn rà soát (YYYY-MM-DD)"),
    limit: Optional[int] = Query(None, ge=1, le=500, description="Số dòng tối đa trên mỗi trang"),
    offset: int = Query(0, ge=0, description="Vị trí bắt đầu phân trang"),
):
    try:
        checked_date = validate_iso_date_str(ref_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await run_in_threadpool(
        _call_engine,
        "authoring_queue",
        provenance=provenance,
        include_mock_only=include_mock_only,
        ref_date=checked_date,
        limit=limit,
        offset=offset,
    )


@app.get("/api/admin/storage", summary="Trạng thái lưu trữ (chỉ quản trị)")
def storage_status():
    return _call_engine("storage_status")


@app.post("/api/admin/storage/backup", summary="Sao lưu tài liệu và toàn bộ lịch sử (chỉ quản trị)")
async def backup_storage():
    return await _mutate_documents("backup_storage")


@app.get("/api/admin/storage/backups/{filename}", summary="Tải bản sao lưu riêng tư (chỉ quản trị)")
def download_storage_backup(filename: str):
    if not re.fullmatch(r"hocvu-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}\.zip", filename):
        raise HTTPException(status_code=404, detail="Không tìm thấy bản sao lưu.")
    candidate_roots = [DATA / "backups", ROOT / "generated-artifacts" / "backups"]
    for root in candidate_roots:
        path = root / filename
        if not path.is_symlink() and path.is_file():
            return FileResponse(path, filename=filename, media_type="application/zip", headers={"Cache-Control": "no-store"})
    raise HTTPException(status_code=404, detail="Bản sao lưu không có trong cache; kiểm tra bản riêng tư trên App Storage.")


@app.post("/api/documents/upload", status_code=status.HTTP_201_CREATED, summary="Tải lên tài liệu quy chế mới")
async def upload_document(
    file: UploadFile = File(...),
    ocr: Optional[str] = Form("", max_length=16),
    order: Optional[str] = Form("", max_length=20),
    decision_number: Optional[str] = Form("", max_length=100),
    article_clause: Optional[str] = Form("", max_length=100),
    document_date: Optional[str] = Form("", max_length=32),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Hãy chọn một tệp PDF, DOCX hoặc ảnh.")

    use_ocr = str(ocr).strip().lower() in {"1", "true", "on", "yes"}
    metadata = {
        "order": order or "",
        "decision_number": decision_number or "",
        "article_clause": article_clause or "",
        "document_date": document_date or "",
    }
    async with _document_write_lock:
        content = await file.read(DocumentRepository.max_bytes + 1)
        if len(content) > DocumentRepository.max_bytes:
            raise HTTPException(status_code=400, detail="Kích thước tệp vượt quá 25 MB.")
        try:
            return await _finish_document_write(
                "add_document", file.filename, content,
                use_ocr=use_ocr, metadata=metadata,
            )
        except DocumentError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception:
            logger.exception("Single document upload failed")
            raise HTTPException(status_code=400, detail="Không thể đọc hoặc xử lý tệp tải lên.") from None


@app.post("/api/documents/upload-batch", status_code=201, summary="Tải một lô, lập chỉ mục một lần")
async def upload_documents(request: Request):
    # Parse a bounded number of spooled files only after writer admission.
    # Do not accumulate full-size buffers for requests waiting on another writer.
    async with _document_write_lock:
        async with request.form(
            max_files=DocumentRepository.max_batch_files, max_fields=1, max_part_size=65536,
        ) as form:
            files = form.getlist("files")
            try:
                DocumentRepository.validate_batch_count(len(files))
                raw = form.get("metadata", "[]")
                if not isinstance(raw, str) or len(raw) > 65536:
                    raise DocumentError("Thông tin tài liệu quá dài hoặc không hợp lệ.")
                metadata = json.loads(raw)
                if not isinstance(metadata, list) or len(metadata) != len(files):
                    raise DocumentError("Thông tin tài liệu phải khớp từng tệp trong lô.")
                metadata = [DocumentBatchMetadata.model_validate(item) for item in metadata]
                uploads, total = [], 0
                for file, item in zip(files, metadata):
                    if not isinstance(file, StarletteUploadFile) or not file.filename:
                        raise DocumentError("Hãy chọn tệp có tên hợp lệ.")
                    # Bound even the last read: aggregate limit plus one sentinel
                    # byte, rather than another complete 25 MB file.
                    limit = min(DocumentRepository.max_bytes, DocumentRepository.max_batch_bytes - total)
                    content = await file.read(limit + 1)
                    if len(content) > limit:
                        raise DocumentError("Tệp vượt quá 25 MB hoặc tổng dung lượng lô vượt quá 50 MB.")
                    total += len(content)
                    values = item.model_dump()
                    uploads.append({
                        "filename": file.filename, "content": content,
                        "use_ocr": values.pop("ocr"), "metadata": values,
                    })
                return await _finish_document_write("add_documents", uploads)
            except (DocumentError, json.JSONDecodeError, ValidationError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            except Exception as exc:
                raise HTTPException(
                    status_code=503,
                    detail="Chưa thể tải lô và cập nhật chỉ mục. Cả lô đã được hoàn tác; hãy thử lại.",
                ) from exc


@app.post("/api/documents/delete-batch", summary="Xóa một lô, lập chỉ mục một lần")
async def remove_documents(payload: DocumentDeleteBatch):
    try:
        return await _mutate_documents("remove_documents", payload.ids)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Chưa thể xóa lô và cập nhật chỉ mục. Cả lô được giữ nguyên; hãy thử lại.",
        ) from exc


@app.get("/api/documents/{item_id}/text", summary="Xem nội dung văn bản trích xuất")
def document_text(item_id: str):
    eng = get_engine()
    try:
        return eng.document_text(item_id)
    except DocumentError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/api/documents/{item_id}", summary="Xóa tài liệu khỏi kho dữ liệu")
async def remove_document(item_id: str):
    try:
        await _mutate_documents("remove_document", item_id)
        return {"status": "deleted"}
    except DocumentError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.patch("/api/documents/{item_id}/date", summary="Sửa ngày áp dụng và cập nhật chỉ mục")
async def update_document_date(item_id: str, payload: DocumentDateRequest):
    try:
        return await _mutate_documents("update_document_date", item_id, payload.document_date)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except DocumentError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Chưa thể cập nhật ngày và chỉ mục. Hãy thử lại; ngày áp dụng cũ được giữ nguyên.",
        ) from exc



@app.post("/api/documents/reindex", summary="Tái lập toàn bộ chỉ mục tìm kiếm")
async def reindex_documents():
    return await _mutate_documents("rebuild_index")


@app.get("/api/history", summary="Lấy lịch sử hội thoại theo phiên")
def get_history(
    request: Request,
    response: Response,
    session_id: str = Query(..., min_length=1, max_length=MAX_SESSION_ID_LENGTH, description="Mã phiên hội thoại"),
):
    response.headers["Cache-Control"] = "no-store"
    owner = conversation_owner(request)
    eng = get_engine()
    return eng.history(session_id, owner=owner)


@app.get("/api/conversations", summary="Danh sách hội thoại trong phạm vi truy cập")
def list_conversations(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return _call_engine("list_conversations", conversation_owner(request))


@app.get("/api/history/status", summary="Kiểm tra hội thoại đã bị xóa hay chưa")
def history_status(
    request: Request,
    response: Response,
    session_id: str = Query(..., min_length=1, max_length=MAX_SESSION_ID_LENGTH, description="Mã chính xác của phiên"),
):
    response.headers["Cache-Control"] = "no-store"
    return _call_engine("history_status", session_id, owner=conversation_owner(request))


@app.get("/api/suggestions", summary="Lấy danh mục câu hỏi gợi ý")
def get_suggestions():
    eng = get_engine()
    return eng.suggestion_topics()


@app.delete("/api/history", summary="Xóa vĩnh viễn lịch sử của đúng một phiên")
async def delete_history(
    request: Request,
    session_id: str = Query(
        ..., min_length=1,
        description="Mã chính xác của phiên cần xóa",
    ),
):
    if len(request.query_params.getlist("session_id")) != 1:
        raise HTTPException(status_code=422, detail="Chỉ được chọn một mã phiên để xóa.")
    try:
        validate_session_id(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    owner = conversation_owner(request)
    await run_in_threadpool(_call_engine, "authorize_session", session_id, owner, create=True)
    deleted = await run_in_threadpool(_call_engine, "delete_history", session_id)
    return {"status": "deleted", "session_id": session_id, "deleted_turns": deleted}


# ── Endpoint Xử lý Giọng nói (Server-side Edge-TTS) ──────────────────────────
def _speech_unavailable() -> JSONResponse:
    # A distinct code lets the browser fall back to its own Vietnamese voice.
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Dịch vụ giọng đọc của máy chủ tạm thời không phản hồi. Hãy thử lại sau ít phút.",
            "code": "tts_unavailable",
        },
    )


@app.get("/api/tts", summary="Tổng hợp giọng nói tiếng Việt (GET stream cùng origin)")
async def tts_get(
    request: Request,
    text: str = Query(..., max_length=MAX_TTS_TEXT_CHARS, description="Văn bản cần đọc"),
    voice: Optional[str] = Query(DEFAULT_VOICE, max_length=64, description="Giọng đọc"),
    rate: Optional[str] = Query(DEFAULT_RATE, pattern=RATE_PATTERN, max_length=12, description="Tốc độ đọc"),
):
    scheme = _effective_request_scheme(request)
    expected_origin = f"{scheme}://{request.url.netloc}".lower()
    allowed_origins = trusted_origins | {expected_origin}
    origin = request.headers.get("Origin")
    if request.headers.get("Sec-Fetch-Site") == "cross-site" or (
        origin is not None and origin.lower() not in allowed_origins
    ):
        return JSONResponse(status_code=403, content={"error": "Cross-site audio requests are not allowed."})
    try:
        checked_voice = validate_voice(voice)
        cleaned = clean_text_for_tts(text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not cleaned:
        raise HTTPException(status_code=400, detail="Văn bản rỗng.")
    vm = await run_in_threadpool(get_voice_manager)
    try:
        audio_bytes = await vm.synthesize(cleaned, voice=checked_voice, rate=rate or DEFAULT_RATE)
        return StreamingResponse(
            io.BytesIO(audio_bytes),
            media_type="audio/mpeg",
            headers={"Content-Disposition": "inline; filename=speech.mp3"},
        )
    except SpeechUnavailable:
        return _speech_unavailable()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Speech synthesis failed")
        raise HTTPException(status_code=500, detail="Lỗi tổng hợp giọng nói.") from None


@app.post("/api/tts", summary="Tổng hợp giọng nói tiếng Việt (POST)")
async def tts_post(payload: TTSRequest):
    try:
        cleaned = clean_text_for_tts(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not cleaned:
        raise HTTPException(status_code=400, detail="Văn bản rỗng.")
    vm = await run_in_threadpool(get_voice_manager)
    try:
        audio_url, _ = await vm.generate_audio_file(
            cleaned, voice=payload.voice or DEFAULT_VOICE, rate=payload.rate or DEFAULT_RATE,
        )
        return {"status": "ok", "audio_url": audio_url}
    except SpeechUnavailable:
        return _speech_unavailable()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Speech synthesis failed")
        raise HTTPException(status_code=500, detail="Lỗi tổng hợp giọng nói.") from None


@app.post("/api/stt", summary="Nhận dạng giọng nói tiếng Việt trên máy chủ (hỗ trợ iOS, Android, mọi trình duyệt)")
async def stt_transcribe(audio: UploadFile = File(...)):
    chunks: list[bytes] = []
    total = 0
    try:
        while True:
            part = await audio.read(64 * 1024)
            if not part:
                break
            total += len(part)
            if total > MAX_STT_AUDIO_BYTES:
                raise HTTPException(status_code=413, detail="Đoạn ghi âm vượt quá giới hạn 8 MB.")
            chunks.append(part)
    finally:
        await audio.close()

    audio_bytes = b"".join(chunks)
    active_cfg = config
    try:
        eng = get_engine()
        if isinstance(getattr(eng, "config", None), AppConfig):
            active_cfg = eng.config
    except Exception:
        active_cfg = config

    try:
        return await run_in_threadpool(
            transcribe_audio_bytes,
            audio_bytes,
            audio.content_type,
            active_cfg,
            filename=audio.filename,
        )
    except STTUnavailable as exc:
        return JSONResponse(status_code=503, content={"detail": str(exc)})
    except STTError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Speech transcription failed")
        raise HTTPException(status_code=500, detail="Lỗi nhận dạng giọng nói.") from None


@app.get("/api/audio/{filename}", summary="Phát file âm thanh đã lưu")
async def get_audio_file(filename: str):
    audio_root = AUD.resolve()
    try:
        file_path = (audio_root / filename).resolve()
    except (ValueError, OSError, RuntimeError):
        raise HTTPException(status_code=404, detail="Audio not found")
    if (
        not file_path.is_relative_to(audio_root)
        or Path(filename).name != filename
        or "\\" in filename
        or file_path.suffix.lower() != ".mp3"
    ):
        raise HTTPException(status_code=404, detail="Audio not found")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Audio not found")
    return FileResponse(file_path, media_type="audio/mpeg")


# ── Phục vụ Giao diện Người dùng (Static Files) ──────────────────────────────
@app.get("/", include_in_schema=False)
@app.get("/library", include_in_schema=False)
@app.get("/insights", include_in_schema=False)
@app.get("/documents", include_in_schema=False)
@app.get("/settings", include_in_schema=False)
async def serve_index():
    return FileResponse(UI / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/documents.html", include_in_schema=False)
async def serve_docs_page():
    # Keep native Basic protection for old bookmarks. New React administration
    # uses /documents and the same protected APIs, never the old static page.
    page = UI / "documents.html"
    return FileResponse(
        page if page.is_file() else UI / "index.html",
        headers={"Cache-Control": "no-store"},
    )


# Mount static assets (css, js, vendor)
app.mount("/", StaticFiles(directory=str(UI)), name="ui")


# ── Hàm Khởi chạy Máy chủ Uvicorn ────────────────────────────────────────────
def main(host: str = "127.0.0.1", port: int = 8000, verbose: bool = False, open_browser: bool = False):
    if requires_api_token and not config.api_token:
        raise RuntimeError("Hãy đặt HV_API_TOKEN để bảo vệ tài liệu và API trước khi chạy server.")

    ensure_dirs()
    # Engine and voice providers initialize lazily in their API handlers.
    # An unavailable corpus must yield an explicit 503, not prevent the
    # public UI (including recovery guidance) from being served at all.

    SERVER_META.write_text(json.dumps({"pid": os.getpid(), "port": port, "server": "FastAPI/Uvicorn"}), encoding="utf-8")
    url = f"http://{host}:{port}"
    print(f"HocVu AI (FastAPI + Edge-TTS) is running at {url}")
    if app.docs_url:
        print(f"Interactive API Docs available at {url}/docs")

    if open_browser:
        webbrowser.open(url)

    try:
        log_lvl = "debug" if verbose else "info"
        # Keep the transport peer intact for our explicit trusted-proxy policy.
        uvicorn.run(app, host=host, port=port, log_level=log_lvl, proxy_headers=False)
    finally:
        SERVER_META.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
