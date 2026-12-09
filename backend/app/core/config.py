"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings for VOICEBRIDGE backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "VOICEBRIDGE"
    APP_ENV: str = "development"

    # Gemini AI (backend-only, never exposed to client)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TIMEOUT_SECONDS: int = 180
    GEMINI_MAX_RETRIES: int = 3

    # Security / Auth
    JWT_SECRET_KEY: str = "voicebridge-dev-secret-change-in-production-9f8a7b"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Database (SQLite MVP; PostgreSQL URL supported directly)
    # If DATABASE_URL is not overridden, places voicebridge.db inside LOCAL_STORAGE_DIR
    DATABASE_URL: str = ""

    # Storage
    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_DIR: str = str(BACKEND_DIR / "storage")
    MAX_UPLOAD_SIZE_MB: int = 200

    # Audio chunking
    AUDIO_CHUNK_SECONDS: int = 480
    AUDIO_OVERLAP_SECONDS: int = 15

    # Optional encryption key (Fernet base64 32-byte key)
    ENCRYPTION_KEY: str = ""

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Default retention policy in days
    DEFAULT_RETENTION_DAYS: int = 90

    # Gmail SMTP & OTP settings (backend-only)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    OTP_EXPIRE_MINUTES: int = 10
    OTP_MAX_ATTEMPTS: int = 5
    OTP_ALLOW_PREVIEW_WHEN_SMTP_UNCONFIGURED: bool = True

    @property
    def effective_database_url(self) -> str:
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            return self.DATABASE_URL.strip()
        return f"sqlite:///{(self.storage_root / 'voicebridge.db').as_posix()}"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())

    @property
    def is_smtp_configured(self) -> bool:
        return bool(self.SMTP_USER and self.SMTP_USER.strip() and self.SMTP_PASSWORD and self.SMTP_PASSWORD.strip())

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def storage_root(self) -> Path:
        path = Path(self.LOCAL_STORAGE_DIR)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
