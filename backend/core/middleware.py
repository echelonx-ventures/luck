"""Tenant resolution middleware for multi-tenant SaaS."""

from __future__ import annotations

from typing import Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings
from .database import _engine


def _extract_tenant_slug(request: Request) -> Optional[str]:
    """Resolve tenant slug from header, path prefix or subdomain."""
    # 1. Explicit header (highest priority)
    header_value = request.headers.get("X-Tenant")
    if header_value:
        return header_value.strip()

    # 2. Path prefix: /{tenant}/...
    path_parts = request.url.path.strip("/").split("/")
    if path_parts and path_parts[0] != "health":
        return path_parts[0]

    # 3. Subdomain
    host = request.headers.get("host", "")
    if "." in host:
        subdomain = host.split(".")[0]
        if subdomain and subdomain.lower() not in ("www", "localhost"):
            return subdomain

    # Fallback to default
    return settings.default_tenant_slug


async def _get_jwt_payload(request: Request) -> tuple[str | None, str | None]:
    """Extract user email and role from JWT token in Authorization header.

    Returns (email, role) or (None, None) if no valid token.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None, None

    try:
        from core.security import decode_token
        token = auth_header.split(" ")[1]
        payload = decode_token(token)
        user_email = payload.get("sub")  # email
        role = payload.get("role")
        return user_email, role
    except Exception:
        return None, None


class TenantMiddleware(BaseHTTPMiddleware):
    """Attach resolved tenant to request.state and set PostgreSQL session variables for RLS."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # For auth routes, we still extract tenant info but don't enforce it
        # This ensures RLS session variables are set for auth endpoints
        is_auth_route = request.url.path.startswith("/api/v1/auth")

        tenant_slug = _extract_tenant_slug(request)

        # Only enforce tenant isolation for non-auth routes
        if tenant_slug is None and settings.enforce_tenant_isolation and not is_auth_route:
            return JSONResponse(
                status_code=404,
                content={"detail": "Tenant not found"},
            )

        # Use default tenant if none found (for auth routes or when isolation not enforced)
        tenant_slug = tenant_slug or settings.default_tenant_slug
        request.state.tenant_slug = tenant_slug

        # Get JWT payload (email and role) - no DB queries here
        # The get_db dependency will do the actual DB lookups using its own session
        user_email, user_role = await _get_jwt_payload(request)
        request.state.user_email = user_email
        request.state.user_role = user_role

        response = await call_next(request)
        response.headers["X-Tenant"] = tenant_slug
        return response
