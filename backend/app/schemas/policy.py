"""Pydantic schemas for policy management."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class PolicyCreate(BaseModel):
    """Schema for creating a new policy."""

    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    policy_type: str = Field(..., description="region_lock | data_isolation | cost_ceiling | trust_gate | rate_limit | custom")
    priority: str = Field(default="medium", description="critical | high | medium | low")

    conditions: dict = Field(default_factory=dict)
    actions: dict = Field(default_factory=dict)

    allowed_regions: list[str] = Field(default_factory=list)
    max_cost: float | None = None
    min_trust_score: float | None = Field(None, ge=0.0, le=1.0)
    max_data_classification: str | None = None
    max_calls_per_minute: int | None = Field(None, ge=1)

    applies_to_tags: list[str] = Field(default_factory=list)
    applies_to_mcps: list[str] = Field(default_factory=list)

    enabled: bool = True
    enforce: bool = True


class PolicyUpdate(BaseModel):
    """Schema for partial policy update."""

    description: str | None = None
    priority: str | None = None
    conditions: dict | None = None
    actions: dict | None = None
    allowed_regions: list[str] | None = None
    max_cost: float | None = None
    min_trust_score: float | None = None
    max_data_classification: str | None = None
    max_calls_per_minute: int | None = None
    applies_to_tags: list[str] | None = None
    applies_to_mcps: list[str] | None = None
    enabled: bool | None = None
    enforce: bool | None = None


class PolicyResponse(BaseModel):
    """Full policy response."""

    id: uuid.UUID
    name: str
    description: str | None
    policy_type: str
    priority: str
    conditions: dict
    actions: dict
    allowed_regions: list[str]
    max_cost: float | None
    min_trust_score: float | None
    max_data_classification: str | None
    max_calls_per_minute: int | None
    applies_to_tags: list[str]
    applies_to_mcps: list[str]
    enabled: bool
    enforce: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PolicyListResponse(BaseModel):
    """Paginated list of policies."""

    items: list[PolicyResponse]
    total: int


class PolicyEvaluationResult(BaseModel):
    """Result of evaluating a policy against an MCP."""

    policy_id: uuid.UUID
    policy_name: str
    policy_type: str
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    violations: list[str] = Field(default_factory=list)
    details: dict = Field(default_factory=dict)
