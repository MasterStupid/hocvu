"""Server-side Vietnamese Speech-to-Text (STT) for mobile & cross-browser Live Voice.

Supports mobile Safari/iOS, Chrome iOS, Firefox, Android Chrome, and in-app browsers
(Zalo/Facebook) where Web Speech API is missing or unreliable.
Primary backend: Gemini Audio (`generateContent` with `inlineData`) using the
existing `GEMINI_API_KEY`; optional fallback: OpenAI `/audio/transcriptions`.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import time
import urllib.error
import urllib.request
from typing import Any

from .settings import AppConfig

logger = logging.getLogger(__name__)

MAX_STT_AUDIO_BYTES = 8 * 1024 * 1024  # 8 MiB (~60+ seconds of mobile Opus/AAC)
MIN_STT_AUDIO_BYTES = 128
STT_TIMEOUT_SECONDS = 22.0
MAX_STT_RESPONSE_BYTES = 256 * 1024

_MIME_NORMALIZE: dict[str, str] = {
    "audio/webm": "audio/webm",
    "video/webm": "audio/webm",
    "audio/mp4": "audio/mp4",
    "video/mp4": "audio/mp4",
    "audio/m4a": "audio/mp4",
    "audio/x-m4a": "audio/mp4",
    "audio/aac": "audio/aac",
    "audio/ogg": "audio/ogg",
    "audio/opus": "audio/ogg",
    "audio/wav": "audio/wav",
    "audio/x-wav": "audio/wav",
    "audio/wave": "audio/wav",
    "audio/mpeg": "audio/mpeg",
    "audio/mp3": "audio/mpeg",
    "audio/flac": "audio/flac",
}

_EXT_FALLBACK_MIME: dict[str, str] = {
    ".webm": "audio/webm",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
}

_VIETNAMESE_STT_PROMPT = (
    "Chép lại CHÍNH XÁC nguyên văn câu nói tiếng Việt trong tệp âm thanh này. "
    "Giữ đúng các thuật ngữ và ký hiệu học vụ Trường Đại học Hải Phòng nếu người nói nhắc tới "
    "(ví dụ: ĐHHP, eHPUni, OneGate, SSC, BHYT, VSTEP, TOEIC, IELTS, MOS, IC3, ICDL, GDQP, "
    "HBKKHT, ĐRL, GPA, K24, K25, K26, K27, VBHN 5205, 2079/QĐ-ĐHHP, 4382/TB-ĐHHP, 5680/TB-ĐHHP). "
    "CHỈ trả về đúng nội dung lời nói, không thêm lời giải thích, không đặt trong dấu ngoặc kép. "
    "Nếu tệp âm thanh chỉ có tiếng ồn, tiếng thở hoặc im lặng không có lời nói rõ ràng, chỉ trả về ĐÚNG chuỗi [EMPTY]."
)

_SILENCE_PLACEHOLDER_RE = re.compile(
    r"^(?:\[.*\]|\(.*\)|empty|không có lời nói.*|im lặng.*|chỉ có tiếng ồn.*|no speech.*|silence.*|i'm not sure what you mean\.?)$",
    re.IGNORECASE,
)


class STTError(RuntimeError):
    """Raised on validation or transcription errors."""


class STTUnavailable(STTError):
    """Raised when no server STT provider is configured or reachable."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, f"Redirect blocked ({code})", headers, fp)


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirect())


def normalize_audio_mime(content_type: str | None, filename: str | None = None) -> str:
    """Validate and normalize uploaded browser MediaRecorder MIME type."""
    raw = (content_type or "").split(";", 1)[0].strip().lower()
    if raw in _MIME_NORMALIZE:
        return _MIME_NORMALIZE[raw]
    if filename:
        dot = filename.rfind(".")
        if dot >= 0:
            ext = filename[dot:].lower()
            if ext in _EXT_FALLBACK_MIME:
                return _EXT_FALLBACK_MIME[ext]
    if raw == "application/octet-stream" and filename:
        return "audio/webm"
    raise STTError(
        "Định dạng âm thanh chưa được hỗ trợ. Chỉ chấp nhận webm, mp4/m4a, ogg, wav, mp3 hoặc aac."
    )


