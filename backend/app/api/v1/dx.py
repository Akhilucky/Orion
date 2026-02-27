"""Developer Experience API — config management, test harness, sandbox, diagnostics, playground."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.developer_experience import (
    ConfigImportRequest,
    ConfigImportResponse,
    DiagnosticsResponse,
    PlaygroundRequest,
    PlaygroundResponse,
    QuickStartResponse,
    RoutingConfigExport,
    SandboxRequest,
    SandboxResponse,
    TestHarnessRequest,
    TestHarnessResponse,
)
from app.services.developer_experience import DeveloperExperienceService

router = APIRouter(prefix="/dx", tags=["Developer Experience"])


# ── Config Management ────────────────────────────────────────

@router.get("/config/export", response_model=RoutingConfigExport)
async def export_config(
    db: AsyncSession = Depends(get_db),
) -> RoutingConfigExport:
    """Export the full routing configuration as a portable YAML-compatible dict."""
    svc = DeveloperExperienceService(db)
    result = await svc.export_routing_config()
    return RoutingConfigExport(**result)


@router.post("/config/import", response_model=ConfigImportResponse)
async def import_config(
    payload: ConfigImportRequest,
    db: AsyncSession = Depends(get_db),
) -> ConfigImportResponse:
    """Import a routing configuration. Use dry_run=true to validate without applying."""
    svc = DeveloperExperienceService(db)
    result = await svc.import_routing_config(payload.config, dry_run=payload.dry_run)
    if not payload.dry_run:
        await db.commit()
    return ConfigImportResponse(**result)


# ── Test Harness ─────────────────────────────────────────────

@router.post("/test-harness", response_model=TestHarnessResponse)
async def run_test_harness(
    payload: TestHarnessRequest,
    db: AsyncSession = Depends(get_db),
) -> TestHarnessResponse:
    """Run a set of test queries against an MCP in sandbox mode."""
    svc = DeveloperExperienceService(db)
    result = await svc.test_mcp(payload.mcp_id, payload.queries)
    return TestHarnessResponse(**result)


# ── Sandbox ──────────────────────────────────────────────────

@router.post("/sandbox", response_model=SandboxResponse)
async def provision_sandbox(
    payload: SandboxRequest,
    db: AsyncSession = Depends(get_db),
) -> SandboxResponse:
    """Enable sandbox mode for an MCP with conservative default guardrails."""
    svc = DeveloperExperienceService(db)
    result = await svc.provision_sandbox(payload.mcp_id)
    await db.commit()
    return SandboxResponse(**result)


@router.delete("/sandbox/{mcp_id}", response_model=SandboxResponse)
async def deprovision_sandbox(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> SandboxResponse:
    """Disable sandbox mode for an MCP."""
    svc = DeveloperExperienceService(db)
    result = await svc.deprovision_sandbox(mcp_id)
    await db.commit()
    return SandboxResponse(**result)


# ── System Diagnostics ──────────────────────────────────────

@router.get("/diagnostics", response_model=DiagnosticsResponse)
async def system_diagnostics(
    db: AsyncSession = Depends(get_db),
) -> DiagnosticsResponse:
    """Comprehensive system health check."""
    svc = DeveloperExperienceService(db)
    result = await svc.system_diagnostics()
    return DiagnosticsResponse(**result)


# ── Quick Start Guide ───────────────────────────────────────

@router.get("/quick-start", response_model=QuickStartResponse)
async def quick_start(
    db: AsyncSession = Depends(get_db),
) -> QuickStartResponse:
    """Get a contextual quick-start guide based on current system state."""
    svc = DeveloperExperienceService(db)
    result = await svc.quick_start_guide()
    return QuickStartResponse(**result)


# ── Playground ───────────────────────────────────────────────

@router.post("/playground", response_model=PlaygroundResponse)
async def playground(
    payload: PlaygroundRequest,
    db: AsyncSession = Depends(get_db),
) -> PlaygroundResponse:
    """One-shot playground: route a query, simulate execution, return full trace."""
    svc = DeveloperExperienceService(db)
    result = await svc.playground_route(
        query=payload.query,
        context=payload.context,
        mcp_id=payload.mcp_id,
        dry_run=payload.dry_run,
    )
    return PlaygroundResponse(**result)
