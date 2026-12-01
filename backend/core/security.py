"""JWT token handling and password hashing.

Provides password verification, access/refresh token creation,
and token decoding using the project's ``Settings`` for secrets.
"""
import hashlib
import secrets
import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a plain-text password against a stored hash."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def hash_password(password: str) -> str:
    """Return a bcrypt hash of *password*."""
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")


def create_access_token(
    subject: str,
    expires_delta: timedelta,
    token_data: dict[str, Any] | None = None,
) -> str:
    """Create a short-lived JWT access token.

    Args:
        subject: Typically a user ID or tenant identifier.
        expires_delta: How long the token remains valid.
        token_data: Extra claims to embed (e.g. tenant_id, roles).

    Returns:
        The encoded JWT string.
    """
    to_encode = {"sub": subject} | (token_data or {})
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode["exp"] = expire
    return jwt.encode(to_encode, get_jwt_secret(), algorithm=get_jwt_algorithm())


def create_refresh_token(
    subject: str,
    expires_delta: timedelta,
) -> str:
    """Create a long-lived JWT refresh token."""
    expire = datetime.now(timezone.utc) + expires_delta
    return jwt.encode(
        {"sub": subject, "exp": expire, "type": "refresh"},
        get_jwt_secret(),
        algorithm=get_jwt_algorithm(),
    )


def decode_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT token.

    Raises:
        ValueError: If the token is missing, expired, or otherwise invalid.
    """
    try:
        return jwt.decode(token, get_jwt_secret(), algorithms=[get_jwt_algorithm()])
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}")


def get_jwt_secret() -> str:
    """Return the JWT signing secret from application settings."""
    from .config import settings

    return settings.jwt_secret


def get_jwt_algorithm() -> str:
    """Return the JWT algorithm from application settings (default HS256)."""
    from .config import settings

    return settings.jwt_algorithm


def hash_refresh_token(token: str) -> str:
    """Hash a refresh token for secure storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> tuple[str, str]:
    """Generate a secure refresh token and its hash.

    Returns:
        tuple: (plain_token, token_hash) - plain for client, hash for DB storage
    """
    token = secrets.token_urlsafe(48)
    token_hash = hash_refresh_token(token)
    return token, token_hash


def verify_refresh_token(plain_token: str, token_hash: str) -> bool:
    """Verify a plain refresh token against its stored hash."""
    return hash_refresh_token(plain_token) == token_hash
