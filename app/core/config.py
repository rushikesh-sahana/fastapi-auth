from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Application
    PROJECT_NAME: str = "FastAPI Auth Service"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    CORS_ORIGINS: list[str] = Field(default_factory=list)

    # Token bucket settings shared by the in-memory and Redis backends.
    RATE_LIMIT_BACKEND: Literal["memory", "redis"] = "memory"
    RATE_LIMIT_CAPACITY: int = Field(default=5, ge=1)
    RATE_LIMIT_REFILL_TOKENS: int = Field(default=5, ge=1)
    RATE_LIMIT_REFILL_PERIOD_SECONDS: int = Field(default=60, ge=1)
    RATE_LIMIT_BUCKET_IDLE_TTL_SECONDS: int = Field(default=3600, ge=60)
    RATE_LIMIT_MAX_BUCKETS: int = Field(default=100_000, ge=1)
    RATE_LIMIT_CLEANUP_INTERVAL: int = Field(default=100, ge=1)
    RATE_LIMIT_CLEANUP_BATCH_SIZE: int = Field(default=256, ge=1)
    RATE_LIMIT_TRUSTED_PROXIES: list[str] = Field(default_factory=list)
    RATE_LIMIT_REDIS_URL: str | None = None
    RATE_LIMIT_REDIS_KEY_PREFIX: str = "fastapi-auth:rate-limit"
    RATE_LIMIT_REDIS_MAX_CONNECTIONS: int = Field(default=100, ge=1)
    RATE_LIMIT_REDIS_TIMEOUT_SECONDS: float = Field(default=1.0, gt=0, le=30)
    RATE_LIMIT_REDIS_FAILURE_MODE: Literal["open", "closed"] = "closed"

    # Disabled by default. When enabled, save one tracemalloc snapshot per worker
    # after its resident memory reaches this threshold.
    MEMORY_DUMP_THRESHOLD_MB: int = 500
    MEMORY_DUMP_INTERVAL_SECONDS: int = 30
    MEMORY_DUMP_DIR: str = "memory_dumps"

    # Database
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD:str =  "root"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = 'auth_db'
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # JWT
    JWT_SECRET_KEY: str = '8f3c9a7d2e6b1f40c5a8d9e7b3f6124a9c0e5d8b7f1a6c3e2d9b4a8f5c7e1036'
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        user = quote_plus(self.POSTGRES_USER)
        password = quote_plus(self.POSTGRES_PASSWORD)
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
