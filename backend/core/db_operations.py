"""Database operations utilities (D1-D5).

Provides:
- Migration rollback testing utilities
- Production seed data management
- Backup/restore strategy
- Connection pooling monitoring
- Query performance analysis with pg_stat_statements
"""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import os
import shutil
import subprocess
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

if TYPE_CHECKING:
    from core.config import Settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# D1: Migration Rollback Testing
# ---------------------------------------------------------------------------

async def test_migration_rollback(engine: AsyncEngine, target_revision: str = "head") -> dict[str, Any]:
    """Test migration forward and rollback.

    Runs alembic upgrade to head, then downgrade to target, then upgrade again.
    Returns test results.
    """
    results = {
        "upgrade_to_head": False,
        "downgrade": False,
        "upgrade_again": False,
        "errors": [],
    }

    try:
        # Upgrade to head
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent.parent,
        )
        if result.returncode == 0:
            results["upgrade_to_head"] = True
        else:
            results["errors"].append(f"Upgrade to head failed: {result.stderr}")
            return results

        # Downgrade to target
        result = subprocess.run(
            ["alembic", "downgrade", target_revision],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent.parent,
        )
        if result.returncode == 0:
            results["downgrade"] = True
        else:
            results["errors"].append(f"Downgrade failed: {result.stderr}")
            return results

        # Upgrade again
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent.parent,
        )
        if result.returncode == 0:
            results["upgrade_again"] = True
        else:
            results["errors"].append(f"Upgrade again failed: {result.stderr}")

    except Exception as e:
        results["errors"].append(f"Exception: {str(e)}")

    return results


