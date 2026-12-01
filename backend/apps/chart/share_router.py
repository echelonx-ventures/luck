"""Chart sharing endpoints — create, validate, and access shared charts."""
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import func

from core.database import get_db
from core.security import hash_password, verify_password
from apps.chart.models import BirthChart
from apps.chart.share_models import ShareLink
from apps.chart.schemas import BirthChartResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/charts", tags=["chart-sharing"])


class ShareLinkCreate(BaseModel):
    password: Optional[str] = None
    expires_days: int = 30


class ShareLinkResponse(BaseModel):
    token: str
    url: str
    expires_at: str
    password_required: bool


class ShareAccessResponse(BaseModel):
    chart_id: str
    chart: BirthChartResponse


class ShareValidateRequest(BaseModel):
    password: Optional[str] = None


@router.post("/{chart_id}/share", response_model=ShareLinkResponse)
async def create_share_link(
    chart_id: str,
    body: ShareLinkCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a password-protected shareable link for a chart."""
    # Verify chart exists
    result = await db.execute(select(BirthChart).where(BirthChart.id == chart_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Chart not found")

    token = __import__("secrets").token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=body.expires_days)

    share = ShareLink(
        chart_id=chart_id,
        token=token,
        password_hash=hash_password(body.password) if body.password else None,
        expires_at=expires_at,
        created_at=datetime.now(timezone.utc),
    )
    db.add(share)
    await db.flush()

    return ShareLinkResponse(
        token=token,
        url=f"/api/v1/charts/share/{token}",
        expires_at=expires_at.isoformat(),
        password_required=body.password is not None,
    )


@router.post("/share/{token}/access", response_model=ShareAccessResponse)
async def access_shared_chart(
    token: str,
    body: ShareValidateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Access a shared chart by token, optionally providing a password."""
    result = await db.execute(
        select(ShareLink).where(
            ShareLink.token == token,
            ShareLink.is_active == True,  # noqa: E712
            ShareLink.expires_at > datetime.now(timezone.utc),
        )
    )
    share = result.scalar_one_or_none()
    if not share:
        raise HTTPException(status_code=404, detail="Share link not found or expired")

    if share.password_hash:
        if not body.password:
            raise HTTPException(status_code=401, detail="Password required")
        if not verify_password(body.password, share.password_hash):
            raise HTTPException(status_code=403, detail="Invalid password")

    # Increment view count
    share.view_count += 1
    await db.flush()

    result = await db.execute(select(BirthChart).where(BirthChart.id == share.chart_id))
    chart = result.scalar_one_or_none()
    if not chart:
        raise HTTPException(status_code=404, detail="Chart not found")

    return ShareAccessResponse(
        chart_id=chart.id,
        chart=BirthChartResponse(
            id=chart.id,
            name=chart.name,
            date_of_birth=chart.date_of_birth,
            time_of_birth=chart.time_of_birth,
            latitude=chart.latitude,
            longitude=chart.longitude,
            timezone_offset=chart.timezone_offset,
            ayanamsa=chart.ayanamsa,
            house_system=chart.house_system,
            chart_data=chart.chart_data,
            created_at=chart.created_at,
            updated_at=chart.updated_at,
        ),
    )


@router.get("/share/{token}/info")
async def get_share_info(token: str, db: AsyncSession = Depends(get_db)):
    """Get public info about a share link (no chart data)."""
    result = await db.execute(
        select(ShareLink).where(
            ShareLink.token == token,
            ShareLink.is_active == True,  # noqa: E712
        )
    )
    share = result.scalar_one_or_none()
    if not share:
        raise HTTPException(status_code=404, detail="Share link not found")

    return {
        "chart_id": share.chart_id,
        "expires_at": share.expires_at.isoformat(),
        "password_required": share.password_hash is not None,
        "view_count": share.view_count,
        "is_expired": share.expires_at < datetime.now(timezone.utc),
    }


@router.delete("/{chart_id}/share")
async def delete_share_links(
    chart_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete all share links for a chart."""
    result = await db.execute(
        select(ShareLink).where(ShareLink.chart_id == chart_id)
    )
    links = result.scalars().all()
    for link in links:
        link.is_active = False
    await db.flush()
    return {"deleted": len(links)}