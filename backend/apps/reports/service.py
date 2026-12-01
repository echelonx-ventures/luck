"""PDF report generation service for the Luck astrology platform.

Uses reportlab to produce a professional, multi-page PDF report from
birth chart data, dasha periods, yogas, aspects, and transits.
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

from apps.reports.schemas import ReportConfig, ReportResult

# ── Colour palette ──────────────────────────────────────────────────
NAVY = HexColor("#1a1a2e")
DARK_NAVY = HexColor("#121220")
ACCENT = HexColor("#e94560")
GOLD = HexColor("#d4a843")
LIGHT_ROW = HexColor("#f5f5fa")
WHITE = HexColor("#ffffff")
BODY_TEXT = HexColor("#333333")
LIGHT_GRAY = HexColor("#cccccc")

# ── Page geometry ───────────────────────────────────────────────────
PAGE_WIDTH, PAGE_HEIGHT = A4
LEFT_MARGIN = 50
RIGHT_MARGIN = 50
TOP_MARGIN = 50
BOTTOM_MARGIN = 50
CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
PAGE_HEIGHT = PAGE_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN  # usable height


# ── Font helpers ────────────────────────────────────────────────────
def _build_styles() -> dict[str, ParagraphStyle]:
    """Return a dict of named ParagraphStyle objects."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "rpt_title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            textColor=NAVY,
            spaceAfter=6,
            leading=28,
        ),
        "subtitle": ParagraphStyle(
            "rpt_subtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=12,
            textColor=HexColor("#666666"),
            spaceAfter=4,
        ),
        "section": ParagraphStyle(
            "rpt_section",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=16,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=8,
            borderWidth=1,
            borderColor=ACCENT,
            borderPadding=4,
        ),
        "body": ParagraphStyle(
            "rpt_body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            textColor=BODY_TEXT,
            spaceAfter=6,
            leading=14,
        ),
        "small": ParagraphStyle(
            "rpt_small",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            textColor=HexColor("#555555"),
            spaceAfter=4,
            leading=12,
        ),
        "footer": ParagraphStyle(
            "rpt_footer",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            textColor=LIGHT_GRAY,
            alignment=1,  # center
        ),
        "header_cell": ParagraphStyle(
            "rpt_header_cell",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=WHITE,
            spaceAfter=0,
            leading=11,
        ),
        "cell": ParagraphStyle(
            "rpt_cell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            textColor=BODY_TEXT,
            spaceAfter=0,
            leading=11,
        ),
    }


# ── Table helpers ───────────────────────────────────────────────────
def _make_table_style_header() -> TableStyle:
    """Alternating rows, navy header, thin borders."""
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_ROW]),
        ]
    )


