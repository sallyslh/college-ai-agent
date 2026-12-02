"""
Loads settings from .env: DB connection, OpenAI API key, LLM provider/model.
Every other module should import `settings` from here instead of reading
os.environ directly, so there's exactly one place that knows where
configuration comes from.
"""

from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
import os

# backend/.env, regardless of where the app is actually run from
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH)


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str

    openai_api_key: str

    llm_provider: str
    llm_model: str

    admin_password: str

    # Self-hosted STT (faster-whisper, MIT-licensed -- runs the open Whisper
    # weights locally, no per-request API cost and no commercial-use
    # licensing restriction). "cpu"/"int8" works anywhere for local dev;
    # set WHISPER_DEVICE=cuda and WHISPER_COMPUTE_TYPE=float16 on real GPU
    # hardware for production speed.
    whisper_model_size: str
    whisper_device: str
    whisper_compute_type: str

    # Optional. Base URL of the standalone Arabic code-switching STT
    # service (see arabic-stt-service/, a sibling project kept OUTSIDE
    # this repo -- see its app.py docstring for why: the model it serves
    # is GPL-3.0, and this repo/client deliverable must never bundle it).
    # Empty by default -- speech_to_text.py falls back to the local MIT
    # model whenever this isn't set, so a fresh checkout with no
    # standalone service running behaves exactly as before it existed.
    arabic_stt_service_url: str


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}. "
            f"Check backend/.env against .env.example."
        )
    return value


settings = Settings(
    db_host=os.environ.get("DB_HOST", "localhost"),
    db_port=int(os.environ.get("DB_PORT", "5432")),
    db_name=os.environ.get("DB_NAME", "cis_college"),
    db_user=os.environ.get("DB_USER", "postgres"),
    db_password=_require("DB_PASSWORD"),
    openai_api_key=_require("OPENAI_API_KEY"),
    llm_provider=os.environ.get("LLM_PROVIDER", "openai"),
    llm_model=os.environ.get("LLM_MODEL", "gpt-5-mini"),
    admin_password=_require("ADMIN_PASSWORD"),
    whisper_model_size=os.environ.get("WHISPER_MODEL_SIZE", "small"),
    whisper_device=os.environ.get("WHISPER_DEVICE", "cpu"),
    whisper_compute_type=os.environ.get("WHISPER_COMPUTE_TYPE", "int8"),
    arabic_stt_service_url=os.environ.get("ARABIC_STT_SERVICE_URL", "").rstrip("/"),
)
