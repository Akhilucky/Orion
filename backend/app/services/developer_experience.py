"""Developer Experience Layer — YAML config, test harness, sandbox, diagnostics."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import structlog
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.models.guardrails import Guardrail
from app.models.gateway import AIModel

logger = get_logger(__name__)


class DeveloperExperienceService:
    """Developer-facing utilities: YAML config import/export, test harness,
    sandbox provisioning, system diagnostics, and quick-start helpers."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── YAML Routing Config ──────────────────────────────────────

    async def export_routing_config(self) -> dict:
        """Export the entire routing configuration as a YAML-serialisable dict."""
        from app.models.policy import RoutingPolicy
        from app.models.capability import CapabilityContract

        mcps = (await self.db.execute(select(MCPServer))).scalars().all()
        policies = (await self.db.execute(select(RoutingPolicy))).scalars().all()
        guardrails = (await self.db.execute(select(Guardrail))).scalars().all()

        config: dict[str, Any] = {
            "version": "1.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "mcp_servers": [],
            "policies": [],
            "guardrails": [],
        }

        for mcp in mcps:
            config["mcp_servers"].append({
                "name": mcp.name,
                "url": mcp.url,
                "priority": mcp.priority,
                "tags": mcp.tags or [],
                "sandbox_mode": mcp.sandbox_mode,
                "enabled": mcp.enabled,
                "rate_limit": mcp.rate_limit,
                "cost_per_call": float(mcp.cost_per_call) if mcp.cost_per_call else None,
                "max_latency_ms": mcp.max_latency_ms,
            })

        for policy in policies:
            config["policies"].append({
                "name": policy.name,
                "description": policy.description,
                "policy_type": policy.policy_type,
                "rules": policy.rules,
                "priority": policy.priority,
                "enabled": policy.enabled,
            })

        for g in guardrails:
            config["guardrails"].append({
                "name": g.name,
                "guardrail_type": g.guardrail_type,
                "config": g.config,
                "applies_to_all": g.applies_to_all,
            })

        return config

    async def import_routing_config(self, config: dict, *, dry_run: bool = False) -> dict:
        """Import a YAML-style routing configuration dict.

        In dry-run mode, validates but makes no changes.
        """
        errors: list[str] = []
        warnings: list[str] = []
        changes: list[str] = []

        # Validate version
        version = config.get("version", "unknown")
        if version != "1.0":
            warnings.append(f"Config version '{version}' may not be fully supported")

        # Validate MCPs
        mcp_configs = config.get("mcp_servers", [])
        for i, mcp_cfg in enumerate(mcp_configs):
            if not mcp_cfg.get("name"):
                errors.append(f"mcp_servers[{i}]: missing 'name'")
            if not mcp_cfg.get("url"):
                errors.append(f"mcp_servers[{i}]: missing 'url'")
            else:
                changes.append(f"MCP '{mcp_cfg.get('name', '?')}' will be upserted")

        # Validate policies
        policy_configs = config.get("policies", [])
        for i, pol_cfg in enumerate(policy_configs):
            if not pol_cfg.get("name"):
                errors.append(f"policies[{i}]: missing 'name'")
            else:
                changes.append(f"Policy '{pol_cfg.get('name', '?')}' will be upserted")

        # Validate guardrails
        guardrail_configs = config.get("guardrails", [])
        for i, g_cfg in enumerate(guardrail_configs):
            if not g_cfg.get("name"):
                errors.append(f"guardrails[{i}]: missing 'name'")
            else:
                changes.append(f"Guardrail '{g_cfg.get('name', '?')}' will be upserted")

        if errors:
            return {"valid": False, "errors": errors, "warnings": warnings, "changes": [], "applied": False}

        if dry_run:
            return {"valid": True, "errors": [], "warnings": warnings, "changes": changes, "applied": False}

        # Apply MCPs
        for mcp_cfg in mcp_configs:
            existing = (
                await self.db.execute(select(MCPServer).where(MCPServer.name == mcp_cfg["name"]))
            ).scalar_one_or_none()
            if existing:
                for k, v in mcp_cfg.items():
                    if k != "name" and hasattr(existing, k):
                        setattr(existing, k, v)
            else:
                new_mcp = MCPServer(
                    name=mcp_cfg["name"],
                    url=mcp_cfg["url"],
                    priority=mcp_cfg.get("priority", 0),
                    tags=mcp_cfg.get("tags", []),
                    sandbox_mode=mcp_cfg.get("sandbox_mode", True),
                    enabled=mcp_cfg.get("enabled", True),
                    rate_limit=mcp_cfg.get("rate_limit"),
                    cost_per_call=mcp_cfg.get("cost_per_call"),
                    max_latency_ms=mcp_cfg.get("max_latency_ms"),
                )
                self.db.add(new_mcp)

        # Apply policies (simplified upsert)
        from app.models.policy import RoutingPolicy

        for pol_cfg in policy_configs:
            existing = (
                await self.db.execute(select(RoutingPolicy).where(RoutingPolicy.name == pol_cfg["name"]))
            ).scalar_one_or_none()
            if existing:
                for k, v in pol_cfg.items():
                    if k != "name" and hasattr(existing, k):
                        setattr(existing, k, v)
            else:
                new_pol = RoutingPolicy(**pol_cfg)
                self.db.add(new_pol)

        # Apply guardrails
        for g_cfg in guardrail_configs:
            existing = (
                await self.db.execute(select(Guardrail).where(Guardrail.name == g_cfg["name"]))
            ).scalar_one_or_none()
            if existing:
                for k, v in g_cfg.items():
                    if k != "name" and hasattr(existing, k):
                        setattr(existing, k, v)
            else:
                new_g = Guardrail(**g_cfg)
                self.db.add(new_g)

        return {"valid": True, "errors": [], "warnings": warnings, "changes": changes, "applied": True}

    # ── Test Harness ─────────────────────────────────────────────

    async def test_mcp(self, mcp_id: uuid.UUID, queries: list[str]) -> dict:
        """Local test harness — run a series of queries against an MCP in sandbox mode
        and return consolidated results without side-effects."""
        from app.services.simulation import SimulationService
        from app.services.trust import TrustRiskEngine
        from app.services.guardrails import GuardrailsEngine

        mcp = (await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))).scalar_one_or_none()
        if not mcp:
            raise ValueError(f"MCP {mcp_id} not found")

        sim = SimulationService(self.db)
        trust_engine = TrustRiskEngine(self.db)
        guardrails_engine = GuardrailsEngine(self.db)

        test_results: list[dict] = []
        pass_count = 0

        for query in queries:
            result: dict[str, Any] = {"query": query, "passed": True, "issues": []}

            # Dry run simulation
            try:
                dry = await sim.dry_run(mcp_id, query, simulate_failures=True)
                result["simulation"] = {
                    "trust_score": dry.get("trust", {}).get("overall_score"),
                    "risk_level": dry.get("risk_assessment", {}).get("risk_level"),
                    "estimated_cost": dry.get("cost_estimate", {}).get("cost_per_call"),
                    "estimated_latency": dry.get("latency_estimate", {}).get("estimated_ms"),
                }
                if dry.get("warnings"):
                    result["issues"].extend(dry["warnings"])
            except Exception as e:
                result["simulation"] = {"error": str(e)}
                result["issues"].append(f"Simulation failed: {e}")
                result["passed"] = False

            # Guardrails check
            try:
                guard_check = await guardrails_engine.check_guardrails(
                    mcp_id=mcp_id, requester="test_harness",
                )
                result["guardrails"] = {
                    "allowed": guard_check.get("allowed", True),
                    "violations": guard_check.get("violations", []),
                }
                if not guard_check.get("allowed", True):
                    result["passed"] = False
                    result["issues"].append("Blocked by guardrails")
            except Exception as e:
                result["guardrails"] = {"error": str(e)}

            if result["passed"]:
                pass_count += 1

            test_results.append(result)

        return {
            "mcp_id": str(mcp_id),
            "mcp_name": mcp.name,
            "total_queries": len(queries),
            "passed": pass_count,
            "failed": len(queries) - pass_count,
            "pass_rate": round(pass_count / max(len(queries), 1) * 100, 1),
            "results": test_results,
        }

    # ── Sandbox Provisioning ────────────────────────────────────

    async def provision_sandbox(self, mcp_id: uuid.UUID) -> dict:
        """Enable sandbox mode for an MCP and set conservative guardrails."""
        mcp = (await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))).scalar_one_or_none()
        if not mcp:
            raise ValueError(f"MCP {mcp_id} not found")

        mcp.sandbox_mode = True

        # Create default sandbox guardrails
        sandbox_guardrails = [
            {
                "name": f"sandbox_rate_limit_{mcp.name}",
                "guardrail_type": "rate_limit",
                "config": {"max_calls": 10, "window_seconds": 60},
                "mcp_server_id": mcp.id,
                "applies_to_all": False,
            },
            {
                "name": f"sandbox_cost_ceiling_{mcp.name}",
                "guardrail_type": "cost_ceiling",
                "config": {"max_cost": 1.0, "window_seconds": 3600},
                "mcp_server_id": mcp.id,
                "applies_to_all": False,
            },
            {
                "name": f"sandbox_token_limit_{mcp.name}",
                "guardrail_type": "token_limit",
                "config": {"max_tokens": 5000},
                "mcp_server_id": mcp.id,
                "applies_to_all": False,
            },
        ]

        created_guardrails: list[str] = []
        for g_cfg in sandbox_guardrails:
            existing = (
                await self.db.execute(select(Guardrail).where(Guardrail.name == g_cfg["name"]))
            ).scalar_one_or_none()
            if not existing:
                guardrail = Guardrail(**g_cfg)
                self.db.add(guardrail)
                created_guardrails.append(g_cfg["name"])

        return {
            "mcp_id": str(mcp_id),
            "mcp_name": mcp.name,
            "sandbox_mode": True,
            "guardrails_created": created_guardrails,
            "message": f"Sandbox provisioned for '{mcp.name}' with conservative guardrails",
        }

    async def deprovision_sandbox(self, mcp_id: uuid.UUID) -> dict:
        """Disable sandbox mode for an MCP."""
        mcp = (await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))).scalar_one_or_none()
        if not mcp:
            raise ValueError(f"MCP {mcp_id} not found")

        mcp.sandbox_mode = False

        return {
            "mcp_id": str(mcp_id),
            "mcp_name": mcp.name,
            "sandbox_mode": False,
            "message": f"Sandbox mode disabled for '{mcp.name}'",
        }

    # ── System Diagnostics ──────────────────────────────────────

    async def system_diagnostics(self) -> dict:
        """Comprehensive system health check — DB connectivity, model counts, service status."""
        from app.models.observability import ObservabilityEvent
        from app.models.feedback import FeedbackRecord
        from app.models.ontology import OntologyNode, OntologyEdge

        diagnostics: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "healthy",
            "checks": {},
            "counts": {},
            "warnings": [],
        }

        # Database connectivity
        try:
            await self.db.execute(text("SELECT 1"))
            diagnostics["checks"]["database"] = "ok"
        except Exception as e:
            diagnostics["checks"]["database"] = f"error: {e}"
            diagnostics["status"] = "degraded"

        # pgvector extension
        try:
            result = await self.db.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
            row = result.scalar_one_or_none()
            diagnostics["checks"]["pgvector"] = f"ok (v{row})" if row else "not installed"
            if not row:
                diagnostics["warnings"].append("pgvector extension not installed — embedding features limited")
        except Exception:
            diagnostics["checks"]["pgvector"] = "unknown"

        # Entity counts
        entity_counts = {
            "mcp_servers": (await self.db.execute(select(func.count(MCPServer.id)))).scalar() or 0,
            "guardrails": (await self.db.execute(select(func.count(Guardrail.id)))).scalar() or 0,
            "ai_models": (await self.db.execute(select(func.count(AIModel.id)))).scalar() or 0,
            "observability_events": (await self.db.execute(select(func.count(ObservabilityEvent.id)))).scalar() or 0,
            "feedback_records": (await self.db.execute(select(func.count(FeedbackRecord.id)))).scalar() or 0,
            "ontology_nodes": (await self.db.execute(select(func.count(OntologyNode.id)))).scalar() or 0,
            "ontology_edges": (await self.db.execute(select(func.count(OntologyEdge.id)))).scalar() or 0,
        }
        diagnostics["counts"] = entity_counts

        # Active MCPs
        active_mcps = (
            await self.db.execute(
                select(func.count(MCPServer.id)).where(MCPServer.enabled == True)  # noqa: E712
            )
        ).scalar() or 0
        sandboxed = (
            await self.db.execute(
                select(func.count(MCPServer.id)).where(MCPServer.sandbox_mode == True)  # noqa: E712
            )
        ).scalar() or 0
        diagnostics["counts"]["active_mcps"] = active_mcps
        diagnostics["counts"]["sandboxed_mcps"] = sandboxed

        if entity_counts["mcp_servers"] == 0:
            diagnostics["warnings"].append("No MCP servers registered")
        if entity_counts["ai_models"] == 0:
            diagnostics["warnings"].append("No AI models registered in gateway")

        return diagnostics

    # ── Quick-Start Helper ──────────────────────────────────────

    async def quick_start_guide(self) -> dict:
        """Generate a contextual quick-start guide based on current system state."""
        diag = await self.system_diagnostics()
        counts = diag.get("counts", {})

        steps: list[dict] = []
        step_num = 1

        if counts.get("mcp_servers", 0) == 0:
            steps.append({
                "step": step_num,
                "title": "Register your first MCP server",
                "description": "POST /api/v1/mcp-servers with name, url, and capabilities",
                "endpoint": "POST /api/v1/mcp-servers",
                "example_body": {
                    "name": "my-first-mcp",
                    "url": "http://localhost:3001",
                    "capabilities": ["text-generation", "summarization"],
                    "tags": ["general", "nlp"],
                },
                "completed": False,
            })
            step_num += 1
        else:
            steps.append({
                "step": step_num,
                "title": "MCP servers registered",
                "description": f"{counts['mcp_servers']} server(s) already configured",
                "completed": True,
            })
            step_num += 1

        if counts.get("ai_models", 0) == 0:
            steps.append({
                "step": step_num,
                "title": "Register an AI model",
                "description": "POST /api/v1/gateway/models to register models for intelligent routing",
                "endpoint": "POST /api/v1/gateway/models",
                "example_body": {
                    "name": "gpt-4o",
                    "provider": "openai",
                    "model_id": "gpt-4o",
                    "max_context_tokens": 128000,
                    "cost_per_input_token": 0.000005,
                    "cost_per_output_token": 0.000015,
                },
                "completed": False,
            })
            step_num += 1

        if counts.get("guardrails", 0) == 0:
            steps.append({
                "step": step_num,
                "title": "Set up safety guardrails",
                "description": "POST /api/v1/guardrails to create rate limits, cost ceilings, or anomaly rules",
                "endpoint": "POST /api/v1/guardrails",
                "example_body": {
                    "name": "global-rate-limit",
                    "guardrail_type": "rate_limit",
                    "config": {"max_calls": 100, "window_seconds": 60},
                    "applies_to_all": True,
                },
                "completed": False,
            })
            step_num += 1

        steps.append({
            "step": step_num,
            "title": "Run a test query",
            "description": "POST /api/v1/dx/test-harness to validate your setup end-to-end",
            "endpoint": "POST /api/v1/dx/test-harness",
            "completed": False,
        })
        step_num += 1

        steps.append({
            "step": step_num,
            "title": "Explore the dashboard",
            "description": "GET /api/v1/observability/dashboard for real-time system overview",
            "endpoint": "GET /api/v1/observability/dashboard",
            "completed": False,
        })

        return {
            "title": "Obsidian Quick-Start Guide",
            "system_status": diag["status"],
            "steps": steps,
            "available_endpoints": {
                "registry": "/api/v1/mcp-servers",
                "routing": "/api/v1/routing",
                "capabilities": "/api/v1/capabilities",
                "trust": "/api/v1/trust",
                "guardrails": "/api/v1/guardrails",
                "gateway": "/api/v1/gateway",
                "observability": "/api/v1/observability",
                "feedback": "/api/v1/feedback",
                "simulation": "/api/v1/simulation",
                "ontology": "/api/v1/ontology",
                "context": "/api/v1/context",
                "developer_tools": "/api/v1/dx",
            },
        }

    # ── MCP Playground ──────────────────────────────────────────

    async def playground_route(
        self,
        query: str,
        context: str = "",
        mcp_id: uuid.UUID | None = None,
        dry_run: bool = True,
    ) -> dict:
        """One-shot playground: pick best MCP (or use specified), simulate routing, return full trace."""
        from app.services.routing import RoutingService
        from app.services.simulation import SimulationService

        # If no MCP specified, use routing to pick one
        if mcp_id is None:
            routing = RoutingService(self.db)
            try:
                route_result = await routing.route_query(query, context)
                mcp_id = uuid.UUID(route_result["selected_server"]["id"])
            except Exception as e:
                return {
                    "error": f"Could not route query: {e}",
                    "suggestion": "Register MCP servers first or specify mcp_id explicitly",
                }

        sim = SimulationService(self.db)

        if dry_run:
            result = await sim.dry_run(mcp_id, query, context, simulate_failures=True)
            return {
                "mode": "dry_run",
                "mcp_id": str(mcp_id),
                "query": query,
                "result": result,
            }
        else:
            # In a real scenario this would execute the MCP call
            result = await sim.dry_run(mcp_id, query, context, simulate_failures=False)
            return {
                "mode": "live_preview",
                "mcp_id": str(mcp_id),
                "query": query,
                "result": result,
                "note": "Live execution not yet implemented — showing simulation",
            }
