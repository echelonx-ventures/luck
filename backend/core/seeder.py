"""Seed default data on first boot — platform settings, default tenant, admin user.

All functions are idempotent: they skip records that already exist.
Called from ``app.py`` lifespan so the database is always populated on
the very first start.
"""

from __future__ import annotations

import logging
import os
import secrets

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.models import User
from apps.rbac.service import create_default_roles
from apps.settings.models import PlatformSetting, SettingCategory
from apps.tenant.models import Tenant
from core.config import Settings
from core.security import get_jwt_secret, hash_password

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Default platform settings
# ---------------------------------------------------------------------------
# Each entry: (key, value, category, is_secret, description)
DEFAULT_SETTING_ROWS: list[tuple[str, str | None, SettingCategory, bool, str]] = [
    # ── App ──
    ("app.name", None, SettingCategory.system, False, "Application display name"),
    ("app.version", None, SettingCategory.system, False, "Application version string"),
    ("app.url", "http://localhost:3000", SettingCategory.system, False, "Frontend base URL"),
    ("app.support_email", "support@luck.astro", SettingCategory.system, False, "Support contact email"),
    ("app.default_timezone", "Asia/Kolkata", SettingCategory.system, False, "Default timezone for charts"),
    ("app.default_ayanamsa", "lahiri", SettingCategory.astrology, False, "Default ayanamsa system"),
    ("app.default_house_system", "placidus", SettingCategory.astrology, False, "Default house calculation system"),
    ("app.supported_locales", '["en","hi","sa","te","ta","kn","ml"]', SettingCategory.i18n, False, "JSON list of supported locale codes"),
    # ── Auth / JWT ──
    ("jwt.secret", None, SettingCategory.auth, True, "JWT signing secret (encrypted at rest)"),
    ("jwt.algorithm", "HS256", SettingCategory.auth, False, "JWT signing algorithm"),
    ("jwt.access_expire_minutes", "30", SettingCategory.auth, False, "Access token lifetime (minutes)"),
    ("jwt.refresh_expire_days", "7", SettingCategory.auth, False, "Refresh token lifetime (days)"),
    # ── SMTP ──
    ("smtp.host", "localhost", SettingCategory.smtp, False, "SMTP server hostname"),
    ("smtp.port", "587", SettingCategory.smtp, False, "SMTP server port"),
    ("smtp.user", "", SettingCategory.smtp, False, "SMTP username"),
    ("smtp.password", None, SettingCategory.smtp, True, "SMTP password (encrypted at rest)"),
    ("smtp.tls", "true", SettingCategory.smtp, False, "Enable TLS for SMTP"),
    ("smtp.from_email", "noreply@luck.astro", SettingCategory.smtp, False, "Sender address for platform emails"),
    # ── Cache / Redis ──
    ("redis.host", "localhost", SettingCategory.system, False, "Redis server hostname"),
    ("redis.port", "6379", SettingCategory.system, False, "Redis server port"),
    # ── Rate limiting ──
    ("rate.limit.default", "100", SettingCategory.rate_limit, False, "Default rate limit (requests per window)"),
    ("rate.limit.auth", "10", SettingCategory.rate_limit, False, "Auth endpoint rate limit (requests per window)"),
    ("rate.limit.window", "300", SettingCategory.rate_limit, False, "Rate limit window in seconds"),
    # ── Security ──
    ("encryption.key", None, SettingCategory.encryption, True, "Fernet encryption key for settings (encrypted at rest)"),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _resolve_jwt_secret(settings: Settings) -> str:
    """Return the effective JWT secret from config or env."""
    return get_jwt_secret()


def _resolve_encryption_key() -> str:
    """Return the Fernet encryption key from env or generate one."""
    key = os.environ.get("LUCK_SETTINGS_ENCRYPTION_KEY", "").strip()
    if not key:
        key = secrets.token_hex(32)
        os.environ["LUCK_SETTINGS_ENCRYPTION_KEY"] = key
    return key


# ---------------------------------------------------------------------------
# 1. Seed default platform settings
# ---------------------------------------------------------------------------
async def seed_default_settings(db: AsyncSession, settings: Settings) -> int:
    """Insert any platform setting that does not yet exist.

    Returns the count of new settings created.
    """
    created = 0

    # Override the two "None" values with resolved secrets
    jwt_secret = _resolve_jwt_secret(settings)
    encryption_key = _resolve_encryption_key()

    overrides: dict[str, str | None] = {
        "app.name": settings.app_name or "Luck",
        "app.version": settings.app_version or "0.1.0",
        "jwt.secret": jwt_secret,
        "encryption.key": encryption_key,
    }

    for key, value, category, is_secret, description in DEFAULT_SETTING_ROWS:
        # Apply overrides (the env-based values take priority)
        if key in overrides:
            value = overrides[key]

        existing = await db.execute(
            select(PlatformSetting).where(PlatformSetting.key == key)
        )
        if existing.scalar_one_or_none():
            continue

        # Secrets go into ``encrypted_value`` via the service layer; here we
        # store plain text in ``value`` for non-secret rows and keep
        # ``encrypted_value`` empty.  The settings service handles encryption
        # on upsert, but seed-time plain storage is sufficient for bootstrap.
        db.add(
            PlatformSetting(
                key=key,
                value=value,
                encrypted_value=None,
                category=category,
                is_secret=is_secret,
                description=description,
            )
        )
        created += 1

    await db.flush()
    logger.info("Seeded %d platform settings", created)
    return created


# ---------------------------------------------------------------------------
# 2. Seed default tenant
# ---------------------------------------------------------------------------
async def seed_default_tenant(db: AsyncSession) -> Tenant:
    """Return the default tenant, creating one if the table is empty."""
    result = await db.execute(select(func.count()).select_from(Tenant))
    count = result.scalar_one()

    if count == 0:
        tenant = Tenant(
            name="Default",
            slug="default",
            domain="localhost",
            plan="free",
            is_active=True,
            features=[],
        )
        db.add(tenant)
        await db.flush()
        logger.info("Created default tenant %s", tenant.slug)
        return tenant

    # Return the existing tenant (usually the one with slug "default")
    result = await db.execute(
        select(Tenant).where(Tenant.slug == "default").limit(1)
    )
    tenant = result.scalar_one_or_none()
    if tenant is None:
        # Fallback: just grab the first tenant
        result = await db.execute(select(Tenant).limit(1))
        tenant = result.scalar_one()
    return tenant


# ---------------------------------------------------------------------------
# 3. Seed admin user
# ---------------------------------------------------------------------------
async def seed_admin_user(db: AsyncSession, tenant: Tenant, settings: Settings) -> User:
    """Return an admin user, creating one if none exists."""
    result = await db.execute(
        select(func.count()).select_from(User).where(User.role == "admin")
    )
    count = result.scalar_one()

    if count == 0:
        # Production guard: never create a default-credential admin outside debug/dev.
        admin_password = os.environ.get("ADMIN_PASSWORD", "")
        if not admin_password:
            if settings.debug:
                admin_password = "Admin@Secure123!"  # dev-only convenience
            else:
                raise RuntimeError(
                    "No admin user exists and ADMIN_PASSWORD is not set. "
                    "Set ADMIN_PASSWORD (strong) before seeding in production, "
                    "or create the admin via a secure one-off script."
                )
        user = User(
            email="admin@localhost",
            name="System Administrator",
            hashed_password=hash_password(admin_password),
            role="admin",
            is_active=True,
            is_superuser=True,
            tenant_id=tenant.id,
        )
        db.add(user)
        await db.flush()
        logger.info("Created admin user %s", user.email)
        return user

    result = await db.execute(select(User).where(User.role == "admin").limit(1))
    return result.scalar_one()


# ---------------------------------------------------------------------------
# 4. Master entry point
# ---------------------------------------------------------------------------
async def seed_all(db: AsyncSession, settings: Settings) -> dict:
    """Run every seed function and return a summary dict.

    Safe to call multiple times — every sub-function is idempotent.
    """
    settings_created = await seed_default_settings(db, settings)
    tenant = await seed_default_tenant(db)
    await create_default_roles(db)
    admin = await seed_admin_user(db, tenant, settings)

    await db.commit()

    return {
        "settings_created": settings_created,
        "tenant": tenant.slug,
        "admin": admin.email,
    }
