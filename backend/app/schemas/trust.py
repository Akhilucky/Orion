"""Pydantic schemas for trust + risk scoring engine."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class TrustScoreResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    trust_score: float
    risk_level: str
    components: dict
    weights: dict
    sandbox_recommended: bool


class DriftCheckRequest(BaseModel):
    mcp_id: uuid.UUID
    current_response: dict = Field(..., description="Latest response from the MCP to check for drift")


class DriftCheckResponse(BaseModel):
    mcp_id: str
    drift_detected: bool
    drift_score: float
    details: list[str]
    current_signature: dict
    recommendation: str


class SandboxToggle(BaseModel):
    enabled: bool


class SandboxResponse(BaseModel):
    mcp_id: str
    sandbox_mode: bool
    reason: str


class RiskAssessmentResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    overall_risk: str
    risk_level: str
    risks: list[dict]
    trust_score: float
    sandbox_mode: bool
    recommendations: list[str]
