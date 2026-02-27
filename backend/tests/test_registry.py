"""Tests for MCP Registry API."""

import pytest
from httpx import AsyncClient


SAMPLE_MCP = {
    "name": "code-assistant-v1",
    "display_name": "Code Assistant",
    "description": "An AI-powered code generation and review service supporting multiple languages",
    "version": "1.0.0",
    "endpoint_url": "https://mcp.example.com/code-assistant",
    "capabilities": ["code-generation", "code-review", "refactoring"],
    "capabilities_description": "Generates, reviews, and refactors code in Python, TypeScript, and Go",
    "tools": {
        "generate_code": {"description": "Generate code from prompt", "parameters": {}},
        "review_code": {"description": "Review code for issues", "parameters": {}},
    },
    "data_classification": "internal",
    "trust_score": 0.85,
    "cost_per_call": 0.002,
    "allowed_regions": ["us-east-1", "eu-west-1"],
    "tags": ["coding", "ai", "development"],
}


@pytest.mark.asyncio
async def test_register_mcp(client: AsyncClient):
    """Test MCP server registration."""
    response = await client.post("/api/v1/mcps/", json=SAMPLE_MCP)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "code-assistant-v1"
    assert data["display_name"] == "Code Assistant"
    assert data["trust_score"] == 0.85
    assert "id" in data


@pytest.mark.asyncio
async def test_register_duplicate_mcp(client: AsyncClient):
    """Test that duplicate MCP names are rejected."""
    await client.post("/api/v1/mcps/", json=SAMPLE_MCP)
    response = await client.post("/api/v1/mcps/", json=SAMPLE_MCP)
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_list_mcps(client: AsyncClient):
    """Test listing MCP servers."""
    await client.post("/api/v1/mcps/", json=SAMPLE_MCP)
    response = await client.get("/api/v1/mcps/")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_get_mcp_by_id(client: AsyncClient):
    """Test retrieving a single MCP by ID."""
    create_resp = await client.post("/api/v1/mcps/", json={**SAMPLE_MCP, "name": "test-get-by-id"})
    mcp_id = create_resp.json()["id"]

    response = await client.get(f"/api/v1/mcps/{mcp_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "test-get-by-id"


@pytest.mark.asyncio
async def test_update_mcp(client: AsyncClient):
    """Test partial MCP update."""
    create_resp = await client.post("/api/v1/mcps/", json={**SAMPLE_MCP, "name": "test-update"})
    mcp_id = create_resp.json()["id"]

    response = await client.patch(
        f"/api/v1/mcps/{mcp_id}",
        json={"display_name": "Updated Name", "trust_score": 0.95},
    )
    assert response.status_code == 200
    assert response.json()["display_name"] == "Updated Name"
    assert response.json()["trust_score"] == 0.95


@pytest.mark.asyncio
async def test_delete_mcp(client: AsyncClient):
    """Test MCP deletion."""
    create_resp = await client.post("/api/v1/mcps/", json={**SAMPLE_MCP, "name": "test-delete"})
    mcp_id = create_resp.json()["id"]

    response = await client.delete(f"/api/v1/mcps/{mcp_id}")
    assert response.status_code == 204

    get_resp = await client.get(f"/api/v1/mcps/{mcp_id}")
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """Test health endpoint."""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_system_info(client: AsyncClient):
    """Test system info endpoint."""
    response = await client.get("/api/v1/info")
    assert response.status_code == 200
    data = response.json()
    assert data["app_name"] == "Obsidian"
