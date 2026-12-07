"""Tenant CRUD & isolation tests."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_tenant(admin_client: AsyncClient):
    resp = await admin_client.post("/api/v1/tenants", json={
        "name": "Acme Corp",
        "slug": "acme-corp",
        "domain": "acme.luck.app",
        "plan": "pro",
        "features": ["kundli", "dasha"],
    })
    assert resp.status_code == 200, f"{resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["name"] == "Acme Corp"
    assert data["slug"] == "acme-corp"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_create_tenant_minimal(admin_client: AsyncClient):
    resp = await admin_client.post("/api/v1/tenants", json={
        "name": "Minimal Tenant",
        "slug": "minimal",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["slug"] == "minimal"
    assert data["plan"] == "free"


@pytest.mark.asyncio
async def test_list_tenants(admin_client: AsyncClient):
    await admin_client.post("/api/v1/tenants", json={
        "name": "List1", "slug": "list1",
    })
    await admin_client.post("/api/v1/tenants", json={
        "name": "List2", "slug": "list2",
    })
    resp = await admin_client.get("/api/v1/tenants")
    print(f"LIST STATUS: {resp.status_code}")
    print(f"LIST BODY: {resp.text[:1000]}")
    assert resp.status_code == 200, f"Got {resp.status_code}: {resp.text[:500]}"
    data = resp.json()
    assert "items" in data
    assert len(data["items"]) >= 2


@pytest.mark.asyncio
async def test_get_tenant(admin_client: AsyncClient):
    create_resp = await admin_client.post("/api/v1/tenants", json={
        "name": "GetTest", "slug": "get-test",
    })
    tenant = create_resp.json()
    resp = await admin_client.get(f"/api/v1/tenants/{tenant['slug']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "GetTest"


@pytest.mark.asyncio
async def test_get_tenant_not_found(admin_client: AsyncClient):
    resp = await admin_client.get("/api/v1/tenants/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_tenant(admin_client: AsyncClient):
    create_resp = await admin_client.post("/api/v1/tenants", json={
        "name": "Before", "slug": "update-test",
    })
    tenant = create_resp.json()
    resp = await admin_client.patch(f"/api/v1/tenants/{tenant['slug']}", json={
        "name": "After",
        "plan": "enterprise",
        "features": ["kundli", "dasha", "transit", "matchmaking"],
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "After"
    assert data["plan"] == "enterprise"


@pytest.mark.asyncio
async def test_deactivate_tenant(admin_client: AsyncClient):
    create_resp = await admin_client.post("/api/v1/tenants", json={
        "name": "Deactivate", "slug": "deactivate-test",
    })
    tenant = create_resp.json()
    resp = await admin_client.patch(f"/api/v1/tenants/{tenant['slug']}", json={
        "is_active": False,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_active"] is False


@pytest.mark.asyncio
async def test_duplicate_slug(admin_client: AsyncClient):
    await admin_client.post("/api/v1/tenants", json={
        "name": "First", "slug": "dup-slug",
    })
    resp = await admin_client.post("/api/v1/tenants", json={
        "name": "Second", "slug": "dup-slug",
    })
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_duplicate_domain(admin_client: AsyncClient):
    await admin_client.post("/api/v1/tenants", json={
        "name": "First", "slug": "first-dom", "domain": "same.luck.app",
    })
    resp = await admin_client.post("/api/v1/tenants", json={
        "name": "Second", "slug": "second-dom", "domain": "same.luck.app",
    })
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_tenant_unauthorized(client: AsyncClient):
    resp = await client.get("/api/v1/tenants")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_tenant_user_can_read(client: AsyncClient):
    """A user-role user can read tenants."""
    await client.post("/api/v1/auth/register", json={
        "email": "usernonadmin@test.com",
        "password": "TenantUser@x9kLm!",
        "name": "UserNonAdmin",
        "role": "user",
    })
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "usernonadmin@test.com",
        "password": "TenantUser@x9kLm!",    })
    token = login_resp.json()["access_token"]
    resp = await client.get("/api/v1/tenants", headers={
        "Authorization": f"Bearer {token}",
    })
    assert resp.status_code == 200, f"Expected 200 got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert "items" in data


# ── permission tests ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_tenant_user_cannot_create(auth_client: AsyncClient):
    """A non-admin user (tenant:read only) gets 403 on tenant creation."""
    resp = await auth_client.post("/api/v1/tenants", json={
        "name": "Should Fail",
        "slug": "should-fail",
    })
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"


@pytest.mark.asyncio
async def test_tenant_admin_can_create(admin_client: AsyncClient):
    """An admin user (all permissions) can create a tenant."""
    resp = await admin_client.post("/api/v1/tenants", json={
        "name": "AdminCreated Inc.",
        "slug": "admin-created",
        "domain": "admin.luck.app",
        "plan": "enterprise",
        "features": ["kundli"],
    })
    assert resp.status_code == 200, f"{resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["slug"] == "admin-created"


@pytest.mark.asyncio
async def test_tenant_read_allowed(admin_client: AsyncClient):
    """Admin user can list and get tenants."""
    await admin_client.post("/api/v1/tenants", json={
        "name": "ReadTest", "slug": "read-test",
    })
    resp = await admin_client.get("/api/v1/tenants")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data

    resp = await admin_client.get("/api/v1/tenants/read-test")
    assert resp.status_code == 200
    assert resp.json()["slug"] == "read-test"
