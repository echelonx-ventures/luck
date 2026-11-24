"""Health-check endpoint tests."""

import pytest


@pytest.mark.asyncio
async def test_health_returns_ok(client):
    """GET /health returns 200 with status ok."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert data["environment"] in ("development", "production")


@pytest.mark.asyncio
async def test_health_includes_version(client):
    """Health response contains a version string."""
    response = await client.get("/health")
    assert response.json()["version"]
