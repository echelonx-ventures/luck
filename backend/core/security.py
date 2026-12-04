"""JWT token handling and password hashing.

Provides password verification, access/refresh token creation,
and token decoding using the project's ``Settings`` for secrets.
Supports JWT secret rotation via multiple valid secrets.

Password hashing: Uses Argon2id (primary) with bcrypt fallback for migration.
"""
import hashlib
import secrets
import bcrypt
import argon2
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt


# Argon2 password hasher configuration (OWASP recommended parameters)
_argon2_hasher = argon2.PasswordHasher(
    time_cost=3,        # Iterations (3-5 for production)
    memory_cost=65536,  # Memory in KiB (64 MiB)
    parallelism=2,      # Parallel threads
    hash_len=32,
    salt_len=16,
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a plain-text password against a stored hash.

    Supports both Argon2id (primary) and bcrypt (for migration).
    """
    # Try Argon2 first (new format)
    if hashed_password.startswith("$argon2"):
        try:
            _argon2_hasher.verify(hashed_password, plain_password)
            return True
        except argon2.exceptions.VerificationError:
            return False

    # Fallback to bcrypt (legacy format)
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


def hash_password(password: str) -> str:
    """Return an Argon2id hash of *password*."""
    return _argon2_hasher.hash(password)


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


def get_jwt_secrets() -> list[str]:
    """Return all valid JWT secrets for token verification (current + previous).

    The first secret in the list is the current signing secret.
    Previous secrets are kept for verification during rotation grace period.
    """
    from .config import settings

    secrets_list = [settings.jwt_secret]
    if settings.jwt_secret_rotation_enabled and settings.jwt_previous_secrets:
        prev_secrets = [s.strip() for s in settings.jwt_previous_secrets.split(",") if s.strip()]
        secrets_list.extend(prev_secrets)
    return secrets_list


def get_current_jwt_secret() -> str:
    """Return the current JWT signing secret (for creating new tokens)."""
    return get_jwt_secrets()[0]


def decode_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT token, trying all valid secrets (rotation support).

    Raises:
        ValueError: If the token is missing, expired, or otherwise invalid with all secrets.
    """
    secrets_list = get_jwt_secrets()
    last_error = None

    for secret in secrets_list:
        try:
            return jwt.decode(token, secret, algorithms=[get_jwt_algorithm()])
        except JWTError as e:
            last_error = e
            continue

    # If we get here, all secrets failed
    raise ValueError(f"Invalid token: {last_error}")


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
    return jwt.encode(to_encode, get_current_jwt_secret(), algorithm=get_jwt_algorithm())


def create_refresh_token(
    subject: str,
    expires_delta: timedelta,
) -> str:
    """Create a long-lived JWT refresh token."""
    expire = datetime.now(timezone.utc) + expires_delta
    return jwt.encode(
        {"sub": subject, "exp": expire, "type": "refresh"},
        get_current_jwt_secret(),
        algorithm=get_jwt_algorithm(),
    )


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
