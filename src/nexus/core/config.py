from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Nexus AI"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False

    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL"
    )
    # PostgreSQL + pgvector async connection
    database_url: str = Field(
        default="postgresql+asyncpg://nexus:nexus@localhost:5432/nexus_db",
        description="Async SQLAlchemy database URL",
    )
    test_database_url: str = Field(
        default="postgresql+asyncpg://nexus:nexus_dev_password@localhost:5432/nexus_test",
        description="Async SQLAlchemy database URL for automated tests",
    )
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=200)

    # Authentication & Cryptography
    jwt_secret_key: SecretStr = Field(..., description="Secret key for signing JWT access tokens")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=15, ge=5, le=1440)
    refresh_token_expire_days: int = Field(default=14, ge=1, le=90)
    refresh_cookie_name: str = "nexus_refresh_token"
    refresh_cookie_path: str = "/api/v1/auth"
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # URL-safe base64 32-byte Fernet
    encryption_key: SecretStr = Field(
        ...,
        description="Fernet key (32-byte URL-safe base64) used to encrypt secrets at rest",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
