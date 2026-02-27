"""Schemas for Model-Agnostic Gateway."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class ModelRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    display_name: str = Field(..., min_length=1, max_length=255)
    provider: str = Field(
        ..., pattern="^(openai|anthropic|google|azure|aws_bedrock|local|custom)$"
    )
    model_id: str = Field(..., min_length=1)
    capabilities: list[str] = Field(default_factory=list)
    max_context_tokens: int = Field(4096, ge=1)
    supports_streaming: bool = True
    supports_function_calling: bool = False
    supports_vision: bool = False
    cost_per_input_token: float = Field(0.0, ge=0.0)
    cost_per_output_token: float = Field(0.0, ge=0.0)
    endpoint_url: str | None = None
    api_key_env_var: str | None = None
    config: dict = Field(default_factory=dict)
    fallback_model_name: str | None = None
    priority: int = Field(0, ge=0)


class ModelUpdateRequest(BaseModel):
    display_name: str | None = None
    status: str | None = None
    capabilities: list[str] | None = None
    cost_per_input_token: float | None = None
    cost_per_output_token: float | None = None
    fallback_model_name: str | None = None
    priority: int | None = None
    enabled: bool | None = None
    config: dict | None = None


class ModelResponse(BaseModel):
    id: str
    name: str
    display_name: str
    provider: str
    model_id: str
    status: str
    capabilities: list[str]
    max_context_tokens: int
    supports_streaming: bool
    supports_function_calling: bool
    supports_vision: bool
    cost_per_input_token: float
    cost_per_output_token: float
    avg_latency_ms: float
    avg_quality_score: float
    reliability: float
    total_requests: int
    total_cost: float
    priority: int
    enabled: bool
    fallback_model_name: str | None


class ModelSelectRequest(BaseModel):
    required_capabilities: list[str] | None = None
    max_cost_per_token: float | None = Field(None, ge=0.0)
    min_quality: float | None = Field(None, ge=0.0, le=1.0)
    max_latency_ms: float | None = Field(None, ge=0.0)
    prefer_provider: str | None = None


class ModelSelectResponse(BaseModel):
    selected: ModelResponse | None
    score: float | None = None
    candidates_evaluated: int = 0
    all_scores: list[dict] = Field(default_factory=list)
    reason: str | None = None


class RecordUsageRequest(BaseModel):
    model_id: uuid.UUID
    input_tokens: int = Field(..., ge=0)
    output_tokens: int = Field(..., ge=0)
    latency_ms: float = Field(..., ge=0.0)
    success: bool
    quality_score: float | None = Field(None, ge=0.0, le=1.0)


class UsageResponse(BaseModel):
    model_id: str
    cost: float
    total_cost: float
    reliability: float
    status: str


class BenchmarkResponse(BaseModel):
    models: list[dict]
    best_quality: str | None
    best_value: str | None
    most_reliable: str | None
