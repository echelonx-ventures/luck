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

from apps.reports.schemas import MatchReportConfig, ReportConfig, ReportResult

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

    def generate_match(self, config: MatchReportConfig) -> bytes:
        """Build a Kundali matching PDF report and return raw bytes."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=LEFT_MARGIN,
            rightMargin=RIGHT_MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title="Kundali Matching Report",
            author="Luck",
        )

        elements: list[Any] = []
        cd1 = config.chart_1_data
        cd2 = config.chart_2_data
        match = config.match_result

        elements.extend(self._match_cover_page(cd1, cd2, match))
        elements.append(PageBreak())
        elements.extend(self._ashtakoot_table(match))
        if config.include_detailed_breakdown:
            elements.append(PageBreak())
            elements.extend(self._nakshatra_details(match))
        if config.include_manglik:
            elements.append(PageBreak())
            elements.extend(self._manglik_section(match))
        elements.append(PageBreak())
        elements.extend(self._match_summary(match))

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

    # ════════════════════════════════════════════════════════════════════════
    # KUNDALI MATCHING REPORT METHODS
    # ════════════════════════════════════════════════════════════════════════

    def _match_cover_page(self, cd1: dict, cd2: dict, match: dict) -> list[Any]:
        st = self._styles
        name1 = cd1.get("name", "Person 1")
        name2 = cd2.get("name", "Person 2")
        total_score = match.get("total_score", 0)
        assessment = match.get("assessment", "Unknown")

        elements: list[Any] = []

        # Push content down with spacers
        elements.append(Spacer(1, 2.5 * inch))

        # Branding
        elements.append(Paragraph("LUCK", st["title"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("Kundali Matching Report", st["subtitle"]))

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

        # Names and score
        elements.append(Paragraph(f"<b>{name1}</b>  ❤  <b>{name2}</b>", st["title"]))
        elements.append(Spacer(1, 16))

        # Score display
        score_color = GOLD if total_score >= 24 else (ACCENT if total_score >= 18 else HexColor("#993333"))
        score_style = ParagraphStyle(
            "score_large", parent=st["title"], fontSize=36, textColor=score_color, alignment=1
        )
        elements.append(Paragraph(f"<b>{total_score:.1f} / 36</b>", score_style))
        elements.append(Spacer(1, 8))

        assessment_style = ParagraphStyle(
            "assessment", parent=st["body"], fontSize=16, textColor=score_color, alignment=1, fontName="Helvetica-Bold"
        )
        elements.append(Paragraph(f"<b>{assessment}</b>", assessment_style))

        elements.append(Spacer(1, 24))

        # Compatibility percentage
        pct = match.get("percentage", 0)
        elements.append(Paragraph(f"<b>Compatibility: {pct:.1f}%</b>", ParagraphStyle(
            "pct", parent=st["body"], fontSize=14, alignment=1, textColor=HexColor("#666666")
        )))

        elements.append(Spacer(1, 36))

        # Birth details summary
        details1 = [
            ("Name", name1),
            ("Date", f"{cd1.get('birth_day', '?')}/{cd1.get('birth_month', '?')}/{cd1.get('birth_year', '???')}"),
            ("Time", f"{cd1.get('birth_hour', 0):.0f}:{cd1.get('birth_minute', 0):.0f}"),
            ("Timezone", cd1.get("timezone", "")),
            ("Moon Sign", match.get("person1", {}).get("moon_sign", "").capitalize()),
            ("Nakshatra", match.get("person1", {}).get("nakshatra", "").replace("_", " ").title()),
        ]
        details2 = [
            ("Name", name2),
            ("Date", f"{cd2.get('birth_day', '?')}/{cd2.get('birth_month', '?')}/{cd2.get('birth_year', '???')}"),
            ("Time", f"{cd2.get('birth_hour', 0):.0f}:{cd2.get('birth_minute', 0):.0f}"),
            ("Timezone", cd2.get("timezone", "")),
            ("Moon Sign", match.get("person2", {}).get("moon_sign", "").capitalize()),
            ("Nakshatra", match.get("person2", {}).get("nakshatra", "").replace("_", " ").title()),
        ]

        # Create two-column table for birth details
        detail_data = [["Partner 1", "", "Partner 2", ""]]
        for (l1, v1), (l2, v2) in zip(details1, details2):
            detail_data.append([Paragraph(f"<b>{l1}</b>", st["cell"]), Paragraph(str(v1), st["cell"]),
                                Paragraph(f"<b>{l2}</b>", st["cell"]), Paragraph(str(v2), st["cell"])])

        tbl = Table(detail_data, colWidths=[120, CONTENT_WIDTH/2 - 120, 120, CONTENT_WIDTH/2 - 120])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ]))
        elements.append(tbl)

        elements.append(Spacer(1, 24))
        elements.append(Paragraph(
            f"<i>Generated on {date.today().strftime('%d %B %Y')}</i>",
            st["small"],
        ))
        return elements

    def _ashtakoot_table(self, match: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Ashtakoot Gunam Milan — 8-Fold Compatibility", st["section"]),
            Spacer(1, 8),
        ]

        ashtakoot = match.get("ashtakoot", {})
        criteria_order = [
            ("moola_nakshatra", "Moola Nakshatra (Birth Star Group)"),
            ("gana", "Gana (Temperament)"),
            ("bhakoot", "Bhakoot (Family Welfare)"),
            ("nadi", "Nadi (Health & Genetics)"),
            ("graha", "Graha (Planetary Strength)"),
            ("yogi_dina", "Yogi/Dina (Prosperity)"),
            ("rashi", "Rashi (Zodiac Compatibility)"),
        ]

        rows: list[list[str]] = [
            ["Criterion", "Description", "Score", "Max"],
        ]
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
        styled = [[Paragraph(str(c), st["header_cell"]) for c in rows[0]]] + [
            [Paragraph(str(c), st["cell"]) for c in row] for row in rows[1:-1]
        ]
        # Add total row with bold styling
        total_row = [Paragraph(str(c), ParagraphStyle("total_cell", parent=st["cell"], fontName="Helvetica-Bold")) for c in rows[-1]]
        styled.append(total_row)

        tbl = Table(styled, colWidths=[160, CONTENT_WIDTH - 260, 50, 50])
        # Get base style commands and add total row highlighting
        base_style = _make_table_style_header()
        style_cmds = list(base_style._cmds) if hasattr(base_style, '_cmds') else []
        style_cmds += [
            ("BACKGROUND", (0, -1), (-1, -1), GOLD),
            ("TEXTCOLOR", (0, -1), (-1, -1), NAVY),
        ]
        tbl.setStyle(TableStyle(style_cmds))
        elements.append(tbl)

        elements.append(Spacer(1, 12))

        # Brief explanation
        elements.append(Paragraph(
            "<b>Interpretation:</b> Each of the 8 criteria (koots) evaluates a different dimension of compatibility. "
            "The maximum possible score is 36 points. Scores above 24 indicate good compatibility; "
            "scores above 30 indicate excellent compatibility.",
            st["small"],
        ))
        return elements

    def _nakshatra_details(self, match: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Nakshatra & Planetary Details", st["section"]),
            Spacer(1, 8),
        ]

        p1 = match.get("person1", {})
        p2 = match.get("person2", {})

        rows: list[list[str]] = [
            ["Attribute", "Partner 1", "Partner 2"],
            ["Moon Longitude", f"{p1.get('moon_longitude', 0):.2f}°", f"{p2.get('moon_longitude', 0):.2f}°"],
            ["Moon Sign (Rashi)", p1.get("moon_sign", "").capitalize(), p2.get("moon_sign", "").capitalize()],
            ["Nakshatra", p1.get("nakshatra", "").replace("_", " ").title(), p2.get("nakshatra", "").replace("_", " ").title()],
            ["Nakshatra Index", str(p1.get("nakshatra_index", "")), str(p2.get("nakshatra_index", ""))],
            ["Gana", p1.get("gana", ""), p2.get("gana", "")],
            ["Nadi", p1.get("nadi", ""), p2.get("nadi", "")],
            ["Paaka", p1.get("paaka", ""), p2.get("paaka", "")],
        ]

        elements.append(_data_table(rows, self._styles))
        elements.append(Spacer(1, 12))

        # Gana explanation
        elements.append(Paragraph(
            "<b>Gana:</b> Represents temperament — Brahma (creative/spiritual), Kshatra (warrior/active), Vishna (preserver/practical), "
            "Auspicious (universally compatible). Same gana = best compatibility.",
            st["small"],
        ))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(
            "<b>Nadi:</b> Represents constitutional type — Adhima (Vata/air), Jyeshtha (Pitta/fire), Madhyama (Kapha/water). "
            "Same nadi = 0 points (health concerns for offspring). Different nadi = 8 points.",
            st["small"],
        ))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(
            "<b>Bhakoot:</b> Based on nakshatra distance. Distances 1, 6, 8 are inauspicious (0 points); others are favorable (7 points). "
            "Affects family welfare and prosperity.",
            st["small"],
        ))
        return elements

    def _manglik_section(self, match: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Manglik Dosha Analysis", st["section"]),
            Spacer(1, 8),
        ]

        manglik1 = match.get("manglik_1", {})
        manglik2 = match.get("manglik_2", {})

        def manglik_text(manglik: dict) -> str:
            if manglik.get("has_manglik_dosha"):
                houses = manglik.get("houses", [])
                return f"<b>Yes</b> — Mars in house(s): {', '.join(str(h) for h in houses)}"
            return "<b>No</b> — Mars not in manglik houses (1, 2, 4, 7, 8, 12)"

        rows: list[list[str]] = [
            ["Attribute", "Partner 1", "Partner 2"],
            ["Manglik Dosha", manglik_text(manglik1), manglik_text(manglik2)],
            ["Affected Houses", str(manglik1.get("houses", [])), str(manglik2.get("houses", []))],
        ]

        elements.append(_data_table(rows, self._styles))
        elements.append(Spacer(1, 12))

        # Interpretation
        m1 = manglik1.get("has_manglik_dosha", False)
        m2 = manglik2.get("has_manglik_dosha", False)

        if m1 and m2:
            interp = ("<b>Both partners have Manglik Dosha.</b> This is considered favorable as the dosha cancels out. "
                     "The couple can proceed without Manglik-related concerns.")
        elif m1 or m2:
            interp = ("<b>One partner has Manglik Dosha.</b> Traditional astrology suggests remedies or matching with another Manglik. "
                     "Consult an astrologer for personalized guidance on remedies (e.g., Kumbh Vivah, specific pujas).")
        else:
            interp = ("<b>Neither partner has Manglik Dosha.</b> No Manglik-related concerns for this match.")

        elements.append(Paragraph(interp, st["body"]))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph(
            "<i>Note: Manglik Dosha is determined by Mars placement in houses 1, 2, 4, 7, 8, 12 from the Ascendant. "
            "Its effects vary by chart; a full analysis by a qualified astrologer is recommended.</i>",
            st["small"],
        ))
        return elements

    def _match_summary(self, match: dict) -> list[Any]:
        st = self._styles
        elements: list[Any] = [
            Paragraph("Summary & Recommendations", st["section"]),
            Spacer(1, 8),
        ]

        total = match.get("total_score", 0)
        assessment = match.get("assessment", "")
        recommendations = match.get("recommendations", [])

        elements.append(Paragraph(
            f"Based on the Ashtakoot Gunam Milan analysis, this match scores <b>{total:.1f}/36</b> "
            f"({match.get('percentage', 0):.1f}%) — <b>{assessment}</b> compatibility.",
            st["body"],
        ))
        elements.append(Spacer(1, 12))

        if recommendations:
            elements.append(Paragraph("<b>Key Recommendations:</b>", st["body"]))
            elements.append(Spacer(1, 4))
            for i, rec in enumerate(recommendations, 1):
                elements.append(Paragraph(f"{i}. {rec}", st["body"]))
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
            elements.append(Paragraph("<b>Strengths:</b>", st["body"]))
            for s in strengths:
                elements.append(Paragraph(f"• {s} — Strong alignment", st["body"]))
            elements.append(Spacer(1, 8))

        if challenges:
            elements.append(Paragraph("<b>Areas Needing Attention:</b>", st["body"]))
            for c in challenges:
                elements.append(Paragraph(f"• {c} — Requires conscious effort", st["body"]))
            elements.append(Spacer(1, 8))

        elements.append(Paragraph(
            "Remember: Vedic astrology provides guidance, not determinism. "
            "A successful relationship is built on mutual respect, communication, and shared values. "
            "This report is a tool for understanding potential dynamics — your free will shapes the outcome.",
            st["small"],
        ))
        elements.append(Spacer(1, 16))
        elements.append(Paragraph(
            f"<i>— Generated by <b>Luck</b> • {date.today().strftime('%d %B %Y')}</i>",
            st["footer"],
        ))
        return elements
