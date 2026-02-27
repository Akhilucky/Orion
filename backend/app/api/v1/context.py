"""Context Router API — prompt minimization, redaction, context optimization."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.context_router import (
    BatchContextRequest,
    BatchContextResponse,
    ContextOptimizeRequest,
    ContextOptimizeResponse,
    RedactRequest,
    RedactResponse,
    RedactionPolicySchema,
)
from app.services.context_router import ContextRouter, RedactionPolicy

router = APIRouter(prefix="/context", tags=["Context Router"])


@router.post("/optimize", response_model=ContextOptimizeResponse)
async def optimize_context(
    payload: ContextOptimizeRequest,
    db: AsyncSession = Depends(get_db),
) -> ContextOptimizeResponse:
    """Optimize context for a specific MCP — minimize, redact, trim."""
    from app.services.context_router import ContextRouterRequest

    svc = ContextRouter(db)
    req = ContextRouterRequest(
        mcp_id=payload.mcp_id,
        context=payload.context,
        query=payload.query,
        max_tokens=payload.max_tokens,
        redaction_policy=(
            RedactionPolicy(**payload.redaction_policy.model_dump())
            if payload.redaction_policy
            else None
        ),
        include_only_relevant=payload.include_only_relevant,
    )
    result = await svc.optimize_context(req)
    return ContextOptimizeResponse(**result.model_dump())


@router.post("/redact", response_model=RedactResponse)
async def redact_text(
    payload: RedactRequest,
) -> RedactResponse:
    """Redact PII from arbitrary text (stateless, no DB required)."""
    from app.services.context_router import ContextRouter as CR

    policy = (
        RedactionPolicy(**payload.policy.model_dump())
        if payload.policy
        else RedactionPolicy()
    )
    # Use a dummy session — redaction is pure text processing
    redacted, counts = CR._apply_redaction(None, payload.text, policy)  # type: ignore[arg-type]
    return RedactResponse(
        redacted_text=redacted,
        redactions=counts,
        total_redactions=sum(counts.values()),
    )


@router.post("/batch", response_model=BatchContextResponse)
async def batch_optimize(
    payload: BatchContextRequest,
    db: AsyncSession = Depends(get_db),
) -> BatchContextResponse:
    """Optimize the same context for multiple MCPs simultaneously."""
    from app.services.context_router import ContextRouterRequest

    svc = ContextRouter(db)
    results = []
    total_savings = 0
    total_cost = 0.0

    for mcp_id in payload.mcp_ids:
        req = ContextRouterRequest(
            mcp_id=mcp_id,
            context=payload.context,
            query=payload.query,
            max_tokens=payload.max_tokens,
            redaction_policy=(
                RedactionPolicy(**payload.redaction_policy.model_dump())
                if payload.redaction_policy
                else None
            ),
            include_only_relevant=True,
        )
        try:
            result = await svc.optimize_context(req)
            results.append(ContextOptimizeResponse(**result.model_dump()))
            total_savings += result.token_savings
            total_cost += result.estimated_cost_savings
        except ValueError:
            continue  # Skip unknown MCPs

    return BatchContextResponse(
        results=results,
        total_token_savings=total_savings,
        total_cost_savings=round(total_cost, 6),
    )
