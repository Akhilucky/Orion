"""Trust & Risk API — trust scores, drift detection, sandbox management."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.trust import (
    DriftCheckRequest,
    DriftCheckResponse,
    RiskAssessmentResponse,
    SandboxResponse,
    SandboxToggle,
    TrustScoreResponse,
)
from app.services.trust import TrustRiskEngine

router = APIRouter(prefix="/trust", tags=["Trust & Risk"])


@router.get("/{mcp_id}/score", response_model=TrustScoreResponse)
async def compute_trust_score(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> TrustScoreResponse:
    """Compute and return live trust score for an MCP."""
    engine = TrustRiskEngine(db)
    result = await engine.compute_trust_score(mcp_id)
    return TrustScoreResponse(**result)


@router.post("/drift-check", response_model=DriftCheckResponse)
async def check_drift(
    payload: DriftCheckRequest,
    db: AsyncSession = Depends(get_db),
) -> DriftCheckResponse:
    """Check for behavioral drift in MCP responses."""
    engine = TrustRiskEngine(db)
    result = await engine.check_drift(payload.mcp_id, payload.current_response)
    return DriftCheckResponse(**result)


@router.put("/{mcp_id}/sandbox", response_model=SandboxResponse)
async def toggle_sandbox(
    mcp_id: uuid.UUID,
    payload: SandboxToggle,
    db: AsyncSession = Depends(get_db),
) -> SandboxResponse:
    """Enable or disable sandbox mode for an MCP."""
    engine = TrustRiskEngine(db)
    result = await engine.set_sandbox_mode(mcp_id, payload.enabled)
    return SandboxResponse(**result)


@router.post("/auto-sandbox")
async def auto_sandbox(
    threshold: float = Query(0.3, ge=0.0, le=1.0),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Auto-sandbox all MCPs below trust threshold."""
    engine = TrustRiskEngine(db)
    return await engine.auto_sandbox_untrusted(threshold)


@router.get("/{mcp_id}/risk", response_model=RiskAssessmentResponse)
async def assess_risk(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> RiskAssessmentResponse:
    """Generate comprehensive risk assessment for an MCP."""
    engine = TrustRiskEngine(db)
    result = await engine.assess_risk(mcp_id)
    return RiskAssessmentResponse(**result)


@router.post("/recompute-all")
async def recompute_all_trust(
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Recompute trust scores for all active MCPs."""
    engine = TrustRiskEngine(db)
    return await engine.recompute_all_trust_scores()
