"""Tests for the RBAC system."""

from __future__ import annotations

import httpx
import pytest
from apps.auth.models import User
from apps.rbac.models import Permission, Role
from apps.rbac.service import (
    DEFAULT_PERMISSIONS,
    ROLE_PERMISSION_MAP,
    assign_permission,
    check_permission,
    create_default_roles,
    create_role,
    delete_role,
    get_role,
    get_user_permissions,
    list_permissions,
    list_roles,
    remove_permission,
    update_role,
)
from sqlalchemy import select

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
async def get_role_by_name(db, name: str) -> Role:
    """Fetch a role by name."""
    result = await db.execute(select(Role).where(Role.name == name))
    return result.scalar_one()


async def get_perm_by_name(db, name: str) -> Permission:
    """Fetch a permission by name."""
    result = await db.execute(select(Permission).where(Permission.name == name))
    return result.scalar_one()


async def _create_test_user(db, role_name: str | None = "user") -> User:
    """Create a minimal user for testing."""
    user = User(
        email=f"{role_name or 'none'}@test.com",
        name=role_name or "none",
        hashed_password="not-a-real-hash",
        role=role_name,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return user


# ===================================================================
# Default roles & permissions
# ===================================================================
class TestCreateDefaultRoles:
    async def test_creates_all_roles(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        roles = await list_roles(async_session)
        role_names = {r.name for r in roles}
        assert role_names == {"admin", "user", "astrologer", "support"}

    async def test_creates_all_permissions(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        perms = await list_permissions(async_session)
        perm_names = {p.name for p in perms}
        assert perm_names == set(DEFAULT_PERMISSIONS)

    async def test_admin_has_all_permissions(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        role = await get_role_by_name(async_session, "admin")
        perm_names = {p.name for p in role.permissions}
        assert perm_names == set(DEFAULT_PERMISSIONS)

    async def test_user_has_read_only_permissions(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        role = await get_role_by_name(async_session, "user")
        perm_names = {p.name for p in role.permissions}
        expected = set(ROLE_PERMISSION_MAP["user"])
        assert perm_names == expected
        # No write permissions
        assert "user:write" not in perm_names
        assert "chart:write" not in perm_names
        assert "report:write" not in perm_names

    async def test_astrologer_has_chart_and_report_write(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        role = await get_role_by_name(async_session, "astrologer")
        perm_names = {p.name for p in role.permissions}
        expected = set(ROLE_PERMISSION_MAP["astrologer"])
        assert perm_names == expected
        assert "chart:write" in perm_names
        assert "report:write" in perm_names

    async def test_support_has_billing_read(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        role = await get_role_by_name(async_session, "support")
        perm_names = {p.name for p in role.permissions}
        expected = set(ROLE_PERMISSION_MAP["support"])
        assert perm_names == expected
        assert "billing:read" in perm_names

    async def test_idempotent(self, async_session):
        """Calling create_default_roles twice should not raise errors."""
        await create_default_roles(async_session)
        await async_session.commit()
        await create_default_roles(async_session)
        await async_session.commit()
        roles = await list_roles(async_session)
        assert len(roles) == 4


# ===================================================================
# Role CRUD
# ===================================================================
class TestRoleCRUD:
    async def test_create_role(self, async_session):
        role = await create_role(async_session, "editor", "Can edit content")
        await async_session.commit()
        assert role.name == "editor"
        assert role.description == "Can edit content"
        assert role.is_active is True
        assert role.is_system is False

    async def test_create_duplicate_raises(self, async_session):
        await create_role(async_session, "editor")
        await async_session.commit()
        from core.errors import ConflictError
        with pytest.raises(ConflictError):
            await create_role(async_session, "editor")

    async def test_get_role(self, async_session):
        created = await create_role(async_session, "viewer")
        await async_session.commit()
        fetched = await get_role(async_session, str(created.id))
        assert fetched.id == created.id
        assert fetched.name == "viewer"

    async def test_get_role_not_found(self, async_session):
        from core.errors import NotFoundError
        with pytest.raises(NotFoundError):
            await get_role(async_session, "00000000-0000-0000-0000-000000000000")

    async def test_list_roles(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        await create_role(async_session, "auditor")
        await async_session.commit()
        roles = await list_roles(async_session)
        role_names = {r.name for r in roles}
        assert "auditor" in role_names

    async def test_update_role(self, async_session):
        role = await create_role(async_session, "moderator")
        await async_session.commit()
        updated = await update_role(async_session, str(role.id), name="mod", is_active=False)
        await async_session.commit()
        assert updated.name == "mod"
        assert updated.is_active is False

    async def test_update_system_role_description(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        admin = await get_role_by_name(async_session, "admin")
        updated = await update_role(async_session, str(admin.id), description="System admin")
        await async_session.commit()
        assert updated.description == "System admin"
        assert updated.name == "admin"

    async def test_delete_role_soft(self, async_session):
        role = await create_role(async_session, "temporary")
        await async_session.commit()
        await delete_role(async_session, str(role.id))
        await async_session.commit()
        fetched = await get_role(async_session, str(role.id))
        assert fetched.is_active is False

    async def test_delete_system_role_raises(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()
        admin = await get_role_by_name(async_session, "admin")
        from core.errors import AppError
        with pytest.raises(AppError):
            await delete_role(async_session, str(admin.id))


# ===================================================================
# Permission assignment
# ===================================================================
class TestPermissionAssignment:
    async def _setup(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()

    async def test_assign_permission(self, async_session):
        await self._setup(async_session)
        role = await get_role_by_name(async_session, "user")
        perm = await get_perm_by_name(async_session, "billing:read")
        await assign_permission(async_session, str(role.id), str(perm.id))
        await async_session.commit()
        refreshed = await get_role(async_session, str(role.id))
        assert "billing:read" in {p.name for p in refreshed.permissions}

    async def test_assign_duplicate_raises(self, async_session):
        await self._setup(async_session)
        role = await get_role_by_name(async_session, "admin")
        perm = await get_perm_by_name(async_session, "user:read")
        from core.errors import ConflictError
        with pytest.raises(ConflictError):
            await assign_permission(async_session, str(role.id), str(perm.id))

    async def test_remove_permission(self, async_session):
        await self._setup(async_session)
        role = await get_role_by_name(async_session, "astrologer")
        perm = await get_perm_by_name(async_session, "chart:write")
        await remove_permission(async_session, str(role.id), str(perm.id))
        await async_session.commit()
        refreshed = await get_role(async_session, str(role.id))
        assert "chart:write" not in {p.name for p in refreshed.permissions}

    async def test_remove_missing_raises(self, async_session):
        await self._setup(async_session)
        role = await get_role_by_name(async_session, "user")
        perm = await get_perm_by_name(async_session, "chart:write")
        from core.errors import NotFoundError
        with pytest.raises(NotFoundError):
            await remove_permission(async_session, str(role.id), str(perm.id))


# ===================================================================
# Permission checking
# ===================================================================
class TestCheckPermission:
    async def _setup(self, async_session):
        await create_default_roles(async_session)
        await async_session.commit()

    async def test_admin_has_all(self, async_session):
        await self._setup(async_session)
        user = await _create_test_user(async_session, "admin")
        for perm_name in DEFAULT_PERMISSIONS:
            ok = await check_permission(async_session, user.id, perm_name)
            assert ok, f"Admin should have {perm_name}"

    async def test_user_has_read_only(self, async_session):
        await self._setup(async_session)
        user = await _create_test_user(async_session, "user")
        for perm_name in ROLE_PERMISSION_MAP["user"]:
            ok = await check_permission(async_session, user.id, perm_name)
            assert ok, f"User should have {perm_name}"
        ok = await check_permission(async_session, user.id, "user:write")
        assert not ok, "User should NOT have user:write"

    async def test_astrologer_can_write_charts(self, async_session):
        await self._setup(async_session)
        user = await _create_test_user(async_session, "astrologer")
        assert await check_permission(async_session, user.id, "chart:write")
        assert await check_permission(async_session, user.id, "report:write")
        assert not await check_permission(async_session, user.id, "billing:read")

    async def test_support_can_read_billing(self, async_session):
        await self._setup(async_session)
        user = await _create_test_user(async_session, "support")
        assert await check_permission(async_session, user.id, "billing:read")
        assert not await check_permission(async_session, user.id, "chart:write")

    async def test_no_role_has_no_permissions(self, async_session):
        await self._setup(async_session)
        user = await _create_test_user(async_session, None)
        perms = await get_user_permissions(async_session, user.id)
        assert len(perms) == 0

    async def test_get_user_permissions(self, async_session):
        await self._setup(async_session)
        user = await _create_test_user(async_session, "user")
        perms = await get_user_permissions(async_session, user.id)
        perm_names = {p.name for p in perms}
        assert perm_names == set(ROLE_PERMISSION_MAP["user"])


# ===================================================================
# API integration tests
# ===================================================================
class TestRBACAPI:
    """Integration tests for the RBAC API endpoints.

    These tests mount the RBAC router on a temporary FastAPI app
    since the main agent will wire it into app.py later.
    """

    @pytest.fixture
    async def app(self, async_session):
        """Build a FastAPI app with the RBAC router for testing."""
        from apps.rbac.router import router as rbac_router
        from apps.rbac.service import create_default_roles
        from core.database import get_db
        from fastapi import FastAPI

        app = FastAPI()
        # Override get_db to return our test session
        app.dependency_overrides[get_db] = lambda: async_session

        # Seed default roles
        await create_default_roles(async_session)
        await async_session.commit()

        app.include_router(rbac_router, prefix="/api/v1/rbac")
        return app

    @pytest.fixture
    async def client(self, app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac

    @pytest.fixture
    async def admin_headers(self, async_session):
        """Create an admin user and return Bearer token headers."""
        from datetime import timedelta

        from core.security import create_access_token

        user = await _create_test_user(async_session, "admin")
        await async_session.commit()
        token = create_access_token(user.email, expires_delta=timedelta(hours=1))
        return {"Authorization": f"Bearer {token}"}

    @pytest.fixture
    async def user_headers(self, async_session):
        """Create a regular user and return Bearer token headers."""
        from datetime import timedelta

        from core.security import create_access_token

        user = await _create_test_user(async_session, "user")
        await async_session.commit()
        token = create_access_token(user.email, expires_delta=timedelta(hours=1))
        return {"Authorization": f"Bearer {token}"}

    async def test_list_roles_authenticated(self, client, user_headers):
        response = await client.get("/api/v1/rbac/roles", headers=user_headers)
        assert response.status_code == 200
        data = response.json()
        role_names = {r["name"] for r in data["items"]}
        assert "admin" in role_names
        assert "user" in role_names

    async def test_me_permissions(self, client, user_headers):
        response = await client.get("/api/v1/rbac/me/permissions", headers=user_headers)
        assert response.status_code == 200
        data = response.json()
        assert "permissions" in data
        for p in ROLE_PERMISSION_MAP["user"]:
            assert p in data["permissions"]

    async def test_unauthorized_returns_401(self, client):
        response = await client.get("/api/v1/rbac/roles")
        assert response.status_code == 401

    async def test_create_role(self, client, admin_headers):
        response = await client.post(
            "/api/v1/rbac/roles",
            json={"name": "custom_role", "description": "A custom role"},
            headers=admin_headers,
        )
        print(f"DEBUG create_role status={response.status_code} body={response.text}")
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "custom_role"
        assert data["is_system"] is False

    async def test_non_admin_cannot_create_role(self, client, user_headers):
        """A regular user (role='user') should not be able to create roles."""
        response = await client.post(
            "/api/v1/rbac/roles",
            json={"name": "evil_role"},
            headers=user_headers,
        )
        assert response.status_code == 403

    async def test_delete_role(self, client, admin_headers):
        # Create a non-system role first
        create_resp = await client.post(
            "/api/v1/rbac/roles",
            json={"name": "to_delete"},
            headers=admin_headers,
        )
        role_id = create_resp.json()["id"]
        response = await client.delete(
            f"/api/v1/rbac/roles/{role_id}",
            headers=admin_headers,
        )
        assert response.status_code == 204

    async def test_delete_system_role_returns_403(self, client, admin_headers, async_session):
        admin_role = await get_role_by_name(async_session, "admin")
        response = await client.delete(
            f"/api/v1/rbac/roles/{admin_role.id}",
            headers=admin_headers,
        )
        assert response.status_code == 403

    async def test_list_permissions(self, client, user_headers):
        response = await client.get("/api/v1/rbac/permissions", headers=user_headers)
        assert response.status_code == 200
        data = response.json()
        perm_names = {p["name"] for p in data["items"]}
        assert perm_names == set(DEFAULT_PERMISSIONS)

    async def test_assign_permission_via_api(self, client, admin_headers, async_session):
        user_role = await get_role_by_name(async_session, "user")
        billing_read = await get_perm_by_name(async_session, "billing:read")

        resp = await client.post(
            f"/api/v1/rbac/roles/{user_role.id}/permissions",
            json={"role_id": str(user_role.id), "permission_id": str(billing_read.id)},
            headers=admin_headers,
        )
        assert resp.status_code == 201

    async def test_remove_permission_via_api(self, client, admin_headers, async_session):
        astro_role = await get_role_by_name(async_session, "astrologer")
        chart_write = await get_perm_by_name(async_session, "chart:write")

        resp = await client.delete(
            f"/api/v1/rbac/roles/{astro_role.id}/permissions/{chart_write.id}",
            headers=admin_headers,
        )
        assert resp.status_code == 204

    async def test_get_single_role(self, client, user_headers, async_session):
        user_role = await get_role_by_name(async_session, "user")
        resp = await client.get(f"/api/v1/rbac/roles/{user_role.id}", headers=user_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "user"
        assert "permissions" in data

    async def test_get_role_permissions(self, client, user_headers, async_session):
        user_role = await get_role_by_name(async_session, "user")
        resp = await client.get(
            f"/api/v1/rbac/roles/{user_role.id}/permissions", headers=user_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) > 0
        assert any(p["name"] == "user:read" for p in data)

    async def test_update_role(self, client, admin_headers):
        # Create a custom role to update
        create_resp = await client.post(
            "/api/v1/rbac/roles",
            json={"name": "editable", "description": "Original"},
            headers=admin_headers,
        )
        role_id = create_resp.json()["id"]
        resp = await client.put(
            f"/api/v1/rbac/roles/{role_id}",
            json={"name": "renamed", "description": "Updated", "is_active": True},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "renamed"
        assert data["description"] == "Updated"

    async def test_create_permission(self, client, admin_headers):
        resp = await client.post(
            "/api/v1/rbac/permissions",
            json={"name": "custom:action", "description": "A custom permission"},
            headers=admin_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "custom:action"
