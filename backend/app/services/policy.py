"""Policy enforcement service — evaluates routing constraints."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.models.policy import Policy
from app.schemas.policy import PolicyEvaluationResult
from app.schemas.routing import RouteRequest

logger = get_logger(__name__)
settings = get_settings()

# Data classification hierarchy (lower index = less sensitive)
DATA_CLASSIFICATION_ORDER = ["public", "internal", "confidential", "restricted"]


class PolicyService:
    """Evaluates MCP candidates against registered policies."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_active_policies(self) -> list[Policy]:
        """Load all enabled policies, ordered by priority."""
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        result = await self.db.execute(
            select(Policy).where(Policy.enabled.is_(True))
        )
        policies = list(result.scalars().all())
        policies.sort(key=lambda p: priority_order.get(p.priority.value, 99))
        return policies

    def _applies_to_mcp(self, policy: Policy, mcp: MCPServer) -> bool:
        """Check whether a policy applies to this MCP."""
        # If no targeting, applies to all
        if not policy.applies_to_mcps and not policy.applies_to_tags:
            return True

        if policy.applies_to_mcps and mcp.name in policy.applies_to_mcps:
            return True

        if policy.applies_to_tags and mcp.tags:
            if set(policy.applies_to_tags) & set(mcp.tags):
                return True

        return False

    def evaluate_policy(
        self,
        policy: Policy,
        mcp: MCPServer,
        request: RouteRequest,
    ) -> PolicyEvaluationResult:
        """Evaluate a single policy against an MCP for a given request."""
        violations: list[str] = []
        details: dict = {}

        if not self._applies_to_mcp(policy, mcp):
            return PolicyEvaluationResult(
                policy_id=policy.id,
                policy_name=policy.name,
                policy_type=policy.policy_type.value,
                passed=True,
                score=1.0,
                violations=[],
                details={"skipped": True, "reason": "Policy does not target this MCP"},
            )

        policy_type = policy.policy_type.value

        # ── Region Lock ──────────────────────────────────────────
        if policy_type == "region_lock":
            if policy.allowed_regions:
                if request.preferred_region and request.preferred_region not in policy.allowed_regions:
                    violations.append(
                        f"Requested region '{request.preferred_region}' not in allowed: {policy.allowed_regions}"
                    )
                if mcp.allowed_regions:
                    overlap = set(policy.allowed_regions) & set(mcp.allowed_regions)
                    if not overlap:
                        violations.append(
                            f"MCP regions {mcp.allowed_regions} don't overlap with policy {policy.allowed_regions}"
                        )
                    details["region_overlap"] = list(overlap) if overlap else []

        # ── Cost Ceiling ─────────────────────────────────────────
        elif policy_type == "cost_ceiling":
            max_cost = policy.max_cost or settings.default_cost_ceiling
            if request.max_cost is not None:
                max_cost = min(max_cost, request.max_cost)
            if mcp.cost_per_call > max_cost:
                violations.append(
                    f"MCP cost ${mcp.cost_per_call:.4f} exceeds ceiling ${max_cost:.4f}"
                )
            details["max_cost"] = max_cost
            details["mcp_cost"] = mcp.cost_per_call

        # ── Trust Gate ───────────────────────────────────────────
        elif policy_type == "trust_gate":
            min_trust = policy.min_trust_score or settings.default_trust_threshold
            if request.min_trust is not None:
                min_trust = max(min_trust, request.min_trust)
            if mcp.trust_score < min_trust:
                violations.append(
                    f"MCP trust {mcp.trust_score:.2f} below threshold {min_trust:.2f}"
                )
            details["min_trust"] = min_trust
            details["mcp_trust"] = mcp.trust_score

        # ── Data Isolation ───────────────────────────────────────
        elif policy_type == "data_isolation":
            if policy.max_data_classification:
                max_level = DATA_CLASSIFICATION_ORDER.index(policy.max_data_classification)
                mcp_level = DATA_CLASSIFICATION_ORDER.index(mcp.data_classification.value)
                if mcp_level > max_level:
                    violations.append(
                        f"MCP data classification '{mcp.data_classification.value}' "
                        f"exceeds max '{policy.max_data_classification}'"
                    )
                details["max_classification"] = policy.max_data_classification
                details["mcp_classification"] = mcp.data_classification.value

        # ── Rate Limit ───────────────────────────────────────────
        elif policy_type == "rate_limit":
            if policy.max_calls_per_minute and mcp.rate_limit:
                if mcp.rate_limit > policy.max_calls_per_minute:
                    details["rate_config_ok"] = True
                else:
                    details["rate_config_ok"] = False
            details["policy_rate_limit"] = policy.max_calls_per_minute

        passed = len(violations) == 0
        score = 1.0 if passed else 0.0

        return PolicyEvaluationResult(
            policy_id=policy.id,
            policy_name=policy.name,
            policy_type=policy_type,
            passed=passed,
            score=score,
            violations=violations,
            details=details,
        )

    async def evaluate_mcp(
        self,
        mcp: MCPServer,
        request: RouteRequest,
    ) -> tuple[float, list[PolicyEvaluationResult]]:
        """Evaluate all active policies against an MCP.

        Returns:
            (aggregate_score, list_of_evaluation_results)
            Score is 0.0 if any critical enforced policy fails, else average of scores.
        """
        policies = await self.get_active_policies()
        results: list[PolicyEvaluationResult] = []
        has_critical_failure = False

        for policy in policies:
            result = self.evaluate_policy(policy, mcp, request)
            results.append(result)

            if not result.passed and policy.enforce and policy.priority.value == "critical":
                has_critical_failure = True

        if has_critical_failure:
            return 0.0, results

        if not results:
            return 1.0, results

        scores = [r.score for r in results if not r.details.get("skipped")]
        avg_score = sum(scores) / len(scores) if scores else 1.0

        return avg_score, results
