"""All settings, read once from the environment (and the .env file in the repo root)."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Limits:
    """Provider limits. 0 means "no limit"."""

    requests_per_minute: int = 10
    tokens_per_minute: int = 8_000
    requests_per_day: int = 100
    tokens_per_day: int = 200_000


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8002
    data_dir: Path = ROOT / "data"
    frontend_dir: Path = ROOT / "frontend" / "dist"
    provider: str = "fake"  # "fake" or "openai_compatible"
    sample_data: bool = False
    llm_base_url: str = ""
    llm_api_key: str = field(default="", repr=False)  # never printed in logs
    llm_model: str = ""
    llm_reasoning_effort: str = ""
    limits: Limits = Limits()
    max_request_tokens: int = 7_000

    @property
    def mode(self) -> str:
        """sample, fake or real. Each mode has its own database, so they never mix."""
        if self.sample_data:
            return "sample"
        return "fake" if self.provider == "fake" else "real"

    @property
    def db_path(self) -> Path:
        return self.data_dir / {
            "sample": "sample.db",
            "fake": "practice-fake-ai.db",
            "real": "defend-it.db",
        }[self.mode]


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    try:
        return int(raw) if raw else default
    except ValueError:
        raise SystemExit(f"{name} must be a whole number, but it is {raw!r}.")


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env")
    env = os.environ.get
    provider = (env("LLM_PROVIDER") or "fake").strip()
    if provider not in ("fake", "openai_compatible"):
        raise SystemExit("LLM_PROVIDER must be 'fake' or 'openai_compatible'.")
    settings = Settings(
        host=env("HOST") or "127.0.0.1",
        port=_int("PORT", 8002),
        data_dir=Path(env("DATA_DIR") or ROOT / "data"),
        provider=provider,
        sample_data=(env("SAMPLE_DATA") or "") == "1",
        llm_base_url=(env("LLM_BASE_URL") or "").strip(),
        llm_api_key=(env("LLM_API_KEY") or "").strip(),
        llm_model=(env("LLM_MODEL") or "").strip(),
        llm_reasoning_effort=(env("LLM_REASONING_EFFORT") or "").strip(),
        limits=Limits(
            _int("LLM_REQUESTS_PER_MINUTE", 10),
            _int("LLM_TOKENS_PER_MINUTE", 8_000),
            _int("LLM_REQUESTS_PER_DAY", 100),
            _int("LLM_TOKENS_PER_DAY", 200_000),
        ),
        max_request_tokens=_int("LLM_MAX_REQUEST_TOKENS", 7_000),
    )
    if settings.mode == "real" and not (settings.llm_base_url and settings.llm_model):
        raise SystemExit("LLM_BASE_URL and LLM_MODEL are needed when LLM_PROVIDER=openai_compatible.")
    return settings
