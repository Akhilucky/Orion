"""Schemas for Developer Experience Layer."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field


# ── Config Import / Export ───────────────────────────────────

class RoutingConfigExport(BaseModel):
    version: str
    exported_at: str
    mcp_servers: list[dict]
    policies: list[dict]
    guardrails: list[dict]


class ConfigImportRequest(BaseModel):
    config: dict = Field(..., description="YAML-style routing config dict")
    dry_run: bool = Field(True, description="Validate only; do not apply changes")


class ConfigImportResponse(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]
    changes: list[str]
    applied: bool


# ── Test Harness ─────────────────────────────────────────────

class TestHarnessRequest(BaseModel):
    mcp_id: uuid.UUID
    queries: list[str] = Field(..., min_length=1, max_length=50)


class TestHarnessResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    total_queries: int
    passed: int
    failed: int
    pass_rate: float
    results: list[dict]


# ── Sandbox ──────────────────────────────────────────────────

class SandboxRequest(BaseModel):
    mcp_id: uuid.UUID


class SandboxResponse(BaseModel):
    mcp_id: str
    mcp_name: str
    sandbox_mode: bool
    guardrails_created: list[str] = []
    message: str


# ── System Diagnostics ──────────────────────────────────────

class DiagnosticsResponse(BaseModel):
    timestamp: str
    status: str
    checks: dict
    counts: dict
    warnings: list[str]


# ── Quick Start ──────────────────────────────────────────────

class QuickStartResponse(BaseModel):
    title: str
    system_status: str
    steps: list[dict]
    available_endpoints: dict


# ── Playground ───────────────────────────────────────────────

class PlaygroundRequest(BaseModel):
    query: str = Field(..., min_length=1)
    context: str = ""
    mcp_id: uuid.UUID | None = None
    dry_run: bool = True


class PlaygroundResponse(BaseModel):
    mode: str | None = None
    mcp_id: str | None = None
    query: str | None = None
    result: dict | None = None
    note: str | None = None
    error: str | None = None
    suggestion: str | None = None
