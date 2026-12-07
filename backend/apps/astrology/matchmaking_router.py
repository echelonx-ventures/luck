"""Matchmaking API endpoints — Ashtakoot Gunam Milan and compatibility."""
import logging

from apps.astrology.matchmaking import get_nakshatra, match_kundlis
from apps.chart.models import BirthChart
from core.database import get_db
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/astrology", tags=["matchmaking"])


class MatchRequest(BaseModel):
    chart_id_1: str
    chart_id_2: str


class MatchResponse(BaseModel):
    chart_1_name: str
    chart_2_name: str
    ashtakoot_score: int
    ashtakoot_max: int = 36
    manglik_1: dict
    manglik_2: dict
    nakshatra_1: dict
    nakshatra_2: dict
    criteria: dict
    compatibility: str
    recommendations: list[str]


@router.post("/match", response_model=MatchResponse)
async def match_charts(body: MatchRequest, db: AsyncSession = Depends(get_db)):
    """Perform Ashtakoot Gunam Milan between two birth charts."""
    result1 = await db.execute(
        select(BirthChart).where(BirthChart.id == body.chart_id_1)
    )
    chart1 = result1.scalar_one_or_none()
    result2 = await db.execute(
        select(BirthChart).where(BirthChart.id == body.chart_id_2)
    )
    chart2 = result2.scalar_one_or_none()

    if not chart1 or not chart2:
        raise HTTPException(status_code=404, detail="One or both charts not found")

    cdata1 = chart1.chart_data or {}
    cdata2 = chart2.chart_data or {}

    planets1 = cdata1.get("planets", [])
    planets2 = cdata2.get("planets", [])

    moon1 = None
    moon2 = None
    mars1 = None
    mars2 = None
    asc1 = None
    asc2 = None

    for p in planets1:
        if p.get("name") == "Moon":
            moon1 = p.get("longitude", 0)
        if p.get("name") == "Mars":
            mars1 = p
        if p.get("name") == "Ascendant":
            asc1 = p.get("longitude", 0)

    for p in planets2:
        if p.get("name") == "Moon":
            moon2 = p.get("longitude", 0)
        if p.get("name") == "Mars":
            mars2 = p
        if p.get("name") == "Ascendant":
            asc2 = p.get("longitude", 0)

    if moon1 is None or moon2 is None:
        raise HTTPException(status_code=400, detail="Moon positions required for matching")

    result = match_kundlis(moon1, moon2)
    nak1 = get_nakshatra(moon1)
    nak2 = get_nakshatra(moon2)

    # Manglik Dosha: Mars in houses 1, 2, 4, 7, 8, 12 from Lagna
    def check_manglik(mars_pos, asc_pos):
        if mars_pos is None:
            return {"has_manglik_dosha": False, "houses": [], "score": 0}
        mars_house = mars_pos.get("house", 0)
        manglik_houses = [1, 2, 4, 7, 8, 12]
        affecting = [h for h in manglik_houses if h == mars_house]
        return {
            "has_manglik_dosha": len(affecting) > 0,
            "houses": affecting,
            "score": len(affecting),
        }

    manglik1 = check_manglik(mars1, asc1)
    manglik2 = check_manglik(mars2, asc2)

    # Compatibility level
    score = result["total"]
    if score >= 30:
        compatibility = "Excellent"
        recommendations = [
            "Highly compatible match. Both partners share strong spiritual and emotional bonds.",
            "Family and societal support is likely to be strong.",
            "Focus on maintaining mutual respect and emotional connection.",
        ]
    elif score >= 24:
        compatibility = "Good"
        recommendations = [
            "Good compatibility with some areas needing attention.",
            "Work on communication in the areas with lower scores.",
            "Spiritual practices together can strengthen the bond.",
        ]
    elif score >= 18:
        compatibility = "Fair"
        recommendations = [
            "Moderate compatibility. Some adjustments needed for a harmonious relationship.",
            "Focus on understanding each other's temperament (Gana).",
            "Consider consulting an astrologer for personalized guidance.",
        ]
    else:
        compatibility = "Not Compatible"
        recommendations = [
            "Low compatibility score. Significant differences in temperament and values.",
            "If proceeding, extra effort needed in communication and compromise.",
            "Consider pre-marital counseling or astrological remedies.",
        ]

    return MatchResponse(
        chart_1_name=chart1.name,
        chart_2_name=chart2.name,
        ashtakoot_score=score,
        manglik_1=manglik1,
        manglik_2=manglik2,
        nakshatra_1=nak1,
        nakshatra_2=nak2,
        criteria=result,
        compatibility=compatibility,
        recommendations=recommendations,
    )
