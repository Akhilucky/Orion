"""Schemas for Feedback Learning Loop."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class FeedbackRequest(BaseModel):
    mcp_server_id: uuid.UUID
    signal: str = Field(..., pattern="^(positive|negative|neutral|override)$")
    source: str = Field(default="user", pattern="^(user|system|override)$")
    routing_decision_id: uuid.UUID | None = None
    rating: float | None = Field(None, ge=0.0, le=1.0)
    query: str | None = None
    requester: str | None = None
    tags: dict = Field(default_factory=dict)


class FeedbackResponse(BaseModel):
    feedback_id: str
    signal: str
    reward: float
    applied: bool


class OverrideRequest(BaseModel):
    routing_decision_id: uuid.UUID
    correct_mcp_id: uuid.UUID
    reason: str | None = None
    requester: str | None = None


class OverrideResponse(BaseModel):
    override_recorded: bool
    original_mcp_id: str
    correct_mcp_id: str
    reason: str | None


class MCPRanking(BaseModel):
    mcp_id: str
    feedback_count: int
    total_reward: float
    avg_reward: float
    override_count: int


class SpecializationReport(BaseModel):
    mcp_id: str
    total_feedback: int
    positive_count: int
    negative_count: int
    satisfaction_rate: float
    top_successful_queries: list[str]
    top_failed_queries: list[str]


class FeedbackHistoryItem(BaseModel):
    id: str
    mcp_server_id: str
    signal: str
    source: str
    reward: float
    rating: float | None
    is_override: bool
    query: str | None
    created_at: str
