"""Report generation API endpoints — PDF birth chart reports."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from apps.chart.models import BirthChart
from apps.reports.service import ReportService
from apps.reports.schemas import ReportConfig

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["reports"])


class ReportRequest(BaseModel):
    chart_id: str
    include_dasha: bool = True
    include_yogas: bool = True
    include_transits: bool = True
    include_aspects: bool = True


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