"""Observability Dashboard API — cost tracking, token usage, failure heatmaps, decision trees."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.observability import (
    CostAnalyticsResponse,
    DashboardSummaryResponse,
    DecisionTreeResponse,
    FailureHeatmapResponse,
    LatencyDistributionResponse,
    RecordEventRequest,
    RecordEventResponse,
    TokenUsageResponse,
)
from app.services.observability import ObservabilityService

router = APIRouter(prefix="/observability", tags=["Observability Dashboard"])


@router.post("/events", response_model=RecordEventResponse)
async def record_event(
    payload: RecordEventRequest,
    db: AsyncSession = Depends(get_db),
) -> RecordEventResponse:
    """Record a telemetry event."""
    svc = ObservabilityService(db)
    result = await svc.record_event(**payload.model_dump())
    await db.commit()
    return RecordEventResponse(**result)


@router.get("/cost", response_model=CostAnalyticsResponse)
async def cost_analytics(
    hours: int = Query(24, ge=1, le=720),
    mcp_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
) -> CostAnalyticsResponse:
    """Get cost-per-query analytics."""
    svc = ObservabilityService(db)
    result = await svc.cost_per_query(hours=hours, mcp_id=mcp_id)
    return CostAnalyticsResponse(**result)


@router.get("/tokens", response_model=TokenUsageResponse)
async def token_usage(
    hours: int = Query(24, ge=1, le=720),
    db: AsyncSession = Depends(get_db),
) -> TokenUsageResponse:
    """Get token usage time series."""
    svc = ObservabilityService(db)
    result = await svc.token_usage(hours=hours)
    return TokenUsageResponse(**result)


@router.get("/failures", response_model=FailureHeatmapResponse)
async def failure_heatmap(
    hours: int = Query(168, ge=1, le=720),
    db: AsyncSession = Depends(get_db),
) -> FailureHeatmapResponse:
    """Get failure heatmap data (MCP × hour-of-day)."""
    svc = ObservabilityService(db)
    result = await svc.failure_heatmap(hours=hours)
    return FailureHeatmapResponse(**result)


@router.get("/latency", response_model=LatencyDistributionResponse)
async def latency_distribution(
    hours: int = Query(24, ge=1, le=720),
    mcp_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
) -> LatencyDistributionResponse:
    """Get latency distribution with percentiles."""
    svc = ObservabilityService(db)
    result = await svc.latency_distribution(hours=hours, mcp_id=mcp_id)
    return LatencyDistributionResponse(**result)


@router.get("/decisions/{decision_id}", response_model=DecisionTreeResponse)
async def decision_tree(
    decision_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> DecisionTreeResponse:
    """Reconstruct the full decision tree for a routing event."""
    svc = ObservabilityService(db)
    result = await svc.decision_tree(decision_id)
    return DecisionTreeResponse(**result)


@router.get("/dashboard", response_model=DashboardSummaryResponse)
async def dashboard_summary(
    hours: int = Query(24, ge=1, le=720),
    db: AsyncSession = Depends(get_db),
) -> DashboardSummaryResponse:
    """Full dashboard summary — one-call aggregation."""
    svc = ObservabilityService(db)
    result = await svc.dashboard_summary(hours=hours)
    return DashboardSummaryResponse(**result)