async def verify_schema_consistency(engine: AsyncEngine) -> dict[str, Any]:
    """Verify database schema matches models."""
    from core.database import Base

    results = {
        "tables_match": True,
        "missing_tables": [],
        "extra_tables": [],
        "column_mismatches": [],
    }

    try:
        async with engine.begin() as conn:
            # Get actual tables
            result = await conn.execute(text("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'public'
            """))
            actual_tables = {row[0] for row in result}

            # Get expected tables from metadata
            expected_tables = set(Base.metadata.tables.keys())

            results["missing_tables"] = list(expected_tables - actual_tables)
            results["extra_tables"] = list(actual_tables - expected_tables)
            results["tables_match"] = len(results["missing_tables"]) == 0 and len(results["extra_tables"]) == 0

    except Exception as e:
        results["errors"] = str(e)
        results["tables_match"] = False

    return results


# ---------------------------------------------------------------------------
# D2: Production Seed Data
# ---------------------------------------------------------------------------

DEFAULT_TENANT = {
    "slug": "default",
    "name": "Default Tenant",
    "description": "Default tenant for the Luck platform",
    "is_active": True,
    "settings": {
        "default_locale": "en",
        "supported_locales": ["en", "hi", "sa", "te", "ta", "kn", "ml"],
        "default_ayanamsa": "lahiri",
        "default_house_system": "placidus",
    },
}

DEFAULT_ROLES = [
    {
        "name": "admin",
        "description": "Full system access",
        "is_system": True,
        "permissions": ["*"],  # All permissions
    },
    {
        "name": "user",
        "description": "Standard user",
        "is_system": True,
        "permissions": [
            "chart:read", "chart:write",
            "report:read", "report:write",
            "matchmaking:read",
            "chat:read", "chat:write",
            "billing:read",
        ],
    },
    {
        "name": "astrologer",
        "description": "Astrologer with marketplace access",
        "is_system": True,
        "permissions": [
            "chart:read", "chart:write",
            "report:read", "report:write",
            "matchmaking:read",
            "chat:read", "chat:write",
            "marketplace:read", "marketplace:write",
            "marketplace:booking:read", "marketplace:booking:write",
        ],
    },
    {
        "name": "support",
        "description": "Support staff with limited access",
        "is_system": True,
        "permissions": [
            "chart:read",
            "report:read",
            "billing:read",
            "user:read",
        ],
    },
]

DEFAULT_PERMISSIONS = [
    # Chart permissions
    ("chart:read", "Read birth charts"),
    ("chart:write", "Create/update birth charts"),
    ("chart:delete", "Delete birth charts"),
    ("chart:share", "Share birth charts"),

    # Report permissions
    ("report:read", "Read reports"),
    ("report:write", "Generate reports"),
    ("report:delete", "Delete reports"),

    # Matchmaking permissions
    ("matchmaking:read", "Read matchmaking results"),
    ("matchmaking:write", "Create matchmaking requests"),

    # Dasha permissions
    ("dasha:read", "Read dasha periods"),

    # Transit permissions
    ("transit:read", "Read transit readings"),

    # Yoga permissions
    ("yoga:read", "Read yoga detections"),

    # Chat permissions
    ("chat:read", "Read chat sessions"),
    ("chat:write", "Create chat messages"),
    ("chat:delete", "Delete chat sessions"),
    ("chat:book_astrologer", "Book human astrologer"),

    # Marketplace permissions
    ("marketplace:read", "Browse marketplace"),
    ("marketplace:write", "Manage astrologer profile"),
    ("marketplace:booking:read", "Read bookings"),
    ("marketplace:booking:write", "Create/update bookings"),
    ("marketplace:review:write", "Write reviews"),

    # Billing permissions
    ("billing:read", "Read billing info"),
    ("billing:write", "Manage subscriptions"),
    ("billing:admin", "Admin billing"),

    # User permissions
    ("user:read", "Read user profiles"),
    ("user:write", "Update user profiles"),
    ("user:delete", "Delete users"),
    ("user:admin", "Admin users"),

    # Tenant permissions
    ("tenant:read", "Read tenant info"),
    ("tenant:write", "Update tenant"),
    ("tenant:admin", "Admin tenants"),

    # Settings permissions
    ("settings:read", "Read settings"),
    ("settings:write", "Update settings"),

    # Webhook permissions
    ("webhook:read", "Read webhooks"),
    ("webhook:write", "Manage webhooks"),

    # Audit permissions
    ("audit:read", "Read audit logs"),
]


async def seed_production_data(session: AsyncSession, settings: "Settings") -> dict[str, Any]:
    """Seed production data: tenant, roles, permissions, admin user."""
    from apps.auth.models import User
    from apps.tenant.models import Tenant
    from apps.rbac.models import Role, Permission, role_permissions
    from core.security import get_password_hash

    result = {
        "tenant_created": False,
        "permissions_created": 0,
        "roles_created": 0,
        "admin_created": False,
        "errors": [],
    }

    try:
        # Create default tenant
        tenant_result = await session.execute(
            text("SELECT id FROM tenants WHERE slug = :slug"),
            {"slug": DEFAULT_TENANT["slug"]}
        )
        existing_tenant = tenant_result.first()

        if not existing_tenant:
            tenant = Tenant(**DEFAULT_TENANT)
            session.add(tenant)
            await session.flush()
            tenant_id = tenant.id
            result["tenant_created"] = True
        else:
            tenant_id = existing_tenant[0]

        # Create permissions
        perm_map = {}
        for perm_name, perm_desc in DEFAULT_PERMISSIONS:
            perm_result = await session.execute(
                text("SELECT id FROM permissions WHERE name = :name"),
                {"name": perm_name}
            )
            existing = perm_result.first()
            if not existing:
                perm = Permission(name=perm_name, description=perm_desc)
                session.add(perm)
                await session.flush()
                perm_map[perm_name] = perm.id
                result["permissions_created"] += 1
            else:
                perm_map[perm_name] = existing[0]

        # Create roles
        for role_data in DEFAULT_ROLES:
            role_result = await session.execute(
                text("SELECT id FROM roles WHERE name = :name"),
                {"name": role_data["name"]}
            )
            existing = role_result.first()

            if not existing:
                role = Role(
                    name=role_data["name"],
                    description=role_data["description"],
                    is_system=role_data["is_system"],
                )
                session.add(role)
                await session.flush()

                # Assign permissions
                perms = role_data["permissions"]
                if perms == ["*"]:
                    # All permissions
                    all_perm_ids = list(perm_map.values())
                    for perm_id in all_perm_ids:
                        await session.execute(
                            role_permissions.insert().values(role_id=role.id, permission_id=perm_id)
                        )
                else:
                    for perm_name in perms:
                        if perm_name in perm_map:
                            await session.execute(
                                role_permissions.insert().values(role_id=role.id, permission_id=perm_map[perm_name])
                            )

                result["roles_created"] += 1

        # Create admin user
        admin_email = getattr(settings, "admin_email", "admin@luck.example.com")
        admin_password = getattr(settings, "admin_password", None)

        if admin_password:
            user_result = await session.execute(
                text("SELECT id FROM users WHERE email = :email"),
                {"email": admin_email}
            )
            existing_user = user_result.first()

            if not existing_user:
                admin_user = User(
                    email=admin_email,
                    hashed_password=get_password_hash(admin_password),
                    name="Administrator",
                    is_active=True,
                    is_verified=True,
                    tenant_id=tenant_id,
                )
                session.add(admin_user)
                await session.flush()

                # Assign admin role
                admin_role_result = await session.execute(
                    text("SELECT id FROM roles WHERE name = 'admin'")
                )
                admin_role = admin_role_result.first()
                if admin_role:
                    from apps.auth.models import user_roles
                    await session.execute(
                        user_roles.insert().values(user_id=admin_user.id, role_id=admin_role[0])
                    )

                result["admin_created"] = True

        await session.commit()

    except Exception as e:
        await session.rollback()
        result["errors"].append(str(e))
        logger.error("Seed production data failed: %s", e)

    return result


# ---------------------------------------------------------------------------
# D3: Backup/Restore Strategy
# ---------------------------------------------------------------------------

async def create_backup(
    database_url: str,
    output_path: Path,
    compress: bool = True,
) -> dict[str, Any]:
    """Create database backup using pg_dump."""
    result = {
        "success": False,
        "path": None,
        "size_bytes": 0,
        "duration_seconds": 0,
        "error": None,
    }

    start_time = datetime.now(timezone.utc)

    try:
        # Parse database URL
        # postgresql+asyncpg://user:pass@host:port/dbname
        import re
        match = re.match(
            r"postgresql(?:\+asyncpg)?://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)",
            database_url
        )
        if not match:
            result["error"] = "Invalid database URL format"
            return result

        user, password, host, port, dbname = match.groups()

        # Build pg_dump command
        env = os.environ.copy()
        env["PGPASSWORD"] = password

        cmd = [
            "pg_dump",
            "-h", host,
            "-p", port,
            "-U", user,
            "-d", dbname,
            "--no-owner",
            "--no-privileges",
            "--clean",
            "--if-exists",
        ]

        output_file = output_path / f"backup_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.sql"
        if compress:
            output_file = output_file.with_suffix(".sql.gz")

        if compress:
            # Pipe through gzip
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                with gzip.open(output_file, "wb") as f:
                    f.write(stdout)
                result["success"] = True
            else:
                result["error"] = stderr.decode()
        else:
            # Direct to file
            with open(output_file, "w") as f:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=f,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                )
                _, stderr = await process.communicate()

                if process.returncode == 0:
                    result["success"] = True
                else:
                    result["error"] = stderr.decode()

        if result["success"]:
            result["path"] = str(output_file)
            result["size_bytes"] = output_file.stat().st_size
            result["duration_seconds"] = (datetime.now(timezone.utc) - start_time).total_seconds()

    except Exception as e:
        result["error"] = str(e)

    return result


async def restore_backup(
    database_url: str,
    backup_path: Path,
) -> dict[str, Any]:
    """Restore database from backup using pg_restore or psql."""
    result = {
        "success": False,
        "duration_seconds": 0,
        "error": None,
    }

    start_time = datetime.now(timezone.utc)

    try:
        import re
        match = re.match(
            r"postgresql(?:\+asyncpg)?://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)",
            database_url
        )
        if not match:
            result["error"] = "Invalid database URL format"
            return result

        user, password, host, port, dbname = match.groups()

        env = os.environ.copy()
        env["PGPASSWORD"] = password

        if backup_path.suffix == ".gz":
            # Decompress and pipe to psql
            cmd = ["psql", "-h", host, "-p", port, "-U", user, "-d", dbname, "-q"]
            gunzip_cmd = ["gunzip", "-c", str(backup_path)]

            gunzip = await asyncio.create_subprocess_exec(
                *gunzip_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            psql = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=gunzip.stdout,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            _, stderr = await psql.communicate()

            if psql.returncode == 0:
                result["success"] = True
            else:
                result["error"] = stderr.decode()
        else:
            # Direct SQL file
            cmd = [
                "psql",
                "-h", host,
                "-p", port,
                "-U", user,
                "-d", dbname,
                "-q",
                "-f", str(backup_path),
            ]
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            _, stderr = await process.communicate()

            if process.returncode == 0:
                result["success"] = True
            else:
                result["error"] = stderr.decode()

        if result["success"]:
            result["duration_seconds"] = (datetime.now(timezone.utc) - start_time).total_seconds()

    except Exception as e:
        result["error"] = str(e)

    return result


async def list_backups(backup_dir: Path) -> list[dict[str, Any]]:
    """List available backups."""
    backups = []
    for f in sorted(backup_dir.glob("backup_*.sql*"), reverse=True):
        stat = f.stat()
        backups.append({
            "name": f.name,
            "path": str(f),
            "size_bytes": stat.st_size,
            "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            "compressed": f.suffix == ".gz",
        })
    return backups


# ---------------------------------------------------------------------------
# D4: Connection Pooling Monitoring
# ---------------------------------------------------------------------------

async def get_pool_stats(engine: AsyncEngine) -> dict[str, Any]:
    """Get connection pool statistics."""
    pool = engine.pool
    return {
        "size": pool.size(),
        "checked_in": pool.checkedin(),
        "checked_out": pool.checkedout(),
        "overflow": pool.overflow(),
        "total": pool.size() + pool.overflow(),
    }


async def monitor_pool(engine: AsyncEngine, interval: int = 30) -> dict[str, Any]:
    """Monitor connection pool over time."""
    stats = []
    for _ in range(5):  # Sample 5 times
        stats.append(await get_pool_stats(engine))
        await asyncio.sleep(interval / 5)

    return {
        "samples": stats,
        "avg_checked_out": sum(s["checked_out"] for s in stats) / len(stats),
        "max_checked_out": max(s["checked_out"] for s in stats),
        "pool_size": stats[0]["size"] if stats else 0,
    }


# ---------------------------------------------------------------------------
# D5: Query Performance Analysis
# ---------------------------------------------------------------------------

async def get_slow_queries(
    session: AsyncSession,
    min_duration_ms: float = 100,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Get slow queries from pg_stat_statements."""
    try:
        result = await session.execute(text("""
            SELECT
                query,
                calls,
                total_exec_time,
                mean_exec_time,
                stddev_exec_time,
                rows,
                100.0 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0) AS hit_percent
            FROM pg_stat_statements
            WHERE mean_exec_time >= :min_duration
            ORDER BY mean_exec_time DESC
            LIMIT :limit
        """), {"min_duration": min_duration_ms, "limit": limit})

        return [
            {
                "query": row.query[:500],
                "calls": row.calls,
                "total_time_ms": row.total_exec_time,
                "mean_time_ms": row.mean_exec_time,
                "stddev_time_ms": row.stddev_exec_time,
                "rows": row.rows,
                "cache_hit_percent": float(row.hit_percent) if row.hit_percent else 0,
            }
            for row in result
        ]
    except Exception as e:
        logger.warning("pg_stat_statements not available: %s", e)
        return []


async def get_table_stats(session: AsyncSession) -> list[dict[str, Any]]:
    """Get table size and statistics."""
    try:
        result = await session.execute(text("""
            SELECT
                schemaname,
                relname AS table_name,
                n_live_tup AS row_count,
                pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
                pg_size_pretty(pg_relation_size(relid)) AS table_size,
                pg_size_pretty(pg_total_relation_size(relid) - pg_relation_size(relid)) AS index_size,
                seq_scan,
                idx_scan,
                n_tup_ins AS inserts,
                n_tup_upd AS updates,
                n_tup_del AS deletes
            FROM pg_stat_user_tables
            ORDER BY pg_total_relation_size(relid) DESC
        """))

        return [
            {
                "schema": row.schemaname,
                "table": row.table_name,
                "row_count": row.row_count,
                "total_size": row.total_size,
                "table_size": row.table_size,
                "index_size": row.index_size,
                "seq_scans": row.seq_scan,
                "idx_scans": row.idx_scan,
                "inserts": row.inserts,
                "updates": row.updates,
                "deletes": row.deletes,
            }
            for row in result
        ]
    except Exception as e:
        logger.warning("Table stats not available: %s", e)
        return []


async def get_index_usage(session: AsyncSession) -> list[dict[str, Any]]:
    """Get index usage statistics."""
    try:
        result = await session.execute(text("""
            SELECT
                schemaname,
                relname AS table_name,
                indexrelname AS index_name,
                idx_scan AS scans,
                idx_tup_read AS tuples_read,
                idx_tup_fetch AS tuples_fetched,
                pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
            FROM pg_stat_user_indexes
            ORDER BY idx_scan ASC
        """))

        return [
            {
                "schema": row.schemaname,
                "table": row.table_name,
                "index": row.index_name,
                "scans": row.scans,
                "tuples_read": row.tuples_read,
                "tuples_fetched": row.tuples_fetched,
                "index_size": row.index_size,
            }
            for row in result
        ]
    except Exception as e:
        logger.warning("Index stats not available: %s", e)
        return []


# ---------------------------------------------------------------------------
# Combined Health Check
# ---------------------------------------------------------------------------

async def database_health_check(session: AsyncSession, engine: AsyncEngine) -> dict[str, Any]:
    """Comprehensive database health check."""
    results = {
        "connection_pool": await get_pool_stats(engine),
        "slow_queries": await get_slow_queries(session, min_duration_ms=500, limit=10),
        "table_stats": await get_table_stats(session),
        "index_stats": await get_index_usage(session),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Overall health assessment
    pool = results["connection_pool"]
    if pool["checked_out"] > pool["size"] * 0.9:
        results["pool_warning"] = "High connection usage (>90%)"

    slow_count = len(results["slow_queries"])
    if slow_count > 0:
        results["slow_query_warning"] = f"{slow_count} queries averaging >500ms"

    return results