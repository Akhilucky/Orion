"""Guardrails Engine — rate limiting, cost ceilings, anomaly detection, kill switch."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.guardrails import (
    Guardrail,
    GuardrailStatus,
    GuardrailType,
    GuardrailViolation,
)
from app.models.mcp_server import MCPServer
from app.models.observability import EventType, ObservabilityEvent

logger = get_logger(__name__)


class GuardrailsEngine:
    """Enforces safety limits: rate limits, cost ceilings, anomaly detection, kill switch."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Guardrail CRUD ───────────────────────────────────────────

    async def create_guardrail(self, **kwargs) -> dict:
        guardrail = Guardrail(**kwargs)
        self.db.add(guardrail)
        await self.db.flush()
        return self._guardrail_to_dict(guardrail)

    async def list_guardrails(
        self,
        guardrail_type: str | None = None,
        mcp_id: uuid.UUID | None = None,
        active_only: bool = True,
    ) -> list[dict]:
        query = select(Guardrail)
        if guardrail_type:
            query = query.where(Guardrail.guardrail_type == GuardrailType(guardrail_type))
        if mcp_id:
            query = query.where(
                (Guardrail.mcp_server_id == mcp_id) | (Guardrail.applies_to_all == True)  # noqa
            )
        if active_only:
            query = query.where(Guardrail.status == GuardrailStatus.ACTIVE)
        result = await self.db.execute(query)
        return [self._guardrail_to_dict(g) for g in result.scalars().all()]

    async def update_guardrail(self, guardrail_id: uuid.UUID, **kwargs) -> dict:
        result = await self.db.execute(
            select(Guardrail).where(Guardrail.id == guardrail_id)
        )
        guardrail = result.scalar_one_or_none()
        if not guardrail:
            raise ValueError(f"Guardrail {guardrail_id} not found")
        for k, v in kwargs.items():
            if v is not None and hasattr(guardrail, k):
                setattr(guardrail, k, v)
        await self.db.flush()
        return self._guardrail_to_dict(guardrail)

    async def delete_guardrail(self, guardrail_id: uuid.UUID) -> dict:
        result = await self.db.execute(
            select(Guardrail).where(Guardrail.id == guardrail_id)
        )
        guardrail = result.scalar_one_or_none()
        if not guardrail:
            raise ValueError(f"Guardrail {guardrail_id} not found")
        await self.db.delete(guardrail)
        return {"deleted": str(guardrail_id)}

    # ── Enforcement ──────────────────────────────────────────────

    async def check_guardrails(
        self,
        mcp_id: uuid.UUID,
        input_tokens: int = 0,
        estimated_cost: float = 0.0,
        requester: str | None = None,
    ) -> dict:
        """Check all applicable guardrails before allowing an MCP call."""
        # Get all active guardrails for this MCP
        guardrails = await self.db.execute(
            select(Guardrail).where(
                and_(
                    Guardrail.status == GuardrailStatus.ACTIVE,
                    (Guardrail.mcp_server_id == mcp_id) | (Guardrail.applies_to_all == True),  # noqa
                )
            )
        )
        rules = guardrails.scalars().all()

        violations = []
        blocked = False

        for rule in rules:
            violation = await self._evaluate_guardrail(
                rule, mcp_id, input_tokens, estimated_cost, requester
            )
            if violation:
                violations.append(violation)
                if violation["action"] == "blocked":
                    blocked = True

        return {
            "mcp_id": str(mcp_id),
            "allowed": not blocked,
            "violations": violations,
            "guardrails_checked": len(rules),
        }

    async def _evaluate_guardrail(
        self,
        guardrail: Guardrail,
        mcp_id: uuid.UUID,
        input_tokens: int,
        estimated_cost: float,
        requester: str | None,
    ) -> dict | None:
        """Evaluate a single guardrail. Returns violation dict if triggered."""
        config = guardrail.config or {}

        if guardrail.guardrail_type == GuardrailType.KILL_SWITCH:
            return await self._check_kill_switch(guardrail, mcp_id, requester)

        elif guardrail.guardrail_type == GuardrailType.RATE_LIMIT:
            return await self._check_rate_limit(guardrail, mcp_id, config, requester)

        elif guardrail.guardrail_type == GuardrailType.COST_CEILING:
            return await self._check_cost_ceiling(guardrail, mcp_id, config, estimated_cost, requester)

        elif guardrail.guardrail_type == GuardrailType.TOKEN_LIMIT:
            return self._check_token_limit(guardrail, mcp_id, config, input_tokens, requester)

        elif guardrail.guardrail_type == GuardrailType.ANOMALY_RULE:
            return await self._check_anomaly(guardrail, mcp_id, config, requester)

        return None

    async def _check_kill_switch(
        self, guardrail: Guardrail, mcp_id: uuid.UUID, requester: str | None
    ) -> dict:
        """Kill switch — always blocks."""
        violation = self._record_violation(
            guardrail, mcp_id, "kill_switch_active", "blocked",
            {"message": "Kill switch is active"}, requester,
        )
        return violation

    async def _check_rate_limit(
        self, guardrail: Guardrail, mcp_id: uuid.UUID,
        config: dict, requester: str | None,
    ) -> dict | None:
        max_requests = config.get("max_requests", 100)
        window_seconds = config.get("window_seconds", 3600)
        since = datetime.now(timezone.utc) - timedelta(seconds=window_seconds)

        count_result = await self.db.execute(
            select(func.count(ObservabilityEvent.id)).where(
                and_(
                    ObservabilityEvent.mcp_server_id == mcp_id,
                    ObservabilityEvent.event_type == EventType.MCP_CALL,
                    ObservabilityEvent.created_at >= since,
                )
            )
        )
        current_count = count_result.scalar() or 0

        if current_count >= max_requests:
            return self._record_violation(
                guardrail, mcp_id, "rate_limit_exceeded", "blocked",
                {
                    "current_requests": current_count,
                    "max_requests": max_requests,
                    "window_seconds": window_seconds,
                },
                requester,
            )
        return None

    async def _check_cost_ceiling(
        self, guardrail: Guardrail, mcp_id: uuid.UUID,
        config: dict, estimated_cost: float, requester: str | None,
    ) -> dict | None:
        max_cost = config.get("max_cost", 50.0)
        window_hours = config.get("window_hours", 24)
        since = datetime.now(timezone.utc) - timedelta(hours=window_hours)

        cost_result = await self.db.execute(
            select(func.coalesce(func.sum(ObservabilityEvent.cost), 0.0)).where(
                and_(
                    ObservabilityEvent.mcp_server_id == mcp_id,
                    ObservabilityEvent.created_at >= since,
                )
            )
        )
        current_cost = float(cost_result.scalar() or 0)

        if current_cost + estimated_cost > max_cost:
            return self._record_violation(
                guardrail, mcp_id, "cost_ceiling_exceeded", "blocked",
                {
                    "current_cost": current_cost,
                    "estimated_additional": estimated_cost,
                    "max_cost": max_cost,
                    "window_hours": window_hours,
                },
                requester,
            )
        return None

    def _check_token_limit(
        self, guardrail: Guardrail, mcp_id: uuid.UUID,
        config: dict, input_tokens: int, requester: str | None,
    ) -> dict | None:
        max_tokens = config.get("max_tokens_per_request", 8000)
        if input_tokens > max_tokens:
            return self._record_violation(
                guardrail, mcp_id, "token_limit_exceeded", "blocked",
                {"input_tokens": input_tokens, "max_tokens": max_tokens},
                requester,
            )
        return None

    async def _check_anomaly(
        self, guardrail: Guardrail, mcp_id: uuid.UUID,
        config: dict, requester: str | None,
    ) -> dict | None:
        metric = config.get("metric", "latency_ms")
        threshold = config.get("threshold", 10000)
        action = config.get("action", "alert")

        # Get recent avg for the metric
        mcp_result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        mcp = mcp_result.scalar_one_or_none()
        if not mcp:
            return None

        current_value = 0.0
        if metric == "latency_ms":
            current_value = mcp.avg_latency_ms
        elif metric == "failure_rate":
            current_value = mcp.failure_count / max(mcp.total_calls, 1)
        elif metric == "drift_score":
            current_value = mcp.drift_score
        elif metric == "cost":
            current_value = mcp.total_cost_incurred

        if current_value > threshold:
            return self._record_violation(
                guardrail, mcp_id, f"anomaly_{metric}", action,
                {"metric": metric, "value": current_value, "threshold": threshold},
                requester,
            )
        return None

    # ── Kill Switch ──────────────────────────────────────────────

    async def activate_kill_switch(
        self, mcp_id: uuid.UUID, reason: str = "manual"
    ) -> dict:
        """Emergency kill switch — immediately block all calls to an MCP."""
        # Check if kill switch already exists
        existing = await self.db.execute(
            select(Guardrail).where(
                and_(
                    Guardrail.mcp_server_id == mcp_id,
                    Guardrail.guardrail_type == GuardrailType.KILL_SWITCH,
                    Guardrail.status == GuardrailStatus.ACTIVE,
                )
            )
        )
        if existing.scalar_one_or_none():
            return {"mcp_id": str(mcp_id), "kill_switch": "already_active"}

        guardrail = Guardrail(
            name=f"kill_switch_{mcp_id}",
            guardrail_type=GuardrailType.KILL_SWITCH,
            status=GuardrailStatus.ACTIVE,
            description=f"Kill switch activated: {reason}",
            mcp_server_id=mcp_id,
            config={"reason": reason, "immediate": True},
        )
        self.db.add(guardrail)

        # Also sandbox the MCP
        mcp_result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        mcp = mcp_result.scalar_one_or_none()
        if mcp:
            mcp.sandbox_mode = True
            mcp.enabled = False

        await self.db.flush()
        return {
            "mcp_id": str(mcp_id),
            "kill_switch": "activated",
            "guardrail_id": str(guardrail.id),
            "reason": reason,
        }

    async def deactivate_kill_switch(self, mcp_id: uuid.UUID) -> dict:
        """Deactivate kill switch for an MCP."""
        result = await self.db.execute(
            select(Guardrail).where(
                and_(
                    Guardrail.mcp_server_id == mcp_id,
                    Guardrail.guardrail_type == GuardrailType.KILL_SWITCH,
                    Guardrail.status == GuardrailStatus.ACTIVE,
                )
            )
        )
        guardrail = result.scalar_one_or_none()
        if guardrail:
            guardrail.status = GuardrailStatus.INACTIVE
            await self.db.flush()

        # Re-enable MCP
        mcp_result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        mcp = mcp_result.scalar_one_or_none()
        if mcp:
            mcp.enabled = True
            await self.db.flush()

        return {"mcp_id": str(mcp_id), "kill_switch": "deactivated"}

    # ── Violations ───────────────────────────────────────────────

    async def get_violations(
        self,
        mcp_id: uuid.UUID | None = None,
        guardrail_id: uuid.UUID | None = None,
        limit: int = 50,
    ) -> list[dict]:
        query = select(GuardrailViolation).order_by(
            GuardrailViolation.created_at.desc()
        ).limit(limit)
        if mcp_id:
            query = query.where(GuardrailViolation.mcp_server_id == mcp_id)
        if guardrail_id:
            query = query.where(GuardrailViolation.guardrail_id == guardrail_id)

        result = await self.db.execute(query)
        return [
            {
                "id": str(v.id),
                "guardrail_id": str(v.guardrail_id),
                "mcp_server_id": str(v.mcp_server_id) if v.mcp_server_id else None,
                "violation_type": v.violation_type,
                "details": v.details,
                "action_taken": v.action_taken,
                "requester": v.requester,
                "created_at": v.created_at.isoformat(),
            }
            for v in result.scalars().all()
        ]

    # ── Helpers ──────────────────────────────────────────────────

    def _record_violation(
        self, guardrail: Guardrail, mcp_id: uuid.UUID,
        violation_type: str, action: str,
        details: dict, requester: str | None,
    ) -> dict:
        """Record a violation and update guardrail stats."""
        violation = GuardrailViolation(
            guardrail_id=guardrail.id,
            mcp_server_id=mcp_id,
            violation_type=violation_type,
            details=details,
            action_taken=action,
            requester=requester,
        )
        self.db.add(violation)

        guardrail.trigger_count += 1
        guardrail.last_triggered = datetime.now(timezone.utc).isoformat()

        return {
            "guardrail_id": str(guardrail.id),
            "guardrail_name": guardrail.name,
            "violation_type": violation_type,
            "action": action,
            "details": details,
        }

    @staticmethod
    def _guardrail_to_dict(guardrail: Guardrail) -> dict:
        return {
            "id": str(guardrail.id),
            "name": guardrail.name,
            "guardrail_type": guardrail.guardrail_type.value,
            "status": guardrail.status.value,
            "description": guardrail.description,
            "mcp_server_id": str(guardrail.mcp_server_id) if guardrail.mcp_server_id else None,
            "applies_to_all": guardrail.applies_to_all,
            "config": guardrail.config,
            "trigger_count": guardrail.trigger_count,
            "last_triggered": guardrail.last_triggered,
        }
