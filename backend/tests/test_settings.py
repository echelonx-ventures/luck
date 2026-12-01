"""Platform settings CRUD tests (admin only)."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_settings(admin_client: AsyncClient):
    resp = await admin_client.get("/api/v1/admin/settings")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_get_setting(auth_client: AsyncClient):
    resp = await auth_client.get("/api/v1/admin/settings/app.name")
    assert resp.status_code == 200
    data = resp.json()
    assert "key" in data
    assert data["key"] == "app.name"


@pytest.mark.asyncio
async def test_get_nonexistent_setting(auth_client: AsyncClient):
    resp = await auth_client.get("/api/v1/admin/settings/does.not.exist")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_settings_unauthorized(client: AsyncClient):
    resp = await client.get("/api/v1/admin/settings")
    assert resp.status_code == 401


# ── permission tests ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_user_cannot_write_settings(auth_client: AsyncClient):
    """A 'user' role user gets 403 on write endpoints (PUT/POST)."""
    # Try update (PUT) — should fail
    resp = await auth_client.put("/api/v1/admin/settings/app.name", json={
        "value": "hacker_value",
    })
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"

    # Try create (POST /{key}) — should fail
    resp = await auth_client.post("/api/v1/admin/settings/test.hack", json={
        "key": "test.hack",
        "value": "evil",
        "category": "system",
    })
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"


@pytest.mark.asyncio
async def test_admin_can_write_settings(admin_client: AsyncClient):
    """An admin user can create and update settings."""
    # Create
    resp = await admin_client.post("/api/v1/admin/settings/admin.test.key", json={
        "key": "admin.test.key",
        "value": "admin_value",
        "description": "Admin-created",
        "is_secret": False,
        "category": "system",
    })
    assert resp.status_code == 201, f"{resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["key"] == "admin.test.key"
    assert data["value"] == "admin_value"

    # Update via POST /{key}/value (uses settings:write)
    resp = await admin_client.post("/api/v1/admin/settings/admin.test.key/value?value=updated_via_value")
    assert resp.status_code == 200, f"{resp.status_code}: {resp.text}"
    assert resp.json()["value"] == "updated_via_value"


@pytest.mark.asyncio
async def test_admin_can_read_settings(admin_client: AsyncClient):
    """Admin can read settings (settings:read)."""
    resp = await admin_client.get("/api/v1/admin/settings")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
