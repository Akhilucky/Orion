"""Feedback Learning Loop API — reinforcement signals, overrides, auto-reranking."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.feedback import (
    FeedbackHistoryItem,
    FeedbackRequest,
    FeedbackResponse,
    MCPRanking,
    OverrideRequest,
    OverrideResponse,
    SpecializationReport,
)
from app.services.feedback import FeedbackLearningService

router = APIRouter(prefix="/feedback", tags=["Feedback Learning"])


@router.post("/", response_model=FeedbackResponse)
async def record_feedback(
    payload: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
) -> FeedbackResponse:
    """Record user/system feedback signal for an MCP."""
    svc = FeedbackLearningService(db)
    result = await svc.record_feedback(**payload.model_dump())
    await db.commit()
    return FeedbackResponse(**result)


@router.post("/override", response_model=OverrideResponse)
async def record_override(
    payload: OverrideRequest,
    db: AsyncSession = Depends(get_db),
) -> OverrideResponse:
    """Record a human override of a routing decision."""
    svc = FeedbackLearningService(db)
    result = await svc.record_override(**payload.model_dump())
    await db.commit()
    return OverrideResponse(**result)


@router.get("/rankings", response_model=list[MCPRanking])
async def get_rankings(
    hours: int = Query(168, ge=1, le=720),
    db: AsyncSession = Depends(get_db),
) -> list[MCPRanking]:
    """Get MCP rankings based on cumulative feedback rewards."""
    svc = FeedbackLearningService(db)
    rankings = await svc.compute_mcp_rankings(hours=hours)
    return [MCPRanking(**r) for r in rankings]


@router.get("/specializations", response_model=list[SpecializationReport])
async def discover_specializations(
    min_feedback: int = Query(5, ge=1),
    db: AsyncSession = Depends(get_db),
) -> list[SpecializationReport]:
    """Discover what each MCP is actually best at."""
    svc = FeedbackLearningService(db)
    specs = await svc.discover_specializations(min_feedback=min_feedback)
    return [SpecializationReport(**s) for s in specs]


@router.post("/apply-learning")
async def apply_learning(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Apply accumulated feedback rewards to MCP scores."""
    svc = FeedbackLearningService(db)
    result = await svc.apply_learning_batch()
    await db.commit()
    return result


@router.get("/history", response_model=list[FeedbackHistoryItem])
async def get_history(
    mcp_id: uuid.UUID | None = None,
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> list[FeedbackHistoryItem]:
    """Get recent feedback history."""
    svc = FeedbackLearningService(db)
    records = await svc.get_feedback_history(mcp_id=mcp_id, limit=limit)
    return [FeedbackHistoryItem(**r) for r in records]
