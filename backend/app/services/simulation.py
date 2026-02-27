"""MCP Simulation Environment — dry-run, synthetic queries, risk preview, cost estimation, failure simulation."""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.models.capability import CapabilityContract
from app.services.trust import TrustRiskEngine
from app.services.context_router import ContextRouter, ContextRouterRequest

logger = get_logger(__name__)


class SimulationService:
    """Simulates MCP calls without executing — risk preview, cost estimation, failure modes."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Dry Run ──────────────────────────────────────────────────

    async def dry_run(
        self,
        mcp_id: uuid.UUID,
        query: str,
        context: str = "",
        simulate_failures: bool = False,
    ) -> dict:
        """Simulate a full routing + execution cycle without calling the real MCP."""
        mcp = await self._get_mcp(mcp_id)
        if not mcp:
            raise ValueError(f"MCP {mcp_id} not found")

        # Step 1: Trust assessment
        trust_engine = TrustRiskEngine(self.db)
        trust_result = await trust_engine.compute_trust_score(mcp_id)
        risk_result = await trust_engine.assess_risk(mcp_id)

        # Step 2: Context optimization preview
        context_preview = None
        if context:
            ctx_router = ContextRouter(self.db)
            ctx_req = ContextRouterRequest(
                mcp_id=mcp_id, context=context, query=query
            )
            ctx_result = await ctx_router.optimize_context(ctx_req)
            context_preview = {
                "original_tokens": ctx_result.original_tokens,
                "optimized_tokens": ctx_result.optimized_tokens,
                "reduction_percent": ctx_result.reduction_percent,
                "redactions": ctx_result.redactions,
            }

        # Step 3: Cost estimation
        estimated_tokens = len(query) // 4 + (len(context) // 4 if context else 0)
        estimated_cost = estimated_tokens * mcp.cost_per_call / max(mcp.max_tokens or 4096, 1)

        # Step 4: Latency estimation
        estimated_latency = mcp.avg_latency_ms or 100.0

        # Step 5: Failure simulation
        failure_sim = None
        if simulate_failures:
            failure_sim = self._simulate_failure_modes(mcp)

        return {
            "mcp_id": str(mcp.id),
            "mcp_name": mcp.name,
            "query": query,
            "dry_run": True,
            "trust": {
                "score": trust_result["trust_score"],
                "risk_level": trust_result["risk_level"],
            },
            "risk_assessment": {
                "overall_risk": risk_result["overall_risk"],
                "risk_categories": risk_result["risk_categories"],
            },
            "context_optimization": context_preview,
            "cost_estimate": {
                "estimated_tokens": estimated_tokens,
                "estimated_cost": round(estimated_cost, 6),
                "cost_per_call": mcp.cost_per_call,
            },
            "latency_estimate": {
                "avg_ms": estimated_latency,
                "p95_estimate_ms": estimated_latency * 2.5,
            },
            "failure_simulation": failure_sim,
            "sandbox_mode": mcp.sandbox_mode,
            "warnings": self._generate_warnings(mcp, trust_result),
        }

    # ── Synthetic Query Batch ────────────────────────────────────

    async def synthetic_batch(
        self,
        mcp_id: uuid.UUID,
        queries: list[str],
        context: str = "",
    ) -> dict:
        """Run a batch of synthetic queries against an MCP (no real execution)."""
        results = []
        for q in queries:
            result = await self.dry_run(mcp_id, q, context)
            results.append(result)

        total_cost = sum(r["cost_estimate"]["estimated_cost"] for r in results)
        total_tokens = sum(r["cost_estimate"]["estimated_tokens"] for r in results)
        avg_latency = (
            sum(r["latency_estimate"]["avg_ms"] for r in results) / max(len(results), 1)
        )

        return {
            "mcp_id": str(mcp_id),
            "query_count": len(queries),
            "results": results,
            "aggregate": {
                "total_estimated_cost": round(total_cost, 6),
                "total_estimated_tokens": total_tokens,
                "avg_estimated_latency_ms": round(avg_latency, 2),
            },
        }

    # ── Risk Preview ─────────────────────────────────────────────

    async def risk_preview(self, mcp_id: uuid.UUID) -> dict:
        """Quick risk preview without full simulation."""
        mcp = await self._get_mcp(mcp_id)
        if not mcp:
            raise ValueError(f"MCP {mcp_id} not found")

        trust_engine = TrustRiskEngine(self.db)
        risk = await trust_engine.assess_risk(mcp_id)
        trust = await trust_engine.compute_trust_score(mcp_id)

        return {
            "mcp_id": str(mcp.id),
            "mcp_name": mcp.name,
            "trust_score": trust["trust_score"],
            "risk_level": risk["overall_risk"],
            "risk_categories": risk["risk_categories"],
            "recommendations": risk["recommendations"],
            "sandbox_mode": mcp.sandbox_mode,
            "safe_to_use": risk["overall_risk"] in ("low", "medium") and not mcp.sandbox_mode,
        }

    # ── Cost Estimator ───────────────────────────────────────────

    async def estimate_cost(
        self,
        mcp_id: uuid.UUID,
        input_tokens: int,
        expected_calls: int = 1,
    ) -> dict:
        """Estimate cost for a planned workload."""
        mcp = await self._get_mcp(mcp_id)
        if not mcp:
            raise ValueError(f"MCP {mcp_id} not found")

        cost_per_call = mcp.cost_per_call
        total_cost = cost_per_call * expected_calls
        token_cost = (input_tokens / max(mcp.max_tokens or 4096, 1)) * cost_per_call * expected_calls

        return {
            "mcp_id": str(mcp.id),
            "mcp_name": mcp.name,
            "cost_per_call": cost_per_call,
            "expected_calls": expected_calls,
            "input_tokens": input_tokens,
            "estimated_total_cost": round(total_cost, 6),
            "estimated_token_cost": round(token_cost, 6),
            "estimated_latency_total_ms": (mcp.avg_latency_ms or 100.0) * expected_calls,
            "historical_stats": {
                "total_calls": mcp.total_calls,
                "total_cost_incurred": mcp.total_cost_incurred,
                "total_tokens_consumed": mcp.total_tokens_consumed,
            },
        }

    # ── Compare MCPs ─────────────────────────────────────────────

    async def compare_mcps(
        self,
        mcp_ids: list[uuid.UUID],
        query: str,
        context: str = "",
    ) -> dict:
        """Compare multiple MCPs for the same query — cost, risk, latency."""
        comparisons = []
        for mcp_id in mcp_ids:
            try:
                result = await self.dry_run(mcp_id, query, context)
                comparisons.append(result)
            except ValueError:
                continue

        # Rank by composite score
        for c in comparisons:
            trust = c["trust"]["score"]
            cost = c["cost_estimate"]["estimated_cost"]
            latency = c["latency_estimate"]["avg_ms"]
            # Lower cost and latency are better, higher trust is better
            c["composite_score"] = round(
                trust * 0.5 + (1 / max(cost, 0.0001)) * 0.3 + (1 / max(latency, 1)) * 0.2,
                4,
            )

        comparisons.sort(key=lambda x: x["composite_score"], reverse=True)

        return {
            "query": query,
            "comparisons": comparisons,
            "recommended_mcp_id": comparisons[0]["mcp_id"] if comparisons else None,
        }

    # ── Failure Simulation ───────────────────────────────────────

    def _simulate_failure_modes(self, mcp: MCPServer) -> dict:
        """Simulate possible failure modes for an MCP."""
        failure_rate = mcp.failure_count / max(mcp.total_calls, 1)
        modes = []

        if failure_rate > 0.1:
            modes.append({
                "mode": "high_failure_rate",
                "probability": round(failure_rate, 4),
                "impact": "high",
                "description": f"Historical failure rate is {failure_rate:.1%}",
            })

        if (mcp.avg_latency_ms or 0) > 5000:
            modes.append({
                "mode": "timeout",
                "probability": 0.15,
                "impact": "medium",
                "description": "High average latency increases timeout risk",
            })

        if mcp.drift_score > 0.5:
            modes.append({
                "mode": "behavioral_drift",
                "probability": round(mcp.drift_score, 4),
                "impact": "high",
                "description": "Significant deviation from expected behavior",
            })

        if mcp.rate_limit and mcp.total_calls > mcp.rate_limit * 0.8:
            modes.append({
                "mode": "rate_limited",
                "probability": 0.3,
                "impact": "medium",
                "description": "Approaching rate limit",
            })

        if not modes:
            modes.append({
                "mode": "nominal",
                "probability": 1 - failure_rate,
                "impact": "none",
                "description": "Operating normally within parameters",
            })

        return {
            "overall_failure_probability": round(failure_rate, 4),
            "modes": modes,
        }

    def _generate_warnings(self, mcp: MCPServer, trust: dict) -> list[str]:
        """Generate simulation warnings."""
        warnings = []
        if trust["trust_score"] < 0.3:
            warnings.append("LOW TRUST: Consider using a more trusted alternative")
        if mcp.sandbox_mode:
            warnings.append("SANDBOX: MCP is in restricted sandbox mode")
        if mcp.pii_exposure:
            warnings.append("PII: This MCP may be exposed to sensitive data")
        if mcp.drift_score > 0.5:
            warnings.append("DRIFT: Behavioral drift detected in recent responses")
        if trust["risk_level"] in ("high", "critical"):
            warnings.append(f"RISK: Overall risk level is {trust['risk_level']}")
        return warnings

    async def _get_mcp(self, mcp_id: uuid.UUID) -> MCPServer | None:
        result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        return result.scalar_one_or_none()
