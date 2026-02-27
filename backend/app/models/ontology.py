"""Ontology / Knowledge Graph model — domain relationships, tool→data→domain mappings."""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import (
    Enum,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class NodeType(str, enum.Enum):
    DOMAIN = "domain"          # e.g. "finance", "healthcare"
    CONCEPT = "concept"        # e.g. "invoice", "patient_record"
    TOOL = "tool"              # maps to MCP capability
    DATA_SOURCE = "data_source"
    WORKFLOW = "workflow"


class EdgeType(str, enum.Enum):
    BELONGS_TO = "belongs_to"       # concept → domain
    USES = "uses"                   # tool → data_source
    PRODUCES = "produces"           # tool → concept
    CONSUMES = "consumes"           # tool → concept
    DEPENDS_ON = "depends_on"       # tool → tool
    RELATED_TO = "related_to"      # concept → concept
    PART_OF = "part_of"            # workflow → domain
    EXECUTES = "executes"          # workflow → tool


class OntologyNode(Base, UUIDMixin, TimestampMixin):
    """A node in the knowledge graph — domain, concept, tool, or data source."""

    __tablename__ = "ontology_nodes"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    node_type: Mapped[NodeType] = mapped_column(
        Enum(NodeType), nullable=False, index=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    properties: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(100)), nullable=False, default=[])

    # Link to MCP if node_type == "tool"
    mcp_server_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("mcp_servers.id"), nullable=True
    )

    # Edges where this node is source
    outgoing_edges: Mapped[list["OntologyEdge"]] = relationship(
        back_populates="source_node",
        foreign_keys="OntologyEdge.source_id",
        lazy="selectin",
    )

    __table_args__ = (
        UniqueConstraint("name", "node_type", name="uq_node_name_type"),
    )


class OntologyEdge(Base, UUIDMixin, TimestampMixin):
    """A directed edge between two ontology nodes."""

    __tablename__ = "ontology_edges"

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ontology_nodes.id"), nullable=False, index=True
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ontology_nodes.id"), nullable=False, index=True
    )
    edge_type: Mapped[EdgeType] = mapped_column(
        Enum(EdgeType), nullable=False, index=True
    )
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    properties: Mapped[dict] = mapped_column(JSONB, nullable=False, default={})

    source_node: Mapped[OntologyNode] = relationship(
        back_populates="outgoing_edges", foreign_keys=[source_id]
    )
    target_node: Mapped[OntologyNode] = relationship(foreign_keys=[target_id])

    __table_args__ = (
        Index("ix_edge_source_target", "source_id", "target_id"),
        UniqueConstraint("source_id", "target_id", "edge_type", name="uq_edge"),
    )
