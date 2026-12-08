"""PII field-level encryption at rest.

Provides transparent encryption/decryption for sensitive personal data fields
using Fernet symmetric encryption with key rotation support.
"""

from __future__ import annotations

import os

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import String, Text
from sqlalchemy.ext.asyncio import AsyncSession


class PIIEncryption:
    """Manages encryption keys and provides encrypt/decrypt methods for PII fields.

    Supports key rotation by maintaining multiple key versions.
    Current key version is stored in LUCK_PII_ENCRYPTION_KEY env var.
    Previous key versions can be stored for migration/rotation.
    """

    def __init__(self) -> None:
        self._keys: dict[int, Fernet] = {}
        self._current_version = 1
        self._load_keys()

    def _load_keys(self) -> None:
        """Load encryption keys from environment."""
        from core.config import settings

        # Current key (required outside debug)
        current_key_b64 = os.environ.get("LUCK_PII_ENCRYPTION_KEY", "").strip()
        if not current_key_b64:
            debug = getattr(settings, "debug", False)
            if not debug:
                # A random key would differ per process/restart and silently
                # make stored PII undecryptable. Fail loudly instead.
                raise RuntimeError(
                    "LUCK_PII_ENCRYPTION_KEY must be set when LUCK_DEBUG is "
                    "false. Generate one with: python -c \"from cryptography.fernet "
                    "import Fernet; print(Fernet.generate_key().decode())\""
                )
            # Generate a development key if not set
            current_key_b64 = Fernet.generate_key().decode()
            os.environ["LUCK_PII_ENCRYPTION_KEY"] = current_key_b64
            import warnings
            warnings.warn(
                "LUCK_PII_ENCRYPTION_KEY not set - generated development key. "
                "Set a stable key in production!",
                RuntimeWarning,
            )

        # Validate and store current key
        try:
            self._keys[self._current_version] = Fernet(current_key_b64.encode())
        except Exception as e:
            raise ValueError(f"Invalid LUCK_PII_ENCRYPTION_KEY: {e}") from e

        # Load previous key versions for rotation support
        # Format: LUCK_PII_ENCRYPTION_KEY_v2, LUCK_PII_ENCRYPTION_KEY_v3, etc.
        version = 2
        while True:
            prev_key_env = f"LUCK_PII_ENCRYPTION_KEY_v{version}"
            prev_key_b64 = os.environ.get(prev_key_env, "").strip()
            if not prev_key_b64:
                break
            try:
                self._keys[version] = Fernet(prev_key_b64.encode())
                version += 1
            except Exception:
                break  # Stop at first invalid key

    @property
    def current_version(self) -> int:
        return self._current_version

    def encrypt(self, plaintext: str | None) -> str:
        """Encrypt plaintext using current key.

        Returns base64-encoded ciphertext prefixed with key version: "v1:ciphertext"
        """
        if plaintext is None or plaintext == "":
            return ""

        fernet = self._keys[self._current_version]
        ciphertext = fernet.encrypt(plaintext.encode())
        # Prefix with version for rotation support
        return f"v{self._current_version}:{ciphertext.decode()}"

    def decrypt(self, ciphertext: str) -> str | None:
        """Decrypt ciphertext using appropriate key version.

        Handles:
        - Versioned ciphertexts ("v1:...")
        - Legacy unversioned ciphertexts (encrypted with current key)
        - Plaintext (unencrypted) - returns as-is for migration compatibility
        Returns None for empty strings.
        """
        if not ciphertext:
            return None

        # Check for version prefix
        version = self._current_version
        actual_ciphertext = ciphertext

        if ciphertext.startswith("v") and ":" in ciphertext:
            try:
                version_str, actual_ciphertext = ciphertext.split(":", 1)
                version = int(version_str[1:])
            except (ValueError, IndexError):
                pass  # Treat as unversioned

        # Try to find the key for this version
        fernet = self._keys.get(version)
        if fernet is None:
            # Fallback to current key if version not found
            fernet = self._keys[self._current_version]

        try:
            plaintext = fernet.decrypt(actual_ciphertext.encode()).decode()
            return plaintext if plaintext else None
        except InvalidToken:
            # If current key fails, try all known keys (rotation scenario)
            for v, key in self._keys.items():
                if v == version:
                    continue
                try:
                    plaintext = key.decrypt(actual_ciphertext.encode()).decode()
                    return plaintext if plaintext else None
                except InvalidToken:
                    continue
            # If all decryption attempts fail, it might be plaintext (unencrypted legacy data)
            # Return as-is for backward compatibility during migration
            import logging
            logging.getLogger(__name__).debug(f"Returning plaintext for field (not encrypted): {ciphertext[:50]}...")
            return ciphertext

    def rotate_key(self, new_key_b64: str) -> int:
        """Add a new key version (for key rotation).

        The new key becomes the current version for new encryptions.
        Old versions remain available for decryption.

        Returns the new version number.
        """
        new_version = max(self._keys.keys()) + 1
        self._keys[new_version] = Fernet(new_key_b64.encode())
        self._current_version = new_version
        return new_version


# Global instance
_pii_encryption: PIIEncryption | None = None


def get_pii_encryption() -> PIIEncryption:
    """Get or create the global PII encryption instance."""
    global _pii_encryption
    if _pii_encryption is None:
        _pii_encryption = PIIEncryption()
    return _pii_encryption


# =============================================================================
# SQLAlchemy Column Types for Transparent PII Encryption
# =============================================================================

