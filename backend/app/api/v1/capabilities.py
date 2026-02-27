"""Capability Intelligence API — contract CRUD, versioning, NL translation."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.capability import (
    CapabilityContractCreate,
    CapabilityContractListResponse,
    CapabilityContractResponse,
    CapabilityContractUpdate,
    CapabilityVersionResponse,
    NLCapabilityQuery,
    NLCapabilityResponse,
)
from app.services.capability import CapabilityIntelligenceService

router = APIRouter(prefix="/capabilities", tags=["Capability Intelligence"])


@router.post("/contracts", response_model=CapabilityContractResponse, status_code=201)
async def create_contract(
    payload: CapabilityContractCreate,
    db: AsyncSession = Depends(get_db),
) -> CapabilityContractResponse:
    """Create a machine-readable capability contract for an MCP."""
    svc = CapabilityIntelligenceService(db)
    contract = await svc.create_contract(payload)
    return CapabilityContractResponse.model_validate(contract)


@router.get("/contracts", response_model=CapabilityContractListResponse)
async def list_contracts(
    mcp_server_id: uuid.UUID | None = Query(None),
    domain: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> CapabilityContractListResponse:
    """List all capability contracts, optionally filtered by MCP or domain."""
    svc = CapabilityIntelligenceService(db)
    contracts = await svc.list_contracts(mcp_server_id=mcp_server_id, domain=domain)
    return CapabilityContractListResponse(
        items=[CapabilityContractResponse.model_validate(c) for c in contracts],
        total=len(contracts),
    )


@router.get("/contracts/{contract_id}", response_model=CapabilityContractResponse)
async def get_contract(
    contract_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> CapabilityContractResponse:
    """Get a single capability contract by ID."""
    svc = CapabilityIntelligenceService(db)
    contract = await svc.get_contract(contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    return CapabilityContractResponse.model_validate(contract)


@router.patch("/contracts/{contract_id}", response_model=CapabilityContractResponse)
async def update_contract(
    contract_id: uuid.UUID,
    payload: CapabilityContractUpdate,
    db: AsyncSession = Depends(get_db),
) -> CapabilityContractResponse:
    """Update a capability contract (auto-versions changes)."""
    svc = CapabilityIntelligenceService(db)
    contract = await svc.update_contract(contract_id, payload)
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    return CapabilityContractResponse.model_validate(contract)


@router.delete("/contracts/{contract_id}", status_code=204)
async def delete_contract(
    contract_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a capability contract."""
    svc = CapabilityIntelligenceService(db)
    if not await svc.delete_contract(contract_id):
        raise HTTPException(status_code=404, detail="Contract not found")


@router.get(
    "/contracts/{contract_id}/versions",
    response_model=list[CapabilityVersionResponse],
)
async def get_contract_versions(
    contract_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[CapabilityVersionResponse]:
    """Get version history for a capability contract."""
    svc = CapabilityIntelligenceService(db)
    versions = await svc.get_versions(contract_id)
    return [CapabilityVersionResponse.model_validate(v) for v in versions]


@router.post("/translate", response_model=NLCapabilityResponse)
async def translate_natural_language(
    payload: NLCapabilityQuery,
    db: AsyncSession = Depends(get_db),
) -> NLCapabilityResponse:
    """Translate a natural language query into matching MCP capabilities."""
    svc = CapabilityIntelligenceService(db)
    return await svc.translate_nl_to_capabilities(
        query=payload.query,
        top_k=payload.top_k,
        min_similarity=payload.min_similarity,
    )
