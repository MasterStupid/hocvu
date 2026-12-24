"""Unit and FastAPI integration tests for mobile/cross-browser Server STT (`/api/stt`)."""
from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from core.official_corpus import build_official_corpus
from core.engine import HocVuEngine
from core.searcher import HybridSearcher
from core.settings import AppConfig
from core.splitter import split_regulation
from core.stt import (
    MAX_STT_AUDIO_BYTES,
    STTError,
    STTUnavailable,
    normalize_audio_mime,
    stt_status,
    transcribe_audio_bytes,
)
import server.app as server_app


class _FakeHttpResp:
    def __init__(self, body: dict):
        self._raw = json.dumps(body, ensure_ascii=False).encode("utf-8")

    def read(self, n: int = -1) -> bytes:
        return self._raw if n < 0 else self._raw[:n]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class CoreSttUnitTests(unittest.TestCase):
    def test_normalize_audio_mime_supports_mobile_formats_and_rejects_invalid(self):
        self.assertEqual(normalize_audio_mime("audio/webm;codecs=opus"), "audio/webm")
        self.assertEqual(normalize_audio_mime("audio/mp4"), "audio/mp4")
        self.assertEqual(normalize_audio_mime("video/mp4; codecs=mp4a.40.2"), "audio/mp4")
        self.assertEqual(normalize_audio_mime("audio/x-m4a"), "audio/mp4")
        self.assertEqual(normalize_audio_mime("application/octet-stream", filename="voice.m4a"), "audio/mp4")
        with self.assertRaises(STTError):
            normalize_audio_mime("text/plain", filename="notes.txt")

    def test_stt_status_and_validation_bounds(self):
        cfg_none = AppConfig(semantic_enabled=False, gemini_key="", openai_key="")
        self.assertFalse(stt_status(cfg_none)["available"])

        with self.assertRaises(STTError):
            transcribe_audio_bytes(b"short", "audio/webm", cfg_none)

        with self.assertRaises(STTUnavailable):
            transcribe_audio_bytes(b"\x00" * 512, "audio/webm", cfg_none)

        cfg_gem = AppConfig(semantic_enabled=False, gemini_key="AIza-test-key", gemini_model="gemini-3.1-flash-lite")
        self.assertEqual(stt_status(cfg_gem)["provider"], "gemini")

        with self.assertRaises(STTError):
            transcribe_audio_bytes(b"\x00" * (MAX_STT_AUDIO_BYTES + 1), "audio/webm", cfg_gem)

    def test_gemini_audio_transcription_sends_header_key_and_cleans_output(self):
        cfg = AppConfig(semantic_enabled=False, gemini_key="AIza-test-key", gemini_model="gemini-3.1-flash-lite")
        captured: dict = {}

        def fake_open(req, timeout=20.0):
            captured["url"] = req.full_url
            captured["headers"] = dict(req.header_items())
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeHttpResp({
                "candidates": [{
                    "content": {"parts": [{"text": '“Chuẩn đầu ra IELTS theo QĐ 2079 là bao nhiêu?”'}]}
                }]
            })

        with patch("core.stt._open_request", side_effect=fake_open):
            res = transcribe_audio_bytes(b"OggS" + b"\x01" * 400, "audio/webm;codecs=opus", cfg)

        self.assertEqual(res["provider"], "gemini")
        self.assertEqual(res["text"], "Chuẩn đầu ra IELTS theo QĐ 2079 là bao nhiêu?")
        self.assertNotIn("AIza-test-key", captured["url"])
        self.assertEqual(captured["headers"].get("X-goog-api-key"), "AIza-test-key")
        parts = captured["body"]["contents"][0]["parts"]
        self.assertEqual(parts[1]["inlineData"]["mimeType"], "audio/webm")

        # Silence placeholder returns empty string cleanly
        with patch(
            "core.stt._open_request",
            return_value=_FakeHttpResp({"candidates": [{"content": {"parts": [{"text": "[im lặng]"}]}}]}),
        ):
            res_silent = transcribe_audio_bytes(b"OggS" + b"\x01" * 400, "audio/mp4", cfg)
        self.assertEqual(res_silent["text"], "")


class SttApiIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.engine.SESSION_DB", self.tmp / "sessions.db"))
        self.enterContext(patch("core.engine.DOCS", self.tmp / "documents"))
        self.cfg = AppConfig(
            api_token="test-admin-secret",
            semantic_enabled=False,
            gemini_key="AIza-test-mobile-key",
            gemini_model="gemini-3.1-flash-lite",
        )
        corpus = build_official_corpus()
        chunks = [c for r in corpus for c in split_regulation(r, self.cfg.max_chunk_chars, self.cfg.overlap_sents)]
        searcher = HybridSearcher(self.cfg)
        searcher.build(chunks)
        eng = HocVuEngine(self.cfg, searcher)
        self.enterContext(patch.object(server_app, "config", self.cfg))
        self.enterContext(patch.object(server_app, "engine", eng))
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server_app.app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_health_reports_stt_available_and_post_stt_works_publicly(self):
        h = await self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        hb = h.json()
        self.assertTrue(hb["stt_available"])
        self.assertEqual(hb["stt_provider"], "gemini")

        fake_resp = _FakeHttpResp({
            "candidates": [{"content": {"parts": [{"text": "Mức đóng BHYT năm 2027 bao nhiêu"}]}}]
        })
        with patch("core.stt._open_request", return_value=fake_resp):
            res = await self.client.post(
                "/api/stt",
                files={"audio": ("live.m4a", io.BytesIO(b"\x00" * 600), "audio/mp4")},
                headers={"Origin": "http://test"},
            )
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["text"], "Mức đóng BHYT năm 2027 bao nhiêu")
        self.assertEqual(body["provider"], "gemini")

        # Invalid MIME returns 422
        bad = await self.client.post(
            "/api/stt",
            files={"audio": ("evil.txt", io.BytesIO(b"hello" * 80), "text/plain")},
            headers={"Origin": "http://test"},
        )
        self.assertEqual(bad.status_code, 422)

        # Cross-site origin is rejected with 403
        csrf = await self.client.post(
            "/api/stt",
            files={"audio": ("live.webm", io.BytesIO(b"\x00" * 600), "audio/webm")},
            headers={"Origin": "https://evil.example"},
        )
        self.assertEqual(csrf.status_code, 403)


if __name__ == "__main__":
    unittest.main()
