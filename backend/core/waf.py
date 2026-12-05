"""Web Application Firewall (WAF) - RL3.

Provides protection against common web attacks:
- SQL injection detection
- XSS (Cross-Site Scripting) detection
- Path traversal detection
- Command injection detection
- Request size limiting
- Suspicious pattern blocking
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


@dataclass
class WAFRule:
    """WAF rule definition."""
    name: str
    pattern: re.Pattern
    severity: str  # "low", "medium", "high", "critical"
    description: str
    enabled: bool = True
    # Where to check: "query", "body", "headers", "path", "all"
    locations: list[str] = field(default_factory=lambda: ["all"])


@dataclass
class WAFConfig:
    """WAF configuration."""
    enabled: bool = True
    block_on_detection: bool = True
    log_all: bool = True
    # Max request body size to scan (bytes)
    max_scan_size: int = 1024 * 1024  # 1MB
    # Custom rules
    custom_rules: list[WAFRule] = field(default_factory=list)
    # Excluded paths (no WAF scanning)
    excluded_paths: list[str] = field(default_factory=lambda: ["/health", "/metrics", "/docs", "/openapi.json"])
    # Trusted IPs (bypass WAF)
    trusted_ips: list[str] = field(default_factory=list)


# Pre-compiled patterns for common attacks
SQL_INJECTION_PATTERNS = [
    # Union-based
    (r"(?i)\bunion\s+select\b", "SQL Injection - UNION SELECT"),
    (r"(?i)\bunion\s+all\s+select\b", "SQL Injection - UNION ALL SELECT"),
    # Boolean-based
    (r"(?i)\bor\s+1\s*=\s*1\b", "SQL Injection - OR 1=1"),
    (r"(?i)\band\s+1\s*=\s*1\b", "SQL Injection - AND 1=1"),
    (r"(?i)\bor\s+'\w*'\s*=\s*'\w*'\b", "SQL Injection - OR 'x'='x'"),
    # Time-based
    (r"(?i)\bwaitfor\s+delay\b", "SQL Injection - WAITFOR DELAY"),
    (r"(?i)\bbenchmark\s*\(", "SQL Injection - BENCHMARK"),
    (r"(?i)\bsleep\s*\(", "SQL Injection - SLEEP"),
    # Comment termination
    (r"(?i)--\s*$", "SQL Injection - Comment"),
    (r"/\*.*\*/", "SQL Injection - Block Comment"),
    # Stacked queries
    (r"(?i);\s*(select|insert|update|delete|drop|create|alter|exec)\b", "SQL Injection - Stacked Query"),
    # Information schema
    (r"(?i)information_schema\.", "SQL Injection - Information Schema"),
    (r"(?i)sysobjects|syscolumns|systables", "SQL Injection - System Tables"),
    # MySQL/PostgreSQL specific
    (r"(?i)\bload_file\s*\(", "SQL Injection - LOAD_FILE"),
    (r"(?i)\binto\s+outfile\b", "SQL Injection - INTO OUTFILE"),
    (r"(?i)pg_sleep\s*\(", "SQL Injection - pg_sleep"),
]

XSS_PATTERNS = [
    # Script tags
    (r"(?i)<script[^>]*>.*?</script>", "XSS - Script Tag"),
    (r"(?i)<script[^>]*>", "XSS - Script Tag Open"),
    # Event handlers
    (r"(?i)\bon\w+\s*=\s*[\"'][^\"']*[\"']", "XSS - Event Handler"),
    (r"(?i)\bon\w+\s*=\s*[^\\s>]+", "XSS - Event Handler Unquoted"),
    # JavaScript protocol
    (r"(?i)javascript\s*:", "XSS - JavaScript Protocol"),
    (r"(?i)vbscript\s*:", "XSS - VBScript Protocol"),
    (r"(?i)data\s*:", "XSS - Data Protocol"),
    # Iframe/frame/embed
    (r"(?i)<iframe[^>]*>", "XSS - Iframe"),
    (r"(?i)<frame[^>]*>", "XSS - Frame"),
    (r"(?i)<embed[^>]*>", "XSS - Embed"),
    (r"(?i)<object[^>]*>", "XSS - Object"),
    # HTML injection
    (r"(?i)<img[^>]*onerror\s*=", "XSS - Image onerror"),
    (r"(?i)<svg[^>]*onload\s*=", "XSS - SVG onload"),
    (r"(?i)<body[^>]*onload\s*=", "XSS - Body onload"),
    # Style injection
    (r"(?i)expression\s*\(", "XSS - CSS Expression"),
    (r"(?i)@import\s+", "XSS - CSS Import"),
    # Encoded variants
    (r"(?i)&lt;script", "XSS - Encoded Script"),
    (r"(?i)%3cscript", "XSS - URL Encoded Script"),
]

PATH_TRAVERSAL_PATTERNS = [
    # Directory traversal
    (r"\.\./", "Path Traversal - ../"),
    (r"\.\.\\", "Path Traversal - ..\\"),
    # URL encoded
    (r"%2e%2e%2f", "Path Traversal - URL Encoded ../"),
    (r"%2e%2e/", "Path Traversal - URL Encoded ../"),
    (r"%2e%2e%5c", "Path Traversal - URL Encoded ..\\"),
    # Double encoded
    (r"%252e%252e%252f", "Path Traversal - Double Encoded ../"),
    # Unicode
    (r"..%c0%af", "Path Traversal - Unicode ../"),
    (r"..%c1%9c", "Path Traversal - Unicode ..\\"),
    # Null byte
    (r"%00", "Path Traversal - Null Byte"),
]

COMMAND_INJECTION_PATTERNS = [
    # Shell metacharacters
    (r"[;&|`$]", "Command Injection - Shell Metacharacter"),
    (r"\|\|", "Command Injection - OR Operator"),
    (r"&&", "Command Injection - AND Operator"),
    # Subshell
    (r"\$\([^)]*\)", "Command Injection - Subshell $()"),
    (r"`[^`]*`", "Command Injection - Backticks"),
    # Common commands
    (r"(?i)\bcat\s+/etc/passwd\b", "Command Injection - cat /etc/passwd"),
    (r"(?i)\bls\s+-[la]\b", "Command Injection - ls -la"),
    (r"(?i)\bwhoami\b", "Command Injection - whoami"),
    (r"(?i)\bid\b", "Command Injection - id"),
    (r"(?i)\buname\s+-a\b", "Command Injection - uname -a"),
    (r"(?i)\bps\s+-ef\b", "Command Injection - ps -ef"),
    (r"(?i)\bnetstat\s+", "Command Injection - netstat"),
    (r"(?i)\bifconfig\b", "Command Injection - ifconfig"),
    # Windows
    (r"(?i)\bdir\s+", "Command Injection - dir"),
    (r"(?i)\btype\s+", "Command Injection - type"),
    (r"(?i)\bnet\s+user\b", "Command Injection - net user"),
]

# Combine all patterns
ALL_PATTERNS = [
    *[(re.compile(p), f"SQLi: {d}", "high") for p, d in SQL_INJECTION_PATTERNS],
    *[(re.compile(p), f"XSS: {d}", "high") for p, d in XSS_PATTERNS],
    *[(re.compile(p), f"Path Traversal: {d}", "critical") for p, d in PATH_TRAVERSAL_PATTERNS],
    *[(re.compile(p), f"Cmd Injection: {d}", "critical") for p, d in COMMAND_INJECTION_PATTERNS],
]


def create_default_rules() -> list[WAFRule]:
    """Create default WAF rules."""
    rules = []
    for pattern, desc, severity in ALL_PATTERNS:
        rules.append(WAFRule(
            name=desc,
            pattern=pattern,
            severity=severity,
            description=desc,
            enabled=True,
            locations=["all"],
        ))
    return rules


class WAFMiddleware(BaseHTTPMiddleware):
    """Web Application Firewall middleware."""

    def __init__(self, app, config: WAFConfig | None = None):
        super().__init__(app)
        self.config = config or WAFConfig()
        self.rules = create_default_rules()
        self.rules.extend(self.config.custom_rules)

    def _is_excluded(self, path: str) -> bool:
        """Check if path is excluded from WAF scanning."""
        for excluded in self.config.excluded_paths:
            if path.startswith(excluded):
                return True
        return False

    def _is_trusted_ip(self, ip: str) -> bool:
        """Check if IP is trusted (bypass WAF)."""
        return ip in self.config.trusted_ips

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address."""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def _get_request_body(self, request: Request) -> str:
        """Get request body as string (limited size)."""
        try:
            body = await request.body()
            if len(body) > self.config.max_scan_size:
                return body[:self.config.max_scan_size].decode("utf-8", errors="ignore") + "...[truncated]"
            return body.decode("utf-8", errors="ignore")
        except Exception:
            return ""

    def _check_content(self, content: str, location: str) -> list[WAFRule]:
        """Check content against WAF rules."""
        matched_rules = []
        for rule in self.rules:
            if not rule.enabled:
                continue
            if location not in rule.locations and "all" not in rule.locations:
                continue
            if rule.pattern.search(content):
                matched_rules.append(rule)
        return matched_rules

    async def dispatch(self, request: Request, call_next) -> Response:
        if not self.config.enabled:
            return await call_next(request)

        # Check exclusions
        if self._is_excluded(request.url.path):
            return await call_next(request)

        # Check trusted IPs
        client_ip = self._get_client_ip(request)
        if self._is_trusted_ip(client_ip):
            return await call_next(request)

        # Collect content to scan
        violations = []

        # Scan query parameters
        query_string = str(request.url.query)
        if query_string:
            violations.extend(self._check_content(query_string, "query"))

        # Scan path
        path = request.url.path
        violations.extend(self._check_content(path, "path"))

        # Scan headers (excluding some)
        for header_name, header_value in request.headers.items():
            if header_name.lower() not in ("authorization", "cookie", "x-csrf-token"):
                violations.extend(self._check_content(header_value, "headers"))

        # Scan body for POST/PUT/PATCH
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            body = await self._get_request_body(request)
            if body:
                violations.extend(self._check_content(body, "body"))

        # Process violations
        if violations:
            # Find highest severity
            severity_order = {"low": 0, "medium": 1, "high": 2, "critical": 3}
            max_severity = max(violations, key=lambda v: severity_order.get(v.severity, 0))

            # Log all violations
            if self.config.log_all:
                for v in violations:
                    logger.warning(
                        "WAF violation: rule=%s severity=%s path=%s ip=%s method=%s",
                        v.name, v.severity, request.url.path, client_ip, request.method
                    )

            if self.config.block_on_detection:
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Request blocked by WAF",
                        "rule": max_severity.name,
                        "severity": max_severity.severity,
                    },
                    headers={"X-WAF-Blocked": max_severity.name},
                )

        response = await call_next(request)
        return response


def create_waf_middleware(
    enabled: bool = True,
    block_on_detection: bool = True,
    excluded_paths: list[str] | None = None,
    trusted_ips: list[str] | None = None,
):
    """Factory to create WAF middleware with simple config.

    Returns a middleware class that can be used with app.add_middleware().
    """
    config = WAFConfig(
        enabled=enabled,
        block_on_detection=block_on_detection,
        excluded_paths=excluded_paths or ["/health", "/metrics", "/docs", "/openapi.json"],
        trusted_ips=trusted_ips or [],
    )

    class ConfiguredWAFMiddleware(WAFMiddleware):
        def __init__(self, app):
            super().__init__(app, config)

    return ConfiguredWAFMiddleware