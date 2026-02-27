"""Semantic Routing Engine — the brain of Obsidian.

Combines vector similarity, policy evaluation, and historical success weighting
to select the optimal MCP server for a given query.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.models.routing import RoutingDecision
from app.schemas.mcp_server import MCPServerSummary
from app.schemas.routing import (
    DecisionTrace,
    RouteRequest,
    RouteResponse,
    RoutingCandidate,
    RoutingFeedback,
)
from app.services.embedding import EmbeddingService
from app.services.policy import PolicyService

logger = get_logger(__name__)
settings = get_settings()

# Scoring weights
WEIGHT_SIMILARITY = 0.50
WEIGHT_POLICY = 0.25
WEIGHT_HISTORICAL = 0.25


class RoutingEngine:
    """Orchestrates the full routing pipeline: embed → match → evaluate → select → trace."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.embedding_service = EmbeddingService(db)
        self.policy_service = PolicyService(db)

    def _compute_historical_score(self, mcp: MCPServer) -> float:
        """Compute a historical performance score based on success rate and latency."""
        success_rate = mcp.success_rate if mcp.total_calls > 0 else 0.5
        # Normalize latency (lower is better, assume 5000ms is worst)
        latency_factor = max(0.0, 1.0 - (mcp.avg_latency_ms / 5000.0))
        # Blend: 70% success rate + 30% latency
        return 0.7 * success_rate + 0.3 * latency_factor

    def _mcp_to_summary(self, mcp: MCPServer) -> MCPServerSummary:
        """Convert an MCP model instance to a lightweight summary."""
        return MCPServerSummary(
            id=mcp.id,
            name=mcp.name,
            display_name=mcp.display_name,
            capabilities=mcp.capabilities or [],
            trust_score=mcp.trust_score,
            cost_per_call=mcp.cost_per_call,
            avg_latency_ms=mcp.avg_latency_ms,
            status=mcp.status.value if hasattr(mcp.status, "value") else mcp.status,
        )

    async def route(self, request: RouteRequest) -> RouteResponse:
        """Execute the full routing pipeline."""
        start_time = time.perf_counter()
        reasoning: list[str] = []

        # ── Step 1: Semantic search ──────────────────────────────
        reasoning.append(f"Received query: '{request.query}'")
        reasoning.append(f"Generating embedding using model '{settings.embedding_model}'")

        similar_mcps = await self.embedding_service.find_similar(
            query_text=request.query,
            limit=settings.max_routing_candidates * 2,  # fetch extra to allow filtering
            min_similarity=settings.similarity_threshold * 0.5,  # relaxed initial filter
        )

        reasoning.append(
            f"Found {len(similar_mcps)} candidate MCPs above minimum similarity threshold"
        )

        if not similar_mcps:
            raise ValueError("No MCP servers matched the query. Register relevant MCPs first.")

        # ── Step 2: Evaluate each candidate ──────────────────────
        candidates: list[RoutingCandidate] = []

        for mcp, similarity_score in similar_mcps:
            # Tag filter
            if request.required_tags:
                if not set(request.required_tags).issubset(set(mcp.tags or [])):
                    continue

            # Exclusion filter
            if mcp.name in request.exclude_mcps:
                continue

            # Policy evaluation
            policy_score, policy_results = await self.policy_service.evaluate_mcp(mcp, request)
            violations = []
            for pr in policy_results:
                violations.extend(pr.violations)

            # Historical score
            historical_score = self._compute_historical_score(mcp)

            # Weighted final score
            final_score = (
                WEIGHT_SIMILARITY * similarity_score
                + WEIGHT_POLICY * policy_score
                + WEIGHT_HISTORICAL * historical_score
            )

            rejected = policy_score == 0.0
            rejection_reason = "; ".join(violations) if rejected else None

            candidate = RoutingCandidate(
                mcp=self._mcp_to_summary(mcp),
                similarity_score=round(similarity_score, 4),
                policy_score=round(policy_score, 4),
                historical_score=round(historical_score, 4),
                final_score=round(final_score, 4),
                policy_violations=violations,
                rejected=rejected,
                rejection_reason=rejection_reason,
            )
            candidates.append(candidate)

        if not candidates:
            raise ValueError("All candidate MCPs were filtered out by policies or constraints.")

        # ── Step 3: Rank and select ──────────────────────────────
        # Sort by final_score descending, non-rejected first
        candidates.sort(key=lambda c: (not c.rejected, c.final_score), reverse=True)

        # Trim to max candidates
        candidates = candidates[: settings.max_routing_candidates]

        selected = candidates[0]
        if selected.rejected:
            raise ValueError(
                f"Top candidate '{selected.mcp.name}' was rejected: {selected.rejection_reason}"
            )

        reasoning.append(f"Selected MCP '{selected.mcp.name}' with score {selected.final_score}")
        reasoning.append(
            f"Scores — similarity: {selected.similarity_score}, "
            f"policy: {selected.policy_score}, "
            f"historical: {selected.historical_score}"
        )

        alternatives = [c for c in candidates[1:] if not c.rejected]
        if alternatives:
            reasoning.append(
                f"Alternative candidates: {[a.mcp.name for a in alternatives]}"
            )

        # ── Step 4: Build risk assessment ────────────────────────
        risk_assessment = {
            "trust_score": selected.mcp.trust_score,
            "cost_per_call": selected.mcp.cost_per_call,
            "has_policy_violations": len(selected.policy_violations) > 0,
            "rejected_candidates": sum(1 for c in candidates if c.rejected),
            "total_candidates": len(candidates),
        }

        # ── Step 5: Persist decision ─────────────────────────────
        elapsed_ms = (time.perf_counter() - start_time) * 1000

        decision = RoutingDecision(
            query=request.query,
            query_context=request.context,
            mcp_server_id=selected.mcp.id,
            similarity_score=selected.similarity_score,
            policy_score=selected.policy_score,
            historical_score=selected.historical_score,
            final_score=selected.final_score,
            candidate_count=len(candidates),
            candidates={"ranked": [c.model_dump() for c in candidates]},
            reasoning_trace={"steps": reasoning},
            risk_assessment=risk_assessment,
            policy_violations={"violations": selected.policy_violations},
            requester=request.requester,
        )
        self.db.add(decision)
        await self.db.flush()
        await self.db.refresh(decision)

        reasoning.append(f"Decision persisted as {decision.id}")
        reasoning.append(f"Total routing time: {elapsed_ms:.2f}ms")

        # ── Step 6: Build trace ──────────────────────────────────
        policy_checks = []
        for c in candidates:
            policy_checks.append({
                "mcp": c.mcp.name,
                "violations": c.policy_violations,
                "rejected": c.rejected,
            })

        trace = DecisionTrace(
            decision_id=decision.id,
            query=request.query,
            selected_mcp=selected.mcp,
            candidates=candidates,
            reasoning=reasoning,
            risk_assessment=risk_assessment,
            policy_checks=policy_checks,
            scoring_weights={
                "similarity": WEIGHT_SIMILARITY,
                "policy": WEIGHT_POLICY,
                "historical": WEIGHT_HISTORICAL,
            },
            execution_time_ms=round(elapsed_ms, 2),
            timestamp=datetime.now(timezone.utc),
        )

        return RouteResponse(
            decision_id=decision.id,
            selected_mcp=selected.mcp,
            final_score=selected.final_score,
            trace=trace,
            alternatives=alternatives,
        )

    async def submit_feedback(self, feedback: RoutingFeedback) -> bool:
        """Process feedback on a routing decision and update MCP stats."""
        from app.models.routing import RoutingDecision as RD
        from sqlalchemy import select

        result = await self.db.execute(
            select(RD).where(RD.id == feedback.decision_id)
        )
        decision = result.scalar_one_or_none()
        if not decision:
            return False

        decision.outcome = feedback.outcome
        decision.latency_ms = feedback.latency_ms
        decision.error_message = feedback.error_message

        # Update MCP stats
        from app.services.registry import MCPRegistryService

        registry = MCPRegistryService(self.db)
        await registry.increment_stats(
            mcp_id=decision.mcp_server_id,
            success=feedback.outcome == "success",
            latency_ms=feedback.latency_ms or 0.0,
        )

        await self.db.flush()
        logger.info(
            "Routing feedback processed",
            decision_id=str(feedback.decision_id),
            outcome=feedback.outcome,
        )
        return True
