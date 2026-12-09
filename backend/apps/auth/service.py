"""Authentication business logic."""

import logging
from datetime import UTC, datetime, timedelta

from core.config import Settings
from core.password_strength import PasswordStrengthResult, validate_password
from core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import RefreshToken, User, permissions_for_role

logger = logging.getLogger(__name__)

# Brute-force protection: lock the account for 15 minutes after 5
# consecutive failed logins.
LOCKOUT_THRESHOLD = 5
LOCKOUT_WINDOW = timedelta(minutes=15)


def _token_exp() -> timedelta:
    return timedelta(minutes=Settings().jwt_expire_minutes)


def _refresh_exp() -> timedelta:
    return timedelta(minutes=Settings().jwt_refresh_expire_minutes)


def _raise_password_errors(result: PasswordStrengthResult) -> None:
    """Raise HTTPException if password validation failed."""
    if not result.is_valid:
        detail = "; ".join(result.errors)
        if result.warnings:
            detail += " Warnings: " + "; ".join(result.warnings)
        raise HTTPException(status_code=400, detail=detail)


class AuthService:
    """Stateful service - one instance per request, holding the DB session."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # ── registration ─────────────────────────────────────────────────────────

    async def register(
        self, email: str, password: str, name: str, role: str = "user"
    ) -> tuple[User, str, str]:
        existing = await self.session.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Email already registered")

        # Validate password strength
        result = await validate_password(password, email=email, name=name)
        _raise_password_errors(result)

        user = User(
            email=email,
            name=name,
            hashed_password=hash_password(password),
            role=role,
        )
        self.session.add(user)
        await self.session.flush()

        access = create_access_token(
            subject=email,
            token_data={"role": role, "permissions": permissions_for_role(role)},
            expires_delta=_token_exp(),
        )
        refresh_token, refresh_hash = generate_refresh_token()
        # Store refresh token hash in DB
        rt = RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=datetime.now(UTC) + _refresh_exp(),
        )
        self.session.add(rt)
        await self.session.flush()

        return user, access, refresh_token

    # ── login ────────────────────────────────────────────────────────────────

    async def login(
        self, email: str, password: str, totp_code: str | None = None
    ) -> tuple[User, str, str] | tuple[User, None, None]:
        result = await self.session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        # Check lockout window before any credential check — even a correct
        # password is refused while the account is locked. SQLite returns
        # naive datetimes, so normalise before comparing.
        if user and user.locked_until:
            locked_until = user.locked_until
            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(tzinfo=UTC)
            if locked_until > datetime.now(UTC):
                raise HTTPException(
                    status_code=423,
                    detail="Account temporarily locked due to too many failed "
                    "login attempts. Try again later.",
                )

        if not user or not verify_password(password, user.hashed_password):
            # Brute-force protection: count the failure and lock the account
            # once the threshold is reached. The attempt that trips the
            # threshold reports the lockout (423) so the client learns the
            # account state immediately instead of on the next try.
            if user:
                user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
                if user.failed_login_attempts >= LOCKOUT_THRESHOLD:
                    user.locked_until = datetime.now(UTC) + LOCKOUT_WINDOW
                    await self.session.commit()
                    raise HTTPException(
                        status_code=423,
                        detail="Account temporarily locked due to too many "
                        "failed login attempts. Try again later.",
                    )
            await self.session.commit()
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Successful login: reset the failure counter and clear any lock.
        if user.failed_login_attempts or user.locked_until:
            user.failed_login_attempts = 0
            user.locked_until = None

        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is disabled")

        # 2FA challenge: when the account has TOTP enabled, no tokens are
        # issued until the correct code is supplied. Password alone is not
        # enough — this is the second factor, enforced server-side.
        if user.two_fa_enabled and user.totp_secret:
            if not totp_code:
                return user, None, None
            import pyotp
            totp = pyotp.TOTP(user.totp_secret)
            if not totp.verify(totp_code, valid_window=1):
                raise HTTPException(
                    status_code=401, detail="Invalid two-factor code"
                )

        access = create_access_token(
            subject=email,
            token_data={"role": user.role, "permissions": permissions_for_role(user.role)},
            expires_delta=_token_exp(),
        )
        refresh_token, refresh_hash = generate_refresh_token()
        # Store refresh token hash in DB
        rt = RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=datetime.now(UTC) + _refresh_exp(),
        )
        self.session.add(rt)
        await self.session.flush()

        return user, access, refresh_token

    # ── lookup ───────────────────────────────────────────────────────────────

    async def get_user(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    # ── password change ──────────────────────────────────────────────────────

    async def change_password(
        self, email: str, old_password: str, new_password: str
    ) -> User:
        user = await self.get_user(email)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        if not verify_password(old_password, user.hashed_password):
            raise HTTPException(status_code=401, detail="Current password is incorrect")

        # Validate new password strength
        result = await validate_password(new_password, email=email, name=user.name)
        _raise_password_errors(result)

        user.hashed_password = hash_password(new_password)
        # Revoke all refresh tokens on password change
        await self.revoke_all_user_tokens(user.id)
        await self.session.flush()
        return user

    # ── forgot password ────────────────────────────────────────────────────

    async def create_reset_token(self, email: str) -> str | None:
        """Create a password-reset token for the given email.

        Returns the token (plaintext) or ``None`` if the user doesn't exist
        (silent - no info leakage).
        """
        import secrets

        user = await self.get_user(email)
        if not user:
            return None

        token = secrets.token_urlsafe(48)
        import hashlib
        user.reset_token = hashlib.sha256(token.encode()).hexdigest()
        # Token expires in 1 hour
        user.reset_token_expires_at = datetime.now(UTC) + timedelta(hours=1)
        await self.session.flush()
        return token

    async def reset_password(self, token: str, new_password: str) -> User:
        import hashlib
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        result = await self.session.execute(
            select(User).where(User.reset_token == token_hash)
        )
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=400, detail="Invalid or expired reset token")

        if (
            not user.reset_token_expires_at
            or user.reset_token_expires_at.replace(tzinfo=UTC) < datetime.now(UTC)
        ):
            raise HTTPException(status_code=400, detail="Reset token has expired")

        # Validate new password strength
        result = await validate_password(new_password, email=user.email, name=user.name)
        _raise_password_errors(result)

        user.hashed_password = hash_password(new_password)
        user.reset_token = None
        user.reset_token_expires_at = None
        # Revoke all refresh tokens on password reset
        await self.revoke_all_user_tokens(user.id)
        await self.session.flush()
        return user

    # ── seed demo users (dev only) ───────────────────────────────────────────

    @staticmethod
    async def seed_demo_users(session: AsyncSession) -> None:
        """Create demo admin & user accounts if they don't exist (dev only)."""
        from core.security import hash_password

        demo_users = [
            ("admin@luck.dev", "Admin Demo", "password123", "admin"),
            ("user@luck.dev", "User Demo", "password123", "user"),
        ]
        for email, name, pwd, role in demo_users:
            existing = await session.execute(
                select(User).where(User.email == email)
            )
            if not existing.scalar_one_or_none():
                session.add(
                    User(
                        email=email,
                        name=name,
                        hashed_password=hash_password(pwd),
                        role=role,
                        is_active=True,
                    )
                )

    # ── token refresh ────────────────────────────────────────────────────────

    async def refresh(self, refresh_token: str) -> tuple[User, str, str]:
        # Refresh token is now an opaque token - verify by hashing and looking up in DB
        token_hash = hash_refresh_token(refresh_token)
        result = await self.session.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > datetime.now(UTC),
            )
        )
        stored_token = result.scalar_one_or_none()
        if not stored_token:
            raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

        # Get user from stored token
        user = await self.session.get(User, stored_token.user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User not found or inactive")

        # Rotate: revoke old token
        stored_token.revoked_at = datetime.now(UTC)

        # Create new access + refresh tokens
        access = create_access_token(
            subject=user.email,
            token_data={"role": user.role, "permissions": permissions_for_role(user.role)},
            expires_delta=_token_exp()
        )
        new_refresh_token, new_refresh_hash = generate_refresh_token()
        new_rt = RefreshToken(
            user_id=user.id,
            token_hash=new_refresh_hash,
            expires_at=datetime.now(UTC) + _refresh_exp(),
        )
        self.session.add(new_rt)
        await self.session.flush()

        return user, access, new_refresh_token

    # ── token revocation ─────────────────────────────────────────────────────

    async def revoke_all_user_tokens(self, user_id: int) -> int:
        """Revoke all refresh tokens for a user. Returns count of revoked tokens."""
        result = await self.session.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        tokens = result.scalars().all()
        count = 0
        for t in tokens:
            t.revoked_at = datetime.now(UTC)
            count += 1
        return count

    async def revoke_token(self, refresh_token: str) -> bool:
        """Revoke a specific refresh token. Returns True if found and revoked."""
        token_hash = hash_refresh_token(refresh_token)
        result = await self.session.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked_at.is_(None),
            )
        )
        stored_token = result.scalar_one_or_none()
        if stored_token:
            stored_token.revoked_at = datetime.now(UTC)
            return True
        return False

    async def cleanup_expired_tokens(self) -> int:
        """Delete expired and revoked refresh tokens. Returns count deleted."""
        result = await self.session.execute(
            delete(RefreshToken).where(
                (RefreshToken.expires_at < datetime.now(UTC)) |
                (RefreshToken.revoked_at.is_not(None))
            )
        )
        return result.rowcount

    # ── GDPR: Data Export (Article 15) ────────────────────────────────────────

    async def export_user_data(self, user: User) -> dict:
        """Export all data associated with a user (GDPR Article 15 - Right of Access).

        Returns a dictionary with all user data that can be serialized to JSON.
        """
        # Import models here to avoid circular imports
        from apps.chart.models import BirthChart
        from apps.dasha.models import DashaPeriod
        from apps.notifications.models import Notification
        from apps.transit.models import TransitReading
        from apps.yoga.models import YogaReading

        # Get user's birth charts
        charts_result = await self.session.execute(
            select(BirthChart).where(BirthChart.user_id == user.id)
        )
        charts = charts_result.scalars().all()

        chart_ids = [c.id for c in charts]

        # Get related data for all charts
        dasha_periods = []
        transit_readings = []
        yoga_readings = []

        if chart_ids:
            dasha_result = await self.session.execute(
                select(DashaPeriod).where(DashaPeriod.chart_id.in_(chart_ids))
            )
            dasha_periods = dasha_result.scalars().all()

            transit_result = await self.session.execute(
                select(TransitReading).where(TransitReading.chart_id.in_(chart_ids))
            )
            transit_readings = transit_result.scalars().all()

            yoga_result = await self.session.execute(
                select(YogaReading).where(YogaReading.chart_id.in_(chart_ids))
            )
            yoga_readings = yoga_result.scalars().all()

        # Get notifications
        notif_result = await self.session.execute(
            select(Notification).where(Notification.user_id == user.id)
        )
        notifications = notif_result.scalars().all()

        # Get refresh tokens (metadata only, not the actual tokens)
        refresh_result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.user_id == user.id)
        )
        refresh_tokens = refresh_result.scalars().all()

        # Build export data
        export_data = {
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "role": user.role,
                "is_active": user.is_active,
                "is_superuser": user.is_superuser,
                "tenant_id": user.tenant_id,
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            },
            "birth_charts": [
                {
                    "id": c.id,
                    "name": c.name,
                    "birth_year": c.birth_year,
                    "birth_month": c.birth_month,
                    "birth_day": c.birth_day,
                    "birth_hour": c.birth_hour,
                    "birth_minute": c.birth_minute,
                    "birth_second": c.birth_second,
                    "birth_latitude": c.birth_latitude,
                    "birth_longitude": c.birth_longitude,
                    "timezone": c.timezone,
                    "ayanamsa": c.ayanamsa,
                    "house_system": c.house_system,
                    "calculated_data": c.calculated_data,
                    "is_active": c.is_active,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                    "updated_at": c.updated_at.isoformat() if c.updated_at else None,
                }
                for c in charts
            ],
            "dasha_periods": [
                {
                    "id": d.id,
                    "chart_id": d.chart_id,
                    "dasha_type": d.dasha_type,
                    "mahadasha_planet": d.mahadasha_planet,
                    "antardasha_planet": d.antardasha_planet,
                    "pratyantardasha": d.pratyantardasha,
                    "start_date": d.start_date.isoformat() if d.start_date else None,
                    "end_date": d.end_date.isoformat() if d.end_date else None,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
                for d in dasha_periods
            ],
            "transit_readings": [
                {
                    "id": t.id,
                    "chart_id": t.chart_id,
                    "transit_date": t.transit_date.isoformat() if t.transit_date else None,
                    "transit_type": t.transit_type,
                    "transiting_planet": t.transiting_planet,
                    "transiting_sign": t.transiting_sign,
                    "transiting_longitude": t.transiting_longitude,
                    "affected_house": t.affected_house,
                    "affected_planet": t.affected_planet,
                    "aspect_type": t.aspect_type,
                    "interpretation": t.interpretation,
                    "created_at": t.created_at.isoformat() if t.created_at else None,
                }
                for t in transit_readings
            ],
            "yoga_readings": [
                {
                    "id": y.id,
                    "chart_id": y.chart_id,
                    "yoga_name": y.yoga_name,
                    "yoga_type": y.yoga_type,
                    "description": y.description,
                    "involved_planets": y.involved_planets,
                    "involved_houses": y.involved_houses,
                    "strength": y.strength,
                    "is_active": y.is_active,
                    "created_at": y.created_at.isoformat() if y.created_at else None,
                }
                for y in yoga_readings
            ],
            "notifications": [
                {
                    "id": n.id,
                    "type": n.type.value if hasattr(n.type, 'value') else str(n.type),
                    "title": n.title,
                    "message": n.message,
                    "link": n.link,
                    "is_read": n.is_read,
                    "created_at": n.created_at.isoformat() if n.created_at else None,
                    "read_at": n.read_at.isoformat() if n.read_at else None,
                }
                for n in notifications
            ],
            "refresh_tokens": [
                {
                    "id": rt.id,
                    "expires_at": rt.expires_at.isoformat() if rt.expires_at else None,
                    "created_at": rt.created_at.isoformat() if rt.created_at else None,
                    "revoked_at": rt.revoked_at.isoformat() if rt.revoked_at else None,
                    "user_agent": rt.user_agent,
                    "ip_address": rt.ip_address,
                }
                for rt in refresh_tokens
            ],
            "exported_at": datetime.now(UTC).isoformat(),
        }

        return export_data

    # ── GDPR: Data Deletion (Article 17) ──────────────────────────────────────

    async def delete_user_data(self, user: User, password: str) -> dict:
        """Delete all data associated with a user (GDPR Article 17 - Right to Erasure).

        Requires password verification for security.
        Returns a summary of what was deleted.
        """
        # Verify password
        if not verify_password(password, user.hashed_password):
            raise HTTPException(status_code=401, detail="Invalid password")

        # Import models here to avoid circular imports
        from apps.chart.models import BirthChart
        from apps.dasha.models import DashaPeriod
        from apps.notifications.models import Notification
        from apps.transit.models import TransitReading
        from apps.yoga.models import YogaReading

        user_id = user.id

        # Get charts first (to get chart_ids for cascade deletes)
        charts_result = await self.session.execute(
            select(BirthChart).where(BirthChart.user_id == user_id)
        )
        charts = charts_result.scalars().all()
        chart_ids = [c.id for c in charts]

        # Count items to be deleted
        counts = {
            "birth_charts": len(charts),
            "dasha_periods": 0,
            "transit_readings": 0,
            "yoga_readings": 0,
            "notifications": 0,
            "refresh_tokens": 0,
        }

        if chart_ids:
            # Count related data
            dasha_result = await self.session.execute(
                select(DashaPeriod).where(DashaPeriod.chart_id.in_(chart_ids))
            )
            counts["dasha_periods"] = len(dasha_result.scalars().all())

            transit_result = await self.session.execute(
                select(TransitReading).where(TransitReading.chart_id.in_(chart_ids))
            )
            counts["transit_readings"] = len(transit_result.scalars().all())

            yoga_result = await self.session.execute(
                select(YogaReading).where(YogaReading.chart_id.in_(chart_ids))
            )
            counts["yoga_readings"] = len(yoga_result.scalars().all())

        notif_result = await self.session.execute(
            select(Notification).where(Notification.user_id == user_id)
        )
        counts["notifications"] = len(notif_result.scalars().all())

        refresh_result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.user_id == user_id)
        )
        counts["refresh_tokens"] = len(refresh_result.scalars().all())

        # Delete in correct order (children first due to FK constraints)
        # 1. Delete related chart data (Dasha, Transit, Yoga) -
        #    cascade from chart delete handles this
        # 2. Delete birth charts (cascade will delete Dasha, Transit, Yoga)
        if chart_ids:
            for chart in charts:
                await self.session.delete(chart)

        # 3. Delete notifications
        await self.session.execute(
            delete(Notification).where(Notification.user_id == user_id)
        )

        # 4. Delete refresh tokens
        await self.session.execute(
            delete(RefreshToken).where(RefreshToken.user_id == user_id)
        )

        # 5. Finally delete the user
        await self.session.delete(user)

        await self.session.flush()

        return {
            "detail": "All user data has been permanently deleted",
            "deleted_user_id": user_id,
            "deleted_at": datetime.now(UTC).isoformat(),
            "deleted_counts": counts,
        }

    # ── 2FA TOTP ─────────────────────────────────────────────────────────────

    async def setup_2fa(self, user: User) -> tuple[str, str]:
        """Generate a new TOTP secret and provisioning URI for the user.

        Returns (secret, provisioning_uri). The secret is NOT saved yet —
        the user must verify a code first via ``verify_2fa_setup``.
        """
        import pyotp

        totp = pyotp.TOTP(pyotp.random_base32())
        provisioning_uri = totp.provisioning_uri(
            name=user.email,
            issuer_name="Luck",
        )
        # Store the secret temporarily (not enabled until verified)
        user.totp_secret = totp.secret
        await self.session.flush()
        return totp.secret, provisioning_uri

    async def verify_2fa_setup(self, user: User, code: str) -> bool:
        """Verify the TOTP code and enable 2FA if valid.

        Returns True if the code is valid and 2FA is now enabled.
        """
        import pyotp

        if not user.totp_secret:
            raise HTTPException(status_code=400, detail="2FA not initialized — call setup first")
        if user.two_fa_enabled:
            raise HTTPException(status_code=400, detail="2FA is already enabled")

        totp = pyotp.TOTP(user.totp_secret)
        if not totp.verify(code, valid_window=1):
            raise HTTPException(status_code=400, detail="Invalid TOTP code")

        user.two_fa_enabled = True
        await self.session.flush()
        return True

    async def disable_2fa(self, user: User, password: str) -> None:
        """Disable 2FA after password verification."""
        if not user.two_fa_enabled:
            raise HTTPException(status_code=400, detail="2FA is not enabled")
        if not verify_password(password, user.hashed_password):
            raise HTTPException(status_code=401, detail="Invalid password")

        user.two_fa_enabled = False
        user.totp_secret = None
        await self.session.flush()
