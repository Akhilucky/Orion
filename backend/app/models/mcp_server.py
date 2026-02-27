"""MCP Server registry model — core entity of Obsidian."""

from __future__ import annotations

import enum
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class MCPStatus(str, enum.Enum):
    """Lifecycle status of a registered MCP server."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    DEPRECATED = "deprecated"
    MAINTENANCE = "maintenance"


class DataClassification(str, enum.Enum):
    """Data sensitivity classification for an MCP."""

    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class MCPServer(Base, UUIDMixin, TimestampMixin):
    """Represents a registered MCP server with its full metadata profile."""

    __tablename__ = "mcp_servers"

    # ── Identity ─────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    endpoint_url: Mapped[str] = mapped_column(String(2048), nullable=False)

    # ── Status ───────────────────────────────────────────────────
    status: Mapped[MCPStatus] = mapped_column(
        Enum(MCPStatus), default=MCPStatus.ACTIVE, nullable=False
    )

    # ── Capabilities ─────────────────────────────────────────────
    capabilities: Mapped[list[str]] = mapped_column(ARRAY(String(255)), nullable=False, default=[])
    capabilities_description: Mapped[str] = mapped_column(Text, nullable=True)
    tools: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Embedding (pgvector) ─────────────────────────────────────
    capability_embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384), nullable=True
    )

    # ── Data & Security ──────────────────────────────────────────
    data_classification: Mapped[DataClassification] = mapped_column(
        Enum(DataClassification), default=DataClassification.INTERNAL, nullable=False
    )
    trust_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    auth_type: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # ── Performance ──────────────────────────────────────────────
    avg_latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost_per_call: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rate_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # ── Geography ────────────────────────────────────────────────
    allowed_regions: Mapped[list[str]] = mapped_column(
        ARRAY(String(50)), nullable=False, default=[]
    )

    # ── Metadata ─────────────────────────────────────────────────
    owner: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(100)), nullable=False, default=[])
    metadata_extra: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Flags ────────────────────────────────────────────────────
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # ── Stats ────────────────────────────────────────────────────
    total_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # ── Capability Intelligence ──────────────────────────────────
    capability_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    capability_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_capability_check: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sandbox_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # ── Trust / Risk Extended ────────────────────────────────────
    reliability_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    drift_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    pii_exposure: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_drift_check: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    response_signature: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Token / Cost Tracking ────────────────────────────────────
    total_tokens_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_cost_incurred: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # ── Relationships ────────────────────────────────────────────
    routing_decisions: Mapped[list["RoutingDecision"]] = relationship(
        back_populates="mcp_server", lazy="selectin"
    )
    capability_contracts: Mapped[list["CapabilityContract"]] = relationship(
        back_populates="mcp_server", cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (
        Index("ix_mcp_servers_status", "status"),
        Index("ix_mcp_servers_trust", "trust_score"),
        Index("ix_mcp_servers_enabled", "enabled"),
    )

    @property
    def success_rate(self) -> float:
        """Calculate success rate from call counters."""
        if self.total_calls == 0:
            return 0.0
        return self.success_count / self.total_calls


# Forward references resolved at bottom
from app.models.routing import RoutingDecision  # noqa: E402, F401
from app.models.capability import CapabilityContract  # noqa: E402, F401
