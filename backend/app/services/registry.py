"""MCP Registry service — CRUD operations for MCP servers."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.schemas.mcp_server import MCPServerCreate, MCPServerUpdate

logger = get_logger(__name__)


class MCPRegistryService:
    """Manages MCP server lifecycle: registration, updates, queries."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def register(self, payload: MCPServerCreate) -> MCPServer:
        """Register a new MCP server."""
        logger.info("Registering MCP server", name=payload.name)

        mcp = MCPServer(
            name=payload.name,
            display_name=payload.display_name,
            description=payload.description,
            version=payload.version,
            endpoint_url=str(payload.endpoint_url),
            capabilities=payload.capabilities,
            capabilities_description=payload.capabilities_description,
            tools=payload.tools,
            data_classification=payload.data_classification,
            trust_score=payload.trust_score,
            auth_type=payload.auth_type,
            cost_per_call=payload.cost_per_call,
            rate_limit=payload.rate_limit,
            max_tokens=payload.max_tokens,
            allowed_regions=payload.allowed_regions,
            owner=payload.owner,
            tags=payload.tags,
            metadata_extra=payload.metadata_extra,
            is_default=payload.is_default,
        )

        self.db.add(mcp)
        await self.db.flush()
        await self.db.refresh(mcp)

        logger.info("MCP server registered", id=str(mcp.id), name=mcp.name)
        return mcp

    async def get_by_id(self, mcp_id: uuid.UUID) -> MCPServer | None:
        """Retrieve an MCP server by its UUID."""
        result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> MCPServer | None:
        """Retrieve an MCP server by unique name."""
        result = await self.db.execute(select(MCPServer).where(MCPServer.name == name))
        return result.scalar_one_or_none()

    async def list_servers(
        self,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        tags: list[str] | None = None,
        enabled_only: bool = True,
    ) -> tuple[list[MCPServer], int]:
        """List MCP servers with filtering and pagination."""
        query = select(MCPServer)

        if enabled_only:
            query = query.where(MCPServer.enabled.is_(True))
        if status:
            query = query.where(MCPServer.status == status)
        if tags:
            query = query.where(MCPServer.tags.overlap(tags))

        # Count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()

        # Paginate
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(query)
        servers = list(result.scalars().all())

        return servers, total

    async def update(self, mcp_id: uuid.UUID, payload: MCPServerUpdate) -> MCPServer | None:
        """Update an existing MCP server (partial)."""
        mcp = await self.get_by_id(mcp_id)
        if not mcp:
            return None

        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if field == "endpoint_url" and value is not None:
                value = str(value)
            setattr(mcp, field, value)

        await self.db.flush()
        await self.db.refresh(mcp)
        logger.info("MCP server updated", id=str(mcp_id))
        return mcp

    async def delete(self, mcp_id: uuid.UUID) -> bool:
        """Delete (hard) an MCP server."""
        mcp = await self.get_by_id(mcp_id)
        if not mcp:
            return False
        await self.db.delete(mcp)
        await self.db.flush()
        logger.info("MCP server deleted", id=str(mcp_id))
        return True

    async def get_active_servers(self) -> list[MCPServer]:
        """Return all active and enabled MCP servers (for routing)."""
        result = await self.db.execute(
            select(MCPServer).where(
                MCPServer.enabled.is_(True),
                MCPServer.status == "active",
            )
        )
        return list(result.scalars().all())

    async def increment_stats(
        self, mcp_id: uuid.UUID, success: bool, latency_ms: float
    ) -> None:
        """Update call statistics for an MCP server."""
        mcp = await self.get_by_id(mcp_id)
        if not mcp:
            return

        mcp.total_calls += 1
        if success:
            mcp.success_count += 1
        else:
            mcp.failure_count += 1

        # Exponential moving average for latency
        alpha = 0.1
        mcp.avg_latency_ms = alpha * latency_ms + (1 - alpha) * mcp.avg_latency_ms

        await self.db.flush()
