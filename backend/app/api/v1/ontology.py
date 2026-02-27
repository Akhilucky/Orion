"""Ontology / Knowledge Graph API — domain mapping, graph traversal, reasoning-based routing."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.ontology import (
    AutoMapResponse,
    EdgeCreate,
    EdgeResponse,
    GraphStatsResponse,
    NeighborsResponse,
    NodeCreate,
    NodeResponse,
)
from app.services.ontology import OntologyService

router = APIRouter(prefix="/ontology", tags=["Ontology & Knowledge Graph"])


# ── Nodes ────────────────────────────────────────────────────

@router.post("/nodes", response_model=NodeResponse)
async def create_node(
    payload: NodeCreate,
    db: AsyncSession = Depends(get_db),
) -> NodeResponse:
    svc = OntologyService(db)
    result = await svc.create_node(**payload.model_dump())
    await db.commit()
    return NodeResponse(**result)


@router.get("/nodes", response_model=list[NodeResponse])
async def list_nodes(
    node_type: str | None = None,
    tag: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
) -> list[NodeResponse]:
    svc = OntologyService(db)
    nodes = await svc.list_nodes(node_type=node_type, tag=tag, limit=limit)
    return [NodeResponse(**n) for n in nodes]


@router.get("/nodes/{node_id}", response_model=NodeResponse)
async def get_node(
    node_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> NodeResponse:
    svc = OntologyService(db)
    return NodeResponse(**await svc.get_node(node_id))


@router.delete("/nodes/{node_id}")
async def delete_node(
    node_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    svc = OntologyService(db)
    result = await svc.delete_node(node_id)
    await db.commit()
    return result


# ── Edges ────────────────────────────────────────────────────

@router.post("/edges", response_model=EdgeResponse)
async def create_edge(
    payload: EdgeCreate,
    db: AsyncSession = Depends(get_db),
) -> EdgeResponse:
    svc = OntologyService(db)
    result = await svc.create_edge(**payload.model_dump())
    await db.commit()
    return EdgeResponse(**result)


@router.delete("/edges/{edge_id}")
async def delete_edge(
    edge_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    svc = OntologyService(db)
    result = await svc.delete_edge(edge_id)
    await db.commit()
    return result


# ── Traversal ────────────────────────────────────────────────

@router.get("/nodes/{node_id}/neighbors", response_model=NeighborsResponse)
async def get_neighbors(
    node_id: uuid.UUID,
    edge_type: str | None = None,
    depth: int = Query(1, ge=1, le=5),
    db: AsyncSession = Depends(get_db),
) -> NeighborsResponse:
    svc = OntologyService(db)
    result = await svc.get_neighbors(node_id, edge_type=edge_type, depth=depth)
    return NeighborsResponse(**result)


@router.get("/domains/{domain_name}/tools", response_model=list[NodeResponse])
async def find_tools_for_domain(
    domain_name: str,
    db: AsyncSession = Depends(get_db),
) -> list[NodeResponse]:
    svc = OntologyService(db)
    tools = await svc.find_tools_for_domain(domain_name)
    return [NodeResponse(**t) for t in tools]


# ── Auto-Map ────────────────────────────────────────────────

@router.post("/auto-map/{mcp_id}", response_model=AutoMapResponse)
async def auto_map_mcp(
    mcp_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> AutoMapResponse:
    svc = OntologyService(db)
    result = await svc.auto_map_mcp(mcp_id)
    await db.commit()
    return AutoMapResponse(**result)


# ── Stats ────────────────────────────────────────────────────

@router.get("/stats", response_model=GraphStatsResponse)
async def graph_stats(
    db: AsyncSession = Depends(get_db),
) -> GraphStatsResponse:
    svc = OntologyService(db)
    return GraphStatsResponse(**await svc.graph_stats())
