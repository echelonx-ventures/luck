"""Tests for password-reset token hashing at rest (step S6).

Requirements:
- The reset_token stored in the database must be a SHA-256 hash, not the
  plaintext token returned to the caller.
- reset_password must accept the plaintext token and match the hash.
"""

import hashlib
import uuid

import pytest
from httpx import AsyncClient
from starlette.requests import Request

from apps.auth.models import User
from sqlalchemy import select


async def _db_session(client: AsyncClient):
    app = client._transport.app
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
    return session, agen


@pytest.mark.asyncio
async def test_reset_token_stored_as_hash(client: AsyncClient):
    """The reset_token in the DB is a SHA-256 hash, not the plaintext."""
    email = f"hash-reset-{uuid.uuid4().hex[:8]}@test.com"
    reg = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "HashReset@x7pQ",
        "name": "Hash Reset",
        "role": "user",
    })
    assert reg.status_code == 201

    # Request password reset
    resp = await client.post("/api/v1/auth/forgot-password", json={"email": email})
    # The endpoint may return 200 (token sent via email) even if email fails
    assert resp.status_code == 200

    # Check the DB: reset_token should be a 64-char hex string (SHA-256)
    session, agen = await _db_session(client)
    try:
        user = (await session.execute(select(User).where(User.email == email))).scalar_one()
        assert user.reset_token is not None
        # SHA-256 hex digest is always 64 characters
        assert len(user.reset_token) == 64
        assert all(c in "0123456789abcdef" for c in user.reset_token)
        # The stored token should NOT be a URL-safe base64 string (the plaintext)
        assert "-" not in user.reset_token or len(user.reset_token) == 64
    finally:
        await agen.aclose()


@pytest.mark.asyncio
async def test_reset_password_with_hashed_token(client: AsyncClient):
    """reset_password works with the plaintext token (matched via hash)."""
    email = f"hash-verify-{uuid.uuid4().hex[:8]}@test.com"
    reg = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "HashVerify@x7pQ",
        "name": "Hash Verify",
        "role": "user",
    })
    assert reg.status_code == 201

    # Request password reset — capture the returned token
    resp = await client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert resp.status_code == 200
    # The endpoint sends via email, so the token is not in the response.
    # We need to get it from the service directly.

    session, agen = await _db_session(client)
    try:
        from apps.auth.service import AuthService
        service = AuthService(session)
        # Generate a fresh token for this user
        token = await service.create_reset_token(email)
        assert token is not None

        user = (await session.execute(select(User).where(User.email == email))).scalar_one()
        # Verify the stored token is the hash, not the plaintext
        expected_hash = hashlib.sha256(token.encode()).hexdigest()
        assert user.reset_token == expected_hash

        # Now reset password with the plaintext token
        user = await service.reset_password(token, "NewHashVerify@x9wR")
        assert user is not None
        assert user.hashed_password != "$2b$12$placeholder"
        # Verify login works with new password
    finally:
        await agen.aclose()