"""FastAPI application factory with lifespan, CORS, health check and request-ID middleware."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.middleware.base import BaseHTTPMiddleware

from core.config import settings
from core.database import _engine, init_db
from core.middleware import TenantMiddleware


@asynccontextmanager
async def _lifespan(app: FastAPI):
    """Startup / shutdown: initialise database, then clean up on exit."""
    await init_db()
    app.state.engine = _engine
    # Seed default platform settings if table is empty
    try:
        from apps.settings.service import settings_service
        from core.database import async_session

        async with async_session() as session:
            await settings_service.seed_defaults(session)
    except Exception:  # noqa: BLE001
        import logging

        logging.warning("Could not seed default settings", exc_info=True)
    yield
    await app.state.engine.dispose()


def create_application() -> FastAPI:
    """Build and configure the FastAPI application."""

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=_lifespan,
    )

    app.add_middleware(TenantMiddleware)

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ------------------------------------------------------------------
    # Request-ID middleware — adds a unique ID to every request/response
    # ------------------------------------------------------------------

    class RequestIdMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next) -> Response:
            req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
            request.state.request_id = req_id
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response

    app.add_middleware(RequestIdMiddleware)

    # ------------------------------------------------------------------
    # Exception handlers
    # ------------------------------------------------------------------

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:  # noqa: ARG001
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:  # noqa: ARG001
        errors = []
        for error in exc.errors():
            errors.append({
                "field": ".".join(str(loc) for loc in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            })
        return JSONResponse(
            status_code=422,
            content={"detail": errors},
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_handler(request: Request, exc: ValidationError) -> JSONResponse:  # noqa: ARG001
        errors = []
        for error in exc.errors():
            errors.append({
                "field": ".".join(str(loc) for loc in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            })
        return JSONResponse(
            status_code=422,
            content={"detail": errors},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
        import logging

        logging.exception("Unhandled exception")
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------

    @app.get("/health", include_in_schema=False)
    async def health() -> JSONResponse:
        return JSONResponse(
            content={
                "status": "ok",
                "version": settings.app_version,
                "environment": "development" if settings.debug else "production",
            }
        )

    # ------------------------------------------------------------------
    # Router mounting
    # ------------------------------------------------------------------
    from apps.settings.router import router as settings_router  # noqa: F811,E402
    app.include_router(settings_router)

    # TODO: mount API routers here, e.g.:
    #   from .routers import auth, charts, users
    #   app.include_router(auth.router, prefix=settings.api_prefix)

    return app


app = create_application()
