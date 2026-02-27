"""Guardrails Engine API — rate limits, cost ceilings, anomaly detection, kill switch."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.guardrails import (
    CheckGuardrailsRequest,
    CheckGuardrailsResponse,
    GuardrailCreate,
    GuardrailResponse,
    GuardrailUpdate,
    KillSwitchRequest,
    KillSwitchResponse,
    ViolationResponse,
)
from app.services.guardrails import GuardrailsEngine

router = APIRouter(prefix="/guardrails", tags=["Guardrails Engine"])


@router.post("/", response_model=GuardrailResponse)
async def create_guardrail(
    payload: GuardrailCreate,
    db: AsyncSession = Depends(get_db),
) -> GuardrailResponse:
    svc = GuardrailsEngine(db)
    result = await svc.create_guardrail(**payload.model_dump())
    await db.commit()
    return GuardrailResponse(**result)


@router.get("/", response_model=list[GuardrailResponse])
async def list_guardrails(
    guardrail_type: str | None = None,
    mcp_id: uuid.UUID | None = None,
    active_only: bool = True,
    db: AsyncSession = Depends(get_db),
) -> list[GuardrailResponse]:
    svc = GuardrailsEngine(db)
    items = await svc.list_guardrails(
        guardrail_type=guardrail_type, mcp_id=mcp_id, active_only=active_only,
    )
    return [GuardrailResponse(**g) for g in items]


@router.patch("/{guardrail_id}", response_model=GuardrailResponse)
async def update_guardrail(
    guardrail_id: uuid.UUID,
    payload: GuardrailUpdate,
    db: AsyncSession = Depends(get_db),
) -> GuardrailResponse:
    svc = GuardrailsEngine(db)
    result = await svc.update_guardrail(guardrail_id, **payload.model_dump(exclude_unset=True))
    await db.commit()
    return GuardrailResponse(**result)


@router.delete("/{guardrail_id}")
async def delete_guardrail(
    guardrail_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    svc = GuardrailsEngine(db)
    result = await svc.delete_guardrail(guardrail_id)
    await db.commit()
    return result


@router.post("/check", response_model=CheckGuardrailsResponse)
async def check_guardrails(
    payload: CheckGuardrailsRequest,
    db: AsyncSession = Depends(get_db),
) -> CheckGuardrailsResponse:
    """Check all guardrails before allowing an MCP call."""
    svc = GuardrailsEngine(db)
    result = await svc.check_guardrails(**payload.model_dump())
    return CheckGuardrailsResponse(**result)


@router.post("/kill-switch", response_model=KillSwitchResponse)
async def activate_kill_switch(
    payload: KillSwitchRequest,
    db: AsyncSession = Depends(get_db),
) -> KillSwitchResponse:
    """Emergency kill switch — immediately block an MCP."""
    svc = GuardrailsEngine(db)
    result = await svc.activate_kill_switch(payload.mcp_id, payload.reason)
    await db.commit()
    return KillSwitchResponse(**result)


@router.delete("/kill-switch/{mcp_id}", response_model=KillSwitchResponse)
async def deactivate_kill_switch(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> KillSwitchResponse:
    """Deactivate kill switch for an MCP."""
    svc = GuardrailsEngine(db)
    result = await svc.deactivate_kill_switch(mcp_id)
    await db.commit()
    return KillSwitchResponse(**result)


@router.get("/violations", response_model=list[ViolationResponse])
async def get_violations(
    mcp_id: uuid.UUID | None = None,
    guardrail_id: uuid.UUID | None = None,
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> list[ViolationResponse]:
    svc = GuardrailsEngine(db)
    violations = await svc.get_violations(
        mcp_id=mcp_id, guardrail_id=guardrail_id, limit=limit,
    )
    return [ViolationResponse(**v) for v in violations]
