"""Pydantic schemas for MCP Server registration and responses."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


# ── Enums mirrored from models ──────────────────────────────────
class MCPStatusSchema(str):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DEPRECATED = "deprecated"
    MAINTENANCE = "maintenance"


class DataClassificationSchema(str):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


# ── Request Schemas ──────────────────────────────────────────────

class MCPServerCreate(BaseModel):
    """Schema for registering a new MCP server."""

    name: str = Field(..., min_length=1, max_length=255, description="Unique machine-readable name")
    display_name: str = Field(..., max_length=255, description="Human-readable display name")
    description: str = Field(..., min_length=10, description="Detailed description of capabilities")
    version: str = Field(..., max_length=50, description="Semantic version string")
    endpoint_url: HttpUrl = Field(..., description="Base URL of the MCP server")

    capabilities: list[str] = Field(
        default_factory=list,
        description="List of capability keywords (e.g., 'code-generation', 'search')",
    )
    capabilities_description: str | None = Field(
        None, description="Natural language description of capabilities for embedding"
    )
    tools: dict = Field(default_factory=dict, description="Tool definitions exposed by this MCP")

    data_classification: str = Field(default="internal")
    trust_score: float = Field(default=0.5, ge=0.0, le=1.0)
    auth_type: str | None = None
    cost_per_call: float = Field(default=0.0, ge=0.0)
    rate_limit: int | None = Field(None, ge=1)
    max_tokens: int | None = None
    allowed_regions: list[str] = Field(default_factory=list)
    owner: str | None = None
    tags: list[str] = Field(default_factory=list)
    metadata_extra: dict = Field(default_factory=dict)
    is_default: bool = False


class MCPServerUpdate(BaseModel):
    """Schema for partial update of an MCP server."""

    display_name: str | None = None
    description: str | None = None
    version: str | None = None
    endpoint_url: HttpUrl | None = None
    status: str | None = None
    capabilities: list[str] | None = None
    capabilities_description: str | None = None
    tools: dict | None = None
    data_classification: str | None = None
    trust_score: float | None = Field(None, ge=0.0, le=1.0)
    auth_type: str | None = None
    cost_per_call: float | None = Field(None, ge=0.0)
    rate_limit: int | None = None
    max_tokens: int | None = None
    allowed_regions: list[str] | None = None
    owner: str | None = None
    tags: list[str] | None = None
    metadata_extra: dict | None = None
    is_default: bool | None = None
    enabled: bool | None = None


# ── Response Schemas ─────────────────────────────────────────────

class MCPServerResponse(BaseModel):
    """Full MCP server response returned from the API."""

    id: uuid.UUID
    name: str
    display_name: str
    description: str
    version: str
    endpoint_url: str
    status: str
    capabilities: list[str]
    capabilities_description: str | None
    tools: dict
    data_classification: str
    trust_score: float
    auth_type: str | None
    avg_latency_ms: float
    cost_per_call: float
    rate_limit: int | None
    max_tokens: int | None
    allowed_regions: list[str]
    owner: str | None
    tags: list[str]
    metadata_extra: dict
    is_default: bool
    enabled: bool
    total_calls: int
    success_count: int
    failure_count: int
    success_rate: float
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MCPServerListResponse(BaseModel):
    """Paginated list of MCP servers."""

    items: list[MCPServerResponse]
    total: int
    page: int
    page_size: int


class MCPServerSummary(BaseModel):
    """Lightweight summary used in routing candidate lists."""

    id: uuid.UUID
    name: str
    display_name: str
    capabilities: list[str]
    trust_score: float
    cost_per_call: float
    avg_latency_ms: float
    status: str

    model_config = {"from_attributes": True}
