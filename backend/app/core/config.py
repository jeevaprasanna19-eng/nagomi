"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed backend configuration for NAGOMI."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NAGOMI"
    APP_ENV: str = "development"
    DEBUG: bool = False

    # Security & JWT
    JWT_SECRET_KEY: str = "dev-insecure-change-me-before-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REMEMBER_ME_EXPIRE_DAYS: int = 14
    RESET_TOKEN_EXPIRE_MINUTES: int = 30
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    COOKIE_SECURE: bool = False
    AUTH_COOKIE_NAME: str = "nagomi_session"

    # Database
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'nagomi.db').as_posix()}"

    # Storage
    UPLOAD_DIR: str = str((PROJECT_ROOT / "storage" / "uploads").resolve())
    MAX_UPLOAD_SIZE_MB: int = 10

    # NVIDIA NIM / Nemotron 3 Ultra
    NVIDIA_API_KEY: str = ""
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b"
    NVIDIA_TIMEOUT_SECONDS: float = 90.0
    NVIDIA_MAX_TOKENS: int = 4096
    NVIDIA_TEMPERATURE: float = 0.7
    NVIDIA_TOP_P: float = 0.95
    NVIDIA_ENABLE_THINKING: bool = False

    # Context Engineering & Token Budget
    CONTEXT_MAX_TOKENS: int = 16000
    CONTEXT_RESPONSE_RESERVE_TOKENS: int = 4096
    CONTEXT_RECENT_MESSAGES_LIMIT: int = 12
    CONTEXT_SUMMARIZE_THRESHOLD_TOKENS: int = 8000
    CONTEXT_MEMORY_TOP_K: int = 6
    CONTEXT_DOC_CHUNK_TOP_K: int = 4

    # Rate Limiting
    LOGIN_RATE_LIMIT_ATTEMPTS: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300

    # Password reset dev helper (never returns token in production)
    EXPOSE_RESET_TOKEN_IN_DEV: bool = Field(default=True)

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload file size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def resolved_upload_dir(self) -> Path:
        """Resolve and ensure upload directory exists."""
        path = Path(self.UPLOAD_DIR)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache()
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
