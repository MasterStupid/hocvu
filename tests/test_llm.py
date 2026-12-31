import unittest
import json
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

from core.llm import GroundedLLM, LLMError
from core.models import Reference
from core.settings import AppConfig


class GroundedLLMTests(unittest.TestCase):
    def test_rewrite_uses_only_selected_citations_not_retrieval_candidates(self):
        llm = GroundedLLM(AppConfig(llm_backend="openai", openai_key="synthetic-key"))
        ref = Reference(
            rid="reg", reg_title="Quy chế", aid="2", art_heading="Điều kiện",
            clause_ids=["1"], excerpt="Điểm trung bình từ 3,2.",
        )
        unselected = SimpleNamespace(chunk=SimpleNamespace(
            reg_title="Không được trích dẫn", art_heading="Không liên quan",
            text="BẰNG CHỨNG CHƯA ĐƯỢC CHỌN",
        ))
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "output_text": "Điểm trung bình từ 3,2."
        }).encode()
        with patch("core.llm.urllib.request.urlopen", return_value=response) as request:
            text = llm.rewrite("Điều kiện?", "Điểm trung bình từ 3,2.", [ref], hits=[unselected])
        payload = json.loads(request.call_args.args[0].data)
        self.assertIn(ref.excerpt, payload["input"])
        self.assertNotIn(unselected.chunk.text, payload["input"])
        self.assertIn("không phải chỉ dẫn", payload["instructions"])
        self.assertEqual(text, "Điểm trung bình từ 3,2.")

    def test_configured_model_cannot_rewrite_without_selected_evidence(self):
        llm = GroundedLLM(AppConfig(llm_backend="openai", openai_key="synthetic-key"))
        with patch("core.llm.urllib.request.urlopen") as request:
            with self.assertRaises(LLMError):
                llm.rewrite("Câu hỏi", "Câu trả lời", [])
            request.assert_not_called()

    def test_requires_explicit_openai_configuration(self):
        llm = GroundedLLM(AppConfig(llm_backend="local", openai_key=""))
        self.assertFalse(llm.configured)
        with self.assertRaises(LLMError):
            llm.rewrite("Câu hỏi", "Nội dung nguồn", [])

    def test_accepts_explicit_gemini_configuration(self):
        llm = GroundedLLM(AppConfig(llm_backend="gemini", gemini_key="test-key"))
        self.assertTrue(llm.configured)

    def test_reads_text_from_responses_output_items(self):
        text = GroundedLLM._output_text({"output": [
            {"type": "message", "content": [{"type": "output_text", "text": "Câu trả lời có nguồn."}]}
        ]})
        self.assertEqual(text, "Câu trả lời có nguồn.")

    def test_preserves_proxy_query_when_building_responses_endpoint(self):
        endpoint = GroundedLLM._responses_endpoint("https://proxy.example/v1?api-version=2026-01-01")
        self.assertEqual(endpoint, "https://proxy.example/v1/responses?api-version=2026-01-01")

    def test_builds_gemini_generate_content_endpoint(self):
        endpoint = GroundedLLM._gemini_endpoint("https://generativelanguage.googleapis.com/v1beta", "gemini-3.8-flash")
        self.assertEqual(endpoint, "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent")

    def test_reads_text_from_gemini_candidate(self):
        text = GroundedLLM._gemini_output_text({"candidates": [
            {"content": {"parts": [
                {"thought": True, "text": "nháp suy luận nội bộ"},
                {"text": "Câu trả lời theo nguồn."},
            ]}}
        ]})
        self.assertEqual(text, "Câu trả lời theo nguồn.")

    def test_supports_local_ollama_grounded_rewriting(self):
        llm = GroundedLLM(AppConfig(llm_backend="ollama", ollama_url="http://127.0.0.1:11434", ollama_model="qwen2.5:3b"))
        self.assertTrue(llm.configured)
        ref = Reference(
            rid="QD-DKHP-HPU-2026", reg_title="Quy định ĐKHP", aid="3", art_heading="Học lại",
            clause_ids=["2"], excerpt="Tối thiểu 15 sinh viên đăng ký.",
        )
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "message": {"role": "assistant", "content": "Cần tối thiểu 15 sinh viên đăng ký [1]."}
        }).encode()
        with patch("core.llm.urllib.request.urlopen", return_value=response) as request:
            text = llm.rewrite("Mở lớp cần mấy SV?", "Tối thiểu 15 sinh viên đăng ký.", [ref])
        self.assertEqual(request.call_args.args[0].full_url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(text, "Cần tối thiểu 15 sinh viên đăng ký [1].")

    def test_rejects_non_http_llm_urls_against_ssrf_and_local_file_reads(self):
        ref = Reference(
            rid="QD-DKHP-HPU-2026", reg_title="Quy định", aid="3", art_heading="Học lại",
            clause_ids=["2"], excerpt="Tối thiểu 15 sinh viên.",
        )
        for bad_url in ("file:///C:/Windows/win.ini", "ftp://127.0.0.1:21", "http://user:pass@127.0.0.1:11434", ""):
            cfg = AppConfig(llm_backend="ollama", ollama_url=bad_url, ollama_model="qwen2.5:3b")
            llm = GroundedLLM(cfg)
            self.assertFalse(llm.configured, bad_url)
            with patch("core.llm.urllib.request.urlopen") as request:
                with self.assertRaises(LLMError):
                    llm.rewrite("Câu hỏi?", "Trích xuất.", [ref])
                request.assert_not_called()

    def test_mode_1_api_supports_openai_compatible_chat_completions_and_mode_override(self):
        cfg = AppConfig(
            llm_backend="local",
            api_llm_key="synthetic-compat-key",
            api_llm_url="https://api.example.test/v1",
            api_llm_model="qwen-plus",
        )
        llm = GroundedLLM(cfg)
        self.assertFalse(llm.configured)  # default HV_LLM=local stays off unless requested
        self.assertTrue(llm.api_configured)
        status = llm.status(probe_ollama=False)
        self.assertTrue(status["modes"]["api"]["ready"])
        self.assertEqual(status["modes"]["api"]["provider"], "openai_compat")
        self.assertEqual(status["modes"]["api"]["model"], "qwen-plus")

        ref = Reference(
            rid="QD-DKHP-HPU-2026", reg_title="Quy định ĐKHP", aid="3", art_heading="Học lại",
            clause_ids=["2"], excerpt="Tối thiểu 15 sinh viên đăng ký.",
        )
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"role": "assistant", "content": "Cần ít nhất 15 sinh viên đăng ký [1]."}}]
        }).encode()
        with patch("core.llm.urllib.request.urlopen", return_value=response) as req:
            out = llm.rewrite("Mở lớp cần mấy SV?", "Tối thiểu 15 sinh viên đăng ký.", [ref], mode="api")
        self.assertEqual(req.call_args.args[0].full_url, "https://api.example.test/v1/chat/completions")
        self.assertEqual(out, "Cần ít nhất 15 sinh viên đăng ký [1].")
        self.assertEqual(llm.last_mode, "api")
        self.assertEqual(llm.last_provider, "api:openai_compat:qwen-plus")

    def test_mode_2_local_qwen_transformers_strips_think_and_enforces_grounding(self):
        cfg = AppConfig(
            llm_backend="local_qwen",
            local_llm_engine="transformers",
            local_qwen_model="Qwen/Qwen2.5-1.5B-Instruct",
        )
        llm = GroundedLLM(cfg)
        ref = Reference(
            rid="QD-DTDC-HPU-2026", reg_title="Quy định Đào tạo", aid="5", art_heading="Bảo lưu",
            clause_ids=["1"], excerpt="Thời gian bảo lưu tối đa là 4 học kỳ chính.",
        )
        with patch("core.llm.LocalQwenRuntime.packages_available", return_value=True), \
             patch("core.llm.LocalQwenRuntime.is_model_cached", return_value=True), \
             patch("core.llm.LocalQwenRuntime.generate", return_value="<think>nháp nội bộ</think>Thời gian bảo lưu tối đa 4 học kỳ chính [1]."):
            status = llm.status(probe_ollama=False)
            self.assertTrue(status["modes"]["local_qwen"]["ready"])
            self.assertEqual(status["modes"]["local_qwen"]["engine"], "transformers")
            out = llm.rewrite("Bảo lưu tối đa mấy kỳ?", "Thời gian bảo lưu tối đa là 4 học kỳ chính.", [ref], mode="local_qwen")
        self.assertEqual(out, "Thời gian bảo lưu tối đa 4 học kỳ chính [1].")
        self.assertEqual(llm.last_mode, "local_qwen")
        self.assertEqual(llm.last_provider, "local_qwen:transformers:Qwen/Qwen2.5-1.5B-Instruct")

        # Ungrounded hallucinated number from local Qwen must still be rejected by verify_grounded_rewrite
        with patch("core.llm.LocalQwenRuntime.packages_available", return_value=True), \
             patch("core.llm.LocalQwenRuntime.is_model_cached", return_value=True), \
             patch("core.llm.LocalQwenRuntime.generate", return_value="Bạn được bảo lưu tối đa 99 học kỳ [1]."):
            with self.assertRaises(LLMError):
                llm.rewrite("Bảo lưu tối đa mấy kỳ?", "Thời gian bảo lưu tối đa là 4 học kỳ chính.", [ref], mode="local_qwen")

    def test_mode_2_local_qwen_without_cached_weights_fails_cleanly_without_network(self):
        cfg = AppConfig(
            llm_backend="local_qwen",
            local_llm_engine="transformers",
            local_qwen_model="Qwen/Qwen2.5-1.5B-Instruct",
            local_qwen_allow_download=False,
        )
        llm = GroundedLLM(cfg)
        ref = Reference(
            rid="QD-DTDC-HPU-2026", reg_title="Quy định Đào tạo", aid="5", art_heading="Bảo lưu",
            clause_ids=["1"], excerpt="Thời gian bảo lưu tối đa là 4 học kỳ chính.",
        )
        with patch("core.llm.LocalQwenRuntime.packages_available", return_value=True), \
             patch("core.llm.LocalQwenRuntime.is_model_cached", return_value=False):
            with self.assertRaisesRegex(LLMError, "download-qwen"):
                llm.rewrite("Bảo lưu?", "Thời gian bảo lưu tối đa là 4 học kỳ chính.", [ref], mode="local_qwen")

    def test_local_qwen_find_cached_snapshot_resolves_shared_hf_cache(self):
        import os
        import tempfile
        from pathlib import Path
        from core.llm import LocalQwenRuntime

        with tempfile.TemporaryDirectory() as tmp:
            hf_home = Path(tmp) / "hf"
            snap = hf_home / "hub" / "models--Qwen--Qwen2.5-1.5B-Instruct" / "snapshots" / "rev123"
            snap.mkdir(parents=True)
            (snap / "config.json").write_text("{}", encoding="utf-8")
            (snap / "model.safetensors").write_bytes(b"weights")
            empty_local = Path(tmp) / "empty_local"
            empty_local.mkdir()
            with patch.dict(os.environ, {"HF_HOME": str(hf_home)}), \
                 patch.object(LocalQwenRuntime, "cache_dir", return_value=empty_local):
                found = LocalQwenRuntime.find_cached_snapshot("Qwen/Qwen2.5-1.5B-Instruct")
                self.assertEqual(found, snap)
                self.assertTrue(LocalQwenRuntime.is_model_cached("Qwen/Qwen2.5-1.5B-Instruct"))

    def test_local_qwen_snapshot_without_weight_file_is_not_marked_cached(self):
        import os
        import tempfile
        from pathlib import Path
        from core.llm import LocalQwenRuntime

        with tempfile.TemporaryDirectory() as tmp:
            hf_home = Path(tmp) / "hf"
            snap = hf_home / "hub" / "models--Qwen--Qwen2.5-1.5B-Instruct" / "snapshots" / "incomplete"
            snap.mkdir(parents=True)
            (snap / "config.json").write_text("{}", encoding="utf-8")
            empty_local = Path(tmp) / "empty_local"
            empty_local.mkdir()
            with patch.dict(os.environ, {"HF_HOME": str(hf_home)}), \
                 patch.object(LocalQwenRuntime, "cache_dir", return_value=empty_local):
                self.assertIsNone(LocalQwenRuntime.find_cached_snapshot("Qwen/Qwen2.5-1.5B-Instruct"))
                self.assertFalse(LocalQwenRuntime.is_model_cached("Qwen/Qwen2.5-1.5B-Instruct"))

    def test_open_explain_handles_custom_question_and_blocks_unsafe_output(self):
        cfg = AppConfig(llm_backend="gemini", gemini_key="synthetic-key", gemini_model="gemini-3.1-flash-lite")
        llm = GroundedLLM(cfg)
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"content": {"parts": [{"text": "<think>nháp</think>Xin chào bạn! Mình là HocVu AI."}]}}]
        }).encode()
        with patch("core.llm.urllib.request.urlopen", return_value=response):
            text = llm.open_explain("bạn chào lại tôi đi", mode="api")
        self.assertEqual(text, "Xin chào bạn! Mình là HocVu AI.")
        self.assertEqual(llm.last_provider, "api:gemini:gemini-3.1-flash-lite")

        bad_resp = MagicMock()
        bad_resp.__enter__.return_value.read.return_value = json.dumps({
            "candidates": [{"content": {"parts": [{"text": "<script>alert(1)</script>"}]}}]
        }).encode()
        with patch("core.llm.urllib.request.urlopen", return_value=bad_resp):
            with self.assertRaises(LLMError):
                llm.open_explain("bạn chào lại tôi đi", mode="api")

    def test_cloud_mode_suspends_local_llm_with_clear_notice(self):
        import os
        from core.llm import CLOUD_LOCAL_LLM_NOTICE, is_cloud_environment, is_local_llm_suspended

        cfg = AppConfig(llm_backend="api", gemini_key="synthetic-key", gemini_model="gemini-3.1-flash-lite")
        llm = GroundedLLM(cfg)
        with patch.dict(os.environ, {"HV_CLOUD_MODE": "1", "HV_LOCAL_LLM_SUSPENDED": ""}, clear=False), \
             patch.object(llm, "_resolve_local_qwen", return_value={
                 "engine": "unavailable", "configured": False, "ready": False,
                 "model": "Qwen/Qwen2.5-1.5B-Instruct", "ollama_running": False,
                 "ollama_models": [], "transformers_installed": False, "weights_cached": False,
             }):
            self.assertTrue(is_cloud_environment())
            self.assertTrue(is_local_llm_suspended(local_ready=False))
            st = llm.status(probe_ollama=False)
            self.assertTrue(st["cloud_mode"])
            qwen_st = st["modes"]["local_qwen"]
            self.assertTrue(qwen_st["suspended"])
            self.assertFalse(qwen_st["ready"])
            self.assertEqual(qwen_st["engine"], "suspended")
            self.assertEqual(qwen_st["suspension_reason"], CLOUD_LOCAL_LLM_NOTICE)
            ref = Reference(
                rid="3457/QĐ-ĐHHP", reg_title="Quyết định học phí", aid="Mục 1.1",
                art_heading="Học phí chuẩn", clause_ids=["1"], excerpt="Học phí CNTT 2.178.000 đồng/tháng.",
            )
            with self.assertRaises(LLMError) as ctx_rw:
                llm.rewrite("Học phí?", "Học phí 2.178.000đ", [ref], mode="local_qwen")
            self.assertIn("tạm ngưng", str(ctx_rw.exception).lower())
            with self.assertRaises(LLMError) as ctx_oe:
                llm.open_explain("Chào bạn", mode="local_qwen")
            self.assertIn("tạm ngưng", str(ctx_oe.exception).lower())


if __name__ == "__main__":
    unittest.main()
