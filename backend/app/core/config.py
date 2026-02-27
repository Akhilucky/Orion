"""Core configuration for Obsidian."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_prefix="OBSIDIAN_",
    )

    # ── Application ──────────────────────────────────────────────
    app_name: str = "Obsidian"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"

    # ── API ──────────────────────────────────────────────────────
    api_prefix: str = "/api/v1"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    allowed_origins: list[str] = ["http://localhost:3000"]

    # ── Database ─────────────────────────────────────────────────
    database_url: PostgresDsn = Field(
        default="postgresql+asyncpg://obsidian:obsidian@localhost:5432/obsidian"
    )
    db_pool_size: int = 20
    db_max_overflow: int = 10
    db_echo: bool = False

    # ── Redis ────────────────────────────────────────────────────
    redis_url: RedisDsn = Field(default="redis://localhost:6379/0")

    # ── Embeddings ───────────────────────────────────────────────
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # ── Routing ──────────────────────────────────────────────────
    similarity_threshold: float = 0.65
    max_routing_candidates: int = 5

    # ── Policy ───────────────────────────────────────────────────
    opa_url: str = "http://localhost:8181"
    default_cost_ceiling: float = 10.0
    default_trust_threshold: float = 0.5

    # ── Observability ────────────────────────────────────────────
    otel_exporter_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "obsidian"

    # ── Security ─────────────────────────────────────────────────
    secret_key: str = "change-me-in-production-please"
    access_token_expire_minutes: int = 60


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
