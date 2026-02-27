"""MCP Registry API — CRUD endpoints for MCP server management."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.mcp_server import (
    MCPServerCreate,
    MCPServerListResponse,
    MCPServerResponse,
    MCPServerUpdate,
)
from app.services.embedding import EmbeddingService
from app.services.registry import MCPRegistryService

router = APIRouter(prefix="/mcps", tags=["MCP Registry"])


@router.post("/", response_model=MCPServerResponse, status_code=201)
async def register_mcp(
    payload: MCPServerCreate,
    db: AsyncSession = Depends(get_db),
) -> MCPServerResponse:
    """Register a new MCP server and index its capabilities."""
    service = MCPRegistryService(db)

    # Check for duplicate name
    existing = await service.get_by_name(payload.name)
    if existing:
        raise HTTPException(status_code=409, detail=f"MCP '{payload.name}' already registered")

    mcp = await service.register(payload)

    # Index capability embedding
    embedding_service = EmbeddingService(db)
    await embedding_service.index_mcp(mcp)

    return MCPServerResponse.model_validate(mcp)


@router.get("/", response_model=MCPServerListResponse)
async def list_mcps(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = None,
    tags: str | None = Query(None, description="Comma-separated tags"),
    db: AsyncSession = Depends(get_db),
) -> MCPServerListResponse:
    """List registered MCP servers with pagination and filtering."""
    service = MCPRegistryService(db)
    tag_list = tags.split(",") if tags else None
    servers, total = await service.list_servers(
        page=page, page_size=page_size, status=status, tags=tag_list
    )
    return MCPServerListResponse(
        items=[MCPServerResponse.model_validate(s) for s in servers],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{mcp_id}", response_model=MCPServerResponse)
async def get_mcp(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> MCPServerResponse:
    """Retrieve a single MCP server by ID."""
    service = MCPRegistryService(db)
    mcp = await service.get_by_id(mcp_id)
    if not mcp:
        raise HTTPException(status_code=404, detail="MCP server not found")
    return MCPServerResponse.model_validate(mcp)


@router.patch("/{mcp_id}", response_model=MCPServerResponse)
async def update_mcp(
    mcp_id: uuid.UUID,
    payload: MCPServerUpdate,
    db: AsyncSession = Depends(get_db),
) -> MCPServerResponse:
    """Partially update an MCP server. Re-indexes embedding if capabilities change."""
    service = MCPRegistryService(db)
    mcp = await service.update(mcp_id, payload)
    if not mcp:
        raise HTTPException(status_code=404, detail="MCP server not found")

    # Re-index if capabilities changed
    if payload.capabilities is not None or payload.capabilities_description is not None:
        embedding_service = EmbeddingService(db)
        await embedding_service.index_mcp(mcp)

    return MCPServerResponse.model_validate(mcp)


@router.delete("/{mcp_id}", status_code=204)
async def delete_mcp(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an MCP server from the registry."""
    service = MCPRegistryService(db)
    deleted = await service.delete(mcp_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="MCP server not found")


@router.post("/reindex", status_code=200)
async def reindex_embeddings(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Regenerate capability embeddings for all active MCP servers."""
    embedding_service = EmbeddingService(db)
    count = await embedding_service.reindex_all()
    return {"reindexed": count}