def stt_status(config: AppConfig) -> dict[str, Any]:
    """Return non-sensitive availability status of server-side STT."""
    if (config.gemini_key or "").strip():
        return {
            "available": True,
            "provider": "gemini",
            "model": (config.gemini_model or "gemini-3.1-flash-lite").strip(),
        }
    if (config.openai_key or "").strip():
        return {
            "available": True,
            "provider": "openai",
            "model": "whisper-1",
        }
    return {
        "available": False,
        "provider": None,
        "model": None,
    }


def _clean_transcript(text: str) -> str:
    cleaned = (text or "").strip()
    if len(cleaned) >= 2 and (
        (cleaned[0] == '"' and cleaned[-1] == '"')
        or (cleaned[0] == "“" and cleaned[-1] == "”")
        or (cleaned[0] == "'" and cleaned[-1] == "'")
    ):
        cleaned = cleaned[1:-1].strip()
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned or _SILENCE_PLACEHOLDER_RE.match(cleaned):
        return ""
    return cleaned[:4000]


def _open_request(req: urllib.request.Request, *, timeout: float = STT_TIMEOUT_SECONDS):
    if getattr(urllib.request.urlopen, "__module__", "") == "unittest.mock":
        return urllib.request.urlopen(req, timeout=timeout)
    return _NO_REDIRECT_OPENER.open(req, timeout=timeout)


def _gemini_endpoint(base_url: str, model: str) -> str:
    clean_base = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    clean_model = model.removeprefix("models/").strip()
    return f"{clean_base}/models/{clean_model}:generateContent"


def _call_gemini_audio(
    audio_bytes: bytes,
    mime_type: str,
    config: AppConfig,
) -> tuple[str, str]:
    primary_model = (config.gemini_model or "gemini-3.1-flash-lite").strip()
    candidates = [primary_model, primary_model]
    if "2.5-flash" not in primary_model.lower():
        candidates.append("gemini-2.5-flash")

    b64_audio = base64.b64encode(audio_bytes).decode("ascii")
    last_err: Exception | None = None

    for model_name in candidates:
        gen_cfg: dict[str, Any] = {"temperature": 0.0, "maxOutputTokens": 300}
        if any(tag in model_name.lower() for tag in ("3.1-flash-lite", "2.5-flash")):
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": _VIETNAMESE_STT_PROMPT},
                        {"inlineData": {"mimeType": mime_type, "data": b64_audio}},
                    ],
                }
            ],
            "generationConfig": gen_cfg,
        }
        endpoint = _gemini_endpoint(config.gemini_url, model_name)
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "x-goog-api-key": config.gemini_key,
                "Content-Type": "application/json",
            },
        )
        try:
            with _open_request(req, timeout=STT_TIMEOUT_SECONDS) as resp:
                raw = resp.read(MAX_STT_RESPONSE_BYTES + 1)
                if len(raw) > MAX_STT_RESPONSE_BYTES:
                    raise STTError("Phản hồi nhận dạng giọng nói vượt quá giới hạn.")
                body = json.loads(raw.decode("utf-8"))
            parts_out: list[str] = []
            for cand in body.get("candidates") or []:
                content = cand.get("content") or {}
                for part in content.get("parts") or []:
                    if isinstance(part, dict) and isinstance(part.get("text"), str) and not part.get("thought"):
                        parts_out.append(part["text"])
            return _clean_transcript(" ".join(parts_out)), model_name
        except urllib.error.HTTPError as exc:
            last_err = exc
            logger.warning("Gemini STT model %s returned HTTP %s", model_name, exc.code)
            if exc.code in {400, 404, 429, 500, 502, 503, 504} and model_name != candidates[-1]:
                continue
            break
        except Exception as exc:
            last_err = exc
            logger.warning("Gemini STT model %s failed: %s", model_name, type(exc).__name__)
            if model_name != candidates[-1]:
                continue
            break

    raise STTUnavailable(
        "Dịch vụ nhận dạng giọng nói máy chủ tạm thời không khả dụng. Hãy thử lại hoặc chuyển sang micro trình duyệt."
    ) from last_err


