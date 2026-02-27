"""Schemas for Guardrails Engine."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class GuardrailCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    guardrail_type: str = Field(
        ...,
        pattern="^(rate_limit|cost_ceiling|anomaly_rule|kill_switch|token_limit|pii_block)$",
    )
    description: str | None = None
    mcp_server_id: uuid.UUID | None = None
    applies_to_all: bool = False
    config: dict = Field(default_factory=dict)


class GuardrailUpdate(BaseModel):
    name: str | None = None
    status: str | None = Field(None, pattern="^(active|inactive|triggered)$")
    description: str | None = None
    config: dict | None = None
    applies_to_all: bool | None = None


class GuardrailResponse(BaseModel):
    id: str
    name: str
    guardrail_type: str
    status: str
    description: str | None
    mcp_server_id: str | None
    applies_to_all: bool
    config: dict
    trigger_count: int
    last_triggered: str | None


class CheckGuardrailsRequest(BaseModel):
    mcp_id: uuid.UUID
    input_tokens: int = 0
    estimated_cost: float = 0.0
    requester: str | None = None


class CheckGuardrailsResponse(BaseModel):
    mcp_id: str
    allowed: bool
    violations: list[dict]
    guardrails_checked: int


class KillSwitchRequest(BaseModel):
    mcp_id: uuid.UUID
    reason: str = "manual"


class KillSwitchResponse(BaseModel):
    mcp_id: str
    kill_switch: str
    guardrail_id: str | None = None
    reason: str | None = None


class ViolationResponse(BaseModel):
    id: str
    guardrail_id: str
    mcp_server_id: str | None
    violation_type: str
    details: dict
    action_taken: str
    requester: str | None
    created_at: str
