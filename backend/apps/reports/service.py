"""PDF report generation service for the Luck astrology platform.

Uses reportlab to produce a professional, multi-page PDF report from
birth chart data, dasha periods, yogas, aspects, and transits.
Supports white-label branding configuration and multi-language reports.
"""

from __future__ import annotations

import io
from datetime import datetime, date
from typing import Any

from reportlab.lib import colors
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
    KeepTogether,
)

from apps.reports.schemas import MatchReportConfig, ReportConfig, ReportResult, WhiteLabelConfig, YearlyPredictionConfig
from apps.reports.i18n import get_loader, set_language

# ── Default Colour palette ──────────────────────────────────────────────────
DEFAULT_NAVY = HexColor("#1a1a2e")
DEFAULT_DARK_NAVY = HexColor("#121220")
DEFAULT_ACCENT = HexColor("#e94560")
DEFAULT_GOLD = HexColor("#d4a843")
DEFAULT_LIGHT_ROW = HexColor("#f5f5fa")
DEFAULT_WHITE = HexColor("#ffffff")
DEFAULT_BODY_TEXT = HexColor("#333333")
DEFAULT_LIGHT_GRAY = HexColor("#cccccc")

# ── Page geometry ───────────────────────────────────────────────────
PAGE_WIDTH, PAGE_HEIGHT = A4
LEFT_MARGIN = 50
RIGHT_MARGIN = 50
TOP_MARGIN = 50
BOTTOM_MARGIN = 50
CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
PAGE_HEIGHT = PAGE_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN  # usable height


class _BrandColors:
    """Container for brand-specific colors derived from WhiteLabelConfig."""

    def __init__(self, wl: WhiteLabelConfig | None = None, language: str = "en"):
        self.language = language
        if wl:
            self.primary = HexColor(wl.primary_color)
            self.secondary = HexColor(wl.secondary_color)
            self.accent = HexColor(wl.accent_color)
            self.company_name = wl.company_name
            self.company_tagline = wl.company_tagline
            self.logo_url = wl.logo_url
            self.font_family = wl.font_family
            self.footer_text = wl.footer_text
            self.show_watermark = wl.show_watermark
            self.watermark_text = wl.watermark_text
        else:
            self.primary = DEFAULT_ACCENT
            self.secondary = DEFAULT_NAVY
            self.accent = DEFAULT_GOLD
            self.company_name = "Luck"
            self.company_tagline = "Vedic Astrology Platform"
            self.logo_url = None
            self.font_family = "Helvetica"
            self.footer_text = None
            self.show_watermark = False
            self.watermark_text = "CONFIDENTIAL"

        # Derived colors
        self.navy = self.secondary
        self.dark_navy = HexColor(self._darken(self.secondary.hexval(), 0.2))
        self.gold = self.accent
        self.light_row = DEFAULT_LIGHT_ROW
        self.white = DEFAULT_WHITE
        self.body_text = DEFAULT_BODY_TEXT
        self.light_gray = DEFAULT_LIGHT_GRAY
        self.subtitle_gray = HexColor("#666666")
        self.small_gray = HexColor("#555555")
        self.score_gold = self.gold
        self.score_accent = self.accent
        self.score_red = HexColor("#993333")

    def _darken(self, hex_color: str | int, factor: float) -> str:
        """Darken a hex color by factor."""
        # Handle both hex string (#RRGGBB or 0xRRGGBB) and integer (0xRRGGBB) from HexColor.hexval()
        if isinstance(hex_color, int):
            hex_color = f"#{hex_color:06x}"
        hex_color = hex_color.lstrip('#').lstrip('0x')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        r = max(0, int(r * (1 - factor)))
        g = max(0, int(g * (1 - factor)))
        b = max(0, int(b * (1 - factor)))
        return f"#{r:02x}{g:02x}{b:02x}"

    @property
    def font_bold(self) -> str:
        return f"{self.font_family}-Bold"

    @property
    def font_normal(self) -> str:
        return self.font_family

    @property
    def font_italic(self) -> str:
        return f"{self.font_family}-Oblique"

    def t(self, key: str, default: str = "") -> str:
        """Get translation for current language."""
        return get_loader().get(self.language, key, default)

    def t_list(self, key: str, default: list | None = None) -> list:
        """Get translation list for current language."""
        return get_loader().get_list(self.language, key, default)


