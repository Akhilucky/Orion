"""Simulation API — dry-run, synthetic queries, risk preview, cost estimation."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.simulation import (
    CompareMCPsRequest,
    CompareResponse,
    CostEstimateRequest,
    CostEstimateResponse,
    DryRunRequest,
    DryRunResponse,
    RiskPreviewResponse,
    SyntheticBatchRequest,
    SyntheticBatchResponse,
)
from app.services.simulation import SimulationService

router = APIRouter(prefix="/simulation", tags=["MCP Simulation"])


@router.post("/dry-run", response_model=DryRunResponse)
async def dry_run(
    payload: DryRunRequest,
    db: AsyncSession = Depends(get_db),
) -> DryRunResponse:
    """Simulate a full MCP call without execution."""
    svc = SimulationService(db)
    result = await svc.dry_run(**payload.model_dump())
    return DryRunResponse(**result)


@router.post("/batch", response_model=SyntheticBatchResponse)
async def synthetic_batch(
    payload: SyntheticBatchRequest,
    db: AsyncSession = Depends(get_db),
) -> SyntheticBatchResponse:
    """Run synthetic query batch against an MCP."""
    svc = SimulationService(db)
    result = await svc.synthetic_batch(**payload.model_dump())
    return SyntheticBatchResponse(**result)


@router.get("/risk-preview/{mcp_id}", response_model=RiskPreviewResponse)
async def risk_preview(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> RiskPreviewResponse:
    """Quick risk preview for an MCP."""
    svc = SimulationService(db)
    result = await svc.risk_preview(mcp_id)
    return RiskPreviewResponse(**result)


@router.post("/cost-estimate", response_model=CostEstimateResponse)
async def estimate_cost(
    payload: CostEstimateRequest,
    db: AsyncSession = Depends(get_db),
) -> CostEstimateResponse:
    """Estimate cost for a planned workload."""
    svc = SimulationService(db)
    result = await svc.estimate_cost(**payload.model_dump())
    return CostEstimateResponse(**result)


@router.post("/compare", response_model=CompareResponse)
async def compare_mcps(
    payload: CompareMCPsRequest,
    db: AsyncSession = Depends(get_db),
) -> CompareResponse:
    """Compare multiple MCPs for the same query."""
    svc = SimulationService(db)
    result = await svc.compare_mcps(**payload.model_dump())
    return CompareResponse(**result)
