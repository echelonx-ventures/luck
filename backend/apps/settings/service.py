"""Settings service: Fernet encryption, DB access, in-memory cache."""

from __future__ import annotations

import base64
import os
import uuid
from cryptography.fernet import Fernet
from contextlib import contextmanager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.settings.models import AuditLog, PlatformSetting, SettingCategory, DEFAULT_SETTINGS
from core.database import async_session


class _SettingsService:
    """Singleton — encrypts secrets at rest, serves effective settings from DB + defaults."""

    def __init__(self) -> None:
        key_b64: bytes = os.environ.get("LUCK_SETTINGS_ENCRYPTION_KEY", "").encode()
        if not key_b64:
            # Generate a throw-away key for development; production MUST set LUCK_SETTINGS_ENCRYPTION_KEY
            key_b64 = Fernet.generate_key()
            os.environ["LUCK_SETTINGS_ENCRYPTION_KEY"] = base64.urlsafe_b64encode(key_b64).decode()
        self._fernet = Fernet(key_b64)
        self._cache: dict[str, dict] | None = None

    # ── encryption helpers ────────────────────────────────────────────────

    def encrypt(self, plaintext: str | None) -> str:
        """Encrypt a plaintext value (or empty string when None)."""
        if plaintext is None:
            return self._fernet.encrypt(b"").decode()
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str | None:
        """Decrypt; return None when the stored value was empty bytes."""
        if not ciphertext:
            return None
        plaintext = self._fernet.decrypt(ciphertext.encode()).decode()
        return plaintext or None

    # ── caching ──────────────────────────────────────────────────────────

    async def _load_all(self, session: AsyncSession) -> dict[str, dict]:
        result = await session.execute(select(PlatformSetting))
        mapping: dict[str, dict] = {}
        for row in result.scalars().all():
            mapping[row.key] = {
                "id": row.id,
                "key": row.key,
                "value": row.value,
                "encrypted_value": row.encrypted_value,
                "category": row.category,
                "is_secret": row.is_secret,
                "description": row.description,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }
        return mapping

    async def _get_all(self, session: AsyncSession) -> dict[str, dict]:
        if self._cache is None:
            self._cache = await self._load_all(session)
        return self._cache

    def invalidate_cache(self) -> None:
        self._cache = None

    # ── audit logging ───────────────────────────────────────────────────

    async def log_audit(
        self,
        session: AsyncSession,
        user_id: int | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        details: dict | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """Record an audit log entry."""
        import json

        details_str = json.dumps(details) if details else None
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details_str,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        session.add(entry)

    # ── public API ───────────────────────────────────────────────────────

    @contextmanager
    def session_scope(self):
        """Yield an async session with proper close."""
        session = async_session()
        try:
            yield session
        finally:
            session.close()

    async def get_setting(self, session: AsyncSession, key: str) -> dict | None:
        mapping = await self._get_all(session)
        return mapping.get(key)

    async def get_value(self, session: AsyncSession, key: str, default: str | None = None) -> str | None:
        setting = await self.get_setting(session, key)
        if setting is None:
            return default
        # Secrets always live in encrypted_value
        if setting["is_secret"]:
            return self.decrypt(setting["encrypted_value"])
        # Non-secrets: plain value column takes precedence; fall back to encrypted
        if setting["value"] is not None:
            return setting["value"]
        return self.decrypt(setting["encrypted_value"])

    async def list_settings(
        self, session: AsyncSession, category: SettingCategory | None = None
    ) -> list[dict]:
        result = await self._get_all(session)
        if category is None:
            return sorted(result.values(), key=lambda s: s["key"])
        return sorted(
            (s for s in result.values() if s["category"] == category),
            key=lambda s: s["key"],
        )

    async def upsert_setting(
        self, session: AsyncSession, key: str, value: str | None,
        category: SettingCategory, is_secret: bool = False,
        description: str | None = None,
    ) -> dict:
        existing = await self.get_setting(session, key)
        if existing:
            if is_secret or existing["is_secret"]:
                existing["encrypted_value"] = self.encrypt(value)
                existing["value"] = None
            else:
                existing["value"] = value
                existing["encrypted_value"] = self.encrypt("")
            if description is not None:
                existing["description"] = description
            if is_secret != existing["is_secret"]:
                existing["is_secret"] = is_secret
            # Write back to DB
            db_row = (await session.execute(select(PlatformSetting).where(PlatformSetting.key == key))).scalars().first()
            if db_row:
                db_row.value = existing["value"]
                db_row.encrypted_value = existing["encrypted_value"]
                db_row.description = existing["description"]
                db_row.is_secret = existing["is_secret"]
            self.invalidate_cache()
        else:
            encrypted = self.encrypt(value) if is_secret else self.encrypt("")
            plain = None if is_secret else value
            new_row = PlatformSetting(
                key=key,
                value=plain,
                encrypted_value=encrypted,
                category=category,
                is_secret=is_secret,
                description=description,
            )
            session.add(new_row)
            self.invalidate_cache()
        await session.flush()
        db_row = (await session.execute(select(PlatformSetting).where(PlatformSetting.key == key))).scalars().first()
        return {
            "id": db_row.id,
            "key": db_row.key,
            "value": db_row.value,
            "encrypted_value": db_row.encrypted_value,
            "category": db_row.category,
            "is_secret": db_row.is_secret,
            "description": db_row.description,
            "created_at": db_row.created_at,
            "updated_at": db_row.updated_at,
        }

    async def seed_defaults(self, session: AsyncSession) -> None:
        """Insert any default setting that does not yet exist."""
        for key, value, category, is_secret, description in DEFAULT_SETTINGS:
            if not await self.get_setting(session, key):
                await self.upsert_setting(
                    session, key=key, value=value, category=category,
                    is_secret=is_secret, description=description,
                )

    async def get_effective_dict(self, session: AsyncSession) -> dict[str, str]:
        """Return a flat {key: plaintext_value} dict of all settings."""
        mapping = await self._get_all(session)
        result: dict[str, str] = {}
        for setting in mapping.values():
            if setting["is_secret"]:
                plaintext = self.decrypt(setting["encrypted_value"])
            else:
                plaintext = setting["value"] or self.decrypt(setting["encrypted_value"])
            if plaintext is not None:
                result[setting["key"]] = plaintext
        return result


settings_service = _SettingsService()