def _build_styles(brand: _BrandColors) -> dict[str, ParagraphStyle]:
    """Return a dict of named ParagraphStyle objects with brand colors."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "rpt_title",
            parent=base["Title"],
            fontName=brand.font_bold,
            fontSize=24,
            textColor=brand.navy,
            spaceAfter=6,
            leading=28,
        ),
        "subtitle": ParagraphStyle(
            "rpt_subtitle",
            parent=base["Normal"],
            fontName=brand.font_normal,
            fontSize=12,
            textColor=brand.subtitle_gray,
            spaceAfter=4,
        ),
        "section": ParagraphStyle(
            "rpt_section",
            parent=base["Heading1"],
            fontName=brand.font_bold,
            fontSize=16,
            textColor=brand.navy,
            spaceBefore=12,
            spaceAfter=8,
            borderWidth=1,
            borderColor=brand.accent,
            borderPadding=4,
        ),
        "body": ParagraphStyle(
            "rpt_body",
            parent=base["Normal"],
            fontName=brand.font_normal,
            fontSize=10,
            textColor=brand.body_text,
            spaceAfter=6,
            leading=14,
        ),
        "small": ParagraphStyle(
            "rpt_small",
            parent=base["Normal"],
            fontName=brand.font_normal,
            fontSize=9,
            textColor=brand.small_gray,
            spaceAfter=4,
            leading=12,
        ),
        "footer": ParagraphStyle(
            "rpt_footer",
            parent=base["Normal"],
            fontName=brand.font_normal,
            fontSize=8,
            textColor=brand.light_gray,
            alignment=1,  # center
        ),
        "header_cell": ParagraphStyle(
            "rpt_header_cell",
            parent=base["Normal"],
            fontName=brand.font_bold,
            fontSize=9,
            textColor=brand.white,
            spaceAfter=0,
            leading=11,
        ),
        "cell": ParagraphStyle(
            "rpt_cell",
            parent=base["Normal"],
            fontName=brand.font_normal,
            fontSize=9,
            textColor=brand.body_text,
            spaceAfter=0,
            leading=11,
        ),
    }


def _make_table_style_header(brand: _BrandColors) -> TableStyle:
    """Alternating rows, brand header, thin borders."""
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), brand.navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), brand.white),
            ("FONTNAME", (0, 0), (-1, 0), brand.font_bold),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, brand.light_gray),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [brand.white, brand.light_row]),
        ]
    )


def _data_table(rows: list[list[str]], styles: dict[str, ParagraphStyle], brand: _BrandColors) -> Table:
    """Wrap *rows* in a styled Table. First row is the header."""
    styled = [[Paragraph(str(c), styles["header_cell"]) for c in rows[0]]] + [
        [Paragraph(str(c), styles["cell"]) for c in row] for row in rows[1:]
    ]
    return Table(styled, style=_make_table_style_header(brand))


# ── Sign name lookup ────────────────────────────────────────────────
SIGN_NAMES = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]


def _sign_name(degree: float) -> str:
    idx = int(degree // 30) % 12
    return SIGN_NAMES[idx]


def _deg_str(degree: float) -> str:
    """Format degrees as DD.MM°."""
    return f"{degree:6.2f}°"


def _date_str(dt: Any | None) -> str:
    if dt is None:
        return "–"
    if isinstance(dt, str):
        # ISO string from dasha.to_dict()
        d = datetime.fromisoformat(dt)
        return d.strftime("%d %b %Y")
    if isinstance(dt, date):
        return dt.strftime("%d %b %Y")
    return "–"


# ── Main service ────────────────────────────────────────────────────
class ReportService:
    """Generate professional PDF astrology reports from chart data.

    Supports white-label branding via WhiteLabelConfig in report configs.
    Supports multi-language reports via language field in configs.
    """

    def __init__(self) -> None:
        self._default_brand = _BrandColors()
        self._styles: dict[str, ParagraphStyle] = _build_styles(self._default_brand)

    def _get_brand(self, wl: WhiteLabelConfig | None, language: str = "en") -> _BrandColors:
        """Get brand colors from white-label config or default."""
        return _BrandColors(wl, language) if wl else _BrandColors(None, language)

    def _get_styles(self, wl: WhiteLabelConfig | None, language: str = "en") -> dict[str, ParagraphStyle]:
        """Get paragraph styles for a brand."""
        brand = self._get_brand(wl, language)
        # Check if we have cached styles for this language/brand combo
        if brand is self._default_brand and language == "en":
            return self._styles
        return _build_styles(brand)

    # ── public API ──────────────────────────────────────────────────
    def generate(self, config: ReportConfig) -> bytes:
        """Build the full PDF report and return raw bytes."""
        language = set_language(config.language)
        brand = self._get_brand(config.white_label, language)
        styles = self._get_styles(config.white_label, language)

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_MARGIN,
            rightMargin=RIGHT_MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=f"{brand.company_name} Birth Chart Report",
            author=brand.company_name,
        )

        elements: list[Any] = []
        cd = config.chart_data
        calculated = cd.get("calculated_data") or {}

        elements.extend(self._cover_page(cd, styles, brand))
        elements.append(PageBreak())
        elements.extend(self._planet_positions(calculated, styles, brand))
        elements.append(PageBreak())
        elements.extend(self._house_cusps(calculated, styles, brand))
        if config.include_aspects:
            elements.append(PageBreak())
            elements.extend(self._aspects(calculated, styles, brand))
        if config.include_dasha:
            elements.append(PageBreak())
            elements.extend(self._dasha_section(cd, styles, brand))
        if config.include_yogas:
            elements.append(PageBreak())
            elements.extend(self._yoga_section(cd, styles, brand))
        if config.include_transits:
            elements.append(PageBreak())
            elements.extend(self._transit_section(styles, brand))
        elements.append(PageBreak())
        elements.extend(self._summary_section(cd, styles, brand))

        doc.build(elements)
        return buf.getvalue()

    def generate_match(self, config: MatchReportConfig) -> bytes:
        """Build a Kundali matching PDF report and return raw bytes."""
        language = set_language(config.language)
        brand = self._get_brand(config.white_label, language)
        styles = self._get_styles(config.white_label, language)

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_MARGIN,
            rightMargin=RIGHT_MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=f"{brand.company_name} Kundali Matching Report",
            author=brand.company_name,
        )

        elements: list[Any] = []
        cd1 = config.chart_1_data
        cd2 = config.chart_2_data
        match = config.match_result

        elements.extend(self._match_cover_page(cd1, cd2, match, styles, brand))
        elements.append(PageBreak())
        elements.extend(self._ashtakoot_table(match, styles, brand))
        if config.include_detailed_breakdown:
            elements.append(PageBreak())
            elements.extend(self._nakshatra_details(match, styles, brand))
        if config.include_manglik:
            elements.append(PageBreak())
            elements.extend(self._manglik_section(match, styles, brand))
        elements.append(PageBreak())
        elements.extend(self._match_summary(match, styles, brand))

        doc.build(elements)
        return buf.getvalue()

    def generate_yearly(self, config: YearlyPredictionConfig) -> bytes:
        """Build a Yearly Prediction PDF report and return raw bytes."""
        language = set_language(config.language)
        brand = self._get_brand(config.white_label, language)
        styles = self._get_styles(config.white_label, language)

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_MARGIN,
            rightMargin=RIGHT_MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=f"{brand.company_name} Yearly Prediction {config.year}",
            author=brand.company_name,
        )

        elements: list[Any] = []
        cd = config.chart_data
        year = config.year

        # Calculate yearly data
        yearly_data = self._compute_yearly_data(cd, year)

        elements.extend(self._yearly_cover_page(cd, year, yearly_data, styles, brand))
        elements.append(PageBreak())
        if config.include_dasha:
            elements.extend(self._yearly_dasha_section(yearly_data, styles, brand))
            elements.append(PageBreak())
        if config.include_transits:
            elements.extend(self._yearly_transits_section(yearly_data, styles, brand))
            elements.append(PageBreak())
        if config.include_monthly:
            elements.extend(self._yearly_monthly_section(yearly_data, styles, brand))
            elements.append(PageBreak())
        if config.include_remedies:
            elements.extend(self._yearly_remedies_section(yearly_data, styles, brand))
            elements.append(PageBreak())
        elements.extend(self._yearly_summary_section(yearly_data, styles, brand))

        doc.build(elements)
        return buf.getvalue()

    # ── cover page ──────────────────────────────────────────────────
    def _cover_page(self, cd: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        name = cd.get("name", brand.t("cover.name", "Birth Chart"))
        birth_date = f"{cd.get('birth_day', '?')}/{cd.get('birth_month', '?')}/{cd.get('birth_year', '???')}"
        birth_time = f"{cd.get('birth_hour', 0):.0f}:{cd.get('birth_minute', 0):.0f}"
        tz = cd.get("timezone", "")

        elements: list[Any] = []

        # Push content down with spacers
        elements.append(Spacer(1, 2.5 * inch))

        # Branding
        elements.append(Paragraph(brand.company_name, styles["title"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(brand.t("cover.title", "Vedic Birth Chart Report"), styles["subtitle"]))

        # Accent line
        elements.append(Table(
            [[""]],
            colWidths=[CONTENT_WIDTH],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (0, 0), brand.accent),
                ("VALIGN", (0, 0), (0, 0), "TOP"),
                ("TOPPADDING", (0, 0), (0, 0), 1),
            ]),
        ))

        elements.append(Spacer(1, 30))

        # Birth details in a box
        details = [
            (brand.t("cover.name", "Name"), name),
            (brand.t("cover.date_of_birth", "Date of Birth"), birth_date),
            (brand.t("cover.time", "Time"), birth_time),
            (brand.t("cover.timezone", "Timezone"), tz),
            (brand.t("cover.ayanamsa", "Ayanamsa"), cd.get("ayanamsa", "lahiri")),
            (brand.t("cover.house_system", "House System"), cd.get("house_system", "placidus")),
        ]
        detail_data = [[Paragraph(f"<b>{lbl}</b>", styles["cell"]),
                        Paragraph(str(val), styles["cell"])] for lbl, val in details]
        tbl = Table(detail_data, colWidths=[150, CONTENT_WIDTH - 150])
        tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, brand.light_gray),
            ("FONTNAME", (0, 0), (0, -1), brand.font_bold),
        ]))
        elements.append(tbl)

        elements.append(Spacer(1, 12))
        generated_text = brand.t("cover.generated_on", "Generated on {date}").format(
            date=date.today().strftime('%d %B %Y')
        )
        elements.append(Paragraph(f"<i>{generated_text}</i>", styles["small"]))
        return elements

    # ── planet positions ────────────────────────────────────────────
    def _planet_positions(self, calculated: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("planets.section_title", "Planetary Positions"), styles["section"]),
            Spacer(1, 8),
        ]

        planets = calculated.get("planets", [])
        if not planets:
            elements.append(Paragraph(brand.t("planets.no_data", "No planetary data available."), styles["body"]))
            return elements

        headers = brand.t_list("planets.table_headers", ["Planet", "Sign", "Longitude", "House", "Retrograde"])
        rows: list[list[str]] = [headers]
        for p in planets:
            name = p.get("name", "").title()
            sign = p.get("sign", _sign_name(p.get("longitude", 0)))
            lon = _deg_str(p.get("longitude", 0))
            house = str(p.get("house", "–"))
            retro = brand.t("common.retrograde", "R") if p.get("retrograde") else ""
            rows.append([name, sign, lon, house, retro])

        elements.append(_data_table(rows, styles, brand))
        return elements

    # ── house cusps ─────────────────────────────────────────────────
    def _house_cusps(self, calculated: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("houses.section_title", "House Cusps"), styles["section"]),
            Spacer(1, 8),
        ]

        houses = calculated.get("houses", [])
        if not houses:
            elements.append(Paragraph(brand.t("houses.no_data", "No house data available."), styles["body"]))
            return elements

        headers = brand.t_list("houses.table_headers", ["House", "Cusp Degree", "Sign"])
        rows: list[list[str]] = [headers]
        for h in houses:
            num = str(h.get("house", "–"))
            deg = _deg_str(h.get("cusp_degree", 0))
            sign = h.get("sign", _sign_name(h.get("cusp_degree", 0)))
            rows.append([num, deg, sign])

        elements.append(_data_table(rows, styles, brand))
        return elements

    # ── aspects ─────────────────────────────────────────────────────
    def _aspects(self, calculated: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("aspects.section_title", "Planetary Aspects"), styles["section"]),
            Spacer(1, 8),
        ]

        aspects = calculated.get("aspects", [])
        if not aspects:
            elements.append(Paragraph(brand.t("aspects.no_data", "No aspects recorded."), styles["body"]))
            return elements

        headers = brand.t_list("aspects.table_headers", ["Planet 1", "Planet 2", "Angle", "Type"])
        rows: list[list[str]] = [headers]
        for a in aspects:
            p1 = a.get("planet1", "").title()
            p2 = a.get("planet2", "").title()
            angle = _deg_str(a.get("angle", 0))
            typ = a.get("type", "").capitalize()
            rows.append([p1, p2, angle, typ])

        elements.append(_data_table(rows, styles, brand))
        return elements

    # ── dasha ───────────────────────────────────────────────────────
    def _dasha_section(self, cd: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("dasha.section_title", "Vimshottari Dasha Chart"), styles["section"]),
            Spacer(1, 8),
        ]

        dashas = cd.get("dashas", [])
        if not dashas:
            # Try calculated_data fallback
            calculated = cd.get("calculated_data", {})
            dashas = calculated.get("dashas", [])
        if not dashas:
            elements.append(Paragraph(brand.t("dasha.no_data", "No dasha data available."), styles["body"]))
            return elements

        headers = brand.t_list("dasha.table_headers", ["Major Lord", "Start Date", "End Date", "Duration (yrs)"])
        rows: list[list[str]] = [headers]
        for d in dashas:
            lord = d.get("lord", "").title()
            start = _date_str(d.get("start"))
            end = _date_str(d.get("end"))
            dur = f"{d.get('total_years', 0):.1f}"
            rows.append([lord, start, end, dur])

        elements.append(_data_table(rows, styles, brand))

        # Show sub-periods for the current dasha if available
        sub_periods = cd.get("sub_periods", [])
        if not sub_periods:
            calculated = cd.get("calculated_data", {})
            sub_periods = calculated.get("sub_periods", [])
        if sub_periods:
            elements.append(Spacer(1, 16))
            elements.append(Paragraph(brand.t("dasha.sub_periods_title", "Current Sub-periods (Antardasha)"), styles["section"]))
            elements.append(Spacer(1, 4))
            sub_headers = brand.t_list("dasha.sub_table_headers", ["Sub Lord", "Start", "End", "Duration"])
            sub_rows: list[list[str]] = [sub_headers]
            for s in sub_periods:
                lord = s.get("lord", "").title()
                start = _date_str(s.get("start"))
                end = _date_str(s.get("end"))
                dur = f"{s.get('total_years', 0):.2f}"
                sub_rows.append([lord, start, end, dur])
            elements.append(_data_table(sub_rows, styles, brand))

        return elements

    # ── yogas ───────────────────────────────────────────────────────
    def _yoga_section(self, cd: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yogas.section_title", "Yogas"), styles["section"]),
            Spacer(1, 8),
        ]

        yogas = cd.get("yogas", [])
        if not yogas:
            calculated = cd.get("calculated_data", {})
            yogas = calculated.get("yogas", [])
        if not yogas:
            elements.append(Paragraph(brand.t("yogas.no_data", "No yogas detected."), styles["body"]))
            return elements

        for y in yogas:
            name = y.get("name", "")
            category = y.get("category", "").capitalize()
            planets = ", ".join(p.title() for p in y.get("planets_involved", []))
            description = y.get("description", "")
            elements.append(Paragraph(f"<b>{name}</b> ({category})", styles["body"]))
            elements.append(Paragraph(f"{brand.t('yogas.planets', 'Planets')}: {planets}", styles["small"]))
            elements.append(Paragraph(description, styles["body"]))
            elements.append(Spacer(1, 4))

        return elements

    # ── transits ────────────────────────────────────────────────────
    def _transit_section(self, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("transits.section_title", "Current Transits"), styles["section"]),
            Spacer(1, 8),
        ]
        elements.append(Paragraph(
            brand.t("transits.placeholder", "Transit data will be populated by the transit service at the time of report generation. This section shows how major planets are currently positioned relative to your natal chart."),
            styles["body"],
        ))
        # Placeholder table
        headers = brand.t_list("transits.table_headers", ["Planet", "Current Sign", "Transit House", "Effect"])
        rows: list[list[str]] = [
            headers,
            ["—", "—", "—", brand.t("transits.placeholder", "Run the transit calculator to fill this table.")],
        ]
        elements.append(_data_table(rows, styles, brand))
        return elements

    # ── summary ─────────────────────────────────────────────────────
    def _summary_section(self, cd: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("summary.section_title", "Summary & Recommendations"), styles["section"]),
            Spacer(1, 8),
        ]

        name = cd.get("name", "Dear reader")
        elements.append(Paragraph(
            brand.t("summary.intro", "{name}, this report summarises the key findings from your Vedic birth chart analysis.").format(name=name),
            styles["body"],
        ))
        elements.append(Spacer(1, 8))

        # Collect key yogas for a bullet list
        yogas = cd.get("yogas", [])
        if not yogas:
            calculated = cd.get("calculated_data", {})
            yogas = calculated.get("yogas", [])

        if yogas:
            elements.append(Paragraph(f"<b>{brand.t('summary.key_yogas', 'Key Yogas Found:')}</b>", styles["body"]))
            for y in yogas[:5]:
                elements.append(Paragraph(
                    f"• <b>{y.get('name', 'Unknown')}</b>: {y.get('description', '')}",
                    styles["body"],
                ))
            elements.append(Spacer(1, 8))

        elements.append(Paragraph(
            brand.t("summary.disclaimer", "Remember: Vedic astrology provides guidance, not determinism. Your free will and actions shape your destiny."),
            styles["small"],
        ))
        elements.append(Spacer(1, 16))
        footer_text = brand.t("summary.footer", "— Generated by {brand} • {date}").format(
            brand=brand.company_name,
            date=date.today().strftime('%d %B %Y')
        )
        elements.append(Paragraph(f"<i>{footer_text}</i>", styles["footer"]))
        return elements

    # ════════════════════════════════════════════════════════════════════════
    # YEARLY PREDICTION REPORT METHODS
    # ════════════════════════════════════════════════════════════════════════

    def generate_yearly(self, config: YearlyPredictionConfig) -> bytes:
        """Build a Yearly Prediction PDF report and return raw bytes."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_MARGIN,
            rightMargin=RIGHT_MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=f"Yearly Prediction {config.year}",
            author="Luck",
        )

        elements: list[Any] = []
        cd = config.chart_data
        year = config.year

        # Calculate yearly data
        yearly_data = self._compute_yearly_data(cd, year)

        elements.extend(self._yearly_cover_page(cd, year, yearly_data))
        elements.append(PageBreak())
        if config.include_dasha:
            elements.extend(self._yearly_dasha_section(yearly_data))
            elements.append(PageBreak())
        if config.include_transits:
            elements.extend(self._yearly_transits_section(yearly_data))
            elements.append(PageBreak())
        if config.include_monthly:
            elements.extend(self._yearly_monthly_section(yearly_data))
            elements.append(PageBreak())
        if config.include_remedies:
            elements.extend(self._yearly_remedies_section(yearly_data))
            elements.append(PageBreak())
        elements.extend(self._yearly_summary_section(yearly_data))

        doc.build(elements)
        return buf.getvalue()

    def _compute_yearly_data(self, cd: dict, year: int) -> dict:
        """Compute all yearly prediction data for a chart and year."""
        from datetime import datetime, timezone
        from apps.dasha.service import calculate_vimsopaka, calculate_antardasha, get_current_dasha
        from apps.transit.service import _calculate_transit_positions, _calculate_aspect

        calculated = cd.get("calculated_data", {})
        planets = calculated.get("planets", [])

        # Get birth datetime
        birth_dt = datetime(
            cd.get("birth_year", 1990),
            cd.get("birth_month", 1),
            cd.get("birth_day", 1),
            cd.get("birth_hour", 0),
            cd.get("birth_minute", 0),
        )

        # Calculate Vimshottari dashas
        class ChartObj:
            pass
        chart_obj = ChartObj()
        chart_obj.birth_year = cd.get("birth_year", 1990)
        chart_obj.birth_month = cd.get("birth_month", 1)
        chart_obj.birth_day = cd.get("birth_day", 1)
        chart_obj.birth_hour = cd.get("birth_hour", 0)
        chart_obj.birth_minute = cd.get("birth_minute", 0)

        dashas = calculate_vimsopaka(chart_obj)

        # Find mahadasha for the year
        year_start = datetime(year, 1, 1)
        year_end = datetime(year, 12, 31)

        current_md = None
        for d in dashas:
            if d["start_date"] <= year_end and d["end_date"] >= year_start:
                current_md = d
                break

        # Calculate antardashas within the mahadasha
        antardashas = []
        if current_md:
            antardashas = calculate_antardasha(
                current_md["start_date"],
                current_md["duration_years"],
                current_md["planet"],
            )

        # Filter antardashas that fall within the year
        year_antardashas = [
            ad for ad in antardashas
            if ad["start_date"] <= year_end and ad["end_date"] >= year_start
        ]

        # Calculate transits for key dates in the year (monthly checkpoints)
        slow_planets = ["Saturn", "Jupiter", "Rahu", "Ketu"]
        natal_positions = {p.get("name", "").title(): p for p in planets}

        # Get transits at start of each month
        monthly_transits = []
        for month in range(1, 13):
            check_date = datetime(year, month, 15, tzinfo=timezone.utc)
            transit_positions = _calculate_transit_positions(check_date)
            monthly_transits.append({
                "month": month,
                "date": check_date,
                "transit_positions": transit_positions,
            })

        # Find significant transit events (slow planet sign changes, aspects)
        transit_events = self._find_transit_events(monthly_transits, natal_positions, year)

        return {
            "name": cd.get("name", "Native"),
            "year": year,
            "birth_dt": birth_dt,
            "current_mahadasha": current_md,
            "antardashas": year_antardashas,
            "natal_positions": natal_positions,
            "monthly_transits": monthly_transits,
            "transit_events": transit_events,
            "slow_planets": slow_planets,
        }

    def _find_transit_events(self, monthly_transits: list, natal_positions: dict, year: int) -> list:
        """Find significant transit events for the year."""
        from apps.transit.service import _calculate_aspect, _interpret_transit

        events = []
        slow_planets = ["Saturn", "Jupiter", "Rahu", "Ketu"]

        for i, mt in enumerate(monthly_transits):
            for planet in slow_planets:
                t_data = mt["transit_positions"].get(planet)
                if not t_data:
                    continue

                # Check for sign change (compare with previous month)
                if i > 0:
                    prev_data = monthly_transits[i-1]["transit_positions"].get(planet)
                    if prev_data and t_data["sign"] != prev_data["sign"]:
                        events.append({
                            "date": mt["date"],
                            "type": "sign_change",
                            "planet": planet,
                            "from_sign": prev_data["sign"],
                            "to_sign": t_data["sign"],
                            "description": f"{planet} enters {t_data['sign']}",
                        })

                # Check aspects to natal planets
                for n_name, n_data in natal_positions.items():
                    aspect = _calculate_aspect(t_data["longitude"], n_data.get("longitude", 0))
                    if aspect:
                        house = n_data.get("house")
                        events.append({
                            "date": mt["date"],
                            "type": "aspect",
                            "planet": planet,
                            "aspect": aspect,
                            "affected_planet": n_name,
                            "affected_house": house,
                            "description": _interpret_transit(planet, aspect, n_name),
                        })

        # Deduplicate events (keep first occurrence)
        seen = set()
        unique_events = []
        for e in events:
            key = (e["type"], e["planet"], e.get("affected_planet"), e.get("from_sign"))
            if key not in seen:
                seen.add(key)
                unique_events.append(e)

        return unique_events

    def _yearly_cover_page(self, cd: dict, year: int, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        name = cd.get("name", brand.t("yearly.cover.name", "Native"))
        birth_date = f"{cd.get('birth_day', '?')}/{cd.get('birth_month', '?')}/{cd.get('birth_year', '???')}"
        birth_time = f"{cd.get('birth_hour', 0):.0f}:{cd.get('birth_minute', 0):.0f}"

        elements: list[Any] = []

        # Push content down
        elements.append(Spacer(1, 2.5 * inch))

        # Branding
        elements.append(Paragraph(brand.company_name, styles["title"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(brand.t("yearly.cover.title", "Yearly Prediction {year}").format(year=year), styles["subtitle"]))

        # Accent line
        elements.append(Table(
            [[""]],
            colWidths=[CONTENT_WIDTH],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (0, 0), brand.accent),
                ("VALIGN", (0, 0), (0, 0), "TOP"),
                ("TOPPADDING", (0, 0), (0, 0), 1),
            ]),
        ))

        elements.append(Spacer(1, 30))

        # Name and year
        elements.append(Paragraph(f"<b>{name}</b>", styles["title"]))
        elements.append(Spacer(1, 16))

        # Current mahadasha display
        md = yearly_data.get("current_mahadasha")
        if md:
            md_text = f"<b>{brand.t('yearly.cover.mahadasha', 'Mahadasha')}:</b> {md['planet']} ({_date_str(md['start_date'])} – {_date_str(md['end_date'])})"
            elements.append(Paragraph(md_text, ParagraphStyle("md_info", parent=styles["body"], fontSize=14, alignment=1, textColor=brand.score_gold)))
            elements.append(Spacer(1, 8))

        elements.append(Spacer(1, 24))

        # Birth details
        details = [
            (brand.t("cover.date_of_birth", "Date of Birth"), birth_date),
            (brand.t("cover.time", "Time"), birth_time),
            (brand.t("cover.timezone", "Timezone"), cd.get("timezone", "")),
            (brand.t("yearly.cover.year", "Year of Prediction"), str(year)),
        ]
        detail_data = [[Paragraph(f"<b>{lbl}</b>", styles["cell"]), Paragraph(str(val), styles["cell"])] for lbl, val in details]
        tbl = Table(detail_data, colWidths=[150, CONTENT_WIDTH - 150])
        tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, brand.light_gray),
            ("FONTNAME", (0, 0), (0, -1), brand.font_bold),
        ]))
        elements.append(tbl)

        elements.append(Spacer(1, 24))
        generated_text = brand.t("cover.generated_on", "Generated on {date}").format(
            date=date.today().strftime('%d %B %Y')
        )
        elements.append(Paragraph(f"<i>{generated_text}</i>", styles["small"]))
        return elements

    def _yearly_dasha_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.dasha.section_title", "Vimshottari Dasha — Year Overview").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        md = yearly_data.get("current_mahadasha")
        if not md:
            elements.append(Paragraph(brand.t("yearly.dasha.no_data", "Dasha data not available for this year."), styles["body"]))
            return elements

        elements.append(Paragraph(
            f"<b>{brand.t('yearly.dasha.mahadasha', 'Current Mahadasha')}: {md['planet']}</b> "
            f"({_date_str(md['start_date'])} – {_date_str(md['end_date'])})",
            styles["body"],
        ))
        elements.append(Spacer(1, 8))

        # Mahadasha planet meaning
        planet_meanings = {
            "Sun": "Authority, leadership, father, government, health, vitality.",
            "Moon": "Emotions, mother, home, public image, mind, comfort.",
            "Mars": "Energy, courage, siblings, property, competition, surgery.",
            "Rahu": "Ambition, foreign connections, sudden changes, technology, desires.",
            "Jupiter": "Wisdom, wealth, children, guru, spirituality, expansion.",
            "Saturn": "Discipline, career, longevity, delays, hard work, karma.",
            "Mercury": "Communication, intellect, business, siblings, education.",
            "Venus": "Relationships, luxury, arts, marriage, vehicles, creativity.",
            "Ketu": "Spirituality, detachment, past karma, research, mysticism.",
        }
        meaning = planet_meanings.get(md["planet"], "")
        if meaning:
            elements.append(Paragraph(f"<i>{brand.t('yearly.dasha.theme', 'Theme')}:</i> {meaning}", styles["small"]))
            elements.append(Spacer(1, 12))

        # Antardasha table
        antardashas = yearly_data.get("antardashas", [])
        if antardashas:
            elements.append(Paragraph(brand.t("yearly.dasha.antardasha_during_year", "Antardasha (Sub-periods) During This Year:"), styles["body"]))
            elements.append(Spacer(1, 4))

            headers = brand.t_list("yearly.dasha.table_headers", ["Sub Lord", "Start Date", "End Date", "Duration (months)"])
            rows: list[list[str]] = [headers]
            for ad in antardashas:
                duration_months = round(ad["duration_years"] * 12, 1)
                rows.append([
                    ad["planet"].title(),
                    _date_str(ad["start_date"]),
                    _date_str(ad["end_date"]),
                    str(duration_months),
                ])

            elements.append(_data_table(rows, styles, brand))
            elements.append(Spacer(1, 12))

            # Brief interpretation
            elements.append(Paragraph(
                brand.t("yearly.dasha.antardasha_interpretation", "<b>Key Focus Areas by Antardasha:</b> Each sub-period brings the combined influence of the mahadasha lord and antardasha lord. The houses they rule and occupy in your birth chart indicate the life areas most activated."),
                styles["small"],
            ))
        else:
            elements.append(Paragraph(brand.t("yearly.dasha.no_antardasha_changes", "No antardasha changes during this year."), styles["body"]))

        return elements

    def _yearly_transits_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.transits.section_title", "Major Planetary Transits in {year}").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        events = yearly_data.get("transit_events", [])
        if not events:
            elements.append(Paragraph(brand.t("yearly.transits.no_data", "No major transit events for this year."), styles["body"]))
            return elements

        # Group by type
        sign_changes = [e for e in events if e["type"] == "sign_change"]
        aspects = [e for e in events if e["type"] == "aspect"]

        if sign_changes:
            elements.append(Paragraph(f"<b>{brand.t('yearly.transits.sign_changes_title', 'Slow Planet Sign Changes:')}</b>", styles["body"]))
            elements.append(Spacer(1, 4))

            headers = ["Date", "Planet", "From", "To", "Significance"]
            rows: list[list[str]] = [headers]
            for e in sign_changes:
                rows.append([
                    _date_str(e["date"]),
                    e["planet"],
                    e["from_sign"],
                    e["to_sign"],
                    f"{e['planet']} {brand.t('yearly.transits.shifts_focus', 'shifts focus to')} {e['to_sign']} {brand.t('yearly.transits.themes', 'themes')}",
                ])
            elements.append(_data_table(rows, styles, brand))
            elements.append(Spacer(1, 12))

        # Key aspects (limit to most significant)
        if aspects:
            elements.append(Paragraph(f"<b>{brand.t('yearly.transits.significant_aspects', 'Significant Aspects:')}</b>", styles["body"]))
            elements.append(Spacer(1, 4))

            # Prioritize: conjunction, opposition, square, trine, sextile
            aspect_priority = {"conjunction": 5, "opposition": 4, "square": 3, "trine": 2, "sextile": 1}
            aspects.sort(key=lambda x: aspect_priority.get(x["aspect"], 0), reverse=True)

            headers = ["Date", "Transiting", "Aspect", "Natal Planet", "House", "Interpretation"]
            rows: list[list[str]] = [headers]
            for e in aspects[:15]:  # Limit to top 15
                rows.append([
                    _date_str(e["date"]),
                    e["planet"],
                    e["aspect"].capitalize(),
                    e["affected_planet"],
                    str(e.get("affected_house", "–")),
                    e["description"][:80] + "..." if len(e["description"]) > 80 else e["description"],
                ])
            elements.append(_data_table(rows, styles, brand))
            elements.append(Spacer(1, 12))

        # Explanation
        elements.append(Paragraph(
            brand.t("yearly.transits.interpretation", "<b>How to Read Transits:</b> Slow planets (Saturn, Jupiter, Rahu, Ketu) define the major themes of the year. Their sign changes mark shifts in long-term focus areas. Aspects to natal planets trigger events related to the houses and planets involved. Conjunctions intensify, squares challenge, trines support, oppositions require balance."),
            styles["small"],
        ))
        return elements

    def _yearly_monthly_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.monthly.section_title", "Monthly Highlights for {year}").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        monthly = yearly_data.get("monthly_transits", [])
        events = yearly_data.get("transit_events", [])

        month_names = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ]

        for i, mt in enumerate(monthly):
            month_name = month_names[i]
            month_events = [e for e in events if e["date"].month == mt["date"].month]

            elements.append(Paragraph(f"<b>{month_name}</b>", styles["body"]))
            elements.append(Spacer(1, 2))

            # Key planetary positions
            t_pos = mt["transit_positions"]
            slow_planets = yearly_data.get("slow_planets", ["Saturn", "Jupiter", "Rahu", "Ketu"])
            pos_text = ", ".join([f"{p}: {t_pos.get(p, {}).get('sign', '?')}" for p in slow_planets if p in t_pos])
            elements.append(Paragraph(f"<i>{brand.t('yearly.monthly.slow_planets', 'Slow planets')}: {pos_text}</i>", styles["small"]))

            if month_events:
                for e in month_events[:3]:  # Limit to 3 events per month
                    if e["type"] == "sign_change":
                        elements.append(Paragraph(
                            f"• {e['planet']} {brand.t('yearly.transits.sign_change', 'enters')} {e['to_sign']} — {brand.t('yearly.monthly.new_themes', 'new themes emerge')}",
                            styles["body"],
                        ))
                    else:
                        elements.append(Paragraph(
                            f"• {e['planet']} {e['aspect']} {brand.t('yearly.transits.natal', 'natal')} {e['affected_planet']} ({brand.t('common.house', 'House')} {e.get('affected_house', '?')})",
                            styles["body"],
                        ))
            else:
                elements.append(Paragraph(f"• {brand.t('yearly.monthly.steady', 'Steady period — continue ongoing efforts')}", styles["body"]))

            elements.append(Spacer(1, 6))

        return elements

    def _yearly_remedies_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.remedies.section_title", "Suggested Remedies for {year}").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        md = yearly_data.get("current_mahadasha")
        events = yearly_data.get("transit_events", [])

        # General remedies based on mahadasha
        dasha_remedies = {
            "Sun": [
                "Offer water to the Sun at sunrise (Surya Arghya)",
                "Chant Gayatri Mantra or Aditya Hridayam",
                "Wear ruby (if recommended by astrologer)",
                "Respect father/father figures, serve government/authority",
            ],
            "Moon": [
                "Drink water from silver vessel, wear white on Mondays",
                "Chant Chandra Mantra: 'Om Som Somaya Namah'",
                "Wear pearl (if recommended)",
                "Care for mother, maintain emotional balance, avoid stress",
            ],
            "Mars": [
                "Chant Hanuman Chalisa or Mangal Mantra: 'Om Ang Angarakaya Namah'",
                "Exercise regularly, channel energy into sports/martial arts",
                "Wear red coral (if recommended)",
                "Donate red lentils, help siblings, avoid arguments",
            ],
            "Rahu": [
                "Chant Rahu Mantra: 'Om Raam Rahave Namah' (especially Saturday)",
                "Wear hessonite/gomed (if recommended)",
                "Donate blue/black items, help marginalized communities",
                "Avoid shortcuts, be ethical in ambitions, practice meditation",
            ],
            "Jupiter": [
                "Chant Guru Mantra: 'Om Brim Brihaspataye Namah' (Thursday)",
                "Wear yellow sapphire (if recommended)",
                "Study scriptures, teach/share knowledge, respect teachers",
                "Donate yellow items, turmeric, gold, help children/education",
            ],
            "Saturn": [
                "Chant Shani Mantra: 'Om Sham Shanicharaya Namah' (Saturday)",
                "Wear blue sapphire (if recommended, with caution)",
                "Serve elderly, disabled, do charity, maintain discipline",
                "Donate black sesame, iron, oil; practice patience and humility",
            ],
            "Mercury": [
                "Chant Budh Mantra: 'Om Bum Budhaya Namah' (Wednesday)",
                "Wear emerald (if recommended)",
                "Improve communication, learn new skills, write/journal",
                "Donate green items, help students, care for siblings",
            ],
            "Venus": [
                "Chant Shukra Mantra: 'Om Shum Shukraya Namah' (Friday)",
                "Wear diamond/white sapphire (if recommended)",
                "Cultivate arts, maintain relationships, practice gratitude",
                "Donate white items, rice, sweets; appreciate beauty",
            ],
            "Ketu": [
                "Chant Ketu Mantra: 'Om Kem Ketave Namah' (Tuesday/Saturday)",
                "Wear cat's eye (if recommended)",
                "Practice meditation, yoga, study spirituality, let go",
                "Donate multi-colored items, help spiritual causes, serve animals",
            ],
        }

        remedies = dasha_remedies.get(md["planet"] if md else "", [
            "Follow general daily spiritual practice (meditation, prayer)",
            "Maintain ethical conduct and help others",
            "Consult a qualified astrologer for personalized remedies",
        ])

        elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.mahadasha_remedies', 'Mahadasha Remedies ({planet})').format(planet=md['planet'] if md else 'Unknown')}</b>", styles["body"]))
        elements.append(Spacer(1, 4))
        for r in remedies:
            elements.append(Paragraph(f"• {r}", styles["body"]))
        elements.append(Spacer(1, 12))

        # Transit-specific advice
        saturn_events = [e for e in events if e["planet"] == "Saturn" and e["type"] == "aspect"]
        jupiter_events = [e for e in events if e["planet"] == "Jupiter" and e["type"] == "aspect"]
        rahu_ketu_events = [e for e in events if e["planet"] in ("Rahu", "Ketu")]

        if saturn_events:
            elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.saturn_guidance', 'Saturn Transit Guidance:')}</b>", styles["body"]))
            elements.append(Paragraph(
                brand.t("yearly.remedies.saturn_text", "Saturn aspects bring lessons, delays, and the need for disciplined effort. Focus on long-term planning, fulfill responsibilities, and avoid shortcuts. This is a time for building solid foundations."),
                styles["small"],
            ))
            elements.append(Spacer(1, 8))

        if jupiter_events:
            elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.jupiter_guidance', 'Jupiter Transit Guidance:')}</b>", styles["body"]))
            elements.append(Paragraph(
                brand.t("yearly.remedies.jupiter_text", "Jupiter aspects bring opportunities, expansion, and wisdom. Be open to learning, teaching, and new experiences. Financial growth possible through ethical means."),
                styles["small"],
            ))
            elements.append(Spacer(1, 8))

        if rahu_ketu_events:
            elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.rahu_ketu_guidance', 'Rahu/Ketu Transit Guidance:')}</b>", styles["body"]))
            elements.append(Paragraph(
                brand.t("yearly.remedies.rahu_ketu_text", "Rahu brings sudden changes, ambitions, and foreign connections. Ketu brings spiritual insights, detachment, and past karma resolution. Stay grounded, avoid impulsive decisions, and embrace inner growth."),
                styles["small"],
            ))
            elements.append(Spacer(1, 8))

        elements.append(Paragraph(
            brand.t("yearly.remedies.disclaimer", "<i>Disclaimer: These are general Vedic astrology guidelines. Individual results vary based on full birth chart analysis. Consult a qualified astrologer before starting any remedy (gemstones, mantras, etc.).</i>"),
            styles["small"],
        ))
        return elements

    def _yearly_summary_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.summary.section_title", "Year Summary & Outlook"), styles["section"]),
            Spacer(1, 8),
        ]

        name = yearly_data.get("name", brand.t("yearly.cover.name", "Native"))
        year = yearly_data.get("year", 2024)
        md = yearly_data.get("current_mahadasha")
        events = yearly_data.get("transit_events", [])

        elements.append(Paragraph(
            brand.t("yearly.summary.opening", "{name}, the year {year} is shaped primarily by the {mahadasha_planet} Mahadasha and the transits of slow-moving planets.").format(
                name=name,
                year=year,
                mahadasha_planet=f"<b>{md['planet'] if md else brand.t('common.not_available', 'Unknown')}</b>"
            ),
            styles["body"],
        ))
        elements.append(Spacer(1, 12))

        # Key themes
        themes = []
        if md:
            theme_map = {
                "Sun": brand.t("yearly.summary.themes.sun", "Leadership, recognition, health, authority"),
                "Moon": brand.t("yearly.summary.themes.moon", "Emotions, home, mother, public connection"),
                "Mars": brand.t("yearly.summary.themes.mars", "Action, courage, property, siblings"),
                "Rahu": brand.t("yearly.summary.themes.rahu", "Ambition, innovation, foreign links, desires"),
                "Jupiter": brand.t("yearly.summary.themes.jupiter", "Growth, wisdom, wealth, children, spirituality"),
                "Saturn": brand.t("yearly.summary.themes.saturn", "Discipline, career, karma, longevity, structure"),
                "Mercury": brand.t("yearly.summary.themes.mercury", "Communication, intellect, business, education"),
                "Venus": brand.t("yearly.summary.themes.venus", "Relationships, creativity, luxury, marriage"),
                "Ketu": brand.t("yearly.summary.themes.ketu", "Spirituality, detachment, research, liberation"),
            }
            themes.append(theme_map.get(md["planet"], brand.t("yearly.summary.themes.general", "General transformation")))

        # Transit themes
        transit_planets = set(e["planet"] for e in events if e["type"] == "sign_change")
        if "Saturn" in transit_planets:
            themes.append(brand.t("yearly.summary.transit_saturn", "Saturn sign change — structural shifts in life"))
        if "Jupiter" in transit_planets:
            themes.append(brand.t("yearly.summary.transit_jupiter", "Jupiter sign change — new growth opportunities"))
        if "Rahu" in transit_planets or "Ketu" in transit_planets:
            themes.append(brand.t("yearly.summary.transit_rahu_ketu", "Rahu/Ketu axis shift — karmic redirection"))

        if themes:
            elements.append(Paragraph(f"<b>{brand.t('yearly.summary.key_themes', 'Key Themes:')}</b>", styles["body"]))
            for t in themes:
                elements.append(Paragraph(f"• {t}", styles["body"]))
            elements.append(Spacer(1, 12))

        # Advice
        elements.append(Paragraph(f"<b>{brand.t('yearly.summary.advice_title', 'Advice for the Year:')}</b>", styles["body"]))
        elements.append(Paragraph(
            brand.t("yearly.summary.advice_text", "Align your actions with the planetary themes. When Saturn demands discipline, build foundations. When Jupiter expands, learn and grow. When Rahu disrupts, innovate consciously. When Ketu detaches, seek inner truth. Use remedies as support, not substitutes for right action."),
            styles["body"],
        ))
        elements.append(Spacer(1, 12))

        elements.append(Paragraph(
            brand.t("yearly.summary.closing", "May this year bring you growth, prosperity, and spiritual fulfillment."),
            styles["body"],
        ))
        elements.append(Spacer(1, 16))
        footer_text = brand.t("summary.footer", "— Generated by {brand} • {date}").format(
            brand=brand.company_name,
            date=date.today().strftime('%d %B %Y')
        )
        elements.append(Paragraph(f"<i>{footer_text}</i>", styles["footer"]))
        return elements

    # ════════════════════════════════════════════════════════════════════════
    # KUNDALI MATCHING REPORT METHODS
    # ════════════════════════════════════════════════════════════════════════

    def _match_cover_page(self, cd1: dict, cd2: dict, match: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        name1 = cd1.get("name", brand.t("match.cover.partner_1", "Person 1"))
        name2 = cd2.get("name", brand.t("match.cover.partner_2", "Person 2"))
        total_score = match.get("total_score", 0)
        assessment = match.get("assessment", "Unknown")

        elements: list[Any] = []

        # Push content down with spacers
        elements.append(Spacer(1, 2.5 * inch))

        # Branding
        elements.append(Paragraph(brand.company_name, styles["title"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(brand.t("match.cover.title", "Kundali Matching Report"), styles["subtitle"]))

        # Accent line
        elements.append(Table(
            [[""]],
            colWidths=[CONTENT_WIDTH],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (0, 0), brand.accent),
                ("VALIGN", (0, 0), (0, 0), "TOP"),
                ("TOPPADDING", (0, 0), (0, 0), 1),
            ]),
        ))

        elements.append(Spacer(1, 30))

        # Names and score
        elements.append(Paragraph(f"<b>{name1}</b>  ❤  <b>{name2}</b>", styles["title"]))
        elements.append(Spacer(1, 16))

        # Score display
        score_color = brand.score_gold if total_score >= 24 else (brand.score_accent if total_score >= 18 else brand.score_red)
        score_style = ParagraphStyle(
            "score_large", parent=styles["title"], fontSize=36, textColor=score_color, alignment=1
        )
        elements.append(Paragraph(f"<b>{total_score:.1f} / 36</b>", score_style))
        elements.append(Spacer(1, 8))

        assessment_style = ParagraphStyle(
            "assessment", parent=styles["body"], fontSize=16, textColor=score_color, alignment=1, fontName=brand.font_bold
        )
        elements.append(Paragraph(f"<b>{assessment}</b>", assessment_style))

        elements.append(Spacer(1, 24))

        # Compatibility percentage
        pct = match.get("percentage", 0)
        elements.append(Paragraph(f"<b>{brand.t('match.cover.compatibility', 'Compatibility')}: {pct:.1f}%</b>", ParagraphStyle(
            "pct", parent=styles["body"], fontSize=14, alignment=1, textColor=brand.subtitle_gray
        )))

        elements.append(Spacer(1, 36))

        # Birth details summary
        details1 = [
            (brand.t("match.cover.name", "Name"), name1),
            (brand.t("match.cover.date_of_birth", "Date"), f"{cd1.get('birth_day', '?')}/{cd1.get('birth_month', '?')}/{cd1.get('birth_year', '???')}"),
            (brand.t("match.cover.time", "Time"), f"{cd1.get('birth_hour', 0):.0f}:{cd1.get('birth_minute', 0):.0f}"),
            (brand.t("match.cover.timezone", "Timezone"), cd1.get("timezone", "")),
            (brand.t("match.cover.moon_sign", "Moon Sign"), match.get("person1", {}).get("moon_sign", "").capitalize()),
            (brand.t("match.cover.moon_nakshatra", "Nakshatra"), match.get("person1", {}).get("nakshatra", "").replace("_", " ").title()),
        ]
        details2 = [
            (brand.t("match.cover.name", "Name"), name2),
            (brand.t("match.cover.date_of_birth", "Date"), f"{cd2.get('birth_day', '?')}/{cd2.get('birth_month', '?')}/{cd2.get('birth_year', '???')}"),
            (brand.t("match.cover.time", "Time"), f"{cd2.get('birth_hour', 0):.0f}:{cd2.get('birth_minute', 0):.0f}"),
            (brand.t("match.cover.timezone", "Timezone"), cd2.get("timezone", "")),
            (brand.t("match.cover.moon_sign", "Moon Sign"), match.get("person2", {}).get("moon_sign", "").capitalize()),
            (brand.t("match.cover.moon_nakshatra", "Nakshatra"), match.get("person2", {}).get("nakshatra", "").replace("_", " ").title()),
        ]

        # Create two-column table for birth details
        detail_data = [[brand.t("match.cover.partner_1", "Partner 1"), "", brand.t("match.cover.partner_2", "Partner 2"), ""]]
        for (l1, v1), (l2, v2) in zip(details1, details2):
            detail_data.append([Paragraph(f"<b>{l1}</b>", styles["cell"]), Paragraph(str(v1), styles["cell"]),
                                Paragraph(f"<b>{l2}</b>", styles["cell"]), Paragraph(str(v2), styles["cell"])])

        tbl = Table(detail_data, colWidths=[120, CONTENT_WIDTH/2 - 120, 120, CONTENT_WIDTH/2 - 120])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), brand.navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), brand.white),
            ("FONTNAME", (0, 0), (-1, 0), brand.font_bold),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, brand.light_gray),
            ("FONTNAME", (0, 0), (0, -1), brand.font_bold),
            ("FONTNAME", (2, 0), (2, -1), brand.font_bold),
        ]))
        elements.append(tbl)

        elements.append(Spacer(1, 24))
        elements.append(Paragraph(
            f"<i>Generated on {date.today().strftime('%d %B %Y')}</i>",
            styles["small"],
        ))
        return elements

    def _ashtakoot_table(self, match: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("match.ashtakoot.section_title", "Ashtakoot Gunam Milan — 8-Fold Compatibility"), styles["section"]),
            Spacer(1, 8),
        ]

        ashtakoot = match.get("ashtakoot", {})
        criteria_order = [
            ("moola_nakshatra", brand.t("match.ashtakoot.koota_names.varna", "Varna (Spiritual Compatibility)")),
            ("gana", brand.t("match.ashtakoot.koota_names.vashya", "Vashya (Mutual Attraction)")),
            ("bhakoot", brand.t("match.ashtakoot.koota_names.tara", "Tara (Birth Star Compatibility)")),
            ("nadi", brand.t("match.ashtakoot.koota_names.yoni", "Yoni (Sexual Compatibility)")),
            ("graha", brand.t("match.ashtakoot.koota_names.graha_maitri", "Graha Maitri (Planetary Friendship)")),
            ("yogi_dina", brand.t("match.ashtakoot.koota_names.gana", "Gana (Temperament Compatibility)")),
            ("rashi", brand.t("match.ashtakoot.koota_names.bhakoot", "Bhakoot (Health & Longevity)")),
        ]

        headers = brand.t_list("match.ashtakoot.table_headers", ["Criterion", "Description", "Score", "Max"])
        rows: list[list[str]] = [headers]
        for key, label in criteria_order:
            crit = ashtakoot.get(key, {})
            score = crit.get("score", 0)
            max_score = crit.get("max", 0)
            desc = crit.get("description", "")
            rows.append([label, desc, str(score), str(max_score)])

        # Total row
        total = match.get("total_score", 0)
        max_total = match.get("max_score", 36)
        rows.append(["<b>TOTAL</b>", "", f"<b>{total:.1f}</b>", f"<b>{max_total}</b>"])

        # Build table with custom styling for total row
        styled = [[Paragraph(str(c), styles["header_cell"]) for c in rows[0]]] + [
            [Paragraph(str(c), styles["cell"]) for c in row] for row in rows[1:-1]
        ]
        # Add total row with bold styling
        total_row = [Paragraph(str(c), ParagraphStyle("total_cell", parent=styles["cell"], fontName=brand.font_bold)) for c in rows[-1]]
        styled.append(total_row)

        tbl = Table(styled, colWidths=[160, CONTENT_WIDTH - 260, 50, 50])
        # Get base style commands and add total row highlighting
        base_style = _make_table_style_header(brand)
        style_cmds = list(base_style._cmds) if hasattr(base_style, '_cmds') else []
        style_cmds += [
            ("BACKGROUND", (0, -1), (-1, -1), brand.score_gold),
            ("TEXTCOLOR", (0, -1), (-1, -1), brand.navy),
        ]
        tbl.setStyle(TableStyle(style_cmds))
        elements.append(tbl)

        elements.append(Spacer(1, 12))

        # Brief explanation
        elements.append(Paragraph(
            brand.t("match.ashtakoot.interpretation", "<b>Interpretation:</b> Each of the 8 criteria (koots) evaluates a different dimension of compatibility. The maximum possible score is 36 points. Scores above 24 indicate good compatibility; scores above 30 indicate excellent compatibility."),
            styles["small"],
        ))
        return elements

    def _nakshatra_details(self, match: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("match.nakshatra.section_title", "Nakshatra & Planetary Details"), styles["section"]),
            Spacer(1, 8),
        ]

        p1 = match.get("person1", {})
        p2 = match.get("person2", {})

        headers = brand.t_list("match.nakshatra.table_headers", ["Attribute", "Partner 1", "Partner 2"])
        rows: list[list[str]] = [headers]
        rows.append([brand.t("match.nakshatra.moon_longitude", "Moon Longitude"), f"{p1.get('moon_longitude', 0):.2f}°", f"{p2.get('moon_longitude', 0):.2f}°"])
        rows.append([brand.t("match.nakshatra.moon_sign", "Moon Sign (Rashi)"), p1.get("moon_sign", "").capitalize(), p2.get("moon_sign", "").capitalize()])
        rows.append([brand.t("match.nakshatra.nakshatra", "Nakshatra"), p1.get("nakshatra", "").replace("_", " ").title(), p2.get("nakshatra", "").replace("_", " ").title()])
        rows.append([brand.t("match.nakshatra.nakshatra_index", "Nakshatra Index"), str(p1.get("nakshatra_index", "")), str(p2.get("nakshatra_index", ""))])
        rows.append([brand.t("match.nakshatra.gana", "Gana"), p1.get("gana", ""), p2.get("gana", "")])
        rows.append([brand.t("match.nakshatra.nadi", "Nadi"), p1.get("nadi", ""), p2.get("nadi", "")])
        rows.append([brand.t("match.nakshatra.paaka", "Paaka"), p1.get("paaka", ""), p2.get("paaka", "")])

        elements.append(_data_table(rows, styles, brand))
        elements.append(Spacer(1, 12))

        # Gana explanation
        elements.append(Paragraph(
            brand.t("match.nakshatra.gana_explanation", "<b>Gana:</b> Represents temperament — Brahma (creative/spiritual), Kshatra (warrior/active), Vishna (preserver/practical), Auspicious (universally compatible). Same gana = best compatibility."),
            styles["small"],
        ))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(
            brand.t("match.nakshatra.nadi_explanation", "<b>Nadi:</b> Represents constitutional type — Adhima (Vata/air), Jyeshtha (Pitta/fire), Madhyama (Kapha/water). Same nadi = 0 points (health concerns for offspring). Different nadi = 8 points."),
            styles["small"],
        ))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(
            brand.t("match.nakshatra.bhakoot_explanation", "<b>Bhakoot:</b> Based on nakshatra distance. Distances 1, 6, 8 are inauspicious (0 points); others are favorable (7 points). Affects family welfare and prosperity."),
            styles["small"],
        ))
        return elements

    def _manglik_section(self, match: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("match.manglik.section_title", "Manglik Dosha Analysis"), styles["section"]),
            Spacer(1, 8),
        ]

        manglik1 = match.get("manglik_1", {})
        manglik2 = match.get("manglik_2", {})

        def manglik_text(manglik: dict) -> str:
            if manglik.get("has_manglik_dosha"):
                houses = manglik.get("houses", [])
                return f"<b>{brand.t('common.yes', 'Yes')}</b> — {brand.t('match.manglik.mars_in_houses', 'Mars in house(s)')}: {', '.join(str(h) for h in houses)}"
            return f"<b>{brand.t('common.no', 'No')}</b> — {brand.t('match.manglik.not_in_houses', 'Mars not in manglik houses (1, 2, 4, 7, 8, 12)')}"

        headers = brand.t_list("match.manglik.table_headers", ["Attribute", "Partner 1", "Partner 2"])
        rows: list[list[str]] = [headers]
        rows.append([brand.t("match.manglik.has_dosha", "Manglik Dosha"), manglik_text(manglik1), manglik_text(manglik2)])
        rows.append([brand.t("match.manglik.affected_houses", "Affected Houses"), str(manglik1.get("houses", [])), str(manglik2.get("houses", []))])

        elements.append(_data_table(rows, styles, brand))
        elements.append(Spacer(1, 12))

        # Interpretation
        m1 = manglik1.get("has_manglik_dosha", False)
        m2 = manglik2.get("has_manglik_dosha", False)

        if m1 and m2:
            interp = brand.t("match.manglik.both", "<b>Both partners have Manglik Dosha.</b> This is considered favorable as the dosha cancels out. The couple can proceed without Manglik-related concerns.")
        elif m1 or m2:
            interp = brand.t("match.manglik.one", "<b>One partner has Manglik Dosha.</b> Traditional astrology suggests remedies or matching with another Manglik. Consult an astrologer for personalized guidance on remedies (e.g., Kumbh Vivah, specific pujas).")
        else:
            interp = brand.t("match.manglik.none", "<b>Neither partner has Manglik Dosha.</b> No Manglik-related concerns for this match.")

        elements.append(Paragraph(interp, styles["body"]))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(
            brand.t("match.manglik.note", "<i>Note: Manglik Dosha is determined by Mars placement in houses 1, 2, 4, 7, 8, 12 from the Ascendant. Its effects vary by chart; a full analysis by a qualified astrologer is recommended.</i>"),
            styles["small"],
        ))
        return elements

    def _match_summary(self, match: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("match.summary.section_title", "Summary & Recommendations"), styles["section"]),
            Spacer(1, 8),
        ]

        total = match.get("total_score", 0)
        level = match.get("level", match.get("compatibility_level", ""))
        recommendations = match.get("recommendations", [])

        elements.append(Paragraph(
            brand.t("match.summary.overall", "Based on the Ashtakoot Gunam Milan analysis, this match scores <b>{total:.1f}/36</b> ({percentage:.1f}%) — <b>{level}</b> compatibility.").format(
                total=total,
                percentage=match.get('percentage', 0),
                level=level
            ),
            styles["body"],
        ))
        elements.append(Spacer(1, 12))

        if recommendations:
            elements.append(Paragraph(f"<b>{brand.t('match.summary.recommendations', 'Key Recommendations:')}</b>", styles["body"]))
            elements.append(Spacer(1, 4))
            for i, rec in enumerate(recommendations, 1):
                elements.append(Paragraph(f"{i}. {rec}", styles["body"]))
            elements.append(Spacer(1, 12))

        # Add strengths and challenges
        ashtakoot = match.get("ashtakoot", {})
        strengths = []
        challenges = []
        for key, crit in ashtakoot.items():
            if key in ("rashivarg",):
                continue
            score = crit.get("score", 0)
            max_score = crit.get("max", 1)
            name = crit.get("description", key)
            if max_score > 0 and score / max_score >= 0.75:
                strengths.append(name)
            elif max_score > 0 and score == 0:
                challenges.append(name)

        if strengths:
            elements.append(Paragraph(f"<b>{brand.t('match.summary.strengths', 'Strengths:')}</b>", styles["body"]))
            for s in strengths:
                elements.append(Paragraph(f"• {s} — {brand.t('match.summary.strong_alignment', 'Strong alignment')}", styles["body"]))
            elements.append(Spacer(1, 8))

        if challenges:
            elements.append(Paragraph(f"<b>{brand.t('match.summary.challenges', 'Areas Needing Attention:')}</b>", styles["body"]))
            for c in challenges:
                elements.append(Paragraph(f"• {c} — {brand.t('match.summary.requires_effort', 'Requires conscious effort')}", styles["body"]))
            elements.append(Spacer(1, 8))

        elements.append(Paragraph(
            brand.t("summary.disclaimer", "Remember: Vedic astrology provides guidance, not determinism. Your free will and actions shape your destiny."),
            styles["small"],
        ))
        elements.append(Spacer(1, 16))
        footer_text = brand.t("summary.footer", "— Generated by {brand} • {date}").format(
            brand=brand.company_name,
            date=date.today().strftime('%d %B %Y')
        )
        elements.append(Paragraph(f"<i>{footer_text}</i>", styles["footer"]))
        return elements

    # ════════════════════════════════════════════════════════════════════════
    # YEARLY PREDICTION REPORT METHODS
    # ════════════════════════════════════════════════════════════════════════

    def generate_yearly(self, config: YearlyPredictionConfig) -> bytes:
        """Build a Yearly Prediction PDF report and return raw bytes."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_MARGIN,
            rightMargin=RIGHT_MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=f"Yearly Prediction {config.year}",
            author="Luck",
        )

        elements: list[Any] = []
        cd = config.chart_data
        year = config.year

        # Calculate yearly data
        yearly_data = self._compute_yearly_data(cd, year)

        elements.extend(self._yearly_cover_page(cd, year, yearly_data))
        elements.append(PageBreak())
        if config.include_dasha:
            elements.extend(self._yearly_dasha_section(yearly_data))
            elements.append(PageBreak())
        if config.include_transits:
            elements.extend(self._yearly_transits_section(yearly_data))
            elements.append(PageBreak())
        if config.include_monthly:
            elements.extend(self._yearly_monthly_section(yearly_data))
            elements.append(PageBreak())
        if config.include_remedies:
            elements.extend(self._yearly_remedies_section(yearly_data))
            elements.append(PageBreak())
        elements.extend(self._yearly_summary_section(yearly_data))

        doc.build(elements)
        return buf.getvalue()

    def _compute_yearly_data(self, cd: dict, year: int) -> dict:
        """Compute all yearly prediction data for a chart and year."""
        from datetime import datetime, timezone
        from apps.dasha.service import calculate_vimsopaka, calculate_antardasha, get_current_dasha
        from apps.transit.service import _calculate_transit_positions, _calculate_aspect

        calculated = cd.get("calculated_data", {})
        planets = calculated.get("planets", [])

        # Get birth datetime
        birth_dt = datetime(
            cd.get("birth_year", 1990),
            cd.get("birth_month", 1),
            cd.get("birth_day", 1),
            cd.get("birth_hour", 0),
            cd.get("birth_minute", 0),
        )

        # Calculate Vimshottari dashas
        class ChartObj:
            pass
        chart_obj = ChartObj()
        chart_obj.birth_year = cd.get("birth_year", 1990)
        chart_obj.birth_month = cd.get("birth_month", 1)
        chart_obj.birth_day = cd.get("birth_day", 1)
        chart_obj.birth_hour = cd.get("birth_hour", 0)
        chart_obj.birth_minute = cd.get("birth_minute", 0)

        dashas = calculate_vimsopaka(chart_obj)

        # Find mahadasha for the year
        year_start = datetime(year, 1, 1)
        year_end = datetime(year, 12, 31)

        current_md = None
        for d in dashas:
            if d["start_date"] <= year_end and d["end_date"] >= year_start:
                current_md = d
                break

        # Calculate antardashas within the mahadasha
        antardashas = []
        if current_md:
            antardashas = calculate_antardasha(
                current_md["start_date"],
                current_md["duration_years"],
                current_md["planet"],
            )

        # Filter antardashas that fall within the year
        year_antardashas = [
            ad for ad in antardashas
            if ad["start_date"] <= year_end and ad["end_date"] >= year_start
        ]

        # Calculate transits for key dates in the year (monthly checkpoints)
        slow_planets = ["Saturn", "Jupiter", "Rahu", "Ketu"]
        natal_positions = {p.get("name", "").title(): p for p in planets}

        # Get transits at start of each month
        monthly_transits = []
        for month in range(1, 13):
            check_date = datetime(year, month, 15, tzinfo=timezone.utc)
            transit_positions = _calculate_transit_positions(check_date)
            monthly_transits.append({
                "month": month,
                "date": check_date,
                "transit_positions": transit_positions,
            })

        # Find significant transit events (slow planet sign changes, aspects)
        transit_events = self._find_transit_events(monthly_transits, natal_positions, year)

        return {
            "name": cd.get("name", "Native"),
            "year": year,
            "birth_dt": birth_dt,
            "current_mahadasha": current_md,
            "antardashas": year_antardashas,
            "natal_positions": natal_positions,
            "monthly_transits": monthly_transits,
            "transit_events": transit_events,
            "slow_planets": slow_planets,
        }

    def _find_transit_events(self, monthly_transits: list, natal_positions: dict, year: int) -> list:
        """Find significant transit events for the year."""
        from apps.transit.service import _calculate_aspect, _interpret_transit

        events = []
        slow_planets = ["Saturn", "Jupiter", "Rahu", "Ketu"]

        for i, mt in enumerate(monthly_transits):
            for planet in slow_planets:
                t_data = mt["transit_positions"].get(planet)
                if not t_data:
                    continue

                # Check for sign change (compare with previous month)
                if i > 0:
                    prev_data = monthly_transits[i-1]["transit_positions"].get(planet)
                    if prev_data and t_data["sign"] != prev_data["sign"]:
                        events.append({
                            "date": mt["date"],
                            "type": "sign_change",
                            "planet": planet,
                            "from_sign": prev_data["sign"],
                            "to_sign": t_data["sign"],
                            "description": f"{planet} enters {t_data['sign']}",
                        })

                # Check aspects to natal planets
                for n_name, n_data in natal_positions.items():
                    aspect = _calculate_aspect(t_data["longitude"], n_data.get("longitude", 0))
                    if aspect:
                        house = n_data.get("house")
                        events.append({
                            "date": mt["date"],
                            "type": "aspect",
                            "planet": planet,
                            "aspect": aspect,
                            "affected_planet": n_name,
                            "affected_house": house,
                            "description": _interpret_transit(planet, aspect, n_name),
                        })

        # Deduplicate events (keep first occurrence)
        seen = set()
        unique_events = []
        for e in events:
            key = (e["type"], e["planet"], e.get("affected_planet"), e.get("from_sign"))
            if key not in seen:
                seen.add(key)
                unique_events.append(e)

        return unique_events

    def _yearly_cover_page(self, cd: dict, year: int, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        name = cd.get("name", brand.t("yearly.cover.name", "Native"))
        birth_date = f"{cd.get('birth_day', '?')}/{cd.get('birth_month', '?')}/{cd.get('birth_year', '???')}"
        birth_time = f"{cd.get('birth_hour', 0):.0f}:{cd.get('birth_minute', 0):.0f}"

        elements: list[Any] = []

        # Push content down
        elements.append(Spacer(1, 2.5 * inch))

        # Branding
        elements.append(Paragraph(brand.company_name, styles["title"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(brand.t("yearly.cover.title", "Yearly Prediction {year}").format(year=year), styles["subtitle"]))

        # Accent line
        elements.append(Table(
            [[""]],
            colWidths=[CONTENT_WIDTH],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (0, 0), brand.accent),
                ("VALIGN", (0, 0), (0, 0), "TOP"),
                ("TOPPADDING", (0, 0), (0, 0), 1),
            ]),
        ))

        elements.append(Spacer(1, 30))

        # Name and year
        elements.append(Paragraph(f"<b>{name}</b>", styles["title"]))
        elements.append(Spacer(1, 16))

        # Current mahadasha display
        md = yearly_data.get("current_mahadasha")
        if md:
            md_text = f"<b>{brand.t('yearly.cover.mahadasha', 'Mahadasha')}:</b> {md['planet']} ({_date_str(md['start_date'])} – {_date_str(md['end_date'])})"
            elements.append(Paragraph(md_text, ParagraphStyle("md_info", parent=styles["body"], fontSize=14, alignment=1, textColor=brand.score_gold)))
            elements.append(Spacer(1, 8))

        elements.append(Spacer(1, 24))

        # Birth details
        details = [
            (brand.t("cover.date_of_birth", "Date of Birth"), birth_date),
            (brand.t("cover.time", "Time"), birth_time),
            (brand.t("cover.timezone", "Timezone"), cd.get("timezone", "")),
            (brand.t("yearly.cover.year", "Year of Prediction"), str(year)),
        ]
        detail_data = [[Paragraph(f"<b>{lbl}</b>", styles["cell"]), Paragraph(str(val), styles["cell"])] for lbl, val in details]
        tbl = Table(detail_data, colWidths=[150, CONTENT_WIDTH - 150])
        tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, brand.light_gray),
            ("FONTNAME", (0, 0), (0, -1), brand.font_bold),
        ]))
        elements.append(tbl)

        elements.append(Spacer(1, 24))
        generated_text = brand.t("cover.generated_on", "Generated on {date}").format(
            date=date.today().strftime('%d %B %Y')
        )
        elements.append(Paragraph(f"<i>{generated_text}</i>", styles["small"]))
        return elements

    def _yearly_dasha_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.dasha.section_title", "Vimshottari Dasha — Year Overview").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        md = yearly_data.get("current_mahadasha")
        if not md:
            elements.append(Paragraph(brand.t("yearly.dasha.no_data", "Dasha data not available for this year."), styles["body"]))
            return elements

        elements.append(Paragraph(
            f"<b>{brand.t('yearly.dasha.mahadasha', 'Current Mahadasha')}: {md['planet']}</b> "
            f"({_date_str(md['start_date'])} – {_date_str(md['end_date'])})",
            styles["body"],
        ))
        elements.append(Spacer(1, 8))

        # Mahadasha planet meaning
        planet_meanings = {
            "Sun": "Authority, leadership, father, government, health, vitality.",
            "Moon": "Emotions, mother, home, public image, mind, comfort.",
            "Mars": "Energy, courage, siblings, property, competition, surgery.",
            "Rahu": "Ambition, foreign connections, sudden changes, technology, desires.",
            "Jupiter": "Wisdom, wealth, children, guru, spirituality, expansion.",
            "Saturn": "Discipline, career, longevity, delays, hard work, karma.",
            "Mercury": "Communication, intellect, business, siblings, education.",
            "Venus": "Relationships, luxury, arts, marriage, vehicles, creativity.",
            "Ketu": "Spirituality, detachment, past karma, research, mysticism.",
        }
        meaning = planet_meanings.get(md["planet"], "")
        if meaning:
            elements.append(Paragraph(f"<i>{brand.t('yearly.dasha.theme', 'Theme')}:</i> {meaning}", styles["small"]))
            elements.append(Spacer(1, 12))

        # Antardasha table
        antardashas = yearly_data.get("antardashas", [])
        if antardashas:
            elements.append(Paragraph(brand.t("yearly.dasha.antardasha_during_year", "Antardasha (Sub-periods) During This Year:"), styles["body"]))
            elements.append(Spacer(1, 4))

            headers = brand.t_list("yearly.dasha.table_headers", ["Sub Lord", "Start Date", "End Date", "Duration (months)"])
            rows: list[list[str]] = [headers]
            for ad in antardashas:
                duration_months = round(ad["duration_years"] * 12, 1)
                rows.append([
                    ad["planet"].title(),
                    _date_str(ad["start_date"]),
                    _date_str(ad["end_date"]),
                    str(duration_months),
                ])

            elements.append(_data_table(rows, styles, brand))
            elements.append(Spacer(1, 12))

            # Brief interpretation
            elements.append(Paragraph(
                brand.t("yearly.dasha.antardasha_interpretation", "<b>Key Focus Areas by Antardasha:</b> Each sub-period brings the combined influence of the mahadasha lord and antardasha lord. The houses they rule and occupy in your birth chart indicate the life areas most activated."),
                styles["small"],
            ))
        else:
            elements.append(Paragraph(brand.t("yearly.dasha.no_antardasha_changes", "No antardasha changes during this year."), styles["body"]))

        return elements

    def _yearly_transits_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.transits.section_title", "Major Planetary Transits in {year}").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        events = yearly_data.get("transit_events", [])
        if not events:
            elements.append(Paragraph(brand.t("yearly.transits.no_data", "No major transit events for this year."), styles["body"]))
            return elements

        # Group by type
        sign_changes = [e for e in events if e["type"] == "sign_change"]
        aspects = [e for e in events if e["type"] == "aspect"]

        if sign_changes:
            elements.append(Paragraph(f"<b>{brand.t('yearly.transits.sign_changes_title', 'Slow Planet Sign Changes:')}</b>", styles["body"]))
            elements.append(Spacer(1, 4))

            headers = ["Date", "Planet", "From", "To", "Significance"]
            rows: list[list[str]] = [headers]
            for e in sign_changes:
                rows.append([
                    _date_str(e["date"]),
                    e["planet"],
                    e["from_sign"],
                    e["to_sign"],
                    f"{e['planet']} {brand.t('yearly.transits.shifts_focus', 'shifts focus to')} {e['to_sign']} {brand.t('yearly.transits.themes', 'themes')}",
                ])
            elements.append(_data_table(rows, styles, brand))
            elements.append(Spacer(1, 12))

        # Key aspects (limit to most significant)
        if aspects:
            elements.append(Paragraph(f"<b>{brand.t('yearly.transits.significant_aspects', 'Significant Aspects:')}</b>", styles["body"]))
            elements.append(Spacer(1, 4))

            # Prioritize: conjunction, opposition, square, trine, sextile
            aspect_priority = {"conjunction": 5, "opposition": 4, "square": 3, "trine": 2, "sextile": 1}
            aspects.sort(key=lambda x: aspect_priority.get(x["aspect"], 0), reverse=True)

            headers = ["Date", "Transiting", "Aspect", "Natal Planet", "House", "Interpretation"]
            rows: list[list[str]] = [headers]
            for e in aspects[:15]:  # Limit to top 15
                rows.append([
                    _date_str(e["date"]),
                    e["planet"],
                    e["aspect"].capitalize(),
                    e["affected_planet"],
                    str(e.get("affected_house", "–")),
                    e["description"][:80] + "..." if len(e["description"]) > 80 else e["description"],
                ])
            elements.append(_data_table(rows, styles, brand))
            elements.append(Spacer(1, 12))

        # Explanation
        elements.append(Paragraph(
            brand.t("yearly.transits.interpretation", "<b>How to Read Transits:</b> Slow planets (Saturn, Jupiter, Rahu, Ketu) define the major themes of the year. Their sign changes mark shifts in long-term focus areas. Aspects to natal planets trigger events related to the houses and planets involved. Conjunctions intensify, squares challenge, trines support, oppositions require balance."),
            styles["small"],
        ))
        return elements

    def _yearly_monthly_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.monthly.section_title", "Monthly Highlights for {year}").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        monthly = yearly_data.get("monthly_transits", [])
        events = yearly_data.get("transit_events", [])

        month_names = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ]

        for i, mt in enumerate(monthly):
            month_name = month_names[i]
            month_events = [e for e in events if e["date"].month == mt["date"].month]

            elements.append(Paragraph(f"<b>{month_name}</b>", styles["body"]))
            elements.append(Spacer(1, 2))

            # Key planetary positions
            t_pos = mt["transit_positions"]
            slow_planets = yearly_data.get("slow_planets", ["Saturn", "Jupiter", "Rahu", "Ketu"])
            pos_text = ", ".join([f"{p}: {t_pos.get(p, {}).get('sign', '?')}" for p in slow_planets if p in t_pos])
            elements.append(Paragraph(f"<i>{brand.t('yearly.monthly.slow_planets', 'Slow planets')}: {pos_text}</i>", styles["small"]))

            if month_events:
                for e in month_events[:3]:  # Limit to 3 events per month
                    if e["type"] == "sign_change":
                        elements.append(Paragraph(
                            f"• {e['planet']} {brand.t('yearly.transits.sign_change', 'enters')} {e['to_sign']} — {brand.t('yearly.monthly.new_themes', 'new themes emerge')}",
                            styles["body"],
                        ))
                    else:
                        elements.append(Paragraph(
                            f"• {e['planet']} {e['aspect']} {brand.t('yearly.transits.natal', 'natal')} {e['affected_planet']} ({brand.t('common.house', 'House')} {e.get('affected_house', '?')})",
                            styles["body"],
                        ))
            else:
                elements.append(Paragraph(f"• {brand.t('yearly.monthly.steady', 'Steady period — continue ongoing efforts')}", styles["body"]))

            elements.append(Spacer(1, 6))

        return elements

    def _yearly_remedies_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.remedies.section_title", "Suggested Remedies for {year}").format(year=yearly_data.get('year', '')), styles["section"]),
            Spacer(1, 8),
        ]

        md = yearly_data.get("current_mahadasha")
        events = yearly_data.get("transit_events", [])

        # General remedies based on mahadasha
        dasha_remedies = {
            "Sun": [
                "Offer water to the Sun at sunrise (Surya Arghya)",
                "Chant Gayatri Mantra or Aditya Hridayam",
                "Wear ruby (if recommended by astrologer)",
                "Respect father/father figures, serve government/authority",
            ],
            "Moon": [
                "Drink water from silver vessel, wear white on Mondays",
                "Chant Chandra Mantra: 'Om Som Somaya Namah'",
                "Wear pearl (if recommended)",
                "Care for mother, maintain emotional balance, avoid stress",
            ],
            "Mars": [
                "Chant Hanuman Chalisa or Mangal Mantra: 'Om Ang Angarakaya Namah'",
                "Exercise regularly, channel energy into sports/martial arts",
                "Wear red coral (if recommended)",
                "Donate red lentils, help siblings, avoid arguments",
            ],
            "Rahu": [
                "Chant Rahu Mantra: 'Om Raam Rahave Namah' (especially Saturday)",
                "Wear hessonite/gomed (if recommended)",
                "Donate blue/black items, help marginalized communities",
                "Avoid shortcuts, be ethical in ambitions, practice meditation",
            ],
            "Jupiter": [
                "Chant Guru Mantra: 'Om Brim Brihaspataye Namah' (Thursday)",
                "Wear yellow sapphire (if recommended)",
                "Study scriptures, teach/share knowledge, respect teachers",
                "Donate yellow items, turmeric, gold, help children/education",
            ],
            "Saturn": [
                "Chant Shani Mantra: 'Om Sham Shanicharaya Namah' (Saturday)",
                "Wear blue sapphire (if recommended, with caution)",
                "Serve elderly, disabled, do charity, maintain discipline",
                "Donate black sesame, iron, oil; practice patience and humility",
            ],
            "Mercury": [
                "Chant Budh Mantra: 'Om Bum Budhaya Namah' (Wednesday)",
                "Wear emerald (if recommended)",
                "Improve communication, learn new skills, write/journal",
                "Donate green items, help students, care for siblings",
            ],
            "Venus": [
                "Chant Shukra Mantra: 'Om Shum Shukraya Namah' (Friday)",
                "Wear diamond/white sapphire (if recommended)",
                "Cultivate arts, maintain relationships, practice gratitude",
                "Donate white items, rice, sweets; appreciate beauty",
            ],
            "Ketu": [
                "Chant Ketu Mantra: 'Om Kem Ketave Namah' (Tuesday/Saturday)",
                "Wear cat's eye (if recommended)",
                "Practice meditation, yoga, study spirituality, let go",
                "Donate multi-colored items, help spiritual causes, serve animals",
            ],
        }

        remedies = dasha_remedies.get(md["planet"] if md else "", [
            "Follow general daily spiritual practice (meditation, prayer)",
            "Maintain ethical conduct and help others",
            "Consult a qualified astrologer for personalized remedies",
        ])

        elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.mahadasha_remedies', 'Mahadasha Remedies ({planet})').format(planet=md['planet'] if md else 'Unknown')}</b>", styles["body"]))
        elements.append(Spacer(1, 4))
        for r in remedies:
            elements.append(Paragraph(f"• {r}", styles["body"]))
        elements.append(Spacer(1, 12))

        # Transit-specific advice
        saturn_events = [e for e in events if e["planet"] == "Saturn" and e["type"] == "aspect"]
        jupiter_events = [e for e in events if e["planet"] == "Jupiter" and e["type"] == "aspect"]
        rahu_ketu_events = [e for e in events if e["planet"] in ("Rahu", "Ketu")]

        if saturn_events:
            elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.saturn_guidance', 'Saturn Transit Guidance:')}</b>", styles["body"]))
            elements.append(Paragraph(
                brand.t("yearly.remedies.saturn_text", "Saturn aspects bring lessons, delays, and the need for disciplined effort. Focus on long-term planning, fulfill responsibilities, and avoid shortcuts. This is a time for building solid foundations."),
                styles["small"],
            ))
            elements.append(Spacer(1, 8))

        if jupiter_events:
            elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.jupiter_guidance', 'Jupiter Transit Guidance:')}</b>", styles["body"]))
            elements.append(Paragraph(
                brand.t("yearly.remedies.jupiter_text", "Jupiter aspects bring opportunities, expansion, and wisdom. Be open to learning, teaching, and new experiences. Financial growth possible through ethical means."),
                styles["small"],
            ))
            elements.append(Spacer(1, 8))

        if rahu_ketu_events:
            elements.append(Paragraph(f"<b>{brand.t('yearly.remedies.rahu_ketu_guidance', 'Rahu/Ketu Transit Guidance:')}</b>", styles["body"]))
            elements.append(Paragraph(
                brand.t("yearly.remedies.rahu_ketu_text", "Rahu brings sudden changes, ambitions, and foreign connections. Ketu brings spiritual insights, detachment, and past karma resolution. Stay grounded, avoid impulsive decisions, and embrace inner growth."),
                styles["small"],
            ))
            elements.append(Spacer(1, 8))

        elements.append(Paragraph(
            brand.t("yearly.remedies.disclaimer", "<i>Disclaimer: These are general Vedic astrology guidelines. Individual results vary based on full birth chart analysis. Consult a qualified astrologer before starting any remedy (gemstones, mantras, etc.).</i>"),
            styles["small"],
        ))
        return elements

    def _yearly_summary_section(self, yearly_data: dict, styles: dict[str, ParagraphStyle], brand: _BrandColors) -> list[Any]:
        elements: list[Any] = [
            Paragraph(brand.t("yearly.summary.section_title", "Year Summary & Outlook"), styles["section"]),
            Spacer(1, 8),
        ]

        name = yearly_data.get("name", brand.t("yearly.cover.name", "Native"))
        year = yearly_data.get("year", 2024)
        md = yearly_data.get("current_mahadasha")
        events = yearly_data.get("transit_events", [])

        elements.append(Paragraph(
            brand.t("yearly.summary.opening", "{name}, the year {year} is shaped primarily by the {mahadasha_planet} Mahadasha and the transits of slow-moving planets.").format(
                name=name,
                year=year,
                mahadasha_planet=f"<b>{md['planet'] if md else brand.t('common.not_available', 'Unknown')}</b>"
            ),
            styles["body"],
        ))
        elements.append(Spacer(1, 12))

        # Key themes
        themes = []
        if md:
            theme_map = {
                "Sun": brand.t("yearly.summary.themes.sun", "Leadership, recognition, health, authority"),
                "Moon": brand.t("yearly.summary.themes.moon", "Emotions, home, mother, public connection"),
                "Mars": brand.t("yearly.summary.themes.mars", "Action, courage, property, siblings"),
                "Rahu": brand.t("yearly.summary.themes.rahu", "Ambition, innovation, foreign links, desires"),
                "Jupiter": brand.t("yearly.summary.themes.jupiter", "Growth, wisdom, wealth, children, spirituality"),
                "Saturn": brand.t("yearly.summary.themes.saturn", "Discipline, career, karma, longevity, structure"),
                "Mercury": brand.t("yearly.summary.themes.mercury", "Communication, intellect, business, education"),
                "Venus": brand.t("yearly.summary.themes.venus", "Relationships, creativity, luxury, marriage"),
                "Ketu": brand.t("yearly.summary.themes.ketu", "Spirituality, detachment, research, liberation"),
            }
            themes.append(theme_map.get(md["planet"], brand.t("yearly.summary.themes.general", "General transformation")))

        # Transit themes
        transit_planets = set(e["planet"] for e in events if e["type"] == "sign_change")
        if "Saturn" in transit_planets:
            themes.append(brand.t("yearly.summary.transit_saturn", "Saturn sign change — structural shifts in life"))
        if "Jupiter" in transit_planets:
            themes.append(brand.t("yearly.summary.transit_jupiter", "Jupiter sign change — new growth opportunities"))
        if "Rahu" in transit_planets or "Ketu" in transit_planets:
            themes.append(brand.t("yearly.summary.transit_rahu_ketu", "Rahu/Ketu axis shift — karmic redirection"))

        if themes:
            elements.append(Paragraph(f"<b>{brand.t('yearly.summary.key_themes', 'Key Themes:')}</b>", styles["body"]))
            for t in themes:
                elements.append(Paragraph(f"• {t}", styles["body"]))
            elements.append(Spacer(1, 12))

        # Advice
        elements.append(Paragraph(f"<b>{brand.t('yearly.summary.advice_title', 'Advice for the Year:')}</b>", styles["body"]))
        elements.append(Paragraph(
            brand.t("yearly.summary.advice_text", "Align your actions with the planetary themes. When Saturn demands discipline, build foundations. When Jupiter expands, learn and grow. When Rahu disrupts, innovate consciously. When Ketu detaches, seek inner truth. Use remedies as support, not substitutes for right action."),
            styles["body"],
        ))
        elements.append(Spacer(1, 12))

        elements.append(Paragraph(
            brand.t("yearly.summary.closing", "May this year bring you growth, prosperity, and spiritual fulfillment."),
            styles["body"],
        ))
        elements.append(Spacer(1, 16))
        footer_text = brand.t("summary.footer", "— Generated by {brand} • {date}").format(
            brand=brand.company_name,
            date=date.today().strftime('%d %B %Y')
        )
        elements.append(Paragraph(f"<i>{footer_text}</i>", styles["footer"]))
        return elements