def _data_table(rows: list[list[str]], styles: dict[str, ParagraphStyle]) -> Table:
    """Wrap *rows* in a styled Table. First row is the header."""
    styled = [[Paragraph(str(c), styles["header_cell"]) for c in rows[0]]] + [
        [Paragraph(str(c), styles["cell"]) for c in row] for row in rows[1:]
    ]
    return Table(styled, style=_make_table_style_header())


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
    """Generate professional PDF astrology reports from chart data."""

    def __init__(self) -> None:
        self._styles: dict[str, ParagraphStyle] = _build_styles()

    # ── public API ──────────────────────────────────────────────────
    def generate(self, config: ReportConfig) -> bytes:
        """Build the full PDF report and return raw bytes."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_MARGIN,
            rightMargin=RIGHT_MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title="Vedic Birth Chart Report",
            author="Luck",
        )

        elements: list[Any] = []
        cd = config.chart_data
        calculated = cd.get("calculated_data") or {}

        elements.extend(self._cover_page(cd))
        elements.append(PageBreak())
        elements.extend(self._planet_positions(calculated))
        elements.append(PageBreak())
        elements.extend(self._house_cusps(calculated))
        if config.include_aspects:
            elements.append(PageBreak())
            elements.extend(self._aspects(calculated))
        if config.include_dasha:
            elements.append(PageBreak())
            elements.extend(self._dasha_section(cd))
        if config.include_yogas:
            elements.append(PageBreak())
            elements.extend(self._yoga_section(cd))
        if config.include_transits:
            elements.append(PageBreak())
            elements.extend(self._transit_section())
        elements.append(PageBreak())
        elements.extend(self._summary_section(cd))

        doc.build(elements)
        return buf.getvalue()

    # ── cover page ──────────────────────────────────────────────────
    def _cover_page(self, cd: dict) -> list[Any]:
        st = self._styles
        name = cd.get("name", "Birth Chart")
        birth_date = f"{cd.get('birth_day', '?')}/{cd.get('birth_month', '?')}/{cd.get('birth_year', '???')}"
        birth_time = f"{cd.get('birth_hour', 0):.0f}:{cd.get('birth_minute', 0):.0f}"
        tz = cd.get("timezone", "")

        elements: list[Any] = []

        # Push content down with spacers
        elements.append(Spacer(1, 2.5 * inch))

        # Branding
        elements.append(Paragraph("LUCK", st["title"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("Vedic Birth Chart Report", st["subtitle"]))

        # Accent line
        elements.append(Table(
            [[""]],
            colWidths=[CONTENT_WIDTH],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (0, 0), ACCENT),
                ("VALIGN", (0, 0), (0, 0), "TOP"),
                ("TOPPADDING", (0, 0), (0, 0), 1),
            ]),
        ))

        elements.append(Spacer(1, 30))

        # Birth details in a box
        details = [
            ("Name", name),
            ("Date of Birth", birth_date),
            ("Time", birth_time),
            ("Timezone", tz),
            ("Ayanamsa", cd.get("ayanamsa", "lahiri")),
            ("House System", cd.get("house_system", "placidus")),
        ]
        detail_data = [[Paragraph(f"<b>{lbl}</b>", st["cell"]),
                        Paragraph(str(val), st["cell"])] for lbl, val in details]
        tbl = Table(detail_data, colWidths=[150, CONTENT_WIDTH - 150])
        tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ]))
        elements.append(tbl)

        elements.append(Spacer(1, 12))
        elements.append(Paragraph(
            f"<i>Generated on {date.today().strftime('%d %B %Y')}</i>",
            st["small"],
        ))
        return elements

    # ── planet positions ────────────────────────────────────────────
    def _planet_positions(self, calculated: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Planetary Positions", st["section"]),
            Spacer(1, 8),
        ]

        planets = calculated.get("planets", [])
        if not planets:
            elements.append(Paragraph("No planetary data available.", st["body"]))
            return elements

        rows: list[list[str]] = [
            ["Planet", "Sign", "Longitude", "House", "Retrograde"],
        ]
        for p in planets:
            name = p.get("name", "").title()
            sign = p.get("sign", _sign_name(p.get("longitude", 0)))
            lon = _deg_str(p.get("longitude", 0))
            house = str(p.get("house", "–"))
            retro = "R" if p.get("retrograde") else ""
            rows.append([name, sign, lon, house, retro])

        elements.append(_data_table(rows, self._styles))
        return elements

    # ── house cusps ─────────────────────────────────────────────────
    def _house_cusps(self, calculated: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("House Cusps", st["section"]),
            Spacer(1, 8),
        ]

        houses = calculated.get("houses", [])
        if not houses:
            elements.append(Paragraph("No house data available.", st["body"]))
            return elements

        rows: list[list[str]] = [["House", "Cusp Degree", "Sign"]]
        for h in houses:
            num = str(h.get("house", "–"))
            deg = _deg_str(h.get("cusp_degree", 0))
            sign = h.get("sign", _sign_name(h.get("cusp_degree", 0)))
            rows.append([num, deg, sign])

        elements.append(_data_table(rows, self._styles))
        return elements

    # ── aspects ─────────────────────────────────────────────────────
    def _aspects(self, calculated: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Planetary Aspects", st["section"]),
            Spacer(1, 8),
        ]

        aspects = calculated.get("aspects", [])
        if not aspects:
            elements.append(Paragraph("No aspects recorded.", st["body"]))
            return elements

        rows: list[list[str]] = [["Planet 1", "Planet 2", "Angle", "Type"]]
        for a in aspects:
            p1 = a.get("planet1", "").title()
            p2 = a.get("planet2", "").title()
            angle = _deg_str(a.get("angle", 0))
            typ = a.get("type", "").capitalize()
            rows.append([p1, p2, angle, typ])

        elements.append(_data_table(rows, self._styles))
        return elements

    # ── dasha ───────────────────────────────────────────────────────
    def _dasha_section(self, cd: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Vimshottari Dasha Chart", st["section"]),
            Spacer(1, 8),
        ]

        dashas = cd.get("dashas", [])
        if not dashas:
            # Try calculated_data fallback
            calculated = cd.get("calculated_data", {})
            dashas = calculated.get("dashas", [])
        if not dashas:
            elements.append(Paragraph("No dasha data available.", st["body"]))
            return elements

        rows: list[list[str]] = [
            ["Major Lord", "Start Date", "End Date", "Duration (yrs)"],
        ]
        for d in dashas:
            lord = d.get("lord", "").title()
            start = _date_str(d.get("start"))
            end = _date_str(d.get("end"))
            dur = f"{d.get('total_years', 0):.1f}"
            rows.append([lord, start, end, dur])

        elements.append(_data_table(rows, self._styles))

        # Show sub-periods for the current dasha if available
        sub_periods = cd.get("sub_periods", [])
        if not sub_periods:
            calculated = cd.get("calculated_data", {})
            sub_periods = calculated.get("sub_periods", [])
        if sub_periods:
            elements.append(Spacer(1, 16))
            elements.append(Paragraph("Current Sub-periods (Antardasha)", st["section"]))
            elements.append(Spacer(1, 4))
            sub_rows: list[list[str]] = [["Sub Lord", "Start", "End", "Duration"]]
            for s in sub_periods:
                lord = s.get("lord", "").title()
                start = _date_str(s.get("start"))
                end = _date_str(s.get("end"))
                dur = f"{s.get('total_years', 0):.2f}"
                sub_rows.append([lord, start, end, dur])
            elements.append(_data_table(sub_rows))

        return elements

    # ── yogas ───────────────────────────────────────────────────────
    def _yoga_section(self, cd: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Active Yogas", st["section"]),
            Spacer(1, 8),
        ]

        yogas = cd.get("yogas", [])
        if not yogas:
            calculated = cd.get("calculated_data", {})
            yogas = calculated.get("yogas", [])
        if not yogas:
            elements.append(Paragraph("No yogas detected.", st["body"]))
            return elements

        for y in yogas:
            name = y.get("name", "")
            category = y.get("category", "").capitalize()
            planets = ", ".join(p.title() for p in y.get("planets_involved", []))
            description = y.get("description", "")
            elements.append(Paragraph(f"<b>{name}</b> ({category})", st["body"]))
            elements.append(Paragraph(f"Planets: {planets}", st["small"]))
            elements.append(Paragraph(description, st["body"]))
            elements.append(Spacer(1, 4))

        return elements

    # ── transits ────────────────────────────────────────────────────
    def _transit_section(self) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Current Transits", st["section"]),
            Spacer(1, 8),
        ]
        elements.append(Paragraph(
            "Transit data will be populated by the transit service at the time "
            "of report generation. This section shows how major planets are currently "
            "positioned relative to your natal chart.",
            st["body"],
        ))
        # Placeholder table
        rows: list[list[str]] = [
            ["Planet", "Current Sign", "Transit House", "Effect"],
            ["—", "—", "—", "Run the transit calculator to fill this table."],
        ]
        elements.append(_data_table(rows, self._styles))
        return elements

    # ── summary ─────────────────────────────────────────────────────
    def _summary_section(self, cd: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Summary & Recommendations", st["section"]),
            Spacer(1, 8),
        ]

        name = cd.get("name", "Dear reader")
        elements.append(Paragraph(
            f"<b>{name}</b>, this report summarises the key findings "
            "from your Vedic birth chart analysis.",
            st["body"],
        ))
        elements.append(Spacer(1, 8))

        # Collect key yogas for a bullet list
        yogas = cd.get("yogas", [])
        if not yogas:
            calculated = cd.get("calculated_data", {})
            yogas = calculated.get("yogas", [])

        if yogas:
            elements.append(Paragraph("<b>Key Yogas Found:</b>", st["body"]))
            for y in yogas[:5]:
                elements.append(Paragraph(
                    f"• <b>{y.get('name', 'Unknown')}</b>: {y.get('description', '')}",
                    st["body"],
                ))
            elements.append(Spacer(1, 8))

        elements.append(Paragraph(
            "Remember: Vedic astrology provides guidance, not determinism. "
            "Your free will and actions shape your destiny.",
            st["small"],
        ))
        elements.append(Spacer(1, 16))
        elements.append(Paragraph(
            f"<i>— Generated by <b>Luck</b> • {date.today().strftime('%d %B %Y')}</i>",
            st["footer"],
        ))
        return elements
