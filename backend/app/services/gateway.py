"""Model-Agnostic Gateway — model registry, auto-selection, benchmarking, fallback orchestration."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.gateway import AIModel, ModelProvider, ModelStatus

logger = get_logger(__name__)


class GatewayService:
    """Manages the AI model gateway — registration, selection, fallback, benchmarking."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Model CRUD ───────────────────────────────────────────────

    async def register_model(self, **kwargs) -> dict:
        model = AIModel(**kwargs)
        self.db.add(model)
        await self.db.flush()
        return self._model_to_dict(model)

    async def get_model(self, model_id: uuid.UUID) -> dict:
        result = await self.db.execute(select(AIModel).where(AIModel.id == model_id))
        model = result.scalar_one_or_none()
        if not model:
            raise ValueError(f"Model {model_id} not found")
        return self._model_to_dict(model)

    async def list_models(
        self,
        provider: str | None = None,
        status: str | None = None,
        capability: str | None = None,
        enabled_only: bool = True,
    ) -> list[dict]:
        query = select(AIModel).order_by(AIModel.priority.desc())
        if provider:
            query = query.where(AIModel.provider == ModelProvider(provider))
        if status:
            query = query.where(AIModel.status == ModelStatus(status))
        if capability:
            query = query.where(AIModel.capabilities.contains([capability]))
        if enabled_only:
            query = query.where(AIModel.enabled == True)  # noqa: E712
        result = await self.db.execute(query)
        return [self._model_to_dict(m) for m in result.scalars().all()]

    async def update_model(self, model_id: uuid.UUID, **kwargs) -> dict:
        result = await self.db.execute(select(AIModel).where(AIModel.id == model_id))
        model = result.scalar_one_or_none()
        if not model:
            raise ValueError(f"Model {model_id} not found")
        for key, value in kwargs.items():
            if value is not None and hasattr(model, key):
                setattr(model, key, value)
        await self.db.flush()
        return self._model_to_dict(model)

    async def delete_model(self, model_id: uuid.UUID) -> dict:
        result = await self.db.execute(select(AIModel).where(AIModel.id == model_id))
        model = result.scalar_one_or_none()
        if not model:
            raise ValueError(f"Model {model_id} not found")
        await self.db.delete(model)
        return {"deleted": str(model_id)}

    # ── Auto-Selection ───────────────────────────────────────────

    async def select_best_model(
        self,
        required_capabilities: list[str] | None = None,
        max_cost_per_token: float | None = None,
        min_quality: float | None = None,
        max_latency_ms: float | None = None,
        prefer_provider: str | None = None,
    ) -> dict:
        """Select the best model based on requirements and constraints."""
        query = select(AIModel).where(
            and_(AIModel.enabled == True, AIModel.status == ModelStatus.ACTIVE)  # noqa: E712
        )
        result = await self.db.execute(query)
        candidates = list(result.scalars().all())

        # Filter by requirements
        if required_capabilities:
            candidates = [
                m for m in candidates
                if all(cap in (m.capabilities or []) for cap in required_capabilities)
            ]

        if max_cost_per_token is not None:
            candidates = [
                m for m in candidates
                if m.cost_per_input_token <= max_cost_per_token
            ]

        if min_quality is not None:
            candidates = [m for m in candidates if m.avg_quality_score >= min_quality]

        if max_latency_ms is not None:
            candidates = [
                m for m in candidates
                if m.avg_latency_ms <= max_latency_ms or m.avg_latency_ms == 0
            ]

        if not candidates:
            return {"selected": None, "reason": "No models match the given constraints"}

        # Score each candidate
        scored = []
        for m in candidates:
            score = 0.0
            # Quality (40%)
            score += m.avg_quality_score * 0.4
            # Reliability (25%)
            score += m.success_rate * 0.25
            # Cost efficiency (20%) — lower cost = higher score
            max_cost = max(c.cost_per_input_token for c in candidates) or 0.001
            score += (1 - m.cost_per_input_token / max(max_cost, 0.001)) * 0.2
            # Latency (10%) — lower latency = higher score
            max_latency = max(c.avg_latency_ms for c in candidates) or 1
            score += (1 - m.avg_latency_ms / max(max_latency, 1)) * 0.1
            # Priority bonus (5%)
            score += min(m.priority / 10, 1.0) * 0.05

            # Provider preference boost
            if prefer_provider and m.provider.value == prefer_provider:
                score += 0.1

            scored.append((m, round(score, 4)))

        scored.sort(key=lambda x: x[1], reverse=True)
        best = scored[0]

        return {
            "selected": self._model_to_dict(best[0]),
            "score": best[1],
            "candidates_evaluated": len(scored),
            "all_scores": [
                {"model": s[0].name, "score": s[1]} for s in scored[:5]
            ],
        }

    # ── Fallback Chain ───────────────────────────────────────────

    async def get_fallback_chain(self, model_id: uuid.UUID) -> list[dict]:
        """Get the fallback chain for a model."""
        chain = []
        current_id = model_id
        visited: set[str] = set()

        while current_id:
            result = await self.db.execute(
                select(AIModel).where(AIModel.id == current_id)
            )
            model = result.scalar_one_or_none()
            if not model or str(model.id) in visited:
                break
            visited.add(str(model.id))
            chain.append(self._model_to_dict(model))

            # Follow fallback
            if model.fallback_model_name:
                fallback_result = await self.db.execute(
                    select(AIModel).where(AIModel.name == model.fallback_model_name)
                )
                fallback = fallback_result.scalar_one_or_none()
                current_id = fallback.id if fallback else None
            else:
                current_id = None

        return chain

    # ── Benchmarking ─────────────────────────────────────────────

    async def benchmark_report(self) -> dict:
        """Generate a benchmark report comparing all active models."""
        result = await self.db.execute(
            select(AIModel)
            .where(and_(AIModel.enabled == True, AIModel.total_requests > 0))  # noqa: E712
            .order_by(AIModel.avg_quality_score.desc())
        )
        models = result.scalars().all()

        report = []
        for m in models:
            total_tokens = m.total_input_tokens + m.total_output_tokens
            report.append({
                "name": m.name,
                "provider": m.provider.value,
                "quality_score": m.avg_quality_score,
                "reliability": m.success_rate,
                "avg_latency_ms": m.avg_latency_ms,
                "cost_per_1k_tokens": round(
                    (m.cost_per_input_token + m.cost_per_output_token) * 1000, 4
                ),
                "total_requests": m.total_requests,
                "total_tokens": total_tokens,
                "total_cost": m.total_cost,
                "value_score": round(
                    m.avg_quality_score / max(m.cost_per_input_token, 0.0001), 2
                ),
            })

        return {
            "models": report,
            "best_quality": report[0]["name"] if report else None,
            "best_value": (
                max(report, key=lambda x: x["value_score"])["name"] if report else None
            ),
            "most_reliable": (
                max(report, key=lambda x: x["reliability"])["name"] if report else None
            ),
        }

    # ── Record Usage ─────────────────────────────────────────────

    async def record_usage(
        self,
        model_id: uuid.UUID,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float,
        success: bool,
        quality_score: float | None = None,
    ) -> dict:
        """Record usage stats for a model call."""
        result = await self.db.execute(select(AIModel).where(AIModel.id == model_id))
        model = result.scalar_one_or_none()
        if not model:
            raise ValueError(f"Model {model_id} not found")

        model.total_requests += 1
        model.total_input_tokens += input_tokens
        model.total_output_tokens += output_tokens
        cost = (input_tokens * model.cost_per_input_token +
                output_tokens * model.cost_per_output_token)
        model.total_cost += cost

        if not success:
            model.failure_count += 1

        # Update rolling averages
        n = model.total_requests
        model.avg_latency_ms = round(
            model.avg_latency_ms * (n - 1) / n + latency_ms / n, 2
        )
        if quality_score is not None:
            model.avg_quality_score = round(
                model.avg_quality_score * (n - 1) / n + quality_score / n, 4
            )

        # Auto-degrade if reliability drops
        if model.success_rate < 0.9 and n > 10:
            model.status = ModelStatus.DEGRADED

        model.reliability = round(model.success_rate, 4)
        await self.db.flush()

        return {
            "model_id": str(model.id),
            "cost": round(cost, 6),
            "total_cost": round(model.total_cost, 6),
            "reliability": model.reliability,
            "status": model.status.value,
        }

    # ── Helpers ──────────────────────────────────────────────────

    @staticmethod
    def _model_to_dict(model: AIModel) -> dict:
        return {
            "id": str(model.id),
            "name": model.name,
            "display_name": model.display_name,
            "provider": model.provider.value,
            "model_id": model.model_id,
            "status": model.status.value,
            "capabilities": list(model.capabilities or []),
            "max_context_tokens": model.max_context_tokens,
            "supports_streaming": model.supports_streaming,
            "supports_function_calling": model.supports_function_calling,
            "supports_vision": model.supports_vision,
            "cost_per_input_token": model.cost_per_input_token,
            "cost_per_output_token": model.cost_per_output_token,
            "avg_latency_ms": model.avg_latency_ms,
            "avg_quality_score": model.avg_quality_score,
            "reliability": model.reliability,
            "total_requests": model.total_requests,
            "total_cost": model.total_cost,
            "priority": model.priority,
            "enabled": model.enabled,
            "fallback_model_name": model.fallback_model_name,
        }
