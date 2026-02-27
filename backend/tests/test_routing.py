"""Tests for routing API."""

import pytest
from httpx import AsyncClient


SAMPLE_MCPS = [
    {
        "name": "code-gen",
        "display_name": "Code Generator",
        "description": "AI code generation service for creating software components and functions",
        "version": "1.0.0",
        "endpoint_url": "https://mcp.example.com/code-gen",
        "capabilities": ["code-generation", "function-creation", "boilerplate"],
        "capabilities_description": "Generates code from natural language prompts in Python, JS, Go",
        "trust_score": 0.9,
        "cost_per_call": 0.001,
        "tags": ["coding", "generation"],
    },
    {
        "name": "search-engine",
        "display_name": "Enterprise Search",
        "description": "Full-text and semantic search across internal documents and knowledge base",
        "version": "2.0.0",
        "endpoint_url": "https://mcp.example.com/search",
        "capabilities": ["search", "retrieval", "document-lookup"],
        "capabilities_description": "Searches internal docs, wikis, and knowledge repositories",
        "trust_score": 0.8,
        "cost_per_call": 0.0005,
        "tags": ["search", "retrieval"],
    },
    {
        "name": "data-analyzer",
        "display_name": "Data Analysis",
        "description": "Statistical analysis and visualization of datasets and metrics",
        "version": "1.5.0",
        "endpoint_url": "https://mcp.example.com/analytics",
        "capabilities": ["data-analysis", "statistics", "visualization"],
        "capabilities_description": "Analyzes data, generates charts, computes statistical summaries",
        "trust_score": 0.7,
        "cost_per_call": 0.003,
        "tags": ["analytics", "data"],
    },
]


@pytest.mark.asyncio
async def test_route_query(client: AsyncClient):
    """Test basic routing: register MCPs then route a query."""
    # Register all sample MCPs
    for mcp in SAMPLE_MCPS:
        resp = await client.post("/api/v1/mcps/", json=mcp)
        assert resp.status_code in (201, 409)  # 409 if already exists

    # Route a coding query
    route_resp = await client.post(
        "/api/v1/route/",
        json={"query": "Generate a Python function to sort a list"},
    )
    assert route_resp.status_code == 200
    data = route_resp.json()

    assert "decision_id" in data
    assert "selected_mcp" in data
    assert "trace" in data
    assert data["final_score"] > 0


@pytest.mark.asyncio
async def test_route_with_constraints(client: AsyncClient):
    """Test routing with cost and trust constraints."""
    for mcp in SAMPLE_MCPS:
        await client.post("/api/v1/mcps/", json=mcp)

    route_resp = await client.post(
        "/api/v1/route/",
        json={
            "query": "Search for documents about security policies",
            "max_cost": 0.001,
            "min_trust": 0.75,
        },
    )
    assert route_resp.status_code == 200


@pytest.mark.asyncio
async def test_decision_trace_contains_reasoning(client: AsyncClient):
    """Test that decision trace includes reasoning steps."""
    for mcp in SAMPLE_MCPS:
        await client.post("/api/v1/mcps/", json=mcp)

    route_resp = await client.post(
        "/api/v1/route/",
        json={"query": "Analyze sales data and create charts"},
    )
    data = route_resp.json()
    trace = data["trace"]

    assert len(trace["reasoning"]) > 0
    assert "candidates" in trace
    assert "risk_assessment" in trace
    assert trace["execution_time_ms"] > 0


@pytest.mark.asyncio
async def test_routing_feedback(client: AsyncClient):
    """Test submitting feedback on a routing decision."""
    for mcp in SAMPLE_MCPS:
        await client.post("/api/v1/mcps/", json=mcp)

    route_resp = await client.post(
        "/api/v1/route/",
        json={"query": "Generate TypeScript interfaces"},
    )
    decision_id = route_resp.json()["decision_id"]

    feedback_resp = await client.post(
        "/api/v1/route/feedback",
        json={
            "decision_id": decision_id,
            "outcome": "success",
            "latency_ms": 150.0,
        },
    )
    assert feedback_resp.status_code == 200
