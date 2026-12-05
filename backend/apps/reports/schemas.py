"""Pydantic schemas for report generation configuration and results."""

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class ReportConfig(BaseModel):
    """Configuration for generating an astrology PDF report.

    chart_data should contain the full BirthChartResponse-like dict
    (including calculated_data with planets, houses, aspects),
    plus optionally dasha and yoga data computed separately.
    """

    chart_data: dict = Field(
        ...,
        description="Full birth chart data dict including calculated_data",
    )
    include_dasha: bool = True
    include_yogas: bool = True
    include_transits: bool = True
    include_aspects: bool = True


class MatchReportConfig(BaseModel):
    """Configuration for generating a Kundali matching PDF report."""

    chart_1_data: dict = Field(..., description="First birth chart data")
    chart_2_data: dict = Field(..., description="Second birth chart data")
    match_result: dict = Field(..., description="Full match result from match_kundlis")
    include_manglik: bool = True
    include_detailed_breakdown: bool = True


class YearlyPredictionConfig(BaseModel):
    """Configuration for generating a Yearly Prediction PDF report."""

    chart_data: dict = Field(..., description="Birth chart data")
    year: int = Field(..., ge=1900, le=2100, description="Year for prediction")
    include_transits: bool = True
    include_dasha: bool = True
    include_monthly: bool = True
    include_remedies: bool = True


class ReportResult(BaseModel):
    """Result of a PDF report generation."""

    pdf_bytes: bytes = Field(..., description="Generated PDF file content")
    filename: str = Field(..., description="Suggested file name, e.g. chart-report.pdf")
    page_count: int = Field(..., ge=1, description="Total number of pages in the PDF")

    @field_validator("filename")
    @classmethod
    def sanitize_filename(cls, v: str) -> str:
        """Sanitize filename to prevent XSS."""
        return sanitize_plain_text(v)