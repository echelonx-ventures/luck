"""Structured JSON logging with tenant context (O1).

Provides:
- JSON-formatted log output for log aggregation (ELK, Loki, etc.)
- Automatic tenant/user context injection
- Request ID correlation
- Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
- Compatible with Python stdlib logging
"""

from __future__ import annotations

import json
import logging
import sys
import time
import traceback
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

from core.config import settings

# Context variables for request-scoped data
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
tenant_id_var: ContextVar[int | None] = ContextVar("tenant_id", default=None)
user_id_var: ContextVar[int | None] = ContextVar("user_id", default=None)
user_role_var: ContextVar[str | None] = ContextVar("user_role", default=None)
user_email_var: ContextVar[str | None] = ContextVar("user_email", default=None)


class JSONFormatter(logging.Formatter):
    """JSON log formatter with tenant context."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hostname = self._get_hostname()

    def _get_hostname(self) -> str:
        import socket
        try:
            return socket.gethostname()
        except Exception:
            return "unknown"

    def format(self, record: logging.LogRecord) -> str:
        # Base log entry
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "process": record.process,
            "thread": record.thread,
            "hostname": self.hostname,
        }

        # Add request context if available
        request_id = request_id_var.get()
        if request_id:
            log_entry["request_id"] = request_id

        tenant_id = tenant_id_var.get()
        if tenant_id is not None:
            log_entry["tenant_id"] = tenant_id

        user_id = user_id_var.get()
        if user_id is not None:
            log_entry["user_id"] = user_id

        user_role = user_role_var.get()
        if user_role:
            log_entry["user_role"] = user_role

        user_email = user_email_var.get()
        if user_email:
            log_entry["user_email"] = user_email

        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else "Unknown",
                "message": str(record.exc_info[1]) if record.exc_info[1] else "",
                "traceback": "".join(traceback.format_exception(*record.exc_info)) if record.exc_info else "",
            }

        # Add extra fields from record
        extra_fields = {}
        for key, value in record.__dict__.items():
            if key not in {
                "name", "msg", "args", "created", "filename", "funcName",
                "levelname", "levelno", "lineno", "module", "msecs",
                "message", "name", "pathname", "process", "processName",
                "relativeCreated", "thread", "threadName", "exc_info",
                "exc_text", "stack_info", "getMessage"
            }:
                extra_fields[key] = value

        if extra_fields:
            log_entry["extra"] = extra_fields

        return json.dumps(log_entry, default=str, ensure_ascii=False)


class ContextFilter(logging.Filter):
    """Filter to add context variables to log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        # Add context vars as attributes for formatter
        record.request_id = request_id_var.get()
        record.tenant_id = tenant_id_var.get()
        record.user_id = user_id_var.get()
        record.user_role = user_role_var.get()
        record.user_email = user_email_var.get()
        return True


def get_logger(name: str) -> logging.Logger:
    """Get a logger with JSON formatting."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        handler.addFilter(ContextFilter())
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, settings.debug and "DEBUG" or "INFO"))
        logger.propagate = False
    return logger


def set_request_context(
    request_id: str | None = None,
    tenant_id: int | None = None,
    user_id: int | None = None,
    user_role: str | None = None,
    user_email: str | None = None,
) -> None:
    """Set request context for logging."""
    if request_id is not None:
        request_id_var.set(request_id)
    if tenant_id is not None:
        tenant_id_var.set(tenant_id)
    if user_id is not None:
        user_id_var.set(user_id)
    if user_role is not None:
        user_role_var.set(user_role)
    if user_email is not None:
        user_email_var.set(user_email)


def clear_request_context() -> None:
    """Clear request context."""
    request_id_var.set(None)
    tenant_id_var.set(None)
    user_id_var.set(None)
    user_role_var.set(None)
    user_email_var.set(None)


class LoggingMiddleware:
    """ASGI middleware to set request context for logging."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Extract request ID
        request_id = None
        for header_name, header_value in scope.get("headers", []):
            if header_name.decode() == "x-request-id":
                request_id = header_value.decode()
                break

        # Set context
        set_request_context(request_id=request_id)

        async def send_wrapper(message):
            # Add request ID to response headers
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                if request_id:
                    headers.append((b"x-request-id", request_id.encode()))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            clear_request_context()


# Convenience functions for structured logging
def log_info(logger: logging.Logger, message: str, **kwargs) -> None:
    """Log info with extra fields."""
    logger.info(message, extra=kwargs)


def log_warning(logger: logging.Logger, message: str, **kwargs) -> None:
    """Log warning with extra fields."""
    logger.warning(message, extra=kwargs)


def log_error(logger: logging.Logger, message: str, **kwargs) -> None:
    """Log error with extra fields."""
    logger.error(message, extra=kwargs)


def log_debug(logger: logging.Logger, message: str, **kwargs) -> None:
    """Log debug with extra fields."""
    logger.debug(message, extra=kwargs)


def log_critical(logger: logging.Logger, message: str, **kwargs) -> None:
    """Log critical with extra fields."""
    logger.critical(message, extra=kwargs)


# Initialize root logger
def setup_logging() -> None:
    """Configure root logger with JSON formatting."""
    root_logger = logging.getLogger()
    root_logger.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    handler.addFilter(ContextFilter())
    root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, settings.debug and "DEBUG" or "INFO"))

    # Reduce noise from third-party libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


# Performance logging
class PerformanceLogger:
    """Logger for performance metrics."""

    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.start_times: dict[str, float] = {}

    def start(self, operation: str) -> None:
        """Start timing an operation."""
        self.start_times[operation] = time.perf_counter()

    def stop(self, operation: str, **extra) -> float:
        """Stop timing and log duration."""
        start = self.start_times.pop(operation, None)
        if start is None:
            return 0.0

        duration_ms = (time.perf_counter() - start) * 1000
        log_info(self.logger, f"Performance: {operation}", duration_ms=duration_ms, operation=operation, **extra)
        return duration_ms

    def measure(self, operation: str, **extra):
        """Context manager for measuring operation duration."""
        class MeasureContext:
            def __init__(self, perf_logger, op, extra):
                self.perf_logger = perf_logger
                self.op = op
                self.extra = extra

            def __enter__(self):
                self.perf_logger.start(self.op)
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                self.perf_logger.stop(self.op, **self.extra)

        return MeasureContext(self, operation, extra)


def get_performance_logger(name: str) -> PerformanceLogger:
    """Get a performance logger."""
    return PerformanceLogger(get_logger(name))