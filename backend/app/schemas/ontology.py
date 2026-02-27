"""Schemas for Ontology / Knowledge Graph."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class NodeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    node_type: str = Field(..., pattern="^(domain|concept|tool|data_source|workflow)$")
    description: str | None = None
    properties: dict = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    mcp_server_id: uuid.UUID | None = None


class NodeResponse(BaseModel):
    id: str
    name: str
    node_type: str
    description: str | None
    properties: dict
    tags: list[str]
    mcp_server_id: str | None


class EdgeCreate(BaseModel):
    source_id: uuid.UUID
    target_id: uuid.UUID
    edge_type: str = Field(
        ...,
        pattern="^(belongs_to|uses|produces|consumes|depends_on|related_to|part_of|executes)$",
    )
    weight: float = Field(1.0, ge=0.0, le=10.0)
    properties: dict = Field(default_factory=dict)


class EdgeResponse(BaseModel):
    id: str
    source_id: str
    target_id: str
    edge_type: str
    weight: float
    properties: dict


class NeighborLayer(BaseModel):
    node: NodeResponse
    edge: EdgeResponse
    depth: int


class NeighborsResponse(BaseModel):
    origin_node_id: str
    depth: int
    layers: list[list[dict]]
    total_nodes: int


class GraphStatsResponse(BaseModel):
    nodes: dict[str, int]
    edges: dict[str, int]


class AutoMapResponse(BaseModel):
    mcp_id: str
    nodes_created: int
    edges_created: int
    nodes: list[dict]
    edges: list[dict]
