"""Policy model for rules and constraints."""

from __future__ import annotations

import enum

from sqlalchemy import Boolean, Enum, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class PolicyType(str, enum.Enum):
    """Type of policy constraint."""

    REGION_LOCK = "region_lock"
    DATA_ISOLATION = "data_isolation"
    COST_CEILING = "cost_ceiling"
    TRUST_GATE = "trust_gate"
    RATE_LIMIT = "rate_limit"
    CUSTOM = "custom"


class PolicyPriority(str, enum.Enum):
    """Execution priority for policy evaluation."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Policy(Base, UUIDMixin, TimestampMixin):
    """Defines a routing policy / constraint rule."""

    __tablename__ = "policies"

    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    policy_type: Mapped[PolicyType] = mapped_column(Enum(PolicyType), nullable=False)
    priority: Mapped[PolicyPriority] = mapped_column(
        Enum(PolicyPriority), default=PolicyPriority.MEDIUM, nullable=False
    )

    # ── Rule definition ──────────────────────────────────────────
    conditions: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    actions: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    # Region-locking
    allowed_regions: Mapped[list[str]] = mapped_column(
        ARRAY(String(50)), nullable=False, default=[]
    )

    # Cost ceiling
    max_cost: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Trust gating
    min_trust_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Data classification
    max_data_classification: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Rate limit
    max_calls_per_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # ── Targeting ────────────────────────────────────────────────
    applies_to_tags: Mapped[list[str]] = mapped_column(
        ARRAY(String(100)), nullable=False, default=[]
    )
    applies_to_mcps: Mapped[list[str]] = mapped_column(
        ARRAY(String(255)), nullable=False, default=[]
    )

    # ── Flags ────────────────────────────────────────────────────
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enforce: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
