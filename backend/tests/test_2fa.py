"""Tests for 2FA TOTP setup, verification, and disable.

Follows the same pattern as test_auth.py: uses the `client` fixture,
registers a user inline, then exercises the endpoint.
"""
import pytest
import pyotp
from httpx import AsyncClient


async def _register_and_login(client: AsyncClient) -> dict:
    """Register a user and return headers with the access token."""
    await client.post("/api/v1/auth/register", json={
        "email": "2fa-test@example.com",
        "password": "TestPass@x9kLm!",
        "name": "2FA Test User",
        "role": "user",
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "2fa-test@example.com",
        "password": "TestPass@x9kLm!",
    })
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_2fa_setup_returns_secret_and_uri(client: AsyncClient):
    """POST /auth/2fa/setup returns a TOTP secret and provisioning URI."""
    headers = await _register_and_login(client)
    resp = await client.post("/api/v1/auth/2fa/setup", headers=headers)
    assert resp.status_code == 200, f"{resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["secret"]
    assert "otpauth://totp/" in data["provisioning_uri"]
    assert "Luck" in data["provisioning_uri"]


@pytest.mark.asyncio
async def test_2fa_setup_requires_auth(client: AsyncClient):
    """POST /auth/2fa/setup without auth returns 401/403."""
    resp = await client.post("/api/v1/auth/2fa/setup")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_2fa_verify_with_valid_code_enables(client: AsyncClient):
    """POST /auth/2fa/verify with a valid TOTP code enables 2FA."""
    headers = await _register_and_login(client)

    # Setup
    setup_resp = await client.post("/api/v1/auth/2fa/setup", headers=headers)
    assert setup_resp.status_code == 200
    secret = setup_resp.json()["secret"]

    # Generate valid code
    code = pyotp.TOTP(secret).now()

    # Verify
    verify_resp = await client.post(
        "/api/v1/auth/2fa/verify",
        json={"code": code},
        headers=headers,
    )
    assert verify_resp.status_code == 200, f"{verify_resp.status_code}: {verify_resp.text}"
    assert verify_resp.json()["two_fa_enabled"] is True


@pytest.mark.asyncio
async def test_2fa_verify_with_invalid_code_rejected(client: AsyncClient):
    """POST /auth/2fa/verify with a wrong code returns 400."""
    headers = await _register_and_login(client)

    # Setup first
    await client.post("/api/v1/auth/2fa/setup", headers=headers)

    # Verify with wrong code
    resp = await client.post(
        "/api/v1/auth/2fa/verify",
        json={"code": "000000"},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_2fa_verify_without_setup_fails(client: AsyncClient):
    """POST /auth/2fa/verify without calling setup first returns 400."""
    headers = await _register_and_login(client)
    resp = await client.post(
        "/api/v1/auth/2fa/verify",
        json={"code": "123456"},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_2fa_disable_with_correct_password(client: AsyncClient):
    """POST /auth/2fa/disable with the correct password disables 2FA."""
    headers = await _register_and_login(client)

    # Setup and verify to enable
    setup_resp = await client.post("/api/v1/auth/2fa/setup", headers=headers)
    secret = setup_resp.json()["secret"]
    code = pyotp.TOTP(secret).now()
    await client.post("/api/v1/auth/2fa/verify", json={"code": code}, headers=headers)

    # Disable
    resp = await client.post(
        "/api/v1/auth/2fa/disable",
        json={"password": "TestPass@x9kLm!"},
        headers=headers,
    )
    assert resp.status_code == 200, f"{resp.status_code}: {resp.text}"


@pytest.mark.asyncio
async def test_2fa_disable_with_wrong_password_rejected(client: AsyncClient):
    """POST /auth/2fa/disable with wrong password returns 401."""
    headers = await _register_and_login(client)

    # Setup and verify to enable
    setup_resp = await client.post("/api/v1/auth/2fa/setup", headers=headers)
    secret = setup_resp.json()["secret"]
    code = pyotp.TOTP(secret).now()
    await client.post("/api/v1/auth/2fa/verify", json={"code": code}, headers=headers)

    # Disable with wrong password
    resp = await client.post(
        "/api/v1/auth/2fa/disable",
        json={"password": "WrongPass@x9kLm!"},
        headers=headers,
    )
    assert resp.status_code == 401


# ── login enforcement ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_login_without_totp_code_returns_challenge(client: AsyncClient):
    """With 2FA enabled, login with password only issues NO tokens."""
    headers = await _register_and_login(client)
    setup_resp = await client.post("/api/v1/auth/2fa/setup", headers=headers)
    code = pyotp.TOTP(setup_resp.json()["secret"]).now()
    await client.post("/api/v1/auth/2fa/verify", json={"code": code}, headers=headers)

    resp = await client.post("/api/v1/auth/login", json={
        "email": "2fa-test@example.com",
        "password": "TestPass@x9kLm!",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["two_factor_required"] is True
    assert "access_token" not in data
    assert "refresh_token" not in data


@pytest.mark.asyncio
async def test_login_with_correct_totp_code_returns_tokens(client: AsyncClient):
    """With 2FA enabled and the correct TOTP code, login succeeds."""
    headers = await _register_and_login(client)
    setup_resp = await client.post("/api/v1/auth/2fa/setup", headers=headers)
    secret = setup_resp.json()["secret"]
    code = pyotp.TOTP(secret).now()
    await client.post("/api/v1/auth/2fa/verify", json={"code": code}, headers=headers)

    resp = await client.post("/api/v1/auth/login", json={
        "email": "2fa-test@example.com",
        "password": "TestPass@x9kLm!",
        "totp_code": pyotp.TOTP(secret).now(),
    })
    assert resp.status_code == 200, f"{resp.status_code}: {resp.text}"
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "2fa-test@example.com"


@pytest.mark.asyncio
async def test_login_with_wrong_totp_code_rejected(client: AsyncClient):
    """A wrong TOTP code is refused with 401 and issues no tokens."""
    headers = await _register_and_login(client)
    setup_resp = await client.post("/api/v1/auth/2fa/setup", headers=headers)
    code = pyotp.TOTP(setup_resp.json()["secret"]).now()
    await client.post("/api/v1/auth/2fa/verify", json={"code": code}, headers=headers)

    resp = await client.post("/api/v1/auth/login", json={
        "email": "2fa-test@example.com",
        "password": "TestPass@x9kLm!",
        "totp_code": "000000",
    })
    assert resp.status_code == 401
    assert "access_token" not in resp.json()


@pytest.mark.asyncio
async def test_login_without_2fa_unaffected(client: AsyncClient):
    """Accounts without 2FA log in exactly as before (no regression)."""
    await client.post("/api/v1/auth/register", json={
        "email": "no2fa-login@example.com",
        "password": "TestPass@x9kLm!",
        "name": "No 2FA User",
        "role": "user",
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "no2fa-login@example.com",
        "password": "TestPass@x9kLm!",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "two_factor_required" not in data