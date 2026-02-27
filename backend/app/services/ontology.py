"""Ontology / Knowledge Graph service — domain mapping, graph traversal, reasoning-based routing."""

from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.models.ontology import EdgeType, NodeType, OntologyEdge, OntologyNode

logger = get_logger(__name__)


class OntologyService:
    """Manages the knowledge graph: nodes, edges, traversal, reasoning."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Node CRUD ────────────────────────────────────────────────

    async def create_node(
        self,
        name: str,
        node_type: str,
        description: str | None = None,
        properties: dict | None = None,
        tags: list[str] | None = None,
        mcp_server_id: uuid.UUID | None = None,
    ) -> dict:
        node = OntologyNode(
            name=name,
            node_type=NodeType(node_type),
            description=description,
            properties=properties or {},
            tags=tags or [],
            mcp_server_id=mcp_server_id,
        )
        self.db.add(node)
        await self.db.flush()
        return self._node_to_dict(node)

    async def get_node(self, node_id: uuid.UUID) -> dict:
        result = await self.db.execute(select(OntologyNode).where(OntologyNode.id == node_id))
        node = result.scalar_one_or_none()
        if not node:
            raise ValueError(f"Node {node_id} not found")
        return self._node_to_dict(node)

    async def list_nodes(
        self,
        node_type: str | None = None,
        tag: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        query = select(OntologyNode).limit(limit)
        if node_type:
            query = query.where(OntologyNode.node_type == NodeType(node_type))
        if tag:
            query = query.where(OntologyNode.tags.contains([tag]))
        result = await self.db.execute(query)
        return [self._node_to_dict(n) for n in result.scalars().all()]

    async def delete_node(self, node_id: uuid.UUID) -> dict:
        # Delete edges first
        await self.db.execute(
            delete(OntologyEdge).where(
                (OntologyEdge.source_id == node_id) | (OntologyEdge.target_id == node_id)
            )
        )
        result = await self.db.execute(select(OntologyNode).where(OntologyNode.id == node_id))
        node = result.scalar_one_or_none()
        if not node:
            raise ValueError(f"Node {node_id} not found")
        await self.db.delete(node)
        return {"deleted": str(node_id)}

    # ── Edge CRUD ────────────────────────────────────────────────

    async def create_edge(
        self,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
        edge_type: str,
        weight: float = 1.0,
        properties: dict | None = None,
    ) -> dict:
        edge = OntologyEdge(
            source_id=source_id,
            target_id=target_id,
            edge_type=EdgeType(edge_type),
            weight=weight,
            properties=properties or {},
        )
        self.db.add(edge)
        await self.db.flush()
        return self._edge_to_dict(edge)

    async def delete_edge(self, edge_id: uuid.UUID) -> dict:
        result = await self.db.execute(select(OntologyEdge).where(OntologyEdge.id == edge_id))
        edge = result.scalar_one_or_none()
        if not edge:
            raise ValueError(f"Edge {edge_id} not found")
        await self.db.delete(edge)
        return {"deleted": str(edge_id)}

    # ── Graph Traversal ──────────────────────────────────────────

    async def get_neighbors(
        self,
        node_id: uuid.UUID,
        edge_type: str | None = None,
        depth: int = 1,
    ) -> dict:
        """Get neighboring nodes up to N hops, optionally filtered by edge type."""
        visited: set[uuid.UUID] = set()
        layers: list[list[dict]] = []

        current_ids = {node_id}
        for d in range(depth):
            if not current_ids:
                break
            visited.update(current_ids)

            filters = [OntologyEdge.source_id.in_(current_ids)]
            if edge_type:
                filters.append(OntologyEdge.edge_type == EdgeType(edge_type))

            result = await self.db.execute(
                select(OntologyEdge).where(and_(*filters))
            )
            edges = result.scalars().all()

            layer_nodes = []
            next_ids: set[uuid.UUID] = set()
            for e in edges:
                if e.target_id not in visited:
                    # Fetch target node
                    node_result = await self.db.execute(
                        select(OntologyNode).where(OntologyNode.id == e.target_id)
                    )
                    target = node_result.scalar_one_or_none()
                    if target:
                        layer_nodes.append({
                            "node": self._node_to_dict(target),
                            "edge": self._edge_to_dict(e),
                            "depth": d + 1,
                        })
                        next_ids.add(e.target_id)

            layers.append(layer_nodes)
            current_ids = next_ids

        return {
            "origin_node_id": str(node_id),
            "depth": depth,
            "layers": layers,
            "total_nodes": sum(len(layer) for layer in layers),
        }

    # ── Domain-Based Routing ─────────────────────────────────────

    async def find_tools_for_domain(self, domain_name: str) -> list[dict]:
        """Find all MCP tools that serve a specific domain via graph traversal."""
        # Find the domain node
        domain_result = await self.db.execute(
            select(OntologyNode).where(
                and_(
                    OntologyNode.name == domain_name,
                    OntologyNode.node_type == NodeType.DOMAIN,
                )
            )
        )
        domain_node = domain_result.scalar_one_or_none()
        if not domain_node:
            return []

        # Find all tools connected to this domain (directly or through concepts)
        tools = []

        # Direct tool → domain edges
        edges_result = await self.db.execute(
            select(OntologyEdge).where(
                and_(
                    OntologyEdge.target_id == domain_node.id,
                    OntologyEdge.edge_type.in_([EdgeType.BELONGS_TO, EdgeType.PART_OF]),
                )
            )
        )
        for edge in edges_result.scalars().all():
            node_result = await self.db.execute(
                select(OntologyNode).where(
                    and_(
                        OntologyNode.id == edge.source_id,
                        OntologyNode.node_type == NodeType.TOOL,
                    )
                )
            )
            tool_node = node_result.scalar_one_or_none()
            if tool_node:
                tools.append(self._node_to_dict(tool_node))

        # Concept-mediated: concept → domain, tool → concept
        concept_edges = await self.db.execute(
            select(OntologyEdge.source_id).where(
                and_(
                    OntologyEdge.target_id == domain_node.id,
                    OntologyEdge.edge_type == EdgeType.BELONGS_TO,
                )
            )
        )
        concept_ids = [r.source_id for r in concept_edges.all()]

        if concept_ids:
            tool_edges = await self.db.execute(
                select(OntologyEdge).where(
                    and_(
                        OntologyEdge.target_id.in_(concept_ids),
                        OntologyEdge.edge_type.in_([EdgeType.PRODUCES, EdgeType.CONSUMES, EdgeType.USES]),
                    )
                )
            )
            for edge in tool_edges.scalars().all():
                node_result = await self.db.execute(
                    select(OntologyNode).where(
                        and_(
                            OntologyNode.id == edge.source_id,
                            OntologyNode.node_type == NodeType.TOOL,
                        )
                    )
                )
                tool_node = node_result.scalar_one_or_none()
                if tool_node and not any(t["id"] == str(tool_node.id) for t in tools):
                    tools.append(self._node_to_dict(tool_node))

        return tools

    # ── Graph Stats ──────────────────────────────────────────────

    async def graph_stats(self) -> dict:
        """Get knowledge graph statistics."""
        node_counts = await self.db.execute(
            select(OntologyNode.node_type, func.count(OntologyNode.id))
            .group_by(OntologyNode.node_type)
        )
        edge_counts = await self.db.execute(
            select(OntologyEdge.edge_type, func.count(OntologyEdge.id))
            .group_by(OntologyEdge.edge_type)
        )

        return {
            "nodes": {r[0].value: r[1] for r in node_counts.all()},
            "edges": {r[0].value: r[1] for r in edge_counts.all()},
        }

    # ── Auto-Map MCPs ────────────────────────────────────────────

    async def auto_map_mcp(self, mcp_id: uuid.UUID) -> dict:
        """Automatically create ontology nodes/edges for an MCP based on its metadata."""
        mcp_result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        mcp = mcp_result.scalar_one_or_none()
        if not mcp:
            raise ValueError(f"MCP {mcp_id} not found")

        created_nodes = []
        created_edges = []

        # Create tool node for the MCP
        tool_node = OntologyNode(
            name=mcp.name,
            node_type=NodeType.TOOL,
            description=mcp.description,
            properties={"endpoint": mcp.endpoint_url, "version": mcp.version},
            tags=list(mcp.tags or []),
            mcp_server_id=mcp.id,
        )
        self.db.add(tool_node)
        await self.db.flush()
        created_nodes.append(self._node_to_dict(tool_node))

        # Create concept nodes from capabilities
        for capability in (mcp.capabilities or []):
            # Check if concept already exists
            existing = await self.db.execute(
                select(OntologyNode).where(
                    and_(
                        OntologyNode.name == capability,
                        OntologyNode.node_type == NodeType.CONCEPT,
                    )
                )
            )
            concept = existing.scalar_one_or_none()
            if not concept:
                concept = OntologyNode(
                    name=capability,
                    node_type=NodeType.CONCEPT,
                    description=f"Capability: {capability}",
                )
                self.db.add(concept)
                await self.db.flush()
                created_nodes.append(self._node_to_dict(concept))

            # Edge: tool → concept (PRODUCES)
            edge = OntologyEdge(
                source_id=tool_node.id,
                target_id=concept.id,
                edge_type=EdgeType.PRODUCES,
            )
            self.db.add(edge)
            await self.db.flush()
            created_edges.append(self._edge_to_dict(edge))

        # Create domain nodes from tags
        for tag in (mcp.tags or []):
            existing = await self.db.execute(
                select(OntologyNode).where(
                    and_(
                        OntologyNode.name == tag,
                        OntologyNode.node_type == NodeType.DOMAIN,
                    )
                )
            )
            domain = existing.scalar_one_or_none()
            if not domain:
                domain = OntologyNode(
                    name=tag,
                    node_type=NodeType.DOMAIN,
                )
                self.db.add(domain)
                await self.db.flush()
                created_nodes.append(self._node_to_dict(domain))

            edge = OntologyEdge(
                source_id=tool_node.id,
                target_id=domain.id,
                edge_type=EdgeType.BELONGS_TO,
            )
            self.db.add(edge)
            await self.db.flush()
            created_edges.append(self._edge_to_dict(edge))

        return {
            "mcp_id": str(mcp.id),
            "nodes_created": len(created_nodes),
            "edges_created": len(created_edges),
            "nodes": created_nodes,
            "edges": created_edges,
        }

    # ── Helpers ──────────────────────────────────────────────────

    @staticmethod
    def _node_to_dict(node: OntologyNode) -> dict:
        return {
            "id": str(node.id),
            "name": node.name,
            "node_type": node.node_type.value,
            "description": node.description,
            "properties": node.properties,
            "tags": list(node.tags or []),
            "mcp_server_id": str(node.mcp_server_id) if node.mcp_server_id else None,
        }

    @staticmethod
    def _edge_to_dict(edge: OntologyEdge) -> dict:
        return {
            "id": str(edge.id),
            "source_id": str(edge.source_id),
            "target_id": str(edge.target_id),
            "edge_type": edge.edge_type.value,
            "weight": edge.weight,
            "properties": edge.properties,
        }


# Need func import
from sqlalchemy import func  # noqa: E402
