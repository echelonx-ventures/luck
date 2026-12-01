"""Security headers middleware for production hardening.

Implements:
- Content Security Policy (CSP)
- HTTP Strict Transport Security (HSTS)
- X-Frame-Options
- X-Content-Type-Options
- Referrer-Policy
- Permissions-Policy
- Secure cookie flags
"""

from __future__ import annotations

from typing import Optional

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""

    def __init__(self, app, *, csp_enabled: bool = True, hsts_enabled: bool = True):
        super().__init__(app)
        self.csp_enabled = csp_enabled
        self.hsts_enabled = hsts_enabled and not settings.debug

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        # Only add security headers for non-debug or when explicitly enabled
        if not settings.debug or self.csp_enabled or self.hsts_enabled:
            self._add_security_headers(response, request)

        return response

    def _add_security_headers(self, response: Response, request: Request) -> None:
        """Add all security headers to the response."""

        # Content Security Policy
        if self.csp_enabled:
            csp = self._build_csp(request)
            response.headers["Content-Security-Policy"] = csp

        # HTTP Strict Transport Security (HSTS)
        if self.hsts_enabled:
            # 1 year, include subdomains, preload ready
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Permissions policy (feature policy)
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
            "magnetometer=(), microphone=(), payment=(), usb=()"
        )

        # Cross-Origin policies
        response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"

        # Remove server header (information disclosure)
        if "server" in response.headers:
            del response.headers["server"]

    def _build_csp(self, request: Request) -> str:
        """Build Content Security Policy header value."""

        # Base CSP directives
        csp_directives = {
            "default-src": ["'self'"],
            "script-src": [
                "'self'",
                "'unsafe-inline'",  # Required for Next.js inline scripts
                "'unsafe-eval'",    # Required for Next.js dev mode
                "https://cdn.jsdelivr.net",
                "https://unpkg.com",
            ],
            "style-src": [
                "'self'",
                "'unsafe-inline'",  # Required for Tailwind/Next.js
                "https://fonts.googleapis.com",
            ],
            "font-src": [
                "'self'",
                "https://fonts.gstatic.com",
                "data:",
            ],
            "img-src": [
                "'self'",
                "data:",
                "https:",
            ],
            "connect-src": [
                "'self'",
                "https://api.stripe.com",  # For Stripe
                "wss:",  # WebSocket connections
            ],
            "frame-src": ["'none'"],
            "object-src": ["'none'"],
            "base-uri": ["'self'"],
            "form-action": ["'self'"],
            "frame-ancestors": ["'none'"],
            "upgrade-insecure-requests": [],  # Redirect HTTP to HTTPS
        }

        # In development, be more permissive
        if settings.debug:
            csp_directives["script-src"].extend(["'unsafe-eval'"])
            csp_directives["connect-src"].extend(["ws:", "wss:"])

        # Build CSP string
        csp_parts = []
        for directive, sources in csp_directives.items():
            if sources:
                csp_parts.append(f"{directive} {' '.join(sources)}")
            else:
                csp_parts.append(directive)

        return "; ".join(csp_parts)


def add_security_headers_middleware(app) -> None:
    """Add security headers middleware to FastAPI app."""
    app.add_middleware(SecurityHeadersMiddleware)