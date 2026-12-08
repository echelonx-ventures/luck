"""Tests for httpOnly cookie authentication (DEP19).

Requirements:
- Login and register responses set an httpOnly, Secure, SameSite=Strict cookie
- get_current_user falls back to the cookie when no Bearer token is present
- The cookie name is 'luck_token'
- Refresh response also sets the cookie
- Logout clears the cookie
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from core.config import settings


class TestCookieAuthFlags:
    """The auth cookie must be httpOnly, Secure, SameSite=Strict."""

    def test_set_cookie_sets_http_only(self):
        """_set_auth_cookie must set HttpOnly flag."""
        from fastapi import Response
        from apps.auth.router import _set_auth_cookie

        response = Response()
        _set_auth_cookie(response, "test-jwt-token")

        cookie_header = response.headers.get("set-cookie", "")
        assert "luck_token=" in cookie_header
        assert "HttpOnly" in cookie_header
        assert "SameSite=Strict" in cookie_header or "samesite=strict" in cookie_header.lower()

    def test_cookie_secure_not_in_debug(self):
        """Secure flag should be absent when debug=True (tests)."""
        from fastapi import Response
        from apps.auth.router import _set_auth_cookie

        response = Response()
        _set_auth_cookie(response, "test-jwt-token")

        cookie_header = response.headers.get("set-cookie", "")
        # In test env, debug is False by default. If it happens to be True,
        # Secure will be absent; either way we verify consistency.
        if settings.debug:
            assert "Secure" not in cookie_header
        else:
            assert "Secure" in cookie_header

    def test_cookie_max_age_matches_access_token(self):
        """Cookie max-age should match the access token TTL."""
        from fastapi import Response
        from apps.auth.router import _set_auth_cookie

        response = Response()
        _set_auth_cookie(response, "test-jwt-token")

        cookie_header = response.headers.get("set-cookie", "")
        expected_max_age = settings.jwt_expire_minutes * 60
        assert f"Max-Age={expected_max_age}" in cookie_header

    def test_cookie_path_is_root(self):
        from fastapi import Response
        from apps.auth.router import _set_auth_cookie

        response = Response()
        _set_auth_cookie(response, "test-jwt-token")

        cookie_header = response.headers.get("set-cookie", "")
        assert "Path=/" in cookie_header


class TestGetCurrentUserCookieFallback:
    """get_current_user must accept the token from the cookie as fallback."""

    @pytest.mark.asyncio
    async def test_cookie_token_used_when_no_bearer(self):
        """When no Bearer token is present, the cookie should be used."""
        from fastapi import Request

        mock_request = MagicMock(spec=Request)
        mock_request.cookies = {"luck_token": "valid-jwt-token"}

        from apps.auth.dependencies import _extract_token_from_request

        token = _extract_token_from_request(mock_request, None)
        assert token == "valid-jwt-token"

    @pytest.mark.asyncio
    async def test_bearer_takes_precedence_over_cookie(self):
        """Bearer token should take precedence over cookie."""
        from fastapi import Request

        mock_request = MagicMock(spec=Request)
        mock_request.cookies = {"luck_token": "cookie-token"}

        from apps.auth.dependencies import _extract_token_from_request

        token = _extract_token_from_request(mock_request, "bearer-token")
        assert token == "bearer-token"

    @pytest.mark.asyncio
    async def test_no_token_anywhere_returns_none(self):
        from fastapi import Request

        mock_request = MagicMock(spec=Request)
        mock_request.cookies = {}

        from apps.auth.dependencies import _extract_token_from_request

        token = _extract_token_from_request(mock_request, None)
        assert token is None