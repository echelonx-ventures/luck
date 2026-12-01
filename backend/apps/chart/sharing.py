"""Chart sharing — generate and validate share links with optional password.

Each call to :func:`create_share_link` inserts a :class:`ShareLink` row
into the database.  :func:`validate_share_link` looks the token up, checks
expiry, verifies the password (if set), increments the view counter and
returns the chart ID.
"""

import secrets
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select

from sqlalchemy.ext.asyncio import AsyncSession

from core.security import hash_password, verify_password
from .share_models import ShareLink

logger = logging.getLogger(__name__)


# -- helpers ----------------------------------------------------------------


def generate_share_token() -> str:
    """Return a cryptographically random URL-safe token."""
    return secrets.token_urlsafe(32)


# -- public API -------------------------------------------------------------


async def create_share_link(
    db: AsyncSession,
    chart_id: str,
    password: Optional[str] = None,
    expires_days: int = 30,
) -> dict:
    """Create a share link for a chart.

    Returns
    -------
    dict
        ``{token, url, expires_at, password_required}``
    """
    token = generate_share_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=expires_days)

    share_link = ShareLink(
        chart_id=chart_id,
        token=token,
        password_hash=hash_password(password) if password else None,
        expires_at=expires_at,
        view_count=0,
    )
    db.add(share_link)
    await db.flush()  # ensure persistence before we return the token

    return {
        "token": token,
        "url": f"/charts/share/{token}",
        "expires_at": expires_at.isoformat(),
        "password_required": password is not None,
    }


async def validate_share_link(
    db: AsyncSession,
    token: str,
    password: Optional[str] = None,
) -> Optional[str]:
    """Validate a share link.

    Returns the ``chart_id`` if the link is valid, otherwise ``None``.

    Validation order:
    1. Look up the token in the database.
    2. Reject if the link has been deactivated.
    3. Reject if the link has expired.
    4. If a password hash is stored, verify the supplied password.
    5. Increment ``view_count`` and return the chart ID.
    """
    stmt = select(ShareLink).where(ShareLink.token == token)
    result = await db.execute(stmt)
    share_link = result.scalar_one_or_none()

    if share_link is None:
        logger.info("Share token not found: %s", token[:8])
        return None

    # Deactivated link
    if not share_link.is_active:
        logger.info("Share link deactivated: %s", token[:8])
        return None

    # Expired link
    now = datetime.now(timezone.utc)
    if share_link.expires_at.replace(tzinfo=timezone.utc) < now:
        logger.info("Share link expired: %s", token[:8])
        return None

    # Password check (required when password_hash is set)
    if share_link.password_hash is not None:
        if password is None:
            logger.info("Password required but not provided for token %s", token[:8])
            return None
        if not verify_password(password, share_link.password_hash):
            logger.warning("Wrong password for share token %s", token[:8])
            return None

    # Valid — increment view count
    share_link.view_count += 1
    await db.flush()

    logger.info("Share link validated for chart %s (views=%d)", share_link.chart_id, share_link.view_count)
    return share_link.chart_id
