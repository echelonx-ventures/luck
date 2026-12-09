"""Authentication tests: register, login, token verification, password hashing."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "user@example.com",
        "password": "TestPass@x9kLm!",
        "name": "Test User",
        "role": "user",
    })
    assert resp.status_code == 201, f"{resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["user"]["email"] == "user@example.com"
    assert data["user"]["role"] == "user"
    assert data["user"]["is_active"] is True
    assert "access_token" in data


@pytest.mark.asyncio
async def test_register_as_admin(client: AsyncClient):
    """Admin role can be set during registration (bootstrapping)."""
    resp = await client.post("/api/v1/auth/register", json={
        "email": "admin@example.com",
        "password": "AdminPass@x9kLm!",
        "name": "Admin User",
        "role": "admin",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["user"]["role"] == "admin"


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "email": "dup@example.com",
        "password": "DefaultPass@x9kLm!",
        "name": "Dup",
        "role": "user",
    })
    resp = await client.post("/api/v1/auth/register", json={
        "email": "dup@example.com",
        "password": "DefaultPass@x9kLm!",
        "name": "Dup2",
        "role": "user",
    })
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_weak_password(client: AsyncClient):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "weak@example.com",
        "password": "short",
        "name": "Weak",
        "role": "user",
    })
    assert resp.status_code in (400, 422)


@pytest.mark.asyncio
async def test_register_missing_fields(client: AsyncClient):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "nope@example.com",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "email": "login@test.com",
        "password": "LoginPass@x9kLm!",
        "name": "Login User",
        "role": "user",
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "login@test.com",
        "password": "LoginPass@x9kLm!",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "login@test.com"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "email": "wrong@test.com",
        "password": "RightPass@x9kLm!",
        "name": "Wrong",
        "role": "user",
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "wrong@test.com",
        "password": "WrongPass@x9kLm!",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "nope@nope.com",
        "password": "NopePass@x9kLm!",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_endpoint(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "email": "me@test.com",
        "password": "MePass@1234567",
        "name": "Me User",
        "role": "user",
    })
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "me@test.com",
        "password": "MePass@1234567",
    })
    token = login_resp.json()["access_token"]
    resp = await client.get("/api/v1/auth/me", headers={
        "Authorization": f"Bearer {token}",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "me@test.com"


@pytest.mark.asyncio
async def test_me_no_token(client: AsyncClient):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_invalid_token(client: AsyncClient):
    resp = await client.get("/api/v1/auth/me", headers={
        "Authorization": "Bearer invalid.token.here",
    })
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_admin_endpoint_unauthorized(client: AsyncClient):
    """Permission-guarded endpoints reject unauthenticated requests."""
    resp = await client.get("/api/v1/admin/settings/effective")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_permission_endpoint_user_denied(client: AsyncClient):
    """User-role users cannot access settings:write endpoints."""
    await client.post("/api/v1/auth/register", json={
        "email": "regular@test.com",
        "password": "RegPass@x9kLm!",
        "name": "Regular",
        "role": "user",
    })
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "regular@test.com",
        "password": "RegPass@x9kLm!",
    })
    token = login_resp.json()["access_token"]
    # PUT /{key} requires settings:write — user role does not have it
    resp = await client.put("/api/v1/admin/settings/regular.key", json={
        "key": "regular.key",
        "value": "user_tries_write",
        "category": "custom",
    }, headers={
        "Authorization": f"Bearer {token}",
    })
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_endpoint_unauthorized(client: AsyncClient):
    """Permission-guarded endpoints reject unauthenticated requests."""
    resp = await client.get("/api/v1/admin/settings/effective")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_permission_endpoint_user_denied(client: AsyncClient):
    """User-role users cannot access settings:write endpoints."""
    await client.post("/api/v1/auth/register", json={
        "email": "regular@test.com",
        "password": "RegPass@1234567",
        "name": "Regular",
        "role": "user",
    })
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "regular@test.com",
        "password": "RegPass@1234567",
    })
    token = login_resp.json()["access_token"]
    # PUT /{key} requires settings:write — user role does not have it
    resp = await client.put("/api/v1/admin/settings/regular.key", json={
        "key": "regular.key",
        "value": "user_tries_write",
        "category": "custom",
    }, headers={
        "Authorization": f"Bearer {token}",
    })
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_endpoint_with_admin(admin_client: AsyncClient):
    """Admin endpoints allow admin users."""
    resp = await admin_client.get("/api/v1/admin/settings/effective")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "email": "refresh@test.com",
        "password": "StrongPass@x9kLm!",
        "name": "Refresh",
        "role": "user",
    })
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "refresh@test.com",
        "password": "StrongPass@x9kLm!",
    })
    assert login_resp.status_code == 200
    refresh_token = login_resp.json()["refresh_token"]
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": refresh_token,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data


@pytest.mark.asyncio
async def test_refresh_invalid_token(client: AsyncClient):
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": "invalid.token.here",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_change_password(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "email": "changepw@test.com",
        "password": "OldPass@x9kLm!",
        "name": "ChangePW",
        "role": "user",
    })
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "changepw@test.com",
        "password": "OldPass@x9kLm!",
    })
    token = login_resp.json()["access_token"]
    resp = await client.put("/api/v1/auth/password", json={
        "old_password": "OldPass@x9kLm!",
        "new_password": "NewPass@x9kLm!",
    }, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200

    # Verify old password no longer works
    resp = await client.post("/api/v1/auth/login", json={
        "email": "changepw@test.com",
        "password": "OldPass@x9kLm!",
    })
    assert resp.status_code == 401

    # Verify new password works
    resp = await client.post("/api/v1/auth/login", json={
        "email": "changepw@test.com",
        "password": "NewPass@x9kLm!",
    })
    assert resp.status_code == 200
