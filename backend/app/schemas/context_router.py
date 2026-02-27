"""Schemas for the Context Router — request/response models."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class RedactionPolicySchema(BaseModel):
    redact_emails: bool = True
    redact_phones: bool = True
    redact_ssn: bool = True
    redact_credit_cards: bool = True
    redact_ip_addresses: bool = False
    redact_api_keys: bool = True
    redact_jwt_tokens: bool = True
    custom_patterns: list[str] = Field(default_factory=list)
    replacement: str = "[REDACTED]"


class ContextOptimizeRequest(BaseModel):
    mcp_id: uuid.UUID
    context: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    max_tokens: int | None = None
    redaction_policy: RedactionPolicySchema | None = None
    include_only_relevant: bool = True


class ContextOptimizeResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    original_context: str
    optimized_context: str
    original_tokens: int
    optimized_tokens: int
    token_savings: int
    reduction_percent: float
    redactions: dict[str, int]
    relevant_sections: list[str]
    warnings: list[str]
    estimated_cost_savings: float


class RedactRequest(BaseModel):
    text: str = Field(..., min_length=1)
    policy: RedactionPolicySchema | None = None


class RedactResponse(BaseModel):
    redacted_text: str
    redactions: dict[str, int]
    total_redactions: int


class BatchContextRequest(BaseModel):
    """Optimize context for multiple MCPs in one call."""
    mcp_ids: list[uuid.UUID]
    context: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    max_tokens: int | None = None
    redaction_policy: RedactionPolicySchema | None = None


class BatchContextResponse(BaseModel):
    results: list[ContextOptimizeResponse]
    total_token_savings: int
    total_cost_savings: float
