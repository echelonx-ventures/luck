"""Pydantic schemas for report generation configuration and results."""

from core.xss import sanitize_plain_text
from pydantic import BaseModel, Field, field_validator


class WhiteLabelConfig(BaseModel):
    """White-label branding configuration for reports."""

    company_name: str = Field(default="Luck", description="Company/brand name")
    company_tagline: str = Field(default="Vedic Astrology Platform", description="Company tagline")
    logo_url: str | None = Field(default=None, description="URL to logo image (PNG/JPG)")
    primary_color: str = Field(default="#e94560", description="Primary brand color (hex)")
    secondary_color: str = Field(default="#1a1a2e", description="Secondary brand color (hex)")
    accent_color: str = Field(default="#d4a843", description="Accent color for highlights (hex)")
    font_family: str = Field(default="Helvetica", description="Font family (Helvetica, Times-Roman, Courier)")
    footer_text: str | None = Field(default=None, description="Custom footer text")
    show_watermark: bool = Field(default=False, description="Show watermark on pages")
    watermark_text: str = Field(default="CONFIDENTIAL", description="Watermark text")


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
    white_label: WhiteLabelConfig | None = Field(default=None, description="White-label branding config")
    language: str = Field(default="en", description="Report language code (e.g., en, hi)")


class MatchReportConfig(BaseModel):
    """Configuration for generating a Kundali matching PDF report."""

    chart_1_data: dict = Field(..., description="First birth chart data")
    chart_2_data: dict = Field(..., description="Second birth chart data")
    match_result: dict = Field(..., description="Full match result from match_kundlis")
    include_manglik: bool = True
    include_detailed_breakdown: bool = True
    white_label: WhiteLabelConfig | None = Field(default=None, description="White-label branding config")
    language: str = Field(default="en", description="Report language code (e.g., en, hi)")


class YearlyPredictionConfig(BaseModel):
    """Configuration for generating a Yearly Prediction PDF report."""

    chart_data: dict = Field(..., description="Birth chart data")
    year: int = Field(..., ge=1900, le=2100, description="Year for prediction")
    include_transits: bool = True
    include_dasha: bool = True
    include_monthly: bool = True
    include_remedies: bool = True
    white_label: WhiteLabelConfig | None = Field(default=None, description="White-label branding config")
    language: str = Field(default="en", description="Report language code (e.g., en, hi)")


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
