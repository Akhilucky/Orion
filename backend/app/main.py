"""Obsidian — FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown hooks."""
    from app.core.logging import get_logger

    logger = get_logger("obsidian")
    logger.info("Obsidian starting up", version=get_settings().app_version)

    # Create tables if they don't exist (dev convenience)
    from app.core.database import engine
    from app.models.base import Base

    # Import models so they're registered on Base.metadata
    import app.models.mcp_server  # noqa: F401
    import app.models.routing  # noqa: F401
    import app.models.policy  # noqa: F401
    import app.models.capability  # noqa: F401
    import app.models.observability  # noqa: F401
    import app.models.feedback  # noqa: F401
    import app.models.ontology  # noqa: F401
    import app.models.gateway  # noqa: F401
    import app.models.guardrails  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database tables ensured")

    yield

    # Shutdown
    from app.core.database import engine

    await engine.dispose()
    logger.info("Obsidian shut down")


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    setup_logging()

    app = FastAPI(
        title=settings.app_name,
        description="AI Control Plane for MCP Orchestration — Intelligent routing, "
        "policy enforcement, and observability for MCP servers.",
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Request logging ──────────────────────────────────────────
    from app.middleware.logging import RequestLoggingMiddleware

    app.add_middleware(RequestLoggingMiddleware)

    # ── Telemetry (optional, don't fail if collector unavailable) ─
    if settings.environment != "development":
        try:
            from app.core.telemetry import setup_telemetry

            setup_telemetry(app)
        except Exception:
            pass

    # ── Routes ───────────────────────────────────────────────────
    from app.api.v1.health import router as health_router
    from app.api.v1.registry import router as registry_router
    from app.api.v1.routing import router as routing_router
    from app.api.v1.policies import router as policies_router
    from app.api.v1.capabilities import router as capabilities_router
    from app.api.v1.trust import router as trust_router
    from app.api.v1.context import router as context_router
    from app.api.v1.observability import router as observability_router
    from app.api.v1.feedback import router as feedback_router
    from app.api.v1.simulation import router as simulation_router
    from app.api.v1.ontology import router as ontology_router
    from app.api.v1.gateway import router as gateway_router
    from app.api.v1.guardrails import router as guardrails_router
    from app.api.v1.dx import router as dx_router

    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(registry_router, prefix=settings.api_prefix)
    app.include_router(routing_router, prefix=settings.api_prefix)
    app.include_router(policies_router, prefix=settings.api_prefix)
    app.include_router(capabilities_router, prefix=settings.api_prefix)
    app.include_router(trust_router, prefix=settings.api_prefix)
    app.include_router(context_router, prefix=settings.api_prefix)
    app.include_router(observability_router, prefix=settings.api_prefix)
    app.include_router(feedback_router, prefix=settings.api_prefix)
    app.include_router(simulation_router, prefix=settings.api_prefix)
    app.include_router(ontology_router, prefix=settings.api_prefix)
    app.include_router(gateway_router, prefix=settings.api_prefix)
    app.include_router(guardrails_router, prefix=settings.api_prefix)
    app.include_router(dx_router, prefix=settings.api_prefix)

    return app


# Module-level app instance for uvicorn
app = create_app()
