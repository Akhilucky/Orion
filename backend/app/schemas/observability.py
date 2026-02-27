"""Schemas for the Observability Dashboard."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class RecordEventRequest(BaseModel):
    event_type: str
    mcp_server_id: uuid.UUID | None = None
    routing_decision_id: uuid.UUID | None = None
    latency_ms: float | None = None
    tokens_used: int | None = None
    cost: float | None = None
    success: bool | None = None
    trace_id: str | None = None
    requester: str | None = None
    error_message: str | None = None
    payload: dict = Field(default_factory=dict)
    tags: dict = Field(default_factory=dict)


class RecordEventResponse(BaseModel):
    event_id: str
    event_type: str


class CostAnalyticsResponse(BaseModel):
    period_hours: int
    total_queries: int
    total_cost: float
    avg_cost_per_query: float
    total_tokens: int
    per_mcp: list[dict]


class TokenUsageResponse(BaseModel):
    period_hours: int
    buckets: list[dict]


class FailureHeatmapResponse(BaseModel):
    period_hours: int
    heatmap: dict[str, list[dict]]


class LatencyDistributionResponse(BaseModel):
    period_hours: int
    distribution: list[dict]


class DecisionTreeResponse(BaseModel):
    decision_id: str
    query: str
    selected_mcp_id: str
    scores: dict
    candidate_count: int
    candidates: dict
    reasoning_trace: dict
    risk_assessment: dict
    policy_violations: dict
    outcome: str
    latency_ms: float | None
    events: list[dict]


class DashboardSummaryResponse(BaseModel):
    period_hours: int
    event_counts: dict[str, int]
    mcps: list[dict]
    recent_failures: list[dict]