class EncryptedString(String):
    """SQLAlchemy type for transparent string encryption at rest.

    Usage:
        class User(Base):
            email = mapped_column(EncryptedString(255), unique=True, nullable=False)
    """

    def __init__(self, length: int | None = None, **kwargs):
        super().__init__(length=length, **kwargs)

    def bind_expression(self, bindvalue):
        """Encrypt value before binding to SQL."""
        # This is handled at the application level via properties
        return bindvalue

    def result_processor(self, dialect, coltype):
        """Decrypt value when reading from SQL."""
        def process(value):
            if value is None:
                return None
            pii = get_pii_encryption()
            return pii.decrypt(value)
        return process


class EncryptedText(Text):
    """SQLAlchemy type for transparent text encryption at rest.

    Usage:
        class User(Base):
            notes = mapped_column(EncryptedText, nullable=True)
    """

    def result_processor(self, dialect, coltype):
        """Decrypt value when reading from SQL."""
        def process(value):
            if value is None:
                return None
            pii = get_pii_encryption()
            return pii.decrypt(value)
        return process


# =============================================================================
# Mixin for models with PII fields
# =============================================================================

class PIIEncryptionMixin:
    """Mixin to add PII encryption helpers to a model.

    Usage:
        class User(PIIEncryptionMixin, Base):
            _encrypted_email = mapped_column("email", EncryptedString(255), nullable=False)

            @property
            def email(self) -> str:
                return self._get_decrypted("_encrypted_email")

            @email.setter
            def email(self, value: str) -> None:
                self._set_encrypted("_encrypted_email", value)
    """

    def _get_encrypted_value(self, attr_name: str) -> str | None:
        """Get encrypted value from database column."""
        return getattr(self, attr_name, None)

    def _set_encrypted_value(self, attr_name: str, plaintext: str | None) -> None:
        """Set encrypted value on database column."""
        pii = get_pii_encryption()
        encrypted = pii.encrypt(plaintext) if plaintext else ""
        setattr(self, attr_name, encrypted)

    def _get_decrypted(self, encrypted_attr: str) -> str | None:
        """Get decrypted value from encrypted column."""
        encrypted = self._get_encrypted_value(encrypted_attr)
        if not encrypted:
            return None
        pii = get_pii_encryption()
        return pii.decrypt(encrypted)

    def _set_encrypted(self, encrypted_attr: str, plaintext: str | None) -> None:
        """Set encrypted value from plaintext."""
        self._set_encrypted_value(encrypted_attr, plaintext)


# =============================================================================
# PII Field Definitions for Common Models
# =============================================================================

def get_pii_fields_for_model(model_name: str) -> dict[str, dict]:
    """Get PII field definitions for a model.

    Returns dict mapping field_name -> {type, length, description}
    """
    pii_fields = {
        "User": {
            "email": {"type": "string", "length": 255, "description": "User email address"},
            "name": {"type": "string", "length": 255, "description": "User full name"},
            "phone": {"type": "string", "length": 50, "description": "User phone number"},
            "address": {"type": "text", "length": None, "description": "User address"},
            "date_of_birth": {"type": "string", "length": 20, "description": "User date of birth"},
        },
        "BirthChart": {
            "name": {"type": "string", "length": 255, "description": "Chart subject name"},
            "birth_latitude": {"type": "float", "length": None, "description": "Birth location latitude"},
            "birth_longitude": {"type": "float", "length": None, "description": "Birth location longitude"},
            "timezone": {"type": "string", "length": 64, "description": "Birth timezone"},
        },
        "Tenant": {
            "name": {"type": "string", "length": 255, "description": "Tenant organization name"},
            "domain": {"type": "string", "length": 255, "description": "Tenant custom domain"},
            "settings": {"type": "json", "length": None, "description": "Tenant configuration (may contain PII)"},
        },
        "Notification": {
            "title": {"type": "string", "length": 255, "description": "Notification title"},
            "message": {"type": "text", "length": None, "description": "Notification message body"},
        },
    }
    return pii_fields.get(model_name, {})


# =============================================================================
# Migration Helpers
# =============================================================================

async def migrate_pii_fields(
    session: AsyncSession,
    model_class,
    field_names: list[str],
    batch_size: int = 100,
) -> dict[str, int]:
    """Migrate plaintext PII fields to encrypted storage.

    Use this for existing data when enabling PII encryption.

    Args:
        session: Database session
        model_class: SQLAlchemy model class
        field_names: List of field names to encrypt
        batch_size: Process in batches

    Returns:
        Dict with 'total', 'updated', 'errors' counts
    """
    from sqlalchemy import select

    pii = get_pii_encryption()
    total = 0
    updated = 0
    errors = 0

    # Get total count
    result = await session.execute(select(model_class))
    objects = list(result.scalars().all())
    total = len(objects)

    for i, obj in enumerate(objects):
        try:
            for field_name in field_names:
                if hasattr(obj, field_name):
                    plaintext = getattr(obj, field_name)
                    if plaintext and isinstance(plaintext, str) and not plaintext.startswith("v"):
                        # Encrypt and store back
                        encrypted = pii.encrypt(plaintext)
                        setattr(obj, field_name, encrypted)
            if i % batch_size == 0 and i > 0:
                await session.flush()
            updated += 1
        except Exception as e:
            errors += 1
            import logging
            logging.getLogger(__name__).error(f"Failed to encrypt {field_name} for {model_class.__name__} id={obj.id}: {e}")

    await session.flush()
    return {"total": total, "updated": updated, "errors": errors}
