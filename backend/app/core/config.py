"""Application settings loaded from environment variables."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed runtime configuration for the VoxSense AI backend."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "VoxSense AI — Speech Emotion Analytics"
    app_env: str = "development"
    debug: bool = False
    api_prefix: str = "/api"

    # Database (PostgreSQL in production; SQLite fallback for local dev)
    database_url: str = Field(
        default=f"sqlite:///{(BACKEND_DIR / 'voxsense.db').as_posix()}"
    )

    # Security / JWT
    auth_required: bool = True
    secret_key: str = Field(
        default_factory=lambda: secrets.token_urlsafe(48),
        description="HS256 signing secret — MUST be set via SECRET_KEY env var in production.",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Optional initial admin bootstrap (disabled if password is empty)
    initial_admin_email: str = "admin@voxsense.ai"
    initial_admin_password: str = ""
    initial_admin_name: str = "System Administrator"

    # CORS
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    # File Storage & Upload Limits
    upload_dir: str = str(BACKEND_DIR / "storage" / "audio")
    max_upload_size_mb: int = 25
    allowed_audio_extensions: str = "wav,mp3,m4a,webm,ogg"
    data_retention_days: int = 90

    # Rate Limiting
    rate_limit_requests_per_minute: int = 120
    auth_rate_limit_per_minute: int = 20

    # AI / ML Models
    whisper_model_name: str = "base"
    whisper_device: str = "auto"
    text_emotion_model_name: str = "j-hartmann/emotion-english-distilroberta-base"
    audio_emotion_model_path: str = str(
        PROJECT_ROOT / "trained_models" / "audio_emotion_bundle.joblib"
    )
    hf_offline: bool = False
    preload_models: bool = False

    # Hybrid Fusion Settings
    hybrid_audio_weight: float = 0.45
    hybrid_text_weight: float = 0.55
    hybrid_min_confidence: float = 0.30

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {ext.strip().lower().lstrip(".") for ext in self.allowed_audio_extensions.split(",") if ext.strip()}

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton settings."""
    return Settings()
