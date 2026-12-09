"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for DubStudio AI backend and workers."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "DubStudio AI"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True
    log_level: str = "INFO"

    # Server & Security
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    secret_key: str = "dev-insecure-secret-change-in-production"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # Database
    database_url: str = "sqlite:///./dubstudio_dev.db"

    # Celery / RabbitMQ
    celery_broker_url: str = "amqp://dubstudio:dubstudio_dev_password@localhost:5672//"
    celery_result_backend: str = "rpc://"

    # Storage & Quotas
    storage_backend: str = "local"
    storage_root: str = "./storage"
    max_upload_size_mb: int = 500
    max_video_duration_seconds: int = 1800
    default_user_quota_mb: int = 2048

    # AI Model Settings (lazy-loaded in later phases)
    ai_device: str = "cpu"
    whisper_model_size: str = "small"
    whisper_compute_type: str = "int8"
    pyannote_model: str = "pyannote/speaker-diarization-community-1"
    hf_token: str = ""
    translation_model: str = "google/madlad400-3b-mt"
    tts_model: str = "resemble-ai/chatterbox"
    demucs_model: str = "htdemucs"
    enable_demucs: bool = False

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def storage_path(self) -> Path:
        """Resolve storage root path."""
        return Path(self.storage_root).resolve()

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        """Ensure database URL is non-empty."""
        if not value or not value.strip():
            raise ValueError("DATABASE_URL must not be empty")
        return value.strip()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
