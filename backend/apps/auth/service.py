"""Authentication business logic."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import Settings
from core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
    generate_refresh_token,
    hash_refresh_token,
    verify_refresh_token,
)
from core.password_strength import validate_password, PasswordStrengthResult
from .models import User, RefreshToken, permissions_for_role

logger = logging.getLogger(__name__)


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
    """Stateful service – one instance per request, holding the DB session."""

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
            subject=email, token_data={"role": role, "permissions": permissions_for_role(role)}, expires_delta=_token_exp()
        )
        refresh_token, refresh_hash = generate_refresh_token()
        # Store refresh token hash in DB
        rt = RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=datetime.now(timezone.utc) + _refresh_exp(),
        )
        self.session.add(rt)
        await self.session.flush()

        return user, access, refresh_token

    # ── login ────────────────────────────────────────────────────────────────

    async def login(self, email: str, password: str) -> tuple[User, str, str]:
        result = await self.session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is disabled")

        access = create_access_token(
            subject=email, token_data={"role": user.role, "permissions": permissions_for_role(user.role)}, expires_delta=_token_exp()
        )
        refresh_token, refresh_hash = generate_refresh_token()
        # Store refresh token hash in DB
        rt = RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=datetime.now(timezone.utc) + _refresh_exp(),
        )
        self.session.add(rt)
        await self.session.flush()

        return user, access, refresh_token

    # ── lookup ───────────────────────────────────────────────────────────────

    async def get_user(self, email: str) -> Optional[User]:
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

    async def create_reset_token(self, email: str) -> Optional[str]:
        """Create a password-reset token for the given email.

        Returns the token (plaintext) or ``None`` if the user doesn't exist
        (silent – no info leakage).
        """
        import secrets

        user = await self.get_user(email)
        if not user:
            return None

        token = secrets.token_urlsafe(48)
        user.reset_token = token
        # Token expires in 1 hour
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        await self.session.flush()
        return token

    async def reset_password(self, token: str, new_password: str) -> User:
        result = await self.session.execute(
            select(User).where(User.reset_token == token)
        )
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=400, detail="Invalid or expired reset token")

        if (
            not user.reset_token_expires_at
            or user.reset_token_expires_at < datetime.now(timezone.utc)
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
                RefreshToken.expires_at > datetime.now(timezone.utc),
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
        stored_token.revoked_at = datetime.now(timezone.utc)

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
            expires_at=datetime.now(timezone.utc) + _refresh_exp(),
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
            t.revoked_at = datetime.now(timezone.utc)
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
            stored_token.revoked_at = datetime.now(timezone.utc)
            return True
        return False

    async def cleanup_expired_tokens(self) -> int:
        """Delete expired and revoked refresh tokens. Returns count deleted."""
        result = await self.session.execute(
            delete(RefreshToken).where(
                (RefreshToken.expires_at < datetime.now(timezone.utc)) |
                (RefreshToken.revoked_at.is_not(None))
            )
        )
        return result.rowcount
