"""Routing decision model — captures every routing event with full trace."""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class RoutingOutcome(str, enum.Enum):
    """Outcome of a routing decision after execution."""

    PENDING = "pending"
    SUCCESS = "success"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    REJECTED = "rejected"


class RoutingDecision(Base, UUIDMixin, TimestampMixin):
    """Records one routing decision: query → selected MCP + reasoning trace."""

    __tablename__ = "routing_decisions"

    # ── Request ──────────────────────────────────────────────────
    query: Mapped[str] = mapped_column(Text, nullable=False)
    query_context: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Selected MCP ─────────────────────────────────────────────
    mcp_server_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("mcp_servers.id"),
        nullable=False,
    )
    mcp_server: Mapped["MCPServer"] = relationship(back_populates="routing_decisions")

    # ── Scores ───────────────────────────────────────────────────
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    policy_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    historical_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    final_score: Mapped[float] = mapped_column(Float, nullable=False)

    # ── Candidates ───────────────────────────────────────────────
    candidate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    candidates: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Trace ────────────────────────────────────────────────────
    reasoning_trace: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    risk_assessment: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    policy_violations: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Outcome ──────────────────────────────────────────────────
    outcome: Mapped[RoutingOutcome] = mapped_column(
        Enum(RoutingOutcome), default=RoutingOutcome.PENDING, nullable=False
    )
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Context ──────────────────────────────────────────────────
    requester: Mapped[str | None] = mapped_column(String(255), nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


# Forward reference
from app.models.mcp_server import MCPServer  # noqa: E402, F401
