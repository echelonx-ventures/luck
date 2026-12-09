"""Tests for JWT token security (production-readiness step S3).

Requirements:
- core/security.py must define exactly ONE implementation of each token
  function (no shadowing duplicates)
- Access tokens must be short-lived by default (<= 60 minutes) so a stolen
  bearer token is not usable for a full day
- Access tokens carry ``type="access"``; decode_token must reject tokens
  that are not access tokens (refresh credentials)
- Refresh tokens are opaque random strings whose SHA-256 hash can be
  verified against the stored ``refresh_tokens`` record
"""

from __future__ import annotations

import ast
from datetime import timedelta
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
SECURITY_PY = BACKEND_ROOT / "core" / "security.py"

TOKEN_FUNCTIONS = (
    "get_jwt_secret",
    "get_jwt_algorithm",
    "create_access_token",
    "decode_token",
    "generate_refresh_token",
    "hash_refresh_token",
    "verify_refresh_token",
)


class TestNoDuplicateTokenFunctions:
    """Duplicate definitions silently shadow each other — exactly one must exist."""

    @staticmethod
    def _definitions() -> dict[str, list[int]]:
        tree = ast.parse(SECURITY_PY.read_text())
        found: dict[str, list[int]] = {}
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found.setdefault(node.name, []).append(node.lineno)
        return found

    @pytest.mark.parametrize("func", TOKEN_FUNCTIONS)
    def test_single_definition(self, func: str):
        defs = self._definitions().get(func, [])
        assert len(defs) == 1, (
            f"core/security.py defines '{func}' {len(defs)} times (lines {defs}); "
            "the later definition silently shadows the earlier one"
        )

    def test_decode_token_rejects_non_access_tokens(self, monkeypatch):
        """A token that is not type='access' must never authenticate a request."""
        from jose import jwt as pyjwt

        from core.config import settings
        from core.security import decode_token

        forged = pyjwt.encode(
            {"sub": "user@example.com", "type": "refresh"},
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(ValueError, match="access"):
            decode_token(forged)

        bare = pyjwt.encode(
            {"sub": "user@example.com"},
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(ValueError, match="access"):
            decode_token(bare)


class TestAccessTokenTTL:
    """Access tokens are short-lived; the session is carried by refresh tokens."""

    def test_default_access_ttl_is_short(self):
        from core.config import Settings

        # Assert the declared FIELD default (built into the model), which is
        # what an operator gets when they never set LUCK_JWT_EXPIRE_MINUTES.
        field = Settings.model_fields["jwt_expire_minutes"]
        default = field.default
        assert default is not None, "jwt_expire_minutes must have a built-in default"
        assert default <= 60, (
            f"Built-in access-token TTL default is {default} minutes; a stolen "
            "bearer token would stay valid for hours"
        )

    def test_local_env_ttl_is_short(self):
        """The checked-in dev/test env must also use a short TTL."""
        from core.config import settings

        assert settings.jwt_expire_minutes <= 60, (
            f".env sets LUCK_JWT_EXPIRE_MINUTES={settings.jwt_expire_minutes}; "
            "access tokens should live at most 60 minutes"
        )

    def test_access_token_exp_claim_within_ttl(self):
        from datetime import datetime, timezone

        from jose import jwt as pyjwt

        from core.config import settings
        from core.security import create_access_token

        token = create_access_token(
            "user@example.com", token_data={"role": "user"}
        )
        payload = pyjwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        assert payload["type"] == "access"
        lifetime = payload["exp"] - payload["iat"] if "iat" in payload else (
            payload["exp"] - datetime.now(timezone.utc).timestamp()
        )
        assert lifetime <= timedelta(minutes=settings.jwt_expire_minutes).total_seconds() + 5

    def test_roundtrip_preserves_claims(self):
        from core.security import create_access_token, decode_token

        token = create_access_token(
            "user@example.com",
            token_data={"role": "astrologer", "permissions": ["chart:read"]},
        )
        payload = decode_token(token)
        assert payload["sub"] == "user@example.com"
        assert payload["type"] == "access"
        assert payload["role"] == "astrologer"
        assert payload["permissions"] == ["chart:read"]

    def test_expired_token_rejected(self):
        from core.config import settings
        from core.security import decode_token

        from jose import jwt as pyjwt
        from datetime import datetime, timezone

        expired = pyjwt.encode(
            {
                "sub": "user@example.com",
                "type": "access",
                "exp": datetime.now(timezone.utc).timestamp() - 60,
            },
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(ValueError):
            decode_token(expired)


class TestRefreshTokenStorage:
    """Refresh tokens are opaque strings verified by hash — never JWTs."""

    def test_tokens_are_distinct_and_hashable(self):
        from core.security import (
            generate_refresh_token,
            hash_refresh_token,
            verify_refresh_token,
        )

        tok1, hash1 = generate_refresh_token()
        tok2, hash2 = generate_refresh_token()
        assert tok1 != tok2
        assert hash1 != hash2
        assert verify_refresh_token(tok1, hash1)
        assert not verify_refresh_token(tok1, hash2)
        assert not verify_refresh_token(tok2, hash1)

    def test_hash_is_sha256_hex(self):
        import re

        from core.security import generate_refresh_token

        _, h = generate_refresh_token()
        assert re.fullmatch(r"[0-9a-f]{64}", h)