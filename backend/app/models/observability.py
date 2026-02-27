"""Observability event model — captures telemetry, costs, decisions for the dashboard."""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    Integer,
    String,
    Text,
    ForeignKey,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class EventType(str, enum.Enum):
    ROUTING_DECISION = "routing_decision"
    MCP_CALL = "mcp_call"
    TRUST_UPDATE = "trust_update"
    DRIFT_DETECTED = "drift_detected"
    SANDBOX_TOGGLE = "sandbox_toggle"
    POLICY_VIOLATION = "policy_violation"
    REDACTION = "redaction"
    FEEDBACK = "feedback"
    ERROR = "error"
    COST_SPIKE = "cost_spike"


class ObservabilityEvent(Base, UUIDMixin, TimestampMixin):
    """Single observability event — the universal telemetry record."""

    __tablename__ = "observability_events"

    event_type: Mapped[EventType] = mapped_column(
        Enum(EventType), nullable=False, index=True
    )
    mcp_server_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("mcp_servers.id"), nullable=True
    )
    routing_decision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("routing_decisions.id"), nullable=True
    )

    # ── Metrics ──────────────────────────────────────────────────
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    success: Mapped[bool | None] = mapped_column(nullable=True)

    # ── Context ──────────────────────────────────────────────────
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    requester: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Payload ──────────────────────────────────────────────────
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    tags: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
