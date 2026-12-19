"""Runtime configuration for the compliance auditor.

The application is intentionally demo-first: ``MOCK_MODE=true`` requires no
credentials.  Setting it to ``false`` switches both agent implementations to
their live LLM paths.  SubQ is the primary provider; an OpenAI key is supported
as an explicit development fallback.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
CORPUS_DIR = BACKEND_DIR / "data" / "corpus"
GOLDEN_DATASET_PATH = BACKEND_DIR / "app" / "evals" / "golden_dataset.json"

# Load a local .env without overwriting variables supplied by the shell.
load_dotenv(BACKEND_DIR / ".env", override=False)
load_dotenv(PROJECT_DIR / ".env", override=False)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return float(raw)


def _env_optional_float(name: str) -> float | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return None
    return float(raw)


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


def _env_list(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(slots=True)
class Settings:
    app_name: str = "Board-Ready Compliance & Contradiction Auditor"
    mock_mode: bool = field(default_factory=lambda: _env_bool("MOCK_MODE", True))

    subq_api_key: str = field(default_factory=lambda: os.getenv("SUBQ_API_KEY", "").strip())
    subq_base_url: str = field(
        default_factory=lambda: os.getenv("SUBQ_BASE_URL", "https://api.subq.ai/v1").rstrip("/")
    )
    subq_model: str = field(
        default_factory=lambda: os.getenv("SUBQ_MODEL", "subq-savant-1.4")
    )

    openai_api_key: str = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip()
    )
    openai_base_url: str = field(
        default_factory=lambda: os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    )
    openai_fallback_model: str = field(
        default_factory=lambda: os.getenv("OPENAI_FALLBACK_MODEL", "gpt-4.1-mini")
    )

    # SubQ pricing is intentionally expressed in dollars per one million tokens.
    input_cost_per_million: float = field(
        default_factory=lambda: _env_float("SUBQ_INPUT_COST_PER_MILLION", 0.10)
    )
    cached_input_cost_per_million: float = field(
        default_factory=lambda: _env_float("SUBQ_CACHED_INPUT_COST_PER_MILLION", 0.01)
    )
    output_cost_per_million: float = field(
        default_factory=lambda: _env_float("SUBQ_OUTPUT_COST_PER_MILLION", 0.40)
    )

    prompt_cache_enabled: bool = field(
        default_factory=lambda: _env_bool("SUBQ_PROMPT_CACHE", True)
    )
    request_timeout_seconds: int = field(
        default_factory=lambda: _env_int("LLM_REQUEST_TIMEOUT_SECONDS", 240)
    )
    max_output_tokens: int = field(
        default_factory=lambda: _env_int("LLM_MAX_OUTPUT_TOKENS", 12000)
    )
    max_retries: int = field(default_factory=lambda: _env_int("LLM_MAX_RETRIES", 0))
    # Omitted from requests when unset so each provider can apply its own
    # default. Some SubQ models reject any temperature other than 1.
    llm_temperature: float | None = field(
        default_factory=lambda: _env_optional_float("LLM_TEMPERATURE")
    )
    rag_top_k: int = field(default_factory=lambda: _env_int("RAG_TOP_K", 4))
    rag_chunk_chars: int = field(default_factory=lambda: _env_int("RAG_CHUNK_CHARS", 900))

    cors_origins: list[str] = field(
        default_factory=lambda: _env_list(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
    )

    corpus_dir: Path = field(default_factory=lambda: CORPUS_DIR)
    golden_dataset_path: Path = field(default_factory=lambda: GOLDEN_DATASET_PATH)

    @property
    def using_openai_fallback(self) -> bool:
        return not self.subq_api_key and bool(self.openai_api_key)

    @property
    def active_api_key(self) -> str:
        return self.subq_api_key or self.openai_api_key

    @property
    def active_base_url(self) -> str:
        if self.subq_api_key:
            return self.subq_base_url
        return self.openai_base_url

    @property
    def active_model(self) -> str:
        if self.mock_mode or self.subq_api_key:
            return self.subq_model
        return self.openai_fallback_model

    @property
    def mode_label(self) -> str:
        if self.mock_mode:
            return "DEMO / MOCK"
        if self.using_openai_fallback:
            return "LIVE FALLBACK"
        return "LIVE SUBQ"

    @property
    def provider_label(self) -> str:
        if self.mock_mode:
            return "Deterministic demo fixtures"
        if self.using_openai_fallback:
            return "OpenAI-compatible fallback"
        return "SubQ Savant via OpenAI-compatible API"

    def require_live_credentials(self) -> None:
        if self.mock_mode:
            return
        if not self.active_api_key:
            raise RuntimeError(
                "MOCK_MODE=false requires SUBQ_API_KEY (preferred) or OPENAI_API_KEY. "
                "Copy backend/.env.example to backend/.env and add a key, or set MOCK_MODE=true."
            )

    def estimate_cost(
        self,
        input_tokens: int,
        cached_input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Estimate USD cost, charging cached prompt tokens at the cache rate."""
        cached = max(0, min(cached_input_tokens, input_tokens))
        uncached = max(0, input_tokens - cached)
        return (
            (uncached / 1_000_000) * self.input_cost_per_million
            + (cached / 1_000_000) * self.cached_input_cost_per_million
            + (output_tokens / 1_000_000) * self.output_cost_per_million
        )


settings = Settings()
