"""Regression tests for the 18 finding groups in audit_report_1e36309.md."""
from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import zipfile

import httpx

from core.documents import DocumentError, DocumentRepository
from core.engine import HocVuEngine, build_index
from core.generator import Generator
from core.knowledge_library import KnowledgeLibrary, TierBCompiledEntry, redact_student_pii
from core.llm import GroundedLLM, LLMError, verify_grounded_rewrite
from core.models import Chunk, RankedChunk, Reference
from core.numeric_conditions import numeric_verdict
from core.persistent_db import StorageUnavailable, conversation_sql
from core.scenarios import MAX_COMPOUND_QUESTIONS, split_compound_questions
from core.searcher import HybridSearcher
from core.session import MAX_SESSION_ID_LENGTH, SessionStore, validate_session_id
from core.settings import AppConfig, ROOT
from core.storage_transfer import _ZipByteBudget
from core.voice import (
    MAX_TTS_TEXT_CHARS,
    VoiceManager,
    _commit_and_prune_audio,
    clean_text_for_tts,
    normalize_rate,
    validate_voice,
)
import server.app as server
from server.security import SlidingWindowLimiter, parse_trusted_proxies, rate_limit_key


class CriticalAndBackendAuditFixesTests(unittest.TestCase):
    def test_c01_postgres_schema_and_sql_translation_cover_runtime_authoring_queue(self):
        m1 = (ROOT / "migrations" / "001_persistent_storage.sql").read_text(encoding="utf-8")
        m2 = (ROOT / "migrations" / "002_authoring_queue.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE IF NOT EXISTS hv_runtime_authoring_queue", m1)
        self.assertIn("CREATE TABLE IF NOT EXISTS hv_runtime_authoring_queue", m2)
        translated = conversation_sql(
            "INSERT INTO runtime_authoring_queue (norm_key, runtime_hits) VALUES (?, 1) "
            "ON CONFLICT(norm_key) DO UPDATE SET runtime_hits = runtime_authoring_queue.runtime_hits + 1"
        )
        self.assertIn("INSERT INTO hv_runtime_authoring_queue", translated)
        self.assertIn("hv_runtime_authoring_queue.runtime_hits + 1", translated)
        self.assertIn("%s", translated)

    def test_c01_engine_ask_survives_authoring_gap_persistence_failure(self):
        cfg = AppConfig(semantic_enabled=False)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _, searcher = build_index(cfg, return_searcher=True, index_path=tmp_path / "index.json")
            with patch("core.engine.SESSION_DB", tmp_path / "sessions.db"), patch(
                "core.engine.DOCS", tmp_path / "docs"
            ):
                engine = HocVuEngine(cfg, searcher)
                with patch.object(
                    engine.session,
                    "record_authoring_gap",
                    side_effect=RuntimeError("simulated missing table"),
                ):
                    resp = engine.ask("Ký túc xá có bể bơi bốn mùa không?", "resilient-session")
                self.assertTrue(resp.refused)
                self.assertEqual(resp.refusal_reason, "Insufficient grounded context")

    def test_c02_dockerignore_and_dockerfile_preserve_tier_b_and_run_non_root(self):
        dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
        for required_asset in (
            "!data/library_1_demand.json",
            "!data/library_2_grounding.json",
            "!data/library_bridge_mapping.json",
            "!data/index/index.json",
        ):
            self.assertIn(required_asset, dockerignore)
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("USER appuser", dockerfile)
        self.assertIn("HEALTHCHECK", dockerfile)

    def test_c03_invalid_dates_fail_closed_across_tier_b_and_engine(self):
        entry = TierBCompiledEntry.from_dict({
            "entry_id": "TB-TEST-01",
            "category": "Học phí",
            "canonical_target": "Hạn đóng học phí học kỳ 1?",
            "answer": "Đóng trước ngày 15/09/2026.",
            "confidence_tier": "B",
            "verified_date": "2026-08-01",
            "review_deadline": "2026-12-31",
            "valid_from": "2026-08-01",
            "valid_until": "2026-09-15",
            "source_title": "Thông báo học phí",
            "source_url": "https://dhhp.edu.vn/hoc-phi",
        })
        for bad_ref in ("2026-1-5", "2026-02-30", "not-a-date", ""):
            self.assertTrue(entry.is_expired_at(bad_ref), bad_ref)
            self.assertFalse(entry.is_active_at(bad_ref), bad_ref)
        # Before valid_from (2026-08-01), entry must not be active
        self.assertFalse(entry.is_active_at("2026-07-15"))
        self.assertTrue(entry.is_active_at("2026-08-15"))
        self.assertFalse(entry.is_active_at("2026-09-16"))

        bad_entry = TierBCompiledEntry.from_dict({
            "entry_id": "TB-BAD-01",
            "category": "Học phí",
            "canonical_target": "Hạn đóng học phí?",
            "answer": "Nội dung",
            "confidence_tier": "B",
            "verified_date": "2026-08-01",
            "review_deadline": "invalid-deadline",
            "valid_from": "2026-08-01",
            "valid_until": None,
            "source_title": "Thông báo",
            "source_url": "https://dhhp.edu.vn/tb",
        })
        self.assertTrue(bad_entry.is_expired_at("2026-09-01"))

        cfg = AppConfig(semantic_enabled=False)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _, searcher = build_index(cfg, return_searcher=True, index_path=tmp_path / "index.json")
            with patch("core.engine.SESSION_DB", tmp_path / "sessions.db"), patch(
                "core.engine.DOCS", tmp_path / "docs"
            ):
                engine = HocVuEngine(cfg, searcher)
                resp = engine.ask("Điều kiện bảo lưu?", "date-test", ref_date="2026-1-5", record_session=False)
                self.assertTrue(resp.refused)
                self.assertEqual(resp.refusal_reason, "Invalid reference date")

    def test_h01_tts_validation_and_lru_cache_pruning(self):
        with self.assertRaises(ValueError):
            clean_text_for_tts("a" * (MAX_TTS_TEXT_CHARS + 1))
        with self.assertRaises(ValueError):
            validate_voice("en-US-AttackerNeural")
        self.assertEqual(validate_voice("vi-VN-HoaiMyNeural"), "vi-VN-HoaiMyNeural")
        with self.assertRaises(ValueError):
            normalize_rate("+999999%")
        with self.assertRaises(ValueError):
            normalize_rate("-85%")
        self.assertEqual(normalize_rate("+25%"), "+25%")

        with tempfile.TemporaryDirectory() as tmp:
            aud = Path(tmp)
            with patch("core.voice.MAX_CACHED_AUDIO_FILES", 3), patch("core.voice.MAX_CACHED_AUDIO_BYTES", 10_000):
                for idx in range(5):
                    _commit_and_prune_audio(
                        aud / f"reply_{idx:032x}.mp3",
                        b"ID3" + (b"x" * 200),
                        aud,
                    )
            remaining = list(aud.glob("*.mp3"))
            self.assertLessEqual(len(remaining), 3)

    def test_h03_tier_b_rejects_unsafe_source_url_schemes(self):
        entry = TierBCompiledEntry.from_dict({
            "entry_id": "TB-XSS-01",
            "category": "Khác",
            "canonical_target": "Câu hỏi thử nghiệm?",
            "answer": "Trả lời.",
            "confidence_tier": "B",
            "verified_date": "2026-08-01",
            "review_deadline": "2026-12-31",
            "source_title": "Thông báo kiểm định",
            "source_url": "javascript:alert(1)",
            "source_urls": ["javascript:alert(1)", "data:text/html,<script>alert(1)</script>", "https://dhhp.edu.vn/ok"],
        })
        self.assertEqual(entry.source_url, "https://dhhp.edu.vn/ok")
        self.assertEqual(entry.source_urls, ["https://dhhp.edu.vn/ok"])

    def test_h06_docx_xml_bomb_and_zip_byte_budget_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = DocumentRepository(Path(tmp_dir))
            docx_path = Path(tmp_dir) / "xml_bomb.docx"
            with zipfile.ZipFile(docx_path, "w") as zf:
                zf.writestr(
                    "word/document.xml",
                    '<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">]><w:document/>',
                )
            with self.assertRaises(DocumentError):
                repo._extract_docx(docx_path, use_ocr=False)

        budget = _ZipByteBudget(max_total=1024, max_single=512)
        bomb_buf = io.BytesIO()
        with zipfile.ZipFile(bomb_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("huge.json", b"A" * 2048)
        with zipfile.ZipFile(io.BytesIO(bomb_buf.getvalue())) as zf:
            with self.assertRaises(StorageUnavailable):
                budget.read_bytes(zf, "huge.json")

    def test_h07_compound_question_amplification_is_capped(self):
        normal = split_compound_questions(
            "Sinh viên được bảo lưu tối đa mấy học kỳ? Điều kiện xét học bổng khuyến khích học tập là gì?"
        )
        self.assertEqual(len(normal), 2)
        abusive = " ? ".join(["Điều kiện bảo lưu kết quả học tập là gì"] * (MAX_COMPOUND_QUESTIONS + 5)) + "?"
        self.assertEqual(split_compound_questions(abusive), [])

    def test_h08_post_generation_llm_verification_and_default_gemini_model(self):
        self.assertEqual(AppConfig().gemini_model, "gemini-3.1-flash-lite")
        refs = [
            Reference(
                rid="QD-DTDC-HPU-2026",
                reg_title="Quy chế đào tạo",
                aid="Điều 5",
                art_heading="Bảo lưu",
                clause_ids=["1"],
                excerpt="Sinh viên được bảo lưu tối đa 4 học kỳ chính nếu đạt GPA từ 2,00.",
                source_url="https://dhhp.edu.vn/quy-che",
            )
        ]
        extractive = "Sinh viên được bảo lưu tối đa 4 học kỳ chính nếu đạt GPA từ 2,00 [1]."
        q_text = "Điều kiện bảo lưu kết quả học tập là gì?"
        self.assertEqual(
            verify_grounded_rewrite(
                "Theo quy định, sinh viên đạt GPA từ 2.00 được bảo lưu tối đa 4 học kỳ chính [1].",
                question=q_text,
                extractive_answer=extractive,
                references=refs,
            ),
            "Theo quy định, sinh viên đạt GPA từ 2.00 được bảo lưu tối đa 4 học kỳ chính [1].",
        )
        # Hallucinated number (8 học kỳ instead of 4)
        with self.assertRaises(LLMError):
            verify_grounded_rewrite(
                "Sinh viên được bảo lưu tối đa 8 học kỳ chính [1].",
                question=q_text,
                extractive_answer=extractive,
                references=refs,
            )
        # Out-of-range citation [2] when only 1 reference exists
        with self.assertRaises(LLMError):
            verify_grounded_rewrite(
                "Sinh viên được bảo lưu tối đa 4 học kỳ chính [2].",
                question=q_text,
                extractive_answer=extractive,
                references=refs,
            )
        # Ungrounded external URL injected by prompt injection
        with self.assertRaises(LLMError):
            verify_grounded_rewrite(
                "Sinh viên được bảo lưu tối đa 4 học kỳ [1]. Xem https://phishing.example/login",
                question=q_text,
                extractive_answer=extractive,
                references=refs,
            )

    def test_h09_session_id_cap_pii_redaction_and_authoring_queue_accumulation(self):
        with self.assertRaises(ValueError):
            validate_session_id("s" * (MAX_SESSION_ID_LENGTH + 1))

        raw = (
            "Dạ em tên là nguyễn văn minh, sinh ngày 14/08/2006, mã sv 24/CNTT/0198, "
            "link fb https://facebook.com/nguyenvanminh.hp cho em hỏi hạn đóng học phí?"
        )
        scrubbed = redact_student_pii(raw)
        self.assertNotIn("nguyễn văn minh", scrubbed.lower())
        self.assertNotIn("14/08/2006", scrubbed)
        self.assertNotIn("24/CNTT/0198", scrubbed)
        self.assertNotIn("facebook.com/nguyenvanminh", scrubbed.lower())

        lib = KnowledgeLibrary()
        base_queue = lib.authoring_queue(ref_date="2026-12-16")
        first_qid = base_queue["items"][0]["question_id"]
        q_full = lib.authoring_queue(
            runtime_rows=[
                {"matched_question_id": first_qid, "runtime_hits": 3, "sanitized_question": "Biến thể 1"},
                {"matched_question_id": first_qid, "runtime_hits": 5, "sanitized_question": "Biến thể 2"},
            ],
            ref_date="2026-12-16",
        )
        matched_items = [it for it in q_full["items"] if it["question_id"] == first_qid]
        self.assertEqual(len(matched_items), 1)
        self.assertEqual(matched_items[0]["runtime_hits"], 8)
        q_paged = lib.authoring_queue(ref_date="2026-12-16", limit=5, offset=2)
        self.assertLessEqual(len(q_paged["items"]), 5)
        self.assertEqual(q_paged["offset"], 2)

    def test_ipv6_slash64_rate_limit_bucketing_and_ocr_pixel_bomb_rejection(self):
        self.assertEqual(
            rate_limit_key("2001:db8:abcd:1234::1"),
            rate_limit_key("2001:db8:abcd:1234::ffff"),
        )
        self.assertEqual(rate_limit_key("2001:db8:abcd:1234::1"), "2001:db8:abcd:1234::/64")
        self.assertEqual(rate_limit_key("::1"), "::1")
        self.assertEqual(rate_limit_key("198.51.100.7"), "198.51.100.7")

        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = DocumentRepository(Path(tmp_dir))
            fake_huge_image = SimpleNamespace(width=10_000, height=10_000)
            with self.assertRaisesRegex(DocumentError, "25 MP"):
                repo._ocr_pil_image(fake_huge_image)

    def test_chat_and_health_do_not_block_while_corpus_mutation_lock_is_held(self):
        import threading

        cfg = AppConfig(semantic_enabled=False)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _, searcher = build_index(cfg, return_searcher=True, index_path=tmp_path / "index.json")
            with patch("core.engine.SESSION_DB", tmp_path / "sessions.db"), patch(
                "core.engine.DOCS", tmp_path / "docs"
            ):
                engine = HocVuEngine(cfg, searcher)
                entered = threading.Event()
                release = threading.Event()

                def hold_mutation_lock():
                    with engine._corpus_lock:
                        entered.set()
                        release.wait(5)

                worker = threading.Thread(target=hold_mutation_lock)
                worker.start()
                try:
                    self.assertTrue(entered.wait(2))
                    # While a simulated slow OCR upload holds _corpus_lock, health & chat must still succeed immediately.
                    self.assertGreater(engine.health_document_count(), 0)
                    resp = engine.ask("Xin chào", "non-blocking-chat", record_session=False)
                    self.assertFalse(resp.refused)
                finally:
                    release.set()
                    worker.join(timeout=3)

    def test_m02_dynamic_scenario_numbers_penalty_guard_and_mock_free_index(self):
        # Penalty/warning rule must not invert numeric_verdict
        self.assertEqual(
            numeric_verdict(
                "GPA 3.0 có đủ điều kiện không bị cảnh báo không?",
                "Sinh viên bị cảnh báo học vụ khi điểm trung bình tích lũy dưới 2.0.",
            ),
            "",
        )
        # Dynamic attendance percentage extracted from uploaded text (20% instead of hardcoded 25%)
        gen = Generator(AppConfig(semantic_enabled=False))
        c_train = RankedChunk(
            chunk=Chunk(
                cid="c1", rid="REAL-1", reg_title="Quy chế thật", version="2026",
                valid_from="2026-09-01", valid_until=None, aid="Điều 4",
                art_heading="Điểm rèn luyện", clause_ids=["1"],
                text="Đánh giá ý thức học tập và chuyên cần tối đa 25 điểm.",
            ),
            score=0.9, bm25=5.0, vec=0.0,
        )
        c_att = RankedChunk(
            chunk=Chunk(
                cid="c2", rid="REAL-2", reg_title="Quy chế học vụ thật", version="2026",
                valid_from="2026-09-01", valid_until=None, aid="Điều 9",
                art_heading="Dự thi", clause_ids=["2"],
                text="Sinh viên vắng mặt quá 20% tổng số tiết của học phần sẽ bị cấm thi.",
            ),
            score=0.85, bm25=4.5, vec=0.0,
        )
        ans_pair = gen.generate_attendance_training_scenario([c_train, c_att], "Nghỉ 3 tiết có bị trừ ĐRL không?")
        self.assertIsNotNone(ans_pair)
        ans_text = ans_pair[0]
        self.assertIn("25 điểm", ans_text)
        self.assertIn("20%", ans_text)
        self.assertNotIn("25%", ans_text)

        # Default production config disables mock regulations and loads official HPU documents only
        cfg_default = AppConfig(semantic_enabled=False)
        self.assertFalse(cfg_default.include_mock_corpus)
        self.assertTrue(cfg_default.include_official_corpus)
        with tempfile.TemporaryDirectory() as tmp:
            stats_off, searcher_off = build_index(
                cfg_default,
                return_searcher=True,
                index_path=Path(tmp) / "official_only_index.json",
                uploaded_regulations=[],
                document_entries=[],
            )
            self.assertGreaterEqual(stats_off["documents"], 21)
            self.assertFalse(any(c.rid.startswith("QD-") for c in searcher_off.chunks))

        # Disabling both official and mock built-in corpora builds a 0-document index when no uploads exist
        cfg_empty = AppConfig(semantic_enabled=False, include_official_corpus=False, include_mock_corpus=False)
        with tempfile.TemporaryDirectory() as tmp:
            stats, searcher = build_index(
                cfg_empty,
                return_searcher=True,
                index_path=Path(tmp) / "no_mock_index.json",
                uploaded_regulations=[],
                document_entries=[],
            )
            self.assertEqual(stats["documents"], 0)
            self.assertEqual(len(searcher.chunks), 0)


class ApiSecurityHeadersAndAbuseProtectionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        root = Path(self.tmpdir.name)
        cfg = AppConfig(semantic_enabled=False, api_token="audit-admin-secret", rate_limit_per_minute=120)
        _, searcher = build_index(cfg, return_searcher=True, index_path=root / "index.json")
        with patch("core.engine.SESSION_DB", root / "sessions.db"), patch("core.engine.DOCS", root / "docs"):
            self.engine = HocVuEngine(cfg, searcher)

        for p in (
            patch.object(server, "get_engine", return_value=self.engine),
            patch.object(server, "request_limiter", SlidingWindowLimiter()),
            patch.object(server.config, "api_token", "audit-admin-secret"),
            patch.object(server.config, "rate_limit_per_minute", 120),
            patch.object(server, "requires_api_token", True),
            patch.object(server, "browser_auth_enabled", True),
            patch.object(server, "trusted_proxies", parse_trusted_proxies("10.0.0.0/24")),
        ):
            p.start()
            self.addCleanup(p.stop)

        self.untrusted_client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app, client=("198.51.100.42", 54321)),
            base_url="http://test",
        )
        self.addAsyncCleanup(self.untrusted_client.aclose)

    async def test_h04_h05_security_headers_untrusted_forwarded_proto_and_admin_bruteforce_limit(self):
        health = await self.untrusted_client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.headers.get("x-frame-options"), "DENY")
        self.assertEqual(health.headers.get("x-content-type-options"), "nosniff")
        self.assertIn("script-src 'self'", health.headers.get("content-security-policy", ""))
        self.assertNotIn("'unsafe-inline'", health.headers.get("content-security-policy", "").split("style-src")[0])

        # Untrusted peer spoofing X-Forwarded-Proto: https must NOT poison expected_origin or set HSTS on HTTP
        owner_hdr = {"Origin": "http://test", "X-HocVu-Owner": "a" * 64}
        ask_ok = await self.untrusted_client.post(
            "/api/ask",
            json={"question": "Xin chào", "session_id": "proto-test"},
            headers={**owner_hdr, "X-Forwarded-Proto": "https"},
        )
        self.assertEqual(ask_ok.status_code, 200, ask_ok.text)
        self.assertNotIn("strict-transport-security", ask_ok.headers)

        # Invalid ref_date rejected at API boundary with 422
        bad_date = await self.untrusted_client.post(
            "/api/ask",
            json={"question": "Điều kiện bảo lưu?", "session_id": "date-422", "ref_date": "2026-1-5"},
            headers=owner_hdr,
        )
        self.assertEqual(bad_date.status_code, 422)

        # Cross-site GET /api/tts is blocked with 403
        cross_tts = await self.untrusted_client.get(
            "/api/tts",
            params={"text": "Xin chào"},
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        self.assertEqual(cross_tts.status_code, 403)

        # Sanitized semantic_error on public endpoints
        self.engine.searcher.semantic_error = "RuntimeError: /var/data/models/secret_internal_path failed"
        overview = await self.untrusted_client.get("/api/system-overview")
        self.assertEqual(overview.status_code, 200)
        self.assertEqual(overview.json()["pipeline"]["semantic_error"], "unavailable")
        self.assertNotIn("/var/data", overview.text)

        # Global 256 KB body ceiling on public JSON routes rejects oversized payloads with HTTP 413
        oversized_json = b'{"question":"' + (b"a" * (server.MAX_JSON_BODY_BYTES + 1024)) + b'","session_id":"big"}'
        too_big = await self.untrusted_client.post(
            "/api/ask",
            content=oversized_json,
            headers={**owner_hdr, "Content-Type": "application/json"},
        )
        self.assertEqual(too_big.status_code, 413)

        # Admin brute-force throttled at 10 failures/min even though general rate_limit_per_minute is 120
        for _ in range(server.MAX_ADMIN_AUTH_FAILURES_PER_MINUTE):
            res = await self.untrusted_client.get("/api/documents", headers={"X-HocVu-Token": "wrong-guess"})
            self.assertEqual(res.status_code, 401)
        locked = await self.untrusted_client.get("/api/documents", headers={"X-HocVu-Token": "wrong-guess-11"})
        self.assertEqual(locked.status_code, 429)

    async def test_parallel_500_sample_qa_library_and_two_mode_llm_health_endpoint(self):
        import os
        from core.settings import DEFAULT_ADMIN_PASSWORD, load_config

        # Admin password MUST come strictly from server env (HV_API_TOKEN / HV_ADMIN_PASSWORD);
        # zero hardcoded default password in source code (fail-closed when unset).
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(DEFAULT_ADMIN_PASSWORD, "")
            self.assertEqual(load_config().api_token, "")
        with patch.dict(os.environ, {"HV_API_TOKEN": ""}, clear=True):
            self.assertEqual(load_config().api_token, "")
        with patch.dict(os.environ, {"HV_API_TOKEN": "rotated-prod-secret"}, clear=True):
            self.assertEqual(load_config().api_token, "rotated-prod-secret")
        with patch.dict(os.environ, {"HV_ADMIN_PASSWORD": "alias-prod-secret"}, clear=True):
            self.assertEqual(load_config().api_token, "alias-prod-secret")

        health = await self.untrusted_client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        hdata = health.json()
        self.assertEqual(hdata["sample_qa_count"], 500)
        self.assertIn("api", hdata["llm_modes"]["modes"])
        self.assertIn("local_qwen", hdata["llm_modes"]["modes"])

        qa_res = await self.untrusted_client.get("/api/knowledge/qa-library", params={"page": 1, "page_size": 10})
        self.assertEqual(qa_res.status_code, 200)
        qdata = qa_res.json()
        self.assertEqual(qdata["summary"]["total_questions"], 500)
        self.assertEqual(len(qdata["items"]), 10)
        self.assertTrue(all(it["sample_answer"] for it in qdata["items"]))

        # Filtering by origin & query works and stays read-only public
        filtered = await self.untrusted_client.get(
            "/api/knowledge/qa-library",
            params={"origin": "verified_tier_b", "q": "học phí"},
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(it["answer_origin"] == "verified_tier_b" for it in filtered.json()["items"]))


if __name__ == "__main__":
    unittest.main()
