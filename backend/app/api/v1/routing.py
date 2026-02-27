"""Routing API — query-to-MCP routing and feedback endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.routing import RoutingDecision
from app.schemas.routing import (
    DecisionTrace,
    RouteRequest,
    RouteResponse,
    RoutingFeedback,
)
from app.services.routing import RoutingEngine

router = APIRouter(prefix="/route", tags=["Routing"])


@router.post("/", response_model=RouteResponse)
async def route_query(
    request: RouteRequest,
    db: AsyncSession = Depends(get_db),
) -> RouteResponse:
    """Route a query to the optimal MCP server.

    Returns the selected MCP, all candidates with scores,
    and a complete decision trace explaining the routing logic.
    """
    engine = RoutingEngine(db)
    try:
        result = await engine.route(request)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return result


@router.post("/feedback", status_code=200)
async def submit_feedback(
    feedback: RoutingFeedback,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Submit feedback on a routing decision for adaptive learning."""
    engine = RoutingEngine(db)
    success = await engine.submit_feedback(feedback)
    if not success:
        raise HTTPException(status_code=404, detail="Routing decision not found")
    return {"status": "feedback_recorded", "decision_id": str(feedback.decision_id)}


@router.get("/decisions/{decision_id}", response_model=DecisionTrace)
async def get_decision_trace(
    decision_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> DecisionTrace:
    """Retrieve the full decision trace for a past routing decision."""
    result = await db.execute(
        select(RoutingDecision).where(RoutingDecision.id == decision_id)
    )
    decision = result.scalar_one_or_none()
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found")

    # Reconstruct trace from stored data
    from app.schemas.mcp_server import MCPServerSummary
    from app.services.registry import MCPRegistryService

    registry = MCPRegistryService(db)
    mcp = await registry.get_by_id(decision.mcp_server_id)
    if not mcp:
        raise HTTPException(status_code=404, detail="Selected MCP no longer exists")

    from app.services.routing import RoutingEngine

    engine = RoutingEngine(db)
    mcp_summary = engine._mcp_to_summary(mcp)

    candidates_data = decision.candidates.get("ranked", [])
    from app.schemas.routing import RoutingCandidate

    candidates = [RoutingCandidate(**c) for c in candidates_data]

    return DecisionTrace(
        decision_id=decision.id,
        query=decision.query,
        selected_mcp=mcp_summary,
        candidates=candidates,
        reasoning=decision.reasoning_trace.get("steps", []),
        risk_assessment=decision.risk_assessment,
        policy_checks=decision.policy_violations,
        scoring_weights={"similarity": 0.5, "policy": 0.25, "historical": 0.25},
        execution_time_ms=decision.latency_ms or 0.0,
        timestamp=decision.created_at,
    )


@router.get("/decisions", response_model=list[dict])
async def list_decisions(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """List recent routing decisions."""
    result = await db.execute(
        select(RoutingDecision)
        .order_by(RoutingDecision.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    decisions = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "query": d.query,
            "mcp_server_id": str(d.mcp_server_id),
            "final_score": d.final_score,
            "outcome": d.outcome.value if hasattr(d.outcome, "value") else d.outcome,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in decisions
    ]
