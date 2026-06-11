"""Application settings loaded from environment / .env file.

`pydantic-settings` reads `.env` automatically. No real secrets are stored
here — only the variable *names*. Values are loaded at process start.
"""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- App ---
    app_env: str = Field(default="dev", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    cors_allow_origins: str = Field(default="*", alias="CORS_ALLOW_ORIGINS")
    api_prefix: str = Field(default="/api/v1", alias="API_PREFIX")

    # --- Database ---
    database_url: str = Field(
        default="sqlite+aiosqlite:///./doc_audit.db",
        alias="DATABASE_URL",
    )

    # --- LLM ---
    agnes_api_key: str = Field(default="", alias="AGNES_API_KEY")
    agnes_base_url: str = Field(
        default="https://apihub.agnes-ai.com/v1",
        alias="AGNES_BASE_URL",
    )
    agnes_model: str = Field(default="agnes-2.0-flash", alias="AGNES_MODEL")

    # --- Auth ---
    jwt_secret: str = Field(default="change-me-in-production", alias="JWT_SECRET")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expires_min: int = Field(default=60, alias="JWT_EXPIRES_MIN")

    # --- Limits ---
    max_upload_bytes: int = Field(default=52_428_800, alias="MAX_UPLOAD_BYTES")
    rate_limit_global_rps: int = Field(default=100, alias="RATE_LIMIT_GLOBAL_RPS")
    rate_limit_upload_rps: int = Field(default=5, alias="RATE_LIMIT_UPLOAD_RPS")
    rate_limit_export_rps: int = Field(default=2, alias="RATE_LIMIT_EXPORT_RPS")

    @field_validator("cors_allow_origins")
    @classmethod
    def _split_cors(cls, v: str) -> List[str]:
        return [origin.strip() for origin in v.split(",") if origin.strip()]

    @property
    def cors_origins(self) -> List[str]:
        return self.cors_allow_origins


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings singleton (per process)."""
    return Settings()


# Convenience: import this everywhere
settings = get_settings()
