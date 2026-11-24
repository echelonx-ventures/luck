"""Alembic environment configuration — async SQLAlchemy 2.0 + FastAPI."""

import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine, async_engine_from_config

# ---------------------------------------------------------------------------
# Path setup — ensure the *backend* package is importable regardless of cwd.
# ---------------------------------------------------------------------------
BACKEND_DIR = __import__("pathlib").Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# ---------------------------------------------------------------------------
# Import project config and base metadata.
# ---------------------------------------------------------------------------
from core.config import settings  # noqa: E402  (after sys.path fix)
from core.database import Base  # noqa: E402

config = context.config

# Override sqlalchemy.url with the actual database URL from settings.
# The placeholder in alembic.ini is replaced so that `alembic upgrade` works
# out-of-the-box when LUCK_DATABASE_URL (or LUCK_DATABASE_URL) is set.
try:
    config.set_main_option("sqlalchemy.url", settings.database_url)
except Exception:
    # If settings can't be loaded (missing env vars), fall back to alembic.ini.
    pass

# Interpret the config file for loggers.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


# ===================================================================
# Offline context (static SQL generation)
# ===================================================================
def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Generates static SQL and prints to stdout.  Useful for CI or manual
    review.  Enabled by setting `sqlalchemy.url` in alembic.ini to
    `postgresql+asyncpg://...` and running
    ``alembic upgrade head --sql``.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,  # SQLite compatibility
    )

    with context.begin_transaction():
        context.run_migrations()


# ===================================================================
# Online context (async — normal alembic runs)
# ===================================================================
def do_run_migrations(connection: Connection) -> None:
    """Run migrations against the live DB using an already-open connection."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # SQLite compatibility
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in 'online' mode using an async engine.

    This is the modern Alembic pattern for async SQLAlchemy (2.0+).
    We create an async engine, then use ``connection.sync_connection``
    so that Alembic runs DDL on a synchronous connection underneath.
    """
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    import asyncio  # local to avoid top-level asyncio dependency when offline

    asyncio.run(run_async_migrations())


# ===================================================================
# Entry point — Alembic calls this via `env.py`
# ===================================================================
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
