"""Tests for account lockout after repeated failed logins (step S4).

Requirements:
- 5 consecutive failed logins for one account lock it for 15 minutes
- While locked, the CORRECT password is also refused (HTTP 423)
- A successful login resets the failure counter
- Lockout is per-account: failures on one account do not lock another
- A locked account unlocks again once the lock window has passed
- The User model carries failed_login_attempts / locked_until columns
"""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from apps.auth.models import User


async def _register(client: AsyncClient, email: str, password: str = "LockPass@x9kLm1"):
    resp = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "name": "Lock Test",
        "role": "user",
    })
    assert resp.status_code == 201


async def _db_session(client: AsyncClient):
    """Return an AsyncSession bound to the SAME database the app writes to.

    The test client overrides get_db onto a private engine, so the module-
    level core.database.async_session is not the right session here — use
    the app's dependency-overridden get_db instead.
    """
    from starlette.requests import Request

    app = client._transport.app  # type: ignore[union-attr]
    from core.database import get_db as _get_db

    override = app.dependency_overrides[_get_db]
    dummy_scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [],
        "query_string": b"",
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "scheme": "http",
        "root_path": "",
    }
    request = Request(dummy_scope)
    agen = override(request)
    session = await agen.__anext__()
    return session


async def _load_user(client: AsyncClient, email: str) -> User | None:
    session = await _db_session(client)
    res = await session.execute(select(User).where(User.email == email))
    return res.scalar_one_or_none()


async def _user_by_email(client: AsyncClient, email: str) -> User | None:
    """Read the user from the SAME database the app under test writes to."""
    return await _load_user(client, email)


async def _set_user_field(client: AsyncClient, email: str, **fields):
    """Update user columns directly in the app-under-test database."""
    session = await _db_session(client)
    res = await session.execute(select(User).where(User.email == email))
    user = res.scalar_one_or_none()
    for name, value in fields.items():
        setattr(user, name, value)
    await session.commit()


async def _set_failed(client: AsyncClient, email: str, count: int):
    """Set failed_login_attempts directly in the app-under-test database."""
    await _set_user_field(client, email, failed_login_attempts=count)


async def _set_locked_until(client: AsyncClient, email: str, when: datetime):
    """Backdate/clear locked_until in the app-under-test database."""
    await _set_user_field(client, email, locked_until=when)


@pytest.mark.asyncio
async def test_lockout_after_five_failed_logins(client: AsyncClient):
    await _register(client, "lockout@test.com")
    for i in range(4):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "lockout@test.com",
            "password": "WrongPass@x9kLm!",
        })
        assert resp.status_code == 401, f"attempt {i + 1} should be plain 401"

    # 5th failure trips the lockout.
    resp = await client.post("/api/v1/auth/login", json={
        "email": "lockout@test.com",
        "password": "WrongPass@x9kLm!",
    })
    assert resp.status_code == 423
    body = resp.json()
    detail = str(body.get("detail", body))
    assert "lock" in detail.lower()


@pytest.mark.asyncio
async def test_locked_account_rejects_correct_password(client: AsyncClient):
    await _register(client, "locked-ok@test.com")
    for _ in range(5):
        await client.post("/api/v1/auth/login", json={
            "email": "locked-ok@test.com",
            "password": "WrongPass@x9kLm!",
        })

    # Correct password must NOT work while locked.
    resp = await client.post("/api/v1/auth/login", json={
        "email": "locked-ok@test.com",
        "password": "LockPass@x9kLm1",
    })
    assert resp.status_code == 423


@pytest.mark.asyncio
async def test_successful_login_resets_failure_counter(client: AsyncClient):
    await _register(client, "reset-counter@test.com")
    for _ in range(3):
        await client.post("/api/v1/auth/login", json={
            "email": "reset-counter@test.com",
            "password": "WrongPass@x9kLm!",
        })
    login = await client.post("/api/v1/auth/login", json={
        "email": "reset-counter@test.com",
        "password": "LockPass@x9kLm1",
    })
    assert login.status_code == 200

    user = await _user_by_email(client, "reset-counter@test.com")
    assert user is not None
    assert user.failed_login_attempts == 0
    assert user.locked_until is None


@pytest.mark.asyncio
async def test_lockout_is_per_account(client: AsyncClient):
    await _register(client, "per-acct-a@test.com")
    await _register(client, "per-acct-b@test.com")
    for _ in range(5):
        await client.post("/api/v1/auth/login", json={
            "email": "per-acct-a@test.com",
            "password": "WrongPass@x9kLm!",
        })

    # Account B is unaffected and can still log in.
    resp = await client.post("/api/v1/auth/login", json={
        "email": "per-acct-b@test.com",
        "password": "LockPass@x9kLm1",
    })
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_lock_window_expires(client: AsyncClient):
    await _register(client, "unlock@test.com")
    for _ in range(5):
        await client.post("/api/v1/auth/login", json={
            "email": "unlock@test.com",
            "password": "WrongPass@x9kLm!",
        })
    # Simulate the 15-minute window having passed.
    await _set_locked_until(
        client, "unlock@test.com", datetime.now(UTC) - timedelta(minutes=1)
    )

    resp = await client.post("/api/v1/auth/login", json={
        "email": "unlock@test.com",
        "password": "LockPass@x9kLm1",
    })
    assert resp.status_code == 200

    user = await _user_by_email(client, "unlock@test.com")
    assert user.failed_login_attempts == 0
    assert user.locked_until is None


def test_user_model_has_lockout_columns():
    cols = {c.name for c in User.__table__.columns}
    assert "failed_login_attempts" in cols
    assert "locked_until" in cols