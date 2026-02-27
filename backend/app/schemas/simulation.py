"""Schemas for MCP Simulation Environment."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class DryRunRequest(BaseModel):
    mcp_id: uuid.UUID
    query: str = Field(..., min_length=1)
    context: str = ""
    simulate_failures: bool = False


class SyntheticBatchRequest(BaseModel):
    mcp_id: uuid.UUID
    queries: list[str] = Field(..., min_length=1)
    context: str = ""


class CostEstimateRequest(BaseModel):
    mcp_id: uuid.UUID
    input_tokens: int = Field(..., ge=1)
    expected_calls: int = Field(1, ge=1)


class CompareMCPsRequest(BaseModel):
    mcp_ids: list[uuid.UUID] = Field(..., min_length=2)
    query: str = Field(..., min_length=1)
    context: str = ""


class DryRunResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    query: str
    dry_run: bool
    trust: dict
    risk_assessment: dict
    context_optimization: dict | None
    cost_estimate: dict
    latency_estimate: dict
    failure_simulation: dict | None
    sandbox_mode: bool
    warnings: list[str]


class SyntheticBatchResponse(BaseModel):
    mcp_id: str
    query_count: int
    results: list[dict]
    aggregate: dict


class CostEstimateResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    cost_per_call: float
    expected_calls: int
    input_tokens: int
    estimated_total_cost: float
    estimated_token_cost: float
    estimated_latency_total_ms: float
    historical_stats: dict


class RiskPreviewResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    trust_score: float
    risk_level: str
    risk_categories: dict
    recommendations: list[str]
    sandbox_mode: bool
    safe_to_use: bool


class CompareResponse(BaseModel):
    query: str
    comparisons: list[dict]
    recommended_mcp_id: str | None
