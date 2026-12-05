"""Custom exceptions and global exception handlers for FastAPI."""
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base application error.

    Attributes:
        message: Human-readable description.
        code: Machine-readable error code for API clients.
        status_code: HTTP status code for the response.
    """

    def __init__(self, message: str, code: str = "error", status_code: int = 500):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AppError):
    """Raise when a requested resource cannot be found (HTTP 404)."""

    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, "not_found", 404)


class ConflictError(AppError):
    """Raise when a resource already exists (HTTP 409)."""

    def __init__(self, message: str = "Resource already exists"):
        super().__init__(message, "conflict", 409)


class UnauthorizedError(AppError):
    """Raise when the request lacks valid authentication (HTTP 401)."""

    def __init__(self, message: str = "Not authenticated"):
        super().__init__(message, "unauthorized", 401)


class ForbiddenError(AppError):
    """Raise when the authenticated user lacks permission (HTTP 403)."""

    def __init__(self, message: str = "Forbidden"):
        super().__init__(message, "forbidden", 403)


class ValidationError(AppError):
    """Raise when request data fails validation (HTTP 400)."""

    def __init__(self, message: str = "Validation error"):
        super().__init__(message, "validation_error", 400)


class LimitExceededError(AppError):
    """Raise when a rate limit or usage limit is exceeded (HTTP 429)."""

    def __init__(self, message: str = "Limit exceeded"):
        super().__init__(message, "limit_exceeded", 429)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global exception handlers to a FastAPI application.

    Call this once during app startup to centralise error responses.
    """

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.error(f"AppError: {exc.message}", extra={"code": exc.code})
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc), "code": "validation_error"},
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity(
        request: Request, exc: IntegrityError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "detail": "A resource with this value already exists",
                "code": "integrity_error",
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error(f"DBError: {exc}")
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal database error", "code": "database_error"},
        )
