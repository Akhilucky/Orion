"""AI Observability service — analytics, cost tracking, failure heatmaps, decision trees."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, case, cast, func, select, Float as SAFloat
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.models.observability import EventType, ObservabilityEvent
from app.models.routing import RoutingDecision, RoutingOutcome

logger = get_logger(__name__)


class ObservabilityService:
    """Backend for the AI Observability Dashboard."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Event Ingestion ──────────────────────────────────────────

    async def record_event(
        self,
        event_type: str,
        mcp_server_id: uuid.UUID | None = None,
        routing_decision_id: uuid.UUID | None = None,
        latency_ms: float | None = None,
        tokens_used: int | None = None,
        cost: float | None = None,
        success: bool | None = None,
        trace_id: str | None = None,
        requester: str | None = None,
        error_message: str | None = None,
        payload: dict | None = None,
        tags: dict | None = None,
    ) -> dict:
        """Record an observability event."""
        event = ObservabilityEvent(
            event_type=EventType(event_type),
            mcp_server_id=mcp_server_id,
            routing_decision_id=routing_decision_id,
            latency_ms=latency_ms,
            tokens_used=tokens_used,
            cost=cost,
            success=success,
            trace_id=trace_id,
            requester=requester,
            error_message=error_message,
            payload=payload or {},
            tags=tags or {},
        )
        self.db.add(event)
        await self.db.flush()
        return {"event_id": str(event.id), "event_type": event_type}

    # ── Cost Analytics ───────────────────────────────────────────

    async def cost_per_query(
        self, hours: int = 24, mcp_id: uuid.UUID | None = None
    ) -> dict:
        """Get cost breakdown: cost per query, per MCP, total."""
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        filters = [
            ObservabilityEvent.created_at >= since,
            ObservabilityEvent.event_type == EventType.MCP_CALL,
        ]
        if mcp_id:
            filters.append(ObservabilityEvent.mcp_server_id == mcp_id)

        # Overall stats
        overall = await self.db.execute(
            select(
                func.count(ObservabilityEvent.id).label("total_queries"),
                func.coalesce(func.sum(ObservabilityEvent.cost), 0.0).label("total_cost"),
                func.coalesce(func.avg(ObservabilityEvent.cost), 0.0).label("avg_cost"),
                func.coalesce(func.sum(ObservabilityEvent.tokens_used), 0).label("total_tokens"),
            ).where(and_(*filters))
        )
        row = overall.one()

        # Per-MCP breakdown
        per_mcp = await self.db.execute(
            select(
                ObservabilityEvent.mcp_server_id,
                func.count(ObservabilityEvent.id).label("queries"),
                func.coalesce(func.sum(ObservabilityEvent.cost), 0.0).label("cost"),
                func.coalesce(func.sum(ObservabilityEvent.tokens_used), 0).label("tokens"),
            )
            .where(and_(*filters))
            .group_by(ObservabilityEvent.mcp_server_id)
            .order_by(func.sum(ObservabilityEvent.cost).desc())
        )
        breakdown = [
            {
                "mcp_id": str(r.mcp_server_id) if r.mcp_server_id else None,
                "queries": r.queries,
                "cost": float(r.cost),
                "tokens": int(r.tokens),
            }
            for r in per_mcp.all()
        ]

        return {
            "period_hours": hours,
            "total_queries": row.total_queries,
            "total_cost": float(row.total_cost),
            "avg_cost_per_query": float(row.avg_cost),
            "total_tokens": int(row.total_tokens),
            "per_mcp": breakdown,
        }

    # ── Token Usage ──────────────────────────────────────────────

    async def token_usage(self, hours: int = 24, bucket_minutes: int = 60) -> dict:
        """Token usage time series bucketed by interval."""
        since = datetime.now(timezone.utc) - timedelta(hours=hours)

        result = await self.db.execute(
            select(
                func.date_trunc("hour", ObservabilityEvent.created_at).label("bucket"),
                func.coalesce(func.sum(ObservabilityEvent.tokens_used), 0).label("tokens"),
                func.count(ObservabilityEvent.id).label("events"),
            )
            .where(
                and_(
                    ObservabilityEvent.created_at >= since,
                    ObservabilityEvent.tokens_used.isnot(None),
                )
            )
            .group_by("bucket")
            .order_by("bucket")
        )
        buckets = [
            {
                "timestamp": r.bucket.isoformat() if r.bucket else None,
                "tokens": int(r.tokens),
                "events": r.events,
            }
            for r in result.all()
        ]
        return {"period_hours": hours, "buckets": buckets}

    # ── Failure Heatmap ──────────────────────────────────────────

    async def failure_heatmap(self, hours: int = 168) -> dict:
        """Failure rates by MCP and hour-of-day, suitable for heatmap rendering."""
        since = datetime.now(timezone.utc) - timedelta(hours=hours)

        result = await self.db.execute(
            select(
                ObservabilityEvent.mcp_server_id,
                func.extract("hour", ObservabilityEvent.created_at).label("hour_of_day"),
                func.count(ObservabilityEvent.id).label("total"),
                func.sum(
                    case((ObservabilityEvent.success == False, 1), else_=0)  # noqa: E712
                ).label("failures"),
            )
            .where(
                and_(
                    ObservabilityEvent.created_at >= since,
                    ObservabilityEvent.event_type == EventType.MCP_CALL,
                )
            )
            .group_by(ObservabilityEvent.mcp_server_id, "hour_of_day")
            .order_by(ObservabilityEvent.mcp_server_id, "hour_of_day")
        )

        heatmap: dict[str, list[dict]] = {}
        for r in result.all():
            mcp_key = str(r.mcp_server_id) if r.mcp_server_id else "unknown"
            if mcp_key not in heatmap:
                heatmap[mcp_key] = []
            failure_rate = int(r.failures) / max(int(r.total), 1)
            heatmap[mcp_key].append({
                "hour": int(r.hour_of_day),
                "total": int(r.total),
                "failures": int(r.failures),
                "failure_rate": round(failure_rate, 4),
            })

        return {"period_hours": hours, "heatmap": heatmap}

    # ── Latency Distribution ─────────────────────────────────────

    async def latency_distribution(
        self, hours: int = 24, mcp_id: uuid.UUID | None = None
    ) -> dict:
        """Latency percentiles and distribution per MCP."""
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        filters = [
            ObservabilityEvent.created_at >= since,
            ObservabilityEvent.latency_ms.isnot(None),
        ]
        if mcp_id:
            filters.append(ObservabilityEvent.mcp_server_id == mcp_id)

        result = await self.db.execute(
            select(
                ObservabilityEvent.mcp_server_id,
                func.count(ObservabilityEvent.id).label("count"),
                func.avg(ObservabilityEvent.latency_ms).label("avg_ms"),
                func.min(ObservabilityEvent.latency_ms).label("min_ms"),
                func.max(ObservabilityEvent.latency_ms).label("max_ms"),
                func.percentile_cont(0.5).within_group(
                    ObservabilityEvent.latency_ms
                ).label("p50"),
                func.percentile_cont(0.95).within_group(
                    ObservabilityEvent.latency_ms
                ).label("p95"),
                func.percentile_cont(0.99).within_group(
                    ObservabilityEvent.latency_ms
                ).label("p99"),
            )
            .where(and_(*filters))
            .group_by(ObservabilityEvent.mcp_server_id)
        )

        distribution = []
        for r in result.all():
            distribution.append({
                "mcp_id": str(r.mcp_server_id) if r.mcp_server_id else None,
                "count": r.count,
                "avg_ms": round(float(r.avg_ms or 0), 2),
                "min_ms": round(float(r.min_ms or 0), 2),
                "max_ms": round(float(r.max_ms or 0), 2),
                "p50_ms": round(float(r.p50 or 0), 2),
                "p95_ms": round(float(r.p95 or 0), 2),
                "p99_ms": round(float(r.p99 or 0), 2),
            })

        return {"period_hours": hours, "distribution": distribution}

    # ── Decision Tree / Trace ────────────────────────────────────

    async def decision_tree(self, routing_decision_id: uuid.UUID) -> dict:
        """Reconstruct the full decision tree for a routing event."""
        result = await self.db.execute(
            select(RoutingDecision).where(RoutingDecision.id == routing_decision_id)
        )
        decision = result.scalar_one_or_none()
        if not decision:
            raise ValueError(f"Routing decision {routing_decision_id} not found")

        # Fetch associated events
        events = await self.db.execute(
            select(ObservabilityEvent)
            .where(ObservabilityEvent.routing_decision_id == routing_decision_id)
            .order_by(ObservabilityEvent.created_at)
        )
        event_list = events.scalars().all()

        return {
            "decision_id": str(decision.id),
            "query": decision.query,
            "selected_mcp_id": str(decision.mcp_server_id),
            "scores": {
                "similarity": decision.similarity_score,
                "policy": decision.policy_score,
                "historical": decision.historical_score,
                "final": decision.final_score,
            },
            "candidate_count": decision.candidate_count,
            "candidates": decision.candidates,
            "reasoning_trace": decision.reasoning_trace,
            "risk_assessment": decision.risk_assessment,
            "policy_violations": decision.policy_violations,
            "outcome": decision.outcome.value,
            "latency_ms": decision.latency_ms,
            "events": [
                {
                    "id": str(e.id),
                    "type": e.event_type.value,
                    "latency_ms": e.latency_ms,
                    "tokens": e.tokens_used,
                    "cost": e.cost,
                    "success": e.success,
                    "created_at": e.created_at.isoformat(),
                }
                for e in event_list
            ],
        }

    # ── Summary Dashboard ────────────────────────────────────────

    async def dashboard_summary(self, hours: int = 24) -> dict:
        """One-call summary for the full observability dashboard."""
        since = datetime.now(timezone.utc) - timedelta(hours=hours)

        # Counts by event type
        type_counts = await self.db.execute(
            select(
                ObservabilityEvent.event_type,
                func.count(ObservabilityEvent.id).label("count"),
            )
            .where(ObservabilityEvent.created_at >= since)
            .group_by(ObservabilityEvent.event_type)
        )
        event_counts = {r.event_type.value: r.count for r in type_counts.all()}

        # MCP summary
        mcp_stats = await self.db.execute(
            select(
                MCPServer.id,
                MCPServer.name,
                MCPServer.trust_score,
                MCPServer.total_calls,
                MCPServer.success_count,
                MCPServer.failure_count,
                MCPServer.total_tokens_consumed,
                MCPServer.total_cost_incurred,
                MCPServer.sandbox_mode,
                MCPServer.risk_level,
            ).order_by(MCPServer.total_calls.desc())
        )
        mcps = [
            {
                "id": str(r.id),
                "name": r.name,
                "trust_score": r.trust_score,
                "total_calls": r.total_calls,
                "success_rate": r.success_count / max(r.total_calls, 1),
                "tokens": r.total_tokens_consumed,
                "cost": r.total_cost_incurred,
                "sandbox": r.sandbox_mode,
                "risk": r.risk_level,
            }
            for r in mcp_stats.all()
        ]

        # Recent failures
        recent_failures = await self.db.execute(
            select(ObservabilityEvent)
            .where(
                and_(
                    ObservabilityEvent.created_at >= since,
                    ObservabilityEvent.success == False,  # noqa: E712
                )
            )
            .order_by(ObservabilityEvent.created_at.desc())
            .limit(10)
        )
        failures = [
            {
                "id": str(e.id),
                "type": e.event_type.value,
                "mcp_id": str(e.mcp_server_id) if e.mcp_server_id else None,
                "error": e.error_message,
                "created_at": e.created_at.isoformat(),
            }
            for e in recent_failures.scalars().all()
        ]

        return {
            "period_hours": hours,
            "event_counts": event_counts,
            "mcps": mcps,
            "recent_failures": failures,
        }
