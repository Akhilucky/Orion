"""Pydantic schemas for routing requests, responses, and decision traces."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.mcp_server import MCPServerSummary


# ── Request ──────────────────────────────────────────────────────

class RouteRequest(BaseModel):
    """Incoming routing request — what the caller wants done."""

    query: str = Field(..., min_length=1, description="Natural language query / task description")
    context: dict = Field(default_factory=dict, description="Additional context for routing")
    requester: str | None = Field(None, description="Identity of the requesting agent or user")
    preferred_region: str | None = Field(None, description="Preferred geographic region")
    max_cost: float | None = Field(None, ge=0.0, description="Maximum cost per call")
    min_trust: float | None = Field(None, ge=0.0, le=1.0, description="Minimum trust score")
    required_tags: list[str] = Field(default_factory=list, description="MCP must have these tags")
    exclude_mcps: list[str] = Field(default_factory=list, description="MCP names to exclude")


# ── Candidate Details ────────────────────────────────────────────

class RoutingCandidate(BaseModel):
    """A single candidate MCP with scoring breakdown."""

    mcp: MCPServerSummary
    similarity_score: float
    policy_score: float
    historical_score: float
    final_score: float
    policy_violations: list[str] = Field(default_factory=list)
    rejected: bool = False
    rejection_reason: str | None = None


# ── Decision Trace ───────────────────────────────────────────────

class DecisionTrace(BaseModel):
    """Complete explanation of why an MCP was selected."""

    decision_id: uuid.UUID
    query: str
    selected_mcp: MCPServerSummary
    candidates: list[RoutingCandidate]
    reasoning: list[str] = Field(
        description="Step-by-step reasoning chain explaining the selection"
    )
    risk_assessment: dict = Field(
        default_factory=dict,
        description="Risk factors identified during routing",
    )
    policy_checks: list[dict] = Field(
        default_factory=list,
        description="Policy rules evaluated with pass/fail results",
    )
    scoring_weights: dict = Field(
        default_factory=dict,
        description="Weights applied to each scoring dimension",
    )
    execution_time_ms: float
    timestamp: datetime


# ── Response ─────────────────────────────────────────────────────

class RouteResponse(BaseModel):
    """Final routing response returned to the caller."""

    decision_id: uuid.UUID
    selected_mcp: MCPServerSummary
    final_score: float
    trace: DecisionTrace
    alternatives: list[RoutingCandidate] = Field(
        default_factory=list,
        description="Other viable candidates ranked by score",
    )


# ── Feedback ─────────────────────────────────────────────────────

class RoutingFeedback(BaseModel):
    """Feedback on a routing decision to power adaptive learning."""

    decision_id: uuid.UUID
    outcome: str = Field(..., description="success | failure | timeout")
    latency_ms: float | None = None
    error_message: str | None = None
    rating: int | None = Field(None, ge=1, le=5, description="Quality rating 1-5")
    comments: str | None = None
