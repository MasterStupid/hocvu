"""Cấu hình hệ thống HocVu AI — type-safe, env-driven.

Mọi tham số đều có giá trị mặc định offline. Override bằng biến môi trường
hoặc file .env. Không cần bất kỳ thư viện bên thứ ba nào.
"""

from __future__ import annotations

import os
import math
from dataclasses import dataclass, field
from pathlib import Path


# ── Đường dẫn ────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv(path: Path) -> None:
    """Load simple KEY=value local settings without a third-party dependency.

    Existing process variables always win, so host-managed secrets take
    precedence while local `.env` remains convenient.
    """
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip()
        if name and (value[:1] == value[-1:] and value[:1] in {"'", '"'}):
            value = value[1:-1]
        if name:
            os.environ.setdefault(name, value)


_load_dotenv(ROOT / ".env")
# Keep runtime state outside the source tree when the app is deployed.  Local
# development keeps the original ``./data`` layout; a hosted service can set
# HV_DATA_DIR to its persistent-volume mount (for example ``/var/data``).
DATA = Path(os.environ.get("HV_DATA_DIR", str(ROOT / "data"))).expanduser().resolve()
RAW  = DATA / "raw"
IDX  = DATA / "index"
AUD  = DATA / "audio"
DOCS = DATA / "documents"
MODELS = DATA / "models"
UI   = Path(os.environ.get("HV_UI_DIR", str(ROOT / "ui"))).expanduser().resolve()

CORPUS_JSON = RAW / "corpus.json"
CORPUS_MD   = RAW / "corpus.md"
QA_JSON     = RAW / "qa_testset.json"
INDEX_JSON  = IDX / "index.json"
SESSION_DB  = DATA / "sessions.db"
SERVER_META = DATA / "server.json"
EVAL_JSON   = DATA / "eval_result.json"
EVAL_CSV    = DATA / "eval_result.csv"


def _e(name: str, fallback: str) -> str:
    v = os.environ.get(name)
    return fallback if v is None or v == "" else v


def _i(name: str, fallback: int) -> int:
    try:
        return int(_e(name, str(fallback)))
    except ValueError as exc:
        raise ValueError(f"{name} phải là số nguyên hợp lệ.") from exc


def _f(name: str, fallback: float) -> float:
    try:
        value = float(_e(name, str(fallback)))
    except ValueError as exc:
        raise ValueError(f"{name} phải là số thực hợp lệ.") from exc
    if not math.isfinite(value):
        raise ValueError(f"{name} phải là số hữu hạn.")
    return value


def _b(name: str, fallback: bool) -> bool:
    value = _e(name, str(fallback)).strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} phải là true/false (hoặc 1/0).")


# No hardcoded default admin password in source code: admin token MUST be supplied via
# server environment variable HV_API_TOKEN (or HV_ADMIN_PASSWORD). Unset = fail-closed.
DEFAULT_ADMIN_PASSWORD = ""

def clean_api_key(value: str | None) -> str:
    """Treat old example values as unconfigured without assuming a key format."""
    value = (value or "").strip()
    if value.lower() in {"your-api-key-here", "your-gemini-api-key-here"}:
        return ""
    return value


@dataclass(frozen=False)
class AppConfig:
    """Tham số toàn hệ thống — ghi đè bằng env var khi cần."""

    # ── Retrieval ───────────────────────────────
    top_k: int = 5
    bm25_pool: int = 15          # BM25 recall pool
    vec_pool: int = 15           # vector recall pool
    bm25_weight: float = 0.10   # lexical tie-breaker; semantic retrieval leads
    embed_dim: int = 384          # E5-Small native dimension (384); SimHash/OpenAI fallback configurable
    embedding_model: str = "intfloat/multilingual-e5-small"
    semantic_enabled: bool = True

    # ── Chunking ────────────────────────────────
    max_chunk_chars: int = 800
    overlap_sents: int = 1

    # ── Generation ──────────────────────────────
    confidence_floor: float = 0.28
    semantic_floor: float = 0.20
    lexical_coverage_floor: float = 0.50
    max_units: int = 2

    # ── Session / Dialogue ──────────────────────
    max_history: int = 8

    # ── Backends ────────────────────────────────
    # Supported values:
    #   - local        : tắt LLM (chỉ trích xuất tất định, mặc định an toàn)
    #   - api          : Cách 1 — gọi API LLM từ xa (tự chọn Gemini / OpenAI / OpenAI-compatible)
    #   - local_qwen   : Cách 2 — chạy model Qwen cục bộ (Ollama qwen2.5:3b hoặc Python transformers Qwen2.5-1.5B-Instruct)
    #   - Legacy aliases: gemini | openai | openai_compat | ollama | qwen | transformers
    llm_backend: str = "local"

    # ── Cách 1: API LLM (Gemini / OpenAI / OpenAI-compatible) ──
    api_provider: str = "auto"      # auto | gemini | openai | openai_compat
    api_llm_key: str = ""           # Khóa API dùng chung cho mọi cổng tương thích OpenAI (/chat/completions)
    api_llm_url: str = ""           # Ví dụ: https://api.groq.com/openai/v1 | https://api.deepseek.com/v1 | https://openrouter.ai/api/v1
    api_llm_model: str = ""         # Ví dụ: qwen-plus | deepseek-chat | llama-3.3-70b-versatile

    # ── OpenAI (Cách 1 — provider=openai) ───────
    openai_key: str = ""
    openai_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    openai_embed: str = "text-embedding-3-small"

    # ── Gemini (Cách 1 — provider=gemini) ───────
    gemini_key: str = ""
    gemini_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_model: str = "gemini-3.1-flash-lite"

    # ── Cách 2: Local Qwen (Ollama hoặc Python transformers) ──
    local_llm_engine: str = "auto"  # auto | ollama | transformers
    local_qwen_model: str = "Qwen/Qwen2.5-1.5B-Instruct"
    local_qwen_allow_download: bool = False
    local_qwen_max_tokens: int = 320
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"

    # ── API access ─────────────────────────────
    api_token: str = ""
    rate_limit_per_minute: int = 120

    # ── Corpus & Misc ──────────────────────────
    include_official_corpus: bool = True
    include_mock_corpus: bool = False
    seed: int = 20262027

    extra: dict = field(default_factory=dict)

    # ── Helpers ─────────────────────────────────
    def summary(self) -> dict:
        """Tóm tắt config (an toàn, không lộ key)."""
        return {
            "top_k": self.top_k,
            "bm25_weight": self.bm25_weight,
            "embed_dim": self.embed_dim,
            "embedding_model": self.embedding_model,
            "semantic_enabled": self.semantic_enabled,
            "confidence_floor": self.confidence_floor,
            "semantic_floor": self.semantic_floor,
            "lexical_coverage_floor": self.lexical_coverage_floor,
            "llm": self.llm_backend,
            "api_provider": self.api_provider,
            "local_llm_engine": self.local_llm_engine,
            "local_qwen_model": self.local_qwen_model,
            "ollama_model": self.ollama_model,
            "include_official_corpus": self.include_official_corpus,
            "include_mock_corpus": self.include_mock_corpus,
            "rate_limit_per_minute": self.rate_limit_per_minute,
        }


