"""Environment-based configuration. Every secret comes from the environment."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / ".data"


def normalize_database_url(url: str) -> str:
    """Use the installed psycopg 3 driver for plain PostgreSQL connection strings."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(BACKEND_DIR / ".env",), extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    # synthetic = demo/dev data only; real = real patients (enables stricter guards)
    data_mode: Literal["synthetic", "real"] = "synthetic"

    database_url: str = f"sqlite:///{(DATA_DIR / 'medverse.db').as_posix()}"
    storage_dir: Path = DATA_DIR / "storage"

    jwt_secret: str = Field(default="")
    jwt_ttl_minutes: int = 60 * 8
    field_encryption_key: str = Field(default="")  # Fernet key (urlsafe base64, 32 bytes)
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # AI providers (all optional; the platform works with every provider set to "none")
    llm_provider: Literal["none", "ollama", "openai_compat", "gemini", "medgemma"] = "none"
    llm_model: str = "qwen2.5:3b"
    ollama_url: str = "http://localhost:11434"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gastro-ai:latest"
    ollama_external_endpoint: bool = True  # loopback SSH tunnels may still target a remote host
    ollama_timeout: int = Field(default=120, ge=1, le=300)
    openai_compat_url: str = ""
    openai_compat_key: str = ""
    gemini_api_key: str = ""
    medgemma_url: str = ""
    medgemma_api_key: str = ""
    medgemma_model: str = "medgemma-2-e4b-it"
    external_llm_phi_allowed: bool = False

    embeddings_provider: Literal["hashing", "ollama"] = "hashing"
    embeddings_model: str = "nomic-embed-text"

    stt_provider: Literal["none", "onnx_whisper", "faster_whisper"] = "none"
    stt_model: str = "whisper-base"  # onnx_whisper: whisper-base / onnx-community/whisper-small; faster_whisper: base / small
    stt_device: str = "auto"
    stt_warmup: bool = True  # load STT weights at startup (in a background thread)
    tts_provider: Literal["none", "kokoro", "piper"] = "none"
    tts_url: str = ""  # out-of-process TTS server (keeps GPL engines isolated)

    default_region: str = "TN"
    retention_days: int = 365
    max_upload_mb: int = 10
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10


def _persisted_secret(name: str, factory) -> str:
    """Dev convenience: create and persist local secrets so restarts keep sessions/data readable."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / name
    if path.exists():
        return path.read_text().strip()
    value = factory()
    path.write_text(value)
    return value


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.app_env == "production":
        if not s.jwt_secret or not s.field_encryption_key:
            raise RuntimeError("JWT_SECRET and FIELD_ENCRYPTION_KEY are required in production")
    else:
        if not s.jwt_secret:
            s.jwt_secret = _persisted_secret("dev_jwt_secret", lambda: secrets.token_urlsafe(48))
        if not s.field_encryption_key:
            from cryptography.fernet import Fernet

            s.field_encryption_key = _persisted_secret("dev_field_key", lambda: Fernet.generate_key().decode())
    s.storage_dir.mkdir(parents=True, exist_ok=True)
    return s
