"""Tenant resolution middleware for multi-tenant SaaS."""

from __future__ import annotations

from typing import Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings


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


class TenantMiddleware(BaseHTTPMiddleware):
    """Attach resolved tenant to request.state for downstream use."""

    async def dispatch(self, request: Request, call_next) -> Response:
        tenant_slug = _extract_tenant_slug(request)

        if tenant_slug is None and settings.enforce_tenant_isolation:
            return JSONResponse(
                status_code=404,
                content={"detail": "Tenant not found"},
            )

        # Store on request state for dependency injection or further use
        request.state.tenant_slug = tenant_slug or settings.default_tenant_slug

        response = await call_next(request)
        response.headers["X-Tenant"] = request.state.tenant_slug
        return response
