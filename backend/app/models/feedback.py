"""Feedback model — captures reinforcement signals, human overrides, and usage patterns."""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import (
    Boolean,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class FeedbackSignal(str, enum.Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    OVERRIDE = "override"


class FeedbackSource(str, enum.Enum):
    USER = "user"           # Explicit user feedback
    SYSTEM = "system"       # Automated (outcome-based)
    OVERRIDE = "override"   # Human explicitly overrode a routing decision


class FeedbackRecord(Base, UUIDMixin, TimestampMixin):
    """Single feedback signal — ties a routing decision to a learning event."""

    __tablename__ = "feedback_records"

    routing_decision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("routing_decisions.id"), nullable=True, index=True
    )
    mcp_server_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("mcp_servers.id"), nullable=False, index=True
    )

    # ── Signal ───────────────────────────────────────────────────
    signal: Mapped[FeedbackSignal] = mapped_column(
        Enum(FeedbackSignal), nullable=False, index=True
    )
    source: Mapped[FeedbackSource] = mapped_column(
        Enum(FeedbackSource), nullable=False
    )
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0.0–1.0

    # ── Override info ────────────────────────────────────────────
    is_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_from_mcp_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Context ──────────────────────────────────────────────────
    query: Mapped[str | None] = mapped_column(Text, nullable=True)
    requester: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tags: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Reinforcement ────────────────────────────────────────────
    reward: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    applied_to_model: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