def load_config() -> AppConfig:
    """Nạp cấu hình từ env → fallback mặc định."""
    config = AppConfig(
        top_k=_i("HV_TOP_K", 5),
        bm25_pool=_i("HV_BM25_POOL", 15),
        vec_pool=_i("HV_VEC_POOL", 15),
        bm25_weight=_f("HV_BM25_WEIGHT", 0.10),
        embed_dim=_i("HV_EMBED_DIM", 384),
        embedding_model=_e("HV_EMBEDDING_MODEL", "intfloat/multilingual-e5-small"),
        semantic_enabled=_b("HV_SEMANTIC", True),
        max_chunk_chars=_i("HV_MAX_CHUNK_CHARS", 800),
        overlap_sents=_i("HV_OVERLAP_SENTS", 1),
        confidence_floor=_f("HV_CONFIDENCE_FLOOR", 0.28),
        semantic_floor=_f("HV_SEMANTIC_FLOOR", 0.20),
        lexical_coverage_floor=_f("HV_LEXICAL_COVERAGE_FLOOR", 0.50),
        max_units=_i("HV_MAX_UNITS", 2),
        max_history=_i("HV_MAX_HISTORY", 8),
        llm_backend=_e("HV_LLM", "local").strip().lower(),
        api_provider=_e("HV_API_PROVIDER", "auto").strip().lower(),
        api_llm_key=clean_api_key(_e("LLM_API_KEY", "")),
        api_llm_url=_e("LLM_API_BASE_URL", "").strip(),
        api_llm_model=_e("LLM_API_MODEL", "").strip(),
        local_llm_engine=_e("HV_LOCAL_LLM_ENGINE", "auto").strip().lower(),
        local_qwen_model=_e("HV_LOCAL_QWEN_MODEL", "Qwen/Qwen2.5-1.5B-Instruct").strip(),
        local_qwen_allow_download=_b("HV_LOCAL_QWEN_ALLOW_DOWNLOAD", False),
        local_qwen_max_tokens=_i("HV_LOCAL_QWEN_MAX_TOKENS", 320),
        ollama_url=_e("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        ollama_model=_e("OLLAMA_MODEL", "qwen2.5:3b"),
        openai_key=clean_api_key(_e("OPENAI_API_KEY", "")),
        openai_url=_e("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        openai_model=_e("OPENAI_MODEL", "gpt-4o-mini"),
        openai_embed=_e("OPENAI_EMBED_MODEL", "text-embedding-3-small"),
        gemini_key=clean_api_key(_e("GEMINI_API_KEY", "")),
        gemini_url=_e("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"),
        gemini_model=_e("GEMINI_MODEL", "gemini-3.1-flash-lite"),
        api_token=(
            os.environ.get("HV_API_TOKEN")
            if os.environ.get("HV_API_TOKEN") is not None
            else os.environ.get("HV_ADMIN_PASSWORD", "")
        ).strip(),
        rate_limit_per_minute=_i("HV_RATE_LIMIT_PER_MINUTE", 120),
        include_official_corpus=_b("HV_INCLUDE_OFFICIAL_CORPUS", True),
        include_mock_corpus=_b("HV_INCLUDE_MOCK_CORPUS", False),
        seed=_i("HV_SEED", 20262027),
    )
    for name in ("top_k", "bm25_pool", "vec_pool", "embed_dim", "max_chunk_chars", "max_units", "max_history", "rate_limit_per_minute", "local_qwen_max_tokens"):
        if getattr(config, name) <= 0:
            raise ValueError(f"{name} phải lớn hơn 0.")
    if config.overlap_sents < 0:
        raise ValueError("overlap_sents phải lớn hơn hoặc bằng 0.")
    for name in ("bm25_weight", "confidence_floor", "semantic_floor", "lexical_coverage_floor"):
        if not 0 <= getattr(config, name) <= 1:
            raise ValueError(f"{name} phải nằm trong khoảng 0 đến 1.")
    return config


def ensure_dirs() -> None:
    """Tạo sẵn thư mục cần thiết."""
    for d in (DATA, RAW, IDX, AUD, DOCS, MODELS):
        d.mkdir(parents=True, exist_ok=True)
