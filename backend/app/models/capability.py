"""Capability contract model — machine-readable capability definitions with versioning."""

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
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class CapabilityStatus(str, enum.Enum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    EXPERIMENTAL = "experimental"
    RETIRED = "retired"


class CapabilityContract(Base, UUIDMixin, TimestampMixin):
    """Machine-readable capability contract tied to an MCP server."""

    __tablename__ = "capability_contracts"

    mcp_server_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("mcp_servers.id", ondelete="CASCADE"), nullable=False
    )

    # ── Identity ─────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0.0")
    status: Mapped[CapabilityStatus] = mapped_column(
        Enum(CapabilityStatus), default=CapabilityStatus.ACTIVE, nullable=False
    )

    # ── Semantic Contract ────────────────────────────────────────
    description: Mapped[str] = mapped_column(Text, nullable=False)
    natural_language_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Input/output contract
    input_schema: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    output_schema: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    examples: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # ── Behavioral Contract ──────────────────────────────────────
    side_effects: Mapped[list[str]] = mapped_column(ARRAY(String(255)), nullable=False, default=[])
    idempotent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deterministic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_execution_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rate_limit_per_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # ── Data Contract ────────────────────────────────────────────
    data_inputs: Mapped[list[str]] = mapped_column(ARRAY(String(100)), nullable=False, default=[])
    data_outputs: Mapped[list[str]] = mapped_column(ARRAY(String(100)), nullable=False, default=[])
    pii_fields: Mapped[list[str]] = mapped_column(ARRAY(String(100)), nullable=False, default=[])
    data_retention_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # ── Dependency Contract ──────────────────────────────────────
    requires_capabilities: Mapped[list[str]] = mapped_column(
        ARRAY(String(255)), nullable=False, default=[]
    )
    conflicts_with: Mapped[list[str]] = mapped_column(
        ARRAY(String(255)), nullable=False, default=[]
    )

    # ── Tags / Categories ────────────────────────────────────────
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(100)), nullable=False, default=[])
    domain: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # ── Relationships ────────────────────────────────────────────
    mcp_server: Mapped["MCPServer"] = relationship(back_populates="capability_contracts")
    versions: Mapped[list["CapabilityVersion"]] = relationship(
        back_populates="contract", cascade="all, delete-orphan", lazy="selectin"
    )


class CapabilityVersion(Base, UUIDMixin, TimestampMixin):
    """Tracks versioned changes to a capability contract for drift detection."""

    __tablename__ = "capability_versions"

    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("capability_contracts.id", ondelete="CASCADE"), nullable=False
    )

    version: Mapped[str] = mapped_column(String(50), nullable=False)
    change_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="minor"
    )  # major, minor, patch
    change_description: Mapped[str] = mapped_column(Text, nullable=False)

    # Snapshot of contract at this version
    schema_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # Behavioral diff
    breaking_changes: Mapped[list[str]] = mapped_column(
        ARRAY(String(500)), nullable=False, default=[]
    )
    deprecations: Mapped[list[str]] = mapped_column(
        ARRAY(String(500)), nullable=False, default=[]
    )

    # ── Relationships ────────────────────────────────────────────
    contract: Mapped["CapabilityContract"] = relationship(back_populates="versions")


# Forward reference
from app.models.mcp_server import MCPServer  # noqa: E402, F401
