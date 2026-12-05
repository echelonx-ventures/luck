"""Report generation API endpoints — PDF birth chart, matching, and yearly prediction reports."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from apps.chart.models import BirthChart
from apps.astrology.matchmaking import match_kundlis, get_nakshatra
from apps.reports.service import ReportService
from apps.reports.schemas import MatchReportConfig, ReportConfig, YearlyPredictionConfig

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["reports"])


class ReportRequest(BaseModel):
    chart_id: str
    include_dasha: bool = True
    include_yogas: bool = True
    include_transits: bool = True
    include_aspects: bool = True


class MatchReportRequest(BaseModel):
    chart_id_1: str
    chart_id_2: str
    include_manglik: bool = True
    include_detailed_breakdown: bool = True


class YearlyPredictionRequest(BaseModel):
    chart_id: str
    year: int
    include_transits: bool = True
    include_dasha: bool = True
    include_monthly: bool = True
    include_remedies: bool = True


@router.post("/chart", response_class=Response)
async def generate_chart_report(body: ReportRequest, db: AsyncSession = Depends(get_db)):
    """Generate a PDF report for a saved birth chart."""
    result = await db.execute(
        select(BirthChart).where(BirthChart.id == body.chart_id)
    )
    chart = result.scalar_one_or_none()
    if not chart:
        raise HTTPException(status_code=404, detail="Chart not found")

    config = ReportConfig(
        chart_data=chart.chart_data or {},
        include_dasha=body.include_dasha,
        include_yogas=body.include_yogas,
        include_transits=body.include_transits,
        include_aspects=body.include_aspects,
    )
    report_service = ReportService()
    pdf_bytes = report_service.generate(config)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{chart.name.replace(" ", "_")}_report.pdf"'
        },
    )


@router.post("/match", response_class=Response)
async def generate_match_report(body: MatchReportRequest, db: AsyncSession = Depends(get_db)):
    """Generate a Kundali matching PDF report for two birth charts."""
    # Fetch both charts
    result1 = await db.execute(select(BirthChart).where(BirthChart.id == body.chart_id_1))
    chart1 = result1.scalar_one_or_none()
    result2 = await db.execute(select(BirthChart).where(BirthChart.id == body.chart_id_2))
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

    # Perform match
    match_result = match_kundlis(moon1, moon2)

    # Add manglik info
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

    # Add compatibility recommendations
    score = match_result["total_score"]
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

    match_result["compatibility"] = compatibility
    match_result["recommendations"] = recommendations
    match_result["manglik_1"] = manglik1
    match_result["manglik_2"] = manglik2

    # Generate PDF
    config = MatchReportConfig(
        chart_1_data=cdata1,
        chart_2_data=cdata2,
        match_result=match_result,
        include_manglik=body.include_manglik,
        include_detailed_breakdown=body.include_detailed_breakdown,
    )
    report_service = ReportService()
    pdf_bytes = report_service.generate_match(config)

    name1 = chart1.name.replace(" ", "_")
    name2 = chart2.name.replace(" ", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name1}_{name2}_matching_report.pdf"'
        },
    )


@router.post("/yearly", response_class=Response)
async def generate_yearly_report(body: YearlyPredictionRequest, db: AsyncSession = Depends(get_db)):
    """Generate a Yearly Prediction PDF report for a birth chart."""
    result = await db.execute(
        select(BirthChart).where(BirthChart.id == body.chart_id)
    )
    chart = result.scalar_one_or_none()
    if not chart:
        raise HTTPException(status_code=404, detail="Chart not found")

    config = YearlyPredictionConfig(
        chart_data=chart.chart_data or {},
        year=body.year,
        include_transits=body.include_transits,
        include_dasha=body.include_dasha,
        include_monthly=body.include_monthly,
        include_remedies=body.include_remedies,
    )
    report_service = ReportService()
    pdf_bytes = report_service.generate_yearly(config)

    name = chart.name.replace(" ", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name}_yearly_{body.year}_report.pdf"'
        },
    )