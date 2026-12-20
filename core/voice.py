"""Asynchronous Edge-TTS synthesis with strict input bounds, timeout, and bounded LRU audio caching."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import os
import re
import secrets
from pathlib import Path

from .index_storage import atomic_write
from .settings import AUD


DEFAULT_VOICE = "vi-VN-HoaiMyNeural"  # Nữ miền Bắc
MALE_VOICE = "vi-VN-NamMinhNeural"    # Nam miền Bắc
ALLOWED_VOICES: frozenset[str] = frozenset({DEFAULT_VOICE, MALE_VOICE})
DEFAULT_RATE = "+0%"
RATE_PATTERN = r"^[+-][0-9]+%$"
MIN_RATE_PCT = -50
MAX_RATE_PCT = 100
MAX_TTS_TEXT_CHARS = 4000

# The free Edge read-aloud endpoint intermittently closes a request without
# audio, then serves the same text on the next attempt. Retry briefly before
# reporting the provider as unavailable.
SYNTHESIS_ATTEMPTS = 3
SYNTHESIS_RETRY_DELAY = 0.25
SYNTHESIS_TIMEOUT_SECONDS = 6.0

MAX_CACHED_AUDIO_FILES = 256
MAX_CACHED_AUDIO_BYTES = 64 * 1024 * 1024
# Per-process secret key prevents unauthenticated external callers from computing
# deterministic cache filenames offline to probe whether another user heard an answer.
_AUDIO_CACHE_KEY = secrets.token_bytes(32)

logger = logging.getLogger(__name__)


class SpeechUnavailable(Exception):
    """The external speech provider returned no audio after bounded retries."""


def validate_voice(voice: str | None = DEFAULT_VOICE) -> str:
    chosen = DEFAULT_VOICE if voice is None or voice == "" else voice
    if not isinstance(chosen, str) or chosen not in ALLOWED_VOICES:
        raise ValueError("Giọng đọc không hợp lệ (chỉ hỗ trợ vi-VN-HoaiMyNeural hoặc vi-VN-NamMinhNeural).")
    return chosen


def normalize_rate(rate: str | None = DEFAULT_RATE) -> str:
    value = DEFAULT_RATE if rate is None else rate
    if not isinstance(value, str) or len(value) > 12 or not re.fullmatch(RATE_PATTERN, value):
        raise ValueError("Tốc độ đọc phải có dạng +10%, -10% hoặc +0%.")
    pct = int(value[:-1])
    if not (MIN_RATE_PCT <= pct <= MAX_RATE_PCT):
        raise ValueError(f"Tốc độ đọc phải nằm trong khoảng {MIN_RATE_PCT:+d}% đến {MAX_RATE_PCT:+d}%.")
    return f"{pct:+d}%"


def _cached_audio(path: Path) -> bool:
    try:
        if path.is_file() and path.stat().st_size > 0:
            try:
                os.utime(path, None)
            except OSError:
                pass
            return True
        return False
    except FileNotFoundError:
        return False


def _commit_and_prune_audio(path: Path, content: bytes, audio_dir: Path) -> None:
    atomic_write(path, content)
    try:
        entries = []
        total_bytes = 0
        for p in audio_dir.glob("*.mp3"):
            try:
                if p.is_file() and not p.is_symlink():
                    st = p.stat()
                    entries.append((st.st_mtime, st.st_size, p))
                    total_bytes += st.st_size
            except OSError:
                continue
        if len(entries) <= MAX_CACHED_AUDIO_FILES and total_bytes <= MAX_CACHED_AUDIO_BYTES:
            return
        entries.sort(key=lambda item: item[0])  # oldest first
        remaining = len(entries)
        for _mtime, size, candidate in entries:
            if candidate == path:
                continue
            if remaining <= MAX_CACHED_AUDIO_FILES and total_bytes <= MAX_CACHED_AUDIO_BYTES:
                break
            try:
                candidate.unlink(missing_ok=True)
                remaining -= 1
                total_bytes -= size
            except OSError:
                continue
    except OSError:
        pass


def clean_text_for_tts(text: str) -> str:
    """Chuẩn hóa văn bản trước khi đọc bằng TTS."""
    if not text:
        return ""
    if len(text) > MAX_TTS_TEXT_CHARS:
        raise ValueError(f"Văn bản đọc không được vượt quá {MAX_TTS_TEXT_CHARS} ký tự.")
    # Loại bỏ markdown symbols
    cleaned = re.sub(r"[*_#`~]", "", text)
    # Loại bỏ các đường link hoặc thẻ HTML
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    # Rút gọn các trích dẫn dạng [Nguồn: ...]
    cleaned = re.sub(r"\[(?:Nguồn|Tham khảo):[^\]]+\]", "", cleaned)
    # Chuẩn hóa khoảng trắng
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


class VoiceManager:
    """Tổng hợp giọng nói Edge-TTS; nhận dạng do trình duyệt thực hiện."""

    def __init__(self, audio_dir: Path | None = None):
        self.audio_dir = audio_dir or AUD
        self.audio_dir.mkdir(parents=True, exist_ok=True)

    async def synthesize(
        self,
        text: str,
        voice: str = DEFAULT_VOICE,
        rate: str = DEFAULT_RATE,
        pitch: str = "+0Hz",
    ) -> bytes:
        """Tổng hợp giọng nói tiếng Việt chất lượng cao bằng Microsoft Edge TTS."""
        cleaned = clean_text_for_tts(text)
        voice = validate_voice(voice)
        rate = normalize_rate(rate)
        if not cleaned:
            return b""
        import edge_tts

        async def _collect_stream(comm) -> bytes:
            chunks: list[bytes] = []
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    chunks.append(chunk["data"])
            return b"".join(chunks)

        last_error: Exception | None = None
        for attempt in range(1, SYNTHESIS_ATTEMPTS + 1):
            try:
                communicator = edge_tts.Communicate(
                    text=cleaned,
                    voice=voice,
                    rate=rate,
                    pitch=pitch,
                )
                audio = await asyncio.wait_for(
                    _collect_stream(communicator),
                    timeout=SYNTHESIS_TIMEOUT_SECONDS,
                )
                if audio:
                    return audio
                last_error = SpeechUnavailable("empty audio stream")
            except (ValueError, TypeError):
                # Invalid parameters cannot succeed on a retry.
                raise
            except Exception as exc:  # provider/network/timeout failures are transient
                last_error = exc
            logger.warning(
                "Edge TTS attempt %d/%d returned no audio (%s, voice=%s, chars=%d)",
                attempt, SYNTHESIS_ATTEMPTS, type(last_error).__name__, voice, len(cleaned),
            )
            if getattr(last_error, "status", None) in {401, 403}:
                break
            if attempt < SYNTHESIS_ATTEMPTS:
                await asyncio.sleep(SYNTHESIS_RETRY_DELAY * attempt)
        raise SpeechUnavailable(
            "Dịch vụ giọng đọc tạm thời không phản hồi."
        ) from last_error

    async def generate_audio_file(
        self,
        text: str,
        voice: str = DEFAULT_VOICE,
        prefix: str = "reply",
        rate: str = DEFAULT_RATE,
    ) -> tuple[str, Path]:
        """Tổng hợp và lưu file MP3 vào thư mục audio có giới hạn LRU, trả về (url_path, file_path)."""
        cleaned = clean_text_for_tts(text)
        voice = validate_voice(voice)
        rate = normalize_rate(rate)
        safe_prefix = "ask" if prefix == "ask" else "reply"
        digest = hmac.new(
            _AUDIO_CACHE_KEY,
            f"{safe_prefix}:{voice}:{rate}:{cleaned}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:32]
        filename = f"{safe_prefix}_{digest}.mp3"
        filepath = self.audio_dir / filename

        if not await asyncio.to_thread(_cached_audio, filepath):
            audio_bytes = await self.synthesize(cleaned, voice=voice, rate=rate)
            await asyncio.to_thread(_commit_and_prune_audio, filepath, audio_bytes, self.audio_dir)

        return f"/api/audio/{filename}", filepath
