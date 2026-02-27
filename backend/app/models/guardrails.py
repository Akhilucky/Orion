"""Guardrails model — rate limits, cost ceilings, anomaly detection rules, kill switch."""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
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


class GuardrailType(str, enum.Enum):
    RATE_LIMIT = "rate_limit"
    COST_CEILING = "cost_ceiling"
    ANOMALY_RULE = "anomaly_rule"
    KILL_SWITCH = "kill_switch"
    TOKEN_LIMIT = "token_limit"
    PII_BLOCK = "pii_block"


class GuardrailStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    TRIGGERED = "triggered"


class Guardrail(Base, UUIDMixin, TimestampMixin):
    """A guardrail rule — enforces safety limits on MCP usage."""

    __tablename__ = "guardrails"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    guardrail_type: Mapped[GuardrailType] = mapped_column(
        Enum(GuardrailType), nullable=False, index=True
    )
    status: Mapped[GuardrailStatus] = mapped_column(
        Enum(GuardrailStatus), default=GuardrailStatus.ACTIVE, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Scope ────────────────────────────────────────────────────
    mcp_server_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("mcp_servers.id"), nullable=True
    )
    applies_to_all: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # ── Configuration ────────────────────────────────────────────
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    # Examples:
    #   rate_limit: {"max_requests": 100, "window_seconds": 3600}
    #   cost_ceiling: {"max_cost": 50.0, "window_hours": 24}
    #   anomaly_rule: {"metric": "latency_ms", "threshold": 10000, "action": "alert"}
    #   kill_switch: {"immediate": true}
    #   token_limit: {"max_tokens_per_request": 8000}
    #   pii_block: {"block_types": ["ssn", "credit_card"]}

    # ── Tracking ─────────────────────────────────────────────────
    trigger_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_triggered: Mapped[str | None] = mapped_column(String(50), nullable=True)


class GuardrailViolation(Base, UUIDMixin, TimestampMixin):
    """Records when a guardrail is triggered."""

    __tablename__ = "guardrail_violations"

    guardrail_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("guardrails.id"), nullable=False, index=True
    )
    mcp_server_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("mcp_servers.id"), nullable=True
    )
    violation_type: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    action_taken: Mapped[str] = mapped_column(String(100), nullable=False)  # blocked, alerted, throttled
    requester: Mapped[str | None] = mapped_column(String(255), nullable=True)
