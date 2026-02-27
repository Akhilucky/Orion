"""Feedback Learning Loop — reinforcement signals, human overrides, auto-reranking."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.feedback import FeedbackRecord, FeedbackSignal, FeedbackSource
from app.models.mcp_server import MCPServer
from app.models.routing import RoutingDecision

logger = get_logger(__name__)

# Reward mapping for signals
REWARD_MAP = {
    FeedbackSignal.POSITIVE: 1.0,
    FeedbackSignal.NEGATIVE: -1.0,
    FeedbackSignal.NEUTRAL: 0.0,
    FeedbackSignal.OVERRIDE: -0.5,  # Negative — the system chose wrong
}


class FeedbackLearningService:
    """Reinforcement learning loop for MCP routing optimization."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Record Feedback ──────────────────────────────────────────

    async def record_feedback(
        self,
        mcp_server_id: uuid.UUID,
        signal: str,
        source: str = "user",
        routing_decision_id: uuid.UUID | None = None,
        rating: float | None = None,
        query: str | None = None,
        requester: str | None = None,
        tags: dict | None = None,
        is_override: bool = False,
        override_from_mcp_id: uuid.UUID | None = None,
        override_reason: str | None = None,
    ) -> dict:
        """Record a feedback signal and compute reward."""
        signal_enum = FeedbackSignal(signal)
        reward = REWARD_MAP.get(signal_enum, 0.0)
        if rating is not None:
            reward = (rating - 0.5) * 2  # Map 0–1 to -1–1

        record = FeedbackRecord(
            mcp_server_id=mcp_server_id,
            routing_decision_id=routing_decision_id,
            signal=signal_enum,
            source=FeedbackSource(source),
            rating=rating,
            reward=reward,
            query=query,
            requester=requester,
            tags=tags or {},
            is_override=is_override,
            override_from_mcp_id=override_from_mcp_id,
            override_reason=override_reason,
        )
        self.db.add(record)
        await self.db.flush()

        # Auto-update MCP historical score on every feedback
        await self._update_mcp_historical_score(mcp_server_id)

        return {
            "feedback_id": str(record.id),
            "signal": signal,
            "reward": reward,
            "applied": True,
        }

    # ── Record Override ──────────────────────────────────────────

    async def record_override(
        self,
        routing_decision_id: uuid.UUID,
        correct_mcp_id: uuid.UUID,
        reason: str | None = None,
        requester: str | None = None,
    ) -> dict:
        """Record that a human overrode a routing decision."""
        # Get original decision
        decision_result = await self.db.execute(
            select(RoutingDecision).where(RoutingDecision.id == routing_decision_id)
        )
        decision = decision_result.scalar_one_or_none()
        if not decision:
            raise ValueError(f"Routing decision {routing_decision_id} not found")

        original_mcp_id = decision.mcp_server_id

        # Negative feedback for original choice
        await self.record_feedback(
            mcp_server_id=original_mcp_id,
            signal="override",
            source="override",
            routing_decision_id=routing_decision_id,
            is_override=True,
            override_from_mcp_id=original_mcp_id,
            override_reason=reason,
            requester=requester,
        )

        # Positive feedback for correct choice
        await self.record_feedback(
            mcp_server_id=correct_mcp_id,
            signal="positive",
            source="override",
            routing_decision_id=routing_decision_id,
            query=decision.query,
            requester=requester,
        )

        return {
            "override_recorded": True,
            "original_mcp_id": str(original_mcp_id),
            "correct_mcp_id": str(correct_mcp_id),
            "reason": reason,
        }

    # ── Auto-Reranking ───────────────────────────────────────────

    async def compute_mcp_rankings(self, hours: int = 168) -> list[dict]:
        """Compute MCP rankings based on cumulative feedback rewards."""
        since = datetime.now(timezone.utc) - timedelta(hours=hours)

        result = await self.db.execute(
            select(
                FeedbackRecord.mcp_server_id,
                func.count(FeedbackRecord.id).label("feedback_count"),
                func.sum(FeedbackRecord.reward).label("total_reward"),
                func.avg(FeedbackRecord.reward).label("avg_reward"),
                func.sum(
                    func.cast(FeedbackRecord.is_override, type_=func.bool)
                ).label("override_count"),
            )
            .where(FeedbackRecord.created_at >= since)
            .group_by(FeedbackRecord.mcp_server_id)
            .order_by(func.sum(FeedbackRecord.reward).desc())
        )

        rankings = []
        for row in result.all():
            rankings.append({
                "mcp_id": str(row.mcp_server_id),
                "feedback_count": row.feedback_count,
                "total_reward": float(row.total_reward or 0),
                "avg_reward": round(float(row.avg_reward or 0), 4),
                "override_count": int(row.override_count or 0),
            })
        return rankings

    # ── Specialization Discovery ─────────────────────────────────

    async def discover_specializations(self, min_feedback: int = 5) -> list[dict]:
        """Discover what each MCP is actually best at based on usage patterns."""
        result = await self.db.execute(
            select(
                FeedbackRecord.mcp_server_id,
                FeedbackRecord.query,
                FeedbackRecord.signal,
                FeedbackRecord.reward,
            )
            .where(FeedbackRecord.query.isnot(None))
            .order_by(FeedbackRecord.mcp_server_id)
        )

        # Group by MCP
        mcp_queries: dict[str, list[dict]] = {}
        for row in result.all():
            key = str(row.mcp_server_id)
            if key not in mcp_queries:
                mcp_queries[key] = []
            mcp_queries[key].append({
                "query": row.query,
                "signal": row.signal.value,
                "reward": row.reward,
            })

        specializations = []
        for mcp_id, queries in mcp_queries.items():
            if len(queries) < min_feedback:
                continue

            positive = [q for q in queries if q["reward"] > 0]
            negative = [q for q in queries if q["reward"] < 0]

            specializations.append({
                "mcp_id": mcp_id,
                "total_feedback": len(queries),
                "positive_count": len(positive),
                "negative_count": len(negative),
                "satisfaction_rate": len(positive) / max(len(queries), 1),
                "top_successful_queries": [q["query"] for q in positive[:10]],
                "top_failed_queries": [q["query"] for q in negative[:5]],
            })

        return specializations

    # ── Apply Learning ───────────────────────────────────────────

    async def apply_learning_batch(self) -> dict:
        """Apply accumulated feedback rewards to MCP trust/historical scores."""
        # Get unapplied feedback
        result = await self.db.execute(
            select(
                FeedbackRecord.mcp_server_id,
                func.avg(FeedbackRecord.reward).label("avg_reward"),
                func.count(FeedbackRecord.id).label("count"),
            )
            .where(FeedbackRecord.applied_to_model == False)  # noqa: E712
            .group_by(FeedbackRecord.mcp_server_id)
        )

        updated = 0
        for row in result.all():
            await self._update_mcp_historical_score(row.mcp_server_id)
            # Mark as applied
            await self.db.execute(
                update(FeedbackRecord)
                .where(
                    and_(
                        FeedbackRecord.mcp_server_id == row.mcp_server_id,
                        FeedbackRecord.applied_to_model == False,  # noqa: E712
                    )
                )
                .values(applied_to_model=True)
            )
            updated += 1

        return {"mcps_updated": updated}

    # ── Feedback History ─────────────────────────────────────────

    async def get_feedback_history(
        self,
        mcp_id: uuid.UUID | None = None,
        limit: int = 50,
    ) -> list[dict]:
        """Get recent feedback records."""
        query = select(FeedbackRecord).order_by(FeedbackRecord.created_at.desc()).limit(limit)
        if mcp_id:
            query = query.where(FeedbackRecord.mcp_server_id == mcp_id)

        result = await self.db.execute(query)
        return [
            {
                "id": str(r.id),
                "mcp_server_id": str(r.mcp_server_id),
                "signal": r.signal.value,
                "source": r.source.value,
                "reward": r.reward,
                "rating": r.rating,
                "is_override": r.is_override,
                "query": r.query,
                "created_at": r.created_at.isoformat(),
            }
            for r in result.scalars().all()
        ]

    # ── Internal ─────────────────────────────────────────────────

    async def _update_mcp_historical_score(self, mcp_id: uuid.UUID) -> None:
        """Recompute the historical score for an MCP from its feedback."""
        avg_result = await self.db.execute(
            select(func.avg(FeedbackRecord.reward)).where(
                FeedbackRecord.mcp_server_id == mcp_id
            )
        )
        avg_reward = avg_result.scalar() or 0.0

        # Normalize from [-1, 1] to [0, 1] for trust score influence
        normalized = (float(avg_reward) + 1.0) / 2.0

        # Update MCP trust_score with feedback-weighted adjustment
        mcp_result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        mcp = mcp_result.scalar_one_or_none()
        if mcp:
            # Blend current trust with feedback signal (30% feedback, 70% existing)
            mcp.trust_score = round(0.7 * mcp.trust_score + 0.3 * normalized, 4)
            await self.db.flush()
