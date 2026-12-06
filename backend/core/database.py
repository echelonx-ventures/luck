"""Async SQLAlchemy database session factory and base model."""

from __future__ import annotations

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text

from .config import settings



class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


engine_kwargs: dict = {
    "echo": settings.debug,
}
# SQLite (NullPool) doesn't accept pool_size / max_overflow
if not settings.database_url.startswith("sqlite"):
    engine_kwargs["pool_size"] = settings.pool_size
    engine_kwargs["max_overflow"] = settings.max_overflow

_engine = create_async_engine(settings.database_url, **engine_kwargs)

async_session = async_sessionmaker(
    _engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db(request: Request) -> AsyncSession:
    """FastAPI dependency that yields a transaction-scoped async session.

    Sets PostgreSQL session variables for RLS policies using the request state
    populated by TenantMiddleware.
    """
    from sqlalchemy import text
    async with async_session() as session:
        # Set RLS session variables if on PostgreSQL and tenant info is available
        # The middleware runs before this dependency, so request.state should have tenant info
        engine = getattr(request.app.state, "engine", None)
        if engine and engine.dialect.name == "postgresql":
            tenant_id = getattr(request.state, "tenant_id", None)
            user_id = getattr(request.state, "user_id", None)
            user_role = getattr(request.state, "user_role", None)
            user_email = getattr(request.state, "user_email", None)

            # If tenant_id not set but we have email, try to look it up
            if tenant_id is None and user_email:
                # We need to find tenant from the user
                result = await session.execute(
                    text("SELECT tenant_id FROM users WHERE email = :email"),
                    {"email": user_email}
                )
                user = result.first()
                if user and user[0]:
                    tenant_id = user[0]

            # If tenant_id still not set, try to get default tenant
            if tenant_id is None:
                result = await session.execute(
                    text("SELECT id FROM tenants WHERE slug = 'default' AND is_active = true LIMIT 1")
                )
                tenant = result.first()
                if tenant:
                    tenant_id = tenant[0]

            if tenant_id:
                try:
                    await session.execute(
                        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
                        {"tenant_id": str(tenant_id)},
                    )

                    # Get user_id from email if not already set
                    if user_id is None and user_email:
                        result = await session.execute(
                            text("SELECT id FROM users WHERE email = :email"),
                            {"email": user_email}
                        )
                        user = result.first()
                        if user:
                            user_id = user[0]

                    if user_id:
                        await session.execute(
                            text("SELECT set_config('app.current_user_id', :user_id, true)"),
                            {"user_id": str(user_id)},
                        )
                    if user_role:
                        await session.execute(
                            text("SELECT set_config('app.current_user_role', :user_role, true)"),
                            {"user_role": str(user_role)},
                        )
                except Exception:
                    # Ignore RLS errors (e.g., already in transaction)
                    pass
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Create all tables — safe to call in dev / migration bootstrap."""
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
