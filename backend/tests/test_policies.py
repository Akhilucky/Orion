"""Tests for Policy API."""

import pytest
from httpx import AsyncClient


SAMPLE_POLICIES = [
    {
        "name": "region-lock-eu",
        "description": "Lock sensitive MCPs to EU regions only",
        "policy_type": "region_lock",
        "priority": "critical",
        "allowed_regions": ["eu-west-1", "eu-central-1"],
        "enforce": True,
    },
    {
        "name": "cost-ceiling-standard",
        "description": "Standard cost ceiling for all MCPs",
        "policy_type": "cost_ceiling",
        "priority": "high",
        "max_cost": 0.01,
        "enforce": True,
    },
    {
        "name": "trust-gate-minimum",
        "description": "Minimum trust score for production MCPs",
        "policy_type": "trust_gate",
        "priority": "high",
        "min_trust_score": 0.6,
        "enforce": True,
    },
]


@pytest.mark.asyncio
async def test_create_policy(client: AsyncClient):
    """Test policy creation."""
    response = await client.post("/api/v1/policies/", json=SAMPLE_POLICIES[0])
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "region-lock-eu"
    assert data["policy_type"] == "region_lock"


@pytest.mark.asyncio
async def test_list_policies(client: AsyncClient):
    """Test listing policies."""
    for p in SAMPLE_POLICIES:
        await client.post("/api/v1/policies/", json=p)

    response = await client.get("/api/v1/policies/")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_update_policy(client: AsyncClient):
    """Test updating a policy."""
    create_resp = await client.post(
        "/api/v1/policies/",
        json={**SAMPLE_POLICIES[1], "name": "test-update-policy"},
    )
    policy_id = create_resp.json()["id"]

    update_resp = await client.patch(
        f"/api/v1/policies/{policy_id}",
        json={"max_cost": 0.05, "description": "Updated ceiling"},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["max_cost"] == 0.05


@pytest.mark.asyncio
async def test_delete_policy(client: AsyncClient):
    """Test policy deletion."""
    create_resp = await client.post(
        "/api/v1/policies/",
        json={**SAMPLE_POLICIES[2], "name": "test-delete-policy"},
    )
    policy_id = create_resp.json()["id"]

    delete_resp = await client.delete(f"/api/v1/policies/{policy_id}")
    assert delete_resp.status_code == 204

    get_resp = await client.get(f"/api/v1/policies/{policy_id}")
    assert get_resp.status_code == 404