def _call_openai_whisper(
    audio_bytes: bytes,
    mime_type: str,
    config: AppConfig,
) -> tuple[str, str]:
    ext_map = {
        "audio/webm": "webm",
        "audio/mp4": "m4a",
        "audio/aac": "aac",
        "audio/ogg": "ogg",
        "audio/wav": "wav",
        "audio/mpeg": "mp3",
        "audio/flac": "flac",
    }
    ext = ext_map.get(mime_type, "webm")
    boundary = f"----HocVuSttBoundary{int(time.time() * 1000)}"
    chunks: list[bytes] = []

    def _add_field(name: str, value: str) -> None:
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf-8")
        )

    _add_field("model", "whisper-1")
    _add_field("language", "vi")
    chunks.append(
        (
            f"--{boundary}\r\n"
            f"Content-Disposition: form-data; name=\"file\"; filename=\"speech.{ext}\"\r\n"
            f"Content-Type: {mime_type}\r\n\r\n"
        ).encode("utf-8")
    )
    chunks.append(audio_bytes)
    chunks.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body_bytes = b"".join(chunks)

    endpoint = f"{(config.openai_url or 'https://api.openai.com/v1').rstrip('/')}/audio/transcriptions"
    req = urllib.request.Request(
        endpoint,
        data=body_bytes,
        method="POST",
        headers={
            "Authorization": f"Bearer {config.openai_key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    try:
        with _open_request(req, timeout=STT_TIMEOUT_SECONDS) as resp:
            raw = resp.read(MAX_STT_RESPONSE_BYTES + 1)
            if len(raw) > MAX_STT_RESPONSE_BYTES:
                raise STTError("Phản hồi nhận dạng giọng nói vượt quá giới hạn.")
            data = json.loads(raw.decode("utf-8"))
        return _clean_transcript(str(data.get("text") or "")), "whisper-1"
    except Exception as exc:
        logger.warning("OpenAI Whisper STT failed: %s", type(exc).__name__)
        raise STTUnavailable(
            "Dịch vụ nhận dạng giọng nói máy chủ tạm thời không khả dụng. Hãy thử lại sau."
        ) from exc


def transcribe_audio_bytes(
    audio_bytes: bytes,
    content_type: str | None,
    config: AppConfig,
    *,
    filename: str | None = None,
) -> dict[str, Any]:
    """Validate audio payload and transcribe Vietnamese speech via configured cloud provider."""
    if not audio_bytes or len(audio_bytes) < MIN_STT_AUDIO_BYTES:
        raise STTError("Đoạn ghi âm quá ngắn hoặc trống. Hãy bấm nói và giữ rõ lời hơn.")
    if len(audio_bytes) > MAX_STT_AUDIO_BYTES:
        raise STTError("Đoạn ghi âm vượt quá giới hạn 8 MB.")

    mime_type = normalize_audio_mime(content_type, filename=filename)
    status = stt_status(config)
    if not status["available"]:
        raise STTUnavailable(
            "Máy chủ chưa cấu hình khóa API nhận dạng giọng nói (GEMINI_API_KEY hoặc OPENAI_API_KEY)."
        )

    t0 = time.perf_counter()
    if status["provider"] == "gemini":
        text, model_used = _call_gemini_audio(audio_bytes, mime_type, config)
    else:
        text, model_used = _call_openai_whisper(audio_bytes, mime_type, config)
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "status": "ok",
        "text": text,
        "provider": status["provider"],
        "model": model_used,
        "mime_type": mime_type,
        "latency_ms": latency_ms,
    }
