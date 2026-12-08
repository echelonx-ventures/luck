"""Settings service: Fernet encryption, DB access, in-memory cache."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from apps.settings.models import (
    DEFAULT_SETTINGS,
    AuditLog,
    ConsentStatus,
    ConsentType,
    DataRetentionPolicy,
    DataRetentionTarget,
    PlatformSetting,
    PurgeLog,
    SettingCategory,
    UserConsent,
)
from core.config import settings
from core.database import async_session
from cryptography.fernet import Fernet
from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession


class _SettingsService:
    """Singleton — encrypts secrets at rest, serves effective settings from DB + defaults."""

    def __init__(self) -> None:
        key_b64: bytes = os.environ.get("LUCK_SETTINGS_ENCRYPTION_KEY", "").encode()
        if not key_b64:
            debug = getattr(settings, "debug", False)
            if not debug:
                # A random key would differ per process/restart and silently
                # make stored ciphertext undecryptable. Fail loudly instead.
                raise RuntimeError(
                    "LUCK_SETTINGS_ENCRYPTION_KEY must be set when LUCK_DEBUG is "
                    "false. Generate one with: python -c \"from cryptography.fernet "
                    "import Fernet; print(Fernet.generate_key().decode())\""
                )
            # Debug/dev convenience: throw-away key, clearly logged.
            key_b64 = Fernet.generate_key()
            os.environ["LUCK_SETTINGS_ENCRYPTION_KEY"] = key_b64.decode()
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
    ) -> AuditLog:
        """Record an audit log entry with immutable hash chain."""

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
        await session.flush()  # Get the ID assigned

        # Get previous entry's hash for chaining
        prev_result = await session.execute(
            select(AuditLog)
            .where(AuditLog.id < entry.id)
            .order_by(AuditLog.id.desc())
            .limit(1)
        )
        prev_entry = prev_result.scalar_one_or_none()
        previous_hash = prev_entry.current_hash if prev_entry else None

        # Compute and set hash chain
        entry.previous_hash = previous_hash
        entry.current_hash = entry.compute_hash(previous_hash)

        return entry

    async def verify_audit_chain(
        self,
        session: AsyncSession,
        tenant_id: int | None = None,
        start_id: int | None = None,
    ) -> dict:
        """Verify the integrity of the audit log hash chain.

        Returns a dict with verification results.
        """
        query = select(AuditLog).order_by(AuditLog.id.asc())
        if tenant_id is not None:
            query = query.where(AuditLog.tenant_id == tenant_id)
        if start_id is not None:
            query = query.where(AuditLog.id >= start_id)

        result = await session.execute(query)
        entries = result.scalars().all()

        verification = {
            "total_entries": len(entries),
            "verified": 0,
            "broken": 0,
            "first_broken_id": None,
            "details": [],
        }

        expected_previous_hash = None
        for entry in entries:
            computed_hash = entry.compute_hash(expected_previous_hash)
            is_valid = computed_hash == entry.current_hash
            chain_valid = entry.previous_hash == expected_previous_hash

            if is_valid and chain_valid:
                verification["verified"] += 1
            else:
                verification["broken"] += 1
                if verification["first_broken_id"] is None:
                    verification["first_broken_id"] = entry.id
                verification["details"].append({
                    "id": entry.id,
                    "expected_hash": computed_hash,
                    "stored_hash": entry.current_hash,
                    "hash_match": is_valid,
                    "expected_previous": expected_previous_hash,
                    "stored_previous": entry.previous_hash,
                    "chain_match": chain_valid,
                })

            expected_previous_hash = entry.current_hash

        return verification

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

    # ── Data Retention Policies ─────────────────────────────────────────────

    async def create_retention_policy(
        self,
        session: AsyncSession,
        tenant_id: int | None,
        target: DataRetentionTarget,
        retention_days: int,
        is_active: bool = True,
    ) -> DataRetentionPolicy:
        """Create a new data retention policy."""
        policy = DataRetentionPolicy(
            tenant_id=tenant_id,
            target=target,
            retention_days=retention_days,
            is_active=is_active,
        )
        session.add(policy)
        await session.flush()
        return policy

    async def get_retention_policy(
        self,
        session: AsyncSession,
        policy_id: int,
    ) -> DataRetentionPolicy | None:
        """Get a retention policy by ID."""
        result = await session.execute(
            select(DataRetentionPolicy).where(DataRetentionPolicy.id == policy_id)
        )
        return result.scalar_one_or_none()

    async def list_retention_policies(
        self,
        session: AsyncSession,
        tenant_id: int | None = None,
        target: DataRetentionTarget | None = None,
        is_active: bool | None = None,
    ) -> list[DataRetentionPolicy]:
        """List retention policies with optional filters."""
        query = select(DataRetentionPolicy)
        conditions = []
        if tenant_id is not None:
            conditions.append(DataRetentionPolicy.tenant_id == tenant_id)
        if target is not None:
            conditions.append(DataRetentionPolicy.target == target)
        if is_active is not None:
            conditions.append(DataRetentionPolicy.is_active == is_active)
        if conditions:
            query = query.where(and_(*conditions))
        query = query.order_by(DataRetentionPolicy.target, DataRetentionPolicy.tenant_id)
        result = await session.execute(query)
        return list(result.scalars().all())

    async def update_retention_policy(
        self,
        session: AsyncSession,
        policy_id: int,
        retention_days: int | None = None,
        is_active: bool | None = None,
    ) -> DataRetentionPolicy | None:
        """Update a retention policy."""
        policy = await self.get_retention_policy(session, policy_id)
        if not policy:
            return None
        if retention_days is not None:
            policy.retention_days = retention_days
        if is_active is not None:
            policy.is_active = is_active
        await session.flush()
        return policy

    async def delete_retention_policy(
        self,
        session: AsyncSession,
        policy_id: int,
    ) -> bool:
        """Delete a retention policy."""
        policy = await self.get_retention_policy(session, policy_id)
        if not policy:
            return False
        await session.delete(policy)
        await session.flush()
        return True

    # ── Purge Operations ────────────────────────────────────────────────────

    def _get_model_for_target(self, target: DataRetentionTarget):
        """Get the SQLAlchemy model for a retention target."""
        if target == DataRetentionTarget.audit_logs:
            return AuditLog
        elif target == DataRetentionTarget.refresh_tokens:
            from apps.auth.models import RefreshToken
            return RefreshToken
        elif target == DataRetentionTarget.notifications:
            from apps.notifications.models import Notification
            return Notification
        elif target == DataRetentionTarget.transit_readings:
            from apps.transit.models import TransitReading
            return TransitReading
        elif target == DataRetentionTarget.dasha_periods:
            from apps.dasha.models import DashaPeriod
            return DashaPeriod
        elif target == DataRetentionTarget.yoga_readings:
            from apps.yoga.models import YogaReading
            return YogaReading
        elif target == DataRetentionTarget.birth_charts:
            from apps.chart.models import BirthChart
            return BirthChart
        return None

    async def _purge_target(
        self,
        session: AsyncSession,
        target: DataRetentionTarget,
        tenant_id: int | None,
        policy: DataRetentionPolicy,
    ) -> int:
        """Execute purge for a single target. Returns count of deleted records."""
        model = self._get_model_for_target(target)
        if not model:
            return 0

        cutoff = datetime.now(UTC) - timedelta(days=policy.retention_days)

        # Build query based on target
        if target == DataRetentionTarget.audit_logs:
            # AuditLog has tenant_id directly
            if tenant_id is not None:
                query = delete(model).where(
                    and_(
                        model.tenant_id == tenant_id,
                        model.created_at < cutoff,
                    )
                )
            else:
                query = delete(model).where(model.created_at < cutoff)
        elif target == DataRetentionTarget.refresh_tokens:
            # RefreshToken needs to join through User to get tenant
            from apps.auth.models import User
            if tenant_id is not None:
                query = delete(model).where(
                    and_(
                        model.user_id.in_(
                            select(User.id).where(User.tenant_id == tenant_id)
                        ),
                        model.created_at < cutoff,
                    )
                )
            else:
                query = delete(model).where(model.created_at < cutoff)
        elif target == DataRetentionTarget.notifications:
            # Notification needs to join through User
            from apps.auth.models import User
            if tenant_id is not None:
                query = delete(model).where(
                    and_(
                        model.user_id.in_(
                            select(User.id).where(User.tenant_id == tenant_id)
                        ),
                        model.created_at < cutoff,
                    )
                )
            else:
                query = delete(model).where(model.created_at < cutoff)
        elif target in (DataRetentionTarget.transit_readings, DataRetentionTarget.dasha_periods, DataRetentionTarget.yoga_readings):
            # These link to BirthChart which has tenant_id
            from apps.chart.models import BirthChart
            if tenant_id is not None:
                query = delete(model).where(
                    and_(
                        model.chart_id.in_(
                            select(BirthChart.id).where(BirthChart.tenant_id == tenant_id)
                        ),
                        model.created_at < cutoff,
                    )
                )
            else:
                query = delete(model).where(model.created_at < cutoff)
        elif target == DataRetentionTarget.birth_charts:
            # BirthChart has tenant_id directly
            if tenant_id is not None:
                query = delete(model).where(
                    and_(
                        model.tenant_id == tenant_id,
                        model.created_at < cutoff,
                    )
                )
            else:
                query = delete(model).where(model.created_at < cutoff)
        else:
            return 0

        result = await session.execute(query)
        return result.rowcount

    async def run_purge(
        self,
        session: AsyncSession,
        target: DataRetentionTarget | None = None,
        tenant_id: int | None = None,
    ) -> dict:
        """Run data purge for active policies matching the filters.

        Returns a summary of purge operations.
        """
        policies = await self.list_retention_policies(
            session, tenant_id=tenant_id, target=target, is_active=True
        )

        summary = {
            "started_at": datetime.now(UTC).isoformat(),
            "policies_checked": len(policies),
            "purges": [],
            "total_deleted": 0,
        }

        for policy in policies:
            purge_start = datetime.now(UTC)

            # Create purge log entry
            purge_log = PurgeLog(
                tenant_id=policy.tenant_id,
                target=policy.target,
                policy_id=policy.id,
                started_at=purge_start,
                status="running",
            )
            session.add(purge_log)
            await session.flush()

            try:
                # Determine tenant for this purge
                purge_tenant_id = policy.tenant_id
                if tenant_id is not None and purge_tenant_id is None:
                    # Global policy but specific tenant requested
                    purge_tenant_id = tenant_id

                deleted = await self._purge_target(session, policy.target, purge_tenant_id, policy)

                purge_end = datetime.now(UTC)

                # Update purge log
                purge_log.records_deleted = deleted
                purge_log.completed_at = purge_end
                purge_log.status = "completed"

                summary["purges"].append({
                    "target": policy.target.value,
                    "tenant_id": purge_tenant_id,
                    "policy_id": policy.id,
                    "retention_days": policy.retention_days,
                    "deleted": deleted,
                    "status": "completed",
                })
                summary["total_deleted"] += deleted

            except Exception as e:
                purge_end = datetime.now(UTC)
                purge_log.completed_at = purge_end
                purge_log.status = "failed"
                purge_log.error_message = str(e)

                summary["purges"].append({
                    "target": policy.target.value,
                    "tenant_id": policy.tenant_id,
                    "policy_id": policy.id,
                    "retention_days": policy.retention_days,
                    "deleted": 0,
                    "status": "failed",
                    "error": str(e),
                })

            await session.flush()

        summary["completed_at"] = datetime.now(UTC).isoformat()
        return summary

    async def list_purge_logs(
        self,
        session: AsyncSession,
        tenant_id: int | None = None,
        target: DataRetentionTarget | None = None,
        limit: int = 100,
    ) -> list[PurgeLog]:
        """List purge log entries."""
        query = select(PurgeLog).order_by(PurgeLog.started_at.desc()).limit(limit)
        conditions = []
        if tenant_id is not None:
            conditions.append(PurgeLog.tenant_id == tenant_id)
        if target is not None:
            conditions.append(PurgeLog.target == target)
        if conditions:
            query = query.where(and_(*conditions))
        result = await session.execute(query)
        return list(result.scalars().all())

    # ── Consent Management ────────────────────────────────────────────────────

    async def upsert_consent(
        self,
        session: AsyncSession,
        user_id: int,
        consent_type: ConsentType,
        status: ConsentStatus,
        version: str,
        tenant_id: int | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> UserConsent:
        """Create or update a user's consent for a specific type."""
        # Check if consent record exists
        result = await session.execute(
            select(UserConsent).where(
                and_(
                    UserConsent.user_id == user_id,
                    UserConsent.consent_type == consent_type,
                )
            )
        )
        consent = result.scalar_one_or_none()

        if consent:
            # Update existing
            consent.status = status
            consent.version = version
            if ip_address:
                consent.ip_address = ip_address
            if user_agent:
                consent.user_agent = user_agent
            consent.updated_at = datetime.now(UTC)
        else:
            # Create new
            consent = UserConsent(
                user_id=user_id,
                tenant_id=tenant_id,
                consent_type=consent_type,
                status=status,
                version=version,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            session.add(consent)

        await session.flush()
        return consent

    async def get_user_consents(
        self,
        session: AsyncSession,
        user_id: int,
        tenant_id: int | None = None,
    ) -> list[UserConsent]:
        """Get all consent records for a user."""
        query = select(UserConsent).where(UserConsent.user_id == user_id)
        if tenant_id is not None:
            query = query.where(UserConsent.tenant_id == tenant_id)
        result = await session.execute(query)
        return list(result.scalars().all())

    async def get_user_consent(
        self,
        session: AsyncSession,
        user_id: int,
        consent_type: ConsentType,
        tenant_id: int | None = None,
    ) -> UserConsent | None:
        """Get a specific consent record for a user."""
        query = select(UserConsent).where(
            and_(
                UserConsent.user_id == user_id,
                UserConsent.consent_type == consent_type,
            )
        )
        if tenant_id is not None:
            query = query.where(UserConsent.tenant_id == tenant_id)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    async def has_consent(
        self,
        session: AsyncSession,
        user_id: int,
        consent_type: ConsentType,
        tenant_id: int | None = None,
    ) -> bool:
        """Check if user has granted consent for a specific type."""
        consent = await self.get_user_consent(session, user_id, consent_type, tenant_id)
        return consent is not None and consent.status == ConsentStatus.granted

    async def get_consent_config(self) -> dict:
        """Get consent configuration (required/optional types, version, policy URL)."""
        return {
            "required_consents": [ConsentType.necessary],
            "optional_consents": [
                ConsentType.analytics,
                ConsentType.marketing,
                ConsentType.personalization,
                ConsentType.third_party,
            ],
            "current_version": "1.0",
            "policy_url": None,  # Could be configured via settings
        }


_settings_service: _SettingsService | None = None


def get_settings_service() -> _SettingsService:
    """Return the process-wide settings service, creating it on first use.

    Lazy construction ensures the encryption-key environment variable is read
    after the application has loaded its configuration (an eager module-level
    instance would be created at import time, before .env is parsed).
    """
    global _settings_service
    if _settings_service is None:
        _settings_service = _SettingsService()
    return _settings_service


def __getattr__(name: str):
    # Module-level `settings_service` resolves lazily on first attribute access.
    if name == "settings_service":
        return get_settings_service()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
