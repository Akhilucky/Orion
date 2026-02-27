"""Model Gateway model — AI model registry for model-agnostic orchestration."""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import (
    Boolean,
    Enum,
    Float,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class ModelProvider(str, enum.Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    AZURE = "azure"
    AWS_BEDROCK = "aws_bedrock"
    LOCAL = "local"
    CUSTOM = "custom"


class ModelStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    RATE_LIMITED = "rate_limited"
    DEGRADED = "degraded"


class AIModel(Base, UUIDMixin, TimestampMixin):
    """Registered AI model in the gateway."""

    __tablename__ = "ai_models"

    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[ModelProvider] = mapped_column(Enum(ModelProvider), nullable=False, index=True)
    model_id: Mapped[str] = mapped_column(String(255), nullable=False)  # e.g. "gpt-4o"
    status: Mapped[ModelStatus] = mapped_column(
        Enum(ModelStatus), default=ModelStatus.ACTIVE, nullable=False
    )

    # ── Capabilities ─────────────────────────────────────────────
    capabilities: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=[], nullable=False)
    max_context_tokens: Mapped[int] = mapped_column(Integer, default=4096, nullable=False)
    supports_streaming: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_function_calling: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_vision: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # ── Pricing ──────────────────────────────────────────────────
    cost_per_input_token: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost_per_output_token: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # ── Performance ──────────────────────────────────────────────
    avg_latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_quality_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)  # 0–1
    reliability: Mapped[float] = mapped_column(Float, default=0.99, nullable=False)

    # ── Usage ────────────────────────────────────────────────────
    total_requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # ── Config ───────────────────────────────────────────────────
    endpoint_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    api_key_env_var: Mapped[str | None] = mapped_column(String(255), nullable=True)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    fallback_model_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # ── Priority ─────────────────────────────────────────────────
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 1.0
        return 1 - (self.failure_count / self.total_requests)
