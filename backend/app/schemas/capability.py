"""Pydantic schemas for capability contracts and versioning."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# ── Create / Update ─────────────────────────────────────────────

class CapabilityContractCreate(BaseModel):
    """Payload for defining a new capability contract."""

    mcp_server_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    version: str = Field(default="1.0.0", max_length=50)
    description: str = Field(..., min_length=5)
    natural_language_summary: str | None = None

    input_schema: dict = Field(default_factory=dict)
    output_schema: dict = Field(default_factory=dict)
    examples: dict = Field(default_factory=dict)

    side_effects: list[str] = Field(default_factory=list)
    idempotent: bool = False
    deterministic: bool = True
    max_execution_time_ms: int | None = None
    rate_limit_per_minute: int | None = None

    data_inputs: list[str] = Field(default_factory=list)
    data_outputs: list[str] = Field(default_factory=list)
    pii_fields: list[str] = Field(default_factory=list)
    data_retention_hours: int | None = None

    requires_capabilities: list[str] = Field(default_factory=list)
    conflicts_with: list[str] = Field(default_factory=list)

    tags: list[str] = Field(default_factory=list)
    domain: str | None = None


class CapabilityContractUpdate(BaseModel):
    """Partial update for a capability contract."""

    description: str | None = None
    natural_language_summary: str | None = None
    input_schema: dict | None = None
    output_schema: dict | None = None
    examples: dict | None = None
    side_effects: list[str] | None = None
    idempotent: bool | None = None
    deterministic: bool | None = None
    max_execution_time_ms: int | None = None
    rate_limit_per_minute: int | None = None
    data_inputs: list[str] | None = None
    data_outputs: list[str] | None = None
    pii_fields: list[str] | None = None
    data_retention_hours: int | None = None
    requires_capabilities: list[str] | None = None
    conflicts_with: list[str] | None = None
    tags: list[str] | None = None
    domain: str | None = None
    status: str | None = None


# ── Response ─────────────────────────────────────────────────────

class CapabilityVersionResponse(BaseModel):
    id: uuid.UUID
    version: str
    change_type: str
    change_description: str
    breaking_changes: list[str]
    deprecations: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class CapabilityContractResponse(BaseModel):
    id: uuid.UUID
    mcp_server_id: uuid.UUID
    name: str
    version: str
    status: str
    description: str
    natural_language_summary: str | None
    input_schema: dict
    output_schema: dict
    examples: dict
    side_effects: list[str]
    idempotent: bool
    deterministic: bool
    max_execution_time_ms: int | None
    rate_limit_per_minute: int | None
    data_inputs: list[str]
    data_outputs: list[str]
    pii_fields: list[str]
    data_retention_hours: int | None
    requires_capabilities: list[str]
    conflicts_with: list[str]
    tags: list[str]
    domain: str | None
    versions: list[CapabilityVersionResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CapabilityContractListResponse(BaseModel):
    items: list[CapabilityContractResponse]
    total: int


# ── NL Translation ───────────────────────────────────────────────

class NLCapabilityQuery(BaseModel):
    """Natural language query to translate into capability matches."""

    query: str = Field(..., min_length=1, description="Natural language description of what you need")
    top_k: int = Field(default=5, ge=1, le=20)
    min_similarity: float = Field(default=0.3, ge=0.0, le=1.0)


class NLCapabilityMatch(BaseModel):
    """A single capability matched to a natural language query."""

    contract_id: uuid.UUID
    contract_name: str
    mcp_server_id: uuid.UUID
    mcp_name: str
    similarity_score: float
    natural_language_summary: str | None
    description: str


class NLCapabilityResponse(BaseModel):
    """Response from NL → capability translation."""

    query: str
    matches: list[NLCapabilityMatch]
    total_capabilities_searched: int
