"""Embedding service — generates and manages capability embeddings using sentence-transformers."""

from __future__ import annotations

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.mcp_server import MCPServer

logger = get_logger(__name__)
settings = get_settings()

# Lazy-load the model to avoid startup cost if not needed
_model = None


def _get_model():
    """Lazy-load the sentence-transformer model."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading embedding model", model=settings.embedding_model)
        _model = SentenceTransformer(settings.embedding_model)
    return _model


class EmbeddingService:
    """Generates embeddings for MCP capability descriptions and queries."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def embed_text(self, text: str) -> list[float]:
        """Generate an embedding vector for a single text string."""
        model = _get_model()
        embedding = model.encode(text, normalize_embeddings=True)
        return embedding.tolist()

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a batch of texts."""
        model = _get_model()
        embeddings = model.encode(texts, normalize_embeddings=True, batch_size=32)
        return embeddings.tolist()

    def build_capability_text(self, mcp: MCPServer) -> str:
        """Build a rich text representation of an MCP's capabilities for embedding."""
        parts = [
            f"Name: {mcp.display_name}",
            f"Description: {mcp.description}",
        ]

        if mcp.capabilities:
            parts.append(f"Capabilities: {', '.join(mcp.capabilities)}")

        if mcp.capabilities_description:
            parts.append(f"Capability Details: {mcp.capabilities_description}")

        if mcp.tags:
            parts.append(f"Tags: {', '.join(mcp.tags)}")

        if mcp.tools:
            tool_names = list(mcp.tools.keys()) if isinstance(mcp.tools, dict) else []
            if tool_names:
                parts.append(f"Tools: {', '.join(tool_names)}")

        return " | ".join(parts)

    async def index_mcp(self, mcp: MCPServer) -> MCPServer:
        """Generate and store the capability embedding for a single MCP."""
        text = self.build_capability_text(mcp)
        embedding = self.embed_text(text)
        mcp.capability_embedding = embedding
        await self.db.flush()
        logger.info("Indexed MCP embedding", mcp_id=str(mcp.id), text_len=len(text))
        return mcp

    async def reindex_all(self) -> int:
        """Regenerate embeddings for all active MCP servers."""
        result = await self.db.execute(
            select(MCPServer).where(MCPServer.enabled.is_(True))
        )
        servers = list(result.scalars().all())

        if not servers:
            return 0

        texts = [self.build_capability_text(s) for s in servers]
        embeddings = self.embed_batch(texts)

        for server, emb in zip(servers, embeddings):
            server.capability_embedding = emb

        await self.db.flush()
        logger.info("Reindexed all MCP embeddings", count=len(servers))
        return len(servers)

    async def find_similar(
        self,
        query_text: str,
        limit: int = 5,
        min_similarity: float = 0.0,
    ) -> list[tuple[MCPServer, float]]:
        """Find MCP servers most similar to a query using cosine distance.

        Returns list of (MCPServer, similarity_score) tuples, highest first.
        """
        query_embedding = self.embed_text(query_text)

        # Use pgvector's cosine distance operator
        result = await self.db.execute(
            select(
                MCPServer,
                (1 - MCPServer.capability_embedding.cosine_distance(query_embedding)).label(
                    "similarity"
                ),
            )
            .where(
                MCPServer.enabled.is_(True),
                MCPServer.status == "active",
                MCPServer.capability_embedding.isnot(None),
            )
            .order_by(MCPServer.capability_embedding.cosine_distance(query_embedding))
            .limit(limit)
        )

        results = []
        for row in result:
            mcp_server = row[0]
            similarity = float(row[1])
            if similarity >= min_similarity:
                results.append((mcp_server, similarity))

        return results

    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        a_np = np.array(a)
        b_np = np.array(b)
        return float(np.dot(a_np, b_np) / (np.linalg.norm(a_np) * np.linalg.norm(b_np)))
