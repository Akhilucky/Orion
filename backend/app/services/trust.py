"""Trust & Risk Scoring Engine — live trust profiles, drift detection, sandbox mode."""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.mcp_server import MCPServer

logger = get_logger(__name__)
settings = get_settings()

# Data sensitivity weights
SENSITIVITY_WEIGHTS = {
    "public": 0.0,
    "internal": 0.3,
    "confidential": 0.7,
    "restricted": 1.0,
}

# Risk thresholds
RISK_THRESHOLDS = {
    "low": (0.7, 1.0),
    "medium": (0.4, 0.7),
    "high": (0.2, 0.4),
    "critical": (0.0, 0.2),
}


class TrustRiskEngine:
    """Computes and maintains live trust + risk profiles for every MCP."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Trust Score Computation ──────────────────────────────────

    async def compute_trust_score(self, mcp_id: uuid.UUID) -> dict:
        """Compute a comprehensive trust score from multiple signals."""
        mcp = await self._get_mcp(mcp_id)
        if not mcp:
            return {"error": "MCP not found"}

        # Component scores (0-1 each)
        reliability = self._compute_reliability(mcp)
        data_safety = self._compute_data_safety_score(mcp)
        performance = self._compute_performance_score(mcp)
        drift_penalty = mcp.drift_score  # higher = worse
        age_factor = self._compute_age_factor(mcp)

        # Weighted composite
        raw_trust = (
            0.30 * reliability
            + 0.25 * data_safety
            + 0.20 * performance
            + 0.15 * (1.0 - drift_penalty)
            + 0.10 * age_factor
        )

        # Clamp
        trust_score = max(0.0, min(1.0, raw_trust))
        risk_level = self._score_to_risk_level(trust_score)

        # Persist
        mcp.trust_score = round(trust_score, 4)
        mcp.reliability_score = round(reliability, 4)
        mcp.risk_level = risk_level
        await self.db.flush()

        return {
            "mcp_id": str(mcp_id),
            "mcp_name": mcp.name,
            "trust_score": trust_score,
            "risk_level": risk_level,
            "components": {
                "reliability": round(reliability, 4),
                "data_safety": round(data_safety, 4),
                "performance": round(performance, 4),
                "drift_penalty": round(drift_penalty, 4),
                "age_factor": round(age_factor, 4),
            },
            "weights": {
                "reliability": 0.30,
                "data_safety": 0.25,
                "performance": 0.20,
                "drift_stability": 0.15,
                "age_factor": 0.10,
            },
            "sandbox_recommended": trust_score < 0.4 or mcp.sandbox_mode,
        }

    # ── Drift Detection ──────────────────────────────────────────

    async def check_drift(self, mcp_id: uuid.UUID, current_response: dict) -> dict:
        """Detect behavioral drift by comparing response signatures."""
        mcp = await self._get_mcp(mcp_id)
        if not mcp:
            return {"error": "MCP not found"}

        current_sig = self._compute_response_signature(current_response)
        stored_sig = mcp.response_signature or {}

        drift_detected = False
        drift_details: list[str] = []

        if stored_sig:
            # Compare structural signature
            if stored_sig.get("schema_hash") != current_sig.get("schema_hash"):
                drift_detected = True
                drift_details.append("Response structure changed")

            if stored_sig.get("field_types") != current_sig.get("field_types"):
                drift_detected = True
                drift_details.append("Response field types changed")

            # Compare value ranges for numeric fields
            old_ranges = stored_sig.get("numeric_ranges", {})
            new_ranges = current_sig.get("numeric_ranges", {})
            for key in set(old_ranges.keys()) | set(new_ranges.keys()):
                if key in old_ranges and key in new_ranges:
                    old_min, old_max = old_ranges[key]
                    new_val = new_ranges[key]
                    if isinstance(new_val, (list, tuple)):
                        new_min, new_max = new_val
                    else:
                        new_min = new_max = new_val
                    # Check if value is far outside historical range
                    range_size = max(abs(old_max - old_min), 0.001)
                    if new_min < old_min - range_size or new_max > old_max + range_size:
                        drift_detected = True
                        drift_details.append(f"Numeric field '{key}' out of expected range")

        # Update stored signature
        mcp.response_signature = current_sig
        mcp.last_drift_check = datetime.now(timezone.utc)

        # Decay or increase drift score
        if drift_detected:
            mcp.drift_score = min(1.0, mcp.drift_score + 0.2)
        else:
            mcp.drift_score = max(0.0, mcp.drift_score - 0.05)

        await self.db.flush()

        return {
            "mcp_id": str(mcp_id),
            "drift_detected": drift_detected,
            "drift_score": round(mcp.drift_score, 4),
            "details": drift_details,
            "current_signature": current_sig,
            "recommendation": "sandbox" if mcp.drift_score > 0.5 else "ok",
        }

    # ── Sandbox Mode ─────────────────────────────────────────────

    async def set_sandbox_mode(self, mcp_id: uuid.UUID, enabled: bool) -> dict:
        """Enable or disable sandbox mode for an MCP."""
        mcp = await self._get_mcp(mcp_id)
        if not mcp:
            return {"error": "MCP not found"}

        mcp.sandbox_mode = enabled
        await self.db.flush()

        return {
            "mcp_id": str(mcp_id),
            "sandbox_mode": enabled,
            "reason": "manual_override",
        }

    async def auto_sandbox_untrusted(self, threshold: float = 0.3) -> list[dict]:
        """Automatically sandbox MCPs below trust threshold."""
        result = await self.db.execute(
            select(MCPServer).where(
                MCPServer.enabled.is_(True),
                MCPServer.trust_score < threshold,
                MCPServer.sandbox_mode.is_(False),
            )
        )
        mcps = list(result.scalars().all())
        sandboxed = []

        for mcp in mcps:
            mcp.sandbox_mode = True
            sandboxed.append({
                "mcp_id": str(mcp.id),
                "name": mcp.name,
                "trust_score": mcp.trust_score,
            })

        await self.db.flush()
        logger.info("Auto-sandboxed untrusted MCPs", count=len(sandboxed))
        return sandboxed

    # ── Risk Assessment ──────────────────────────────────────────

    async def assess_risk(self, mcp_id: uuid.UUID) -> dict:
        """Generate a comprehensive risk assessment for an MCP."""
        mcp = await self._get_mcp(mcp_id)
        if not mcp:
            return {"error": "MCP not found"}

        risks: list[dict] = []

        # PII risk
        if mcp.pii_exposure:
            risks.append({
                "category": "data_privacy",
                "severity": "high",
                "detail": "MCP handles PII data",
            })

        # Trust risk
        if mcp.trust_score < 0.5:
            risks.append({
                "category": "trust",
                "severity": "high" if mcp.trust_score < 0.3 else "medium",
                "detail": f"Low trust score: {mcp.trust_score:.2f}",
            })

        # Drift risk
        if mcp.drift_score > 0.3:
            risks.append({
                "category": "behavioral_drift",
                "severity": "high" if mcp.drift_score > 0.6 else "medium",
                "detail": f"Behavioral drift detected: {mcp.drift_score:.2f}",
            })

        # Reliability risk
        if mcp.total_calls > 10 and mcp.success_rate < 0.9:
            risks.append({
                "category": "reliability",
                "severity": "high" if mcp.success_rate < 0.7 else "medium",
                "detail": f"Low success rate: {mcp.success_rate:.1%}",
            })

        # Latency risk
        if mcp.avg_latency_ms > 2000:
            risks.append({
                "category": "performance",
                "severity": "medium",
                "detail": f"High latency: {mcp.avg_latency_ms:.0f}ms",
            })

        # Cost risk
        if mcp.cost_per_call > settings.default_cost_ceiling * 0.5:
            risks.append({
                "category": "cost",
                "severity": "medium",
                "detail": f"High cost per call: ${mcp.cost_per_call:.4f}",
            })

        # Data classification
        sensitivity = SENSITIVITY_WEIGHTS.get(mcp.data_classification.value, 0.5)
        if sensitivity >= 0.7:
            risks.append({
                "category": "data_sensitivity",
                "severity": "high",
                "detail": f"Handles {mcp.data_classification.value} data",
            })

        overall_risk = self._compute_overall_risk(risks)

        return {
            "mcp_id": str(mcp_id),
            "mcp_name": mcp.name,
            "overall_risk": overall_risk,
            "risk_level": mcp.risk_level,
            "risks": risks,
            "trust_score": mcp.trust_score,
            "sandbox_mode": mcp.sandbox_mode,
            "recommendations": self._generate_recommendations(risks, mcp),
        }

    # ── Bulk Operations ──────────────────────────────────────────

    async def recompute_all_trust_scores(self) -> list[dict]:
        """Recompute trust scores for all active MCPs."""
        result = await self.db.execute(
            select(MCPServer).where(MCPServer.enabled.is_(True))
        )
        mcps = list(result.scalars().all())
        results = []

        for mcp in mcps:
            score_data = await self.compute_trust_score(mcp.id)
            results.append(score_data)

        return results

    # ── Internal Helpers ─────────────────────────────────────────

    async def _get_mcp(self, mcp_id: uuid.UUID) -> MCPServer | None:
        result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        return result.scalar_one_or_none()

    def _compute_reliability(self, mcp: MCPServer) -> float:
        """Reliability from success rate with Bayesian smoothing."""
        if mcp.total_calls < 5:
            return 0.5  # Prior for unknown MCPs
        # Bayesian: (successes + alpha) / (total + alpha + beta)
        alpha, beta = 2.0, 2.0
        return (mcp.success_count + alpha) / (mcp.total_calls + alpha + beta)

    def _compute_data_safety_score(self, mcp: MCPServer) -> float:
        """Score based on data classification and PII exposure."""
        sensitivity = SENSITIVITY_WEIGHTS.get(mcp.data_classification.value, 0.5)
        pii_penalty = 0.2 if mcp.pii_exposure else 0.0
        return max(0.0, 1.0 - sensitivity - pii_penalty)

    def _compute_performance_score(self, mcp: MCPServer) -> float:
        """Score based on latency and cost normalized."""
        # Normalize latency: 0ms = 1.0, 5000ms = 0.0
        latency_score = max(0.0, 1.0 - (mcp.avg_latency_ms / 5000.0))
        # Normalize cost: $0 = 1.0, $10 = 0.0
        cost_score = max(0.0, 1.0 - (mcp.cost_per_call / settings.default_cost_ceiling))
        return 0.6 * latency_score + 0.4 * cost_score

    def _compute_age_factor(self, mcp: MCPServer) -> float:
        """Newer MCPs get slight penalty until proven; well-established MCPs get bonus."""
        if not mcp.created_at:
            return 0.5
        age_days = (datetime.now(timezone.utc) - mcp.created_at.replace(tzinfo=timezone.utc)).days
        # Sigmoid: matures around 30 days
        return 1.0 / (1.0 + math.exp(-0.1 * (age_days - 30)))

    @staticmethod
    def _score_to_risk_level(score: float) -> str:
        for level, (low, high) in RISK_THRESHOLDS.items():
            if low <= score < high:
                return level
        return "low" if score >= 0.7 else "critical"

    @staticmethod
    def _compute_response_signature(response: dict) -> dict:
        """Compute a structural signature of a response for drift detection."""
        field_types = {}
        numeric_ranges = {}

        def _traverse(obj: dict, prefix: str = "") -> None:
            for key, value in obj.items():
                full_key = f"{prefix}.{key}" if prefix else key
                field_types[full_key] = type(value).__name__
                if isinstance(value, (int, float)):
                    numeric_ranges[full_key] = (value, value)
                elif isinstance(value, dict):
                    _traverse(value, full_key)

        if isinstance(response, dict):
            _traverse(response)

        schema_hash = hashlib.md5(
            json.dumps(sorted(field_types.items())).encode()
        ).hexdigest()

        return {
            "schema_hash": schema_hash,
            "field_types": field_types,
            "numeric_ranges": numeric_ranges,
            "field_count": len(field_types),
        }

    @staticmethod
    def _compute_overall_risk(risks: list[dict]) -> str:
        if any(r["severity"] == "critical" for r in risks):
            return "critical"
        high_count = sum(1 for r in risks if r["severity"] == "high")
        if high_count >= 2:
            return "critical"
        if high_count >= 1:
            return "high"
        if any(r["severity"] == "medium" for r in risks):
            return "medium"
        return "low"

    @staticmethod
    def _generate_recommendations(risks: list[dict], mcp: MCPServer) -> list[str]:
        recs = []
        categories = {r["category"] for r in risks}

        if "data_privacy" in categories:
            recs.append("Enable enhanced data isolation policies for PII-handling MCP")
        if "trust" in categories:
            recs.append("Consider sandboxing until trust score improves above 0.5")
        if "behavioral_drift" in categories:
            recs.append("Investigate response drift — capability contract may need updating")
        if "reliability" in categories:
            recs.append("Review failure logs and consider reducing routing priority")
        if "performance" in categories:
            recs.append("Monitor latency trends; consider caching or alternate MCP")
        if "cost" in categories:
            recs.append("Evaluate cost-effectiveness against alternative MCPs")
        if not recs:
            recs.append("No significant risks detected")

        return recs
