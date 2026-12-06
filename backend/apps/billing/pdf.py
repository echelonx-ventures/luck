"""PDF generation for invoices using WeasyPrint."""

import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from apps.billing.models import Currency, Invoice
from jinja2 import Environment, FileSystemLoader, select_autoescape


class InvoicePDFGenerator:
    """Generate PDF invoices from templates."""

    def __init__(self, template_dir: str | None = None):
        if template_dir is None:
            # Default to templates directory alongside this module
            template_dir = str(Path(__file__).parent / "templates" / "invoices")

        self.template_dir = Path(template_dir)
        self.template_dir.mkdir(parents=True, exist_ok=True)

        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def _get_default_template(self) -> str:
        """Return default HTML template for invoices."""
        return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Invoice {{ invoice.number }}</title>
    <style>
        @page {
            size: A4;
            margin: 2cm;
        }
        body {
            font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
            font-size: 12px;
            line-height: 1.5;
            color: #333;
            margin: 0;
            padding: 0;
        }
        .header {
            display: flex;
            justify-content: space-between;
            margin-bottom: 40px;
            padding-bottom: 20px;
            border-bottom: 2px solid #2c3e50;
        }
        .company-info h1 {
            margin: 0;
            font-size: 28px;
            color: #2c3e50;
        }
        .company-info p {
            margin: 4px 0;
            color: #666;
        }
        .invoice-title {
            text-align: right;
        }
        .invoice-title h2 {
            margin: 0;
            font-size: 24px;
            color: #2c3e50;
        }
        .invoice-title .invoice-number {
            font-size: 14px;
            color: #666;
            margin-top: 4px;
        }
        .invoice-meta {
            display: flex;
            justify-content: space-between;
            margin-bottom: 30px;
        }
        .meta-block h4 {
            margin: 0 0 8px 0;
            font-size: 11px;
            text-transform: uppercase;
            color: #999;
            letter-spacing: 0.5px;
        }
        .meta-block p {
            margin: 4px 0;
            font-size: 13px;
        }
        .meta-block .label {
            color: #666;
            display: inline-block;
            width: 100px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 30px;
        }
        th, td {
            padding: 12px 8px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }
        th {
            background-color: #f8f9fa;
            font-weight: 600;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: #666;
        }
        td {
            font-size: 13px;
        }
        tr:last-child td {
            border-bottom: 2px solid #2c3e50;
        }
        .text-right {
            text-align: right;
        }
        .totals {
            width: 300px;
            margin-left: auto;
        }
        .totals table {
            width: 100%;
        }
        .totals th, .totals td {
            padding: 8px 12px;
        }
        .totals .total-row {
            font-weight: 700;
            font-size: 14px;
            border-top: 2px solid #2c3e50;
            border-bottom: none;
        }
        .notes {
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #eee;
        }
        .notes h4 {
            margin: 0 0 8px 0;
            font-size: 11px;
            text-transform: uppercase;
            color: #999;
            letter-spacing: 0.5px;
        }
        .footer {
            margin-top: 60px;
            padding-top: 20px;
            border-top: 1px solid #eee;
            text-align: center;
            font-size: 11px;
            color: #999;
        }
        .badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 10px;
            font-weight: 600;
            text-transform: uppercase;
        }
        .badge-paid { background: #d4edda; color: #155724; }
        .badge-draft { background: #fff3cd; color: #856404; }
        .badge-open { background: #cce5ff; color: #004085; }
        .badge-void { background: #f8d7da; color: #721c24; }
    </style>
</head>
<body>
    <div class="header">
        <div class="company-info">
            <h1>{{ company_name }}</h1>
            <p>{{ company_address }}</p>
            <p>{{ company_email }} | {{ company_phone }}</p>
        </div>
        <div class="invoice-title">
            <h2>INVOICE</h2>
            <div class="invoice-number">{{ invoice.number }}</div>
            <span class="badge badge-{{ invoice.status }}">{{ invoice.status|upper }}</span>
        </div>
    </div>

    <div class="invoice-meta">
        <div class="meta-block">
            <h4>Bill To</h4>
            <p><strong>{{ tenant.name }}</strong></p>
            {% if tenant.address %}
            <p>{{ tenant.address }}</p>
            {% endif %}
            {% if tenant.email %}
            <p>{{ tenant.email }}</p>
            {% endif %}
            {% if tenant.gst_number %}
            <p>GSTIN: {{ tenant.gst_number }}</p>
            {% endif %}
        </div>
        <div class="meta-block">
            <h4>Invoice Details</h4>
            <p>
                <span class="label">Date:</span>
                {{ invoice.invoice_date.strftime('%B %d, %Y') }}
            </p>
            <p>
                <span class="label">Due Date:</span>
                {% if invoice.due_date %}
                    {{ invoice.due_date.strftime('%B %d, %Y') }}
                {% else %}
                    N/A
                {% endif %}
            </p>
            <p>
                <span class="label">Period:</span>
                {{ invoice.period_start.strftime('%B %d, %Y') }} -
                {{ invoice.period_end.strftime('%B %d, %Y') }}
            </p>
            <p>
                <span class="label">Currency:</span>
                {{ invoice.currency|upper }}
            </p>
        </div>
    </div>

    <table>
        <thead>
            <tr>
                <th style="width: 50%;">Description</th>
                <th style="width: 15%;">Quantity</th>
                <th style="width: 17.5%;">Unit Price</th>
                <th style="width: 17.5%;">Amount</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>
                    <strong>{{ plan.name }}</strong>
                    {% if plan.description %}
                        <br><small>{{ plan.description }}</small>
                    {% endif %}
                    <br>
                    <small>
                        Billing Period:
                        {{ invoice.period_start.strftime('%B %d, %Y') }} -
                        {{ invoice.period_end.strftime('%B %d, %Y') }}
                    </small>
                </td>
                <td class="text-right">1</td>
                <td class="text-right">
                    {{ format_currency(invoice.subtotal, invoice.currency) }}
                </td>
                <td class="text-right">
                    {{ format_currency(invoice.subtotal, invoice.currency) }}
                </td>
            </tr>
        </tbody>
    </table>

    <div class="totals">
        <table>
            <tr>
                <th>Subtotal</th>
                <td class="text-right">
                    {{ format_currency(invoice.subtotal, invoice.currency) }}
                </td>
            </tr>
            {% if invoice.tax > 0 %}
            <tr>
                <th>Tax</th>
                <td class="text-right">
                    {{ format_currency(invoice.tax, invoice.currency) }}
                </td>
            </tr>
            {% endif %}
            <tr class="total-row">
                <th>Total</th>
                <td class="text-right">
                    {{ format_currency(invoice.total, invoice.currency) }}
                </td>
            </tr>
        </table>
    </div>

    {% if invoice.notes %}
    <div class="notes">
        <h4>Notes</h4>
        <p>{{ invoice.notes }}</p>
    </div>
    {% endif %}

    <div class="footer">
        <p>Thank you for your business!</p>
        <p>Invoice generated on {{ now.strftime('%B %d, %Y at %H:%M UTC') }}</p>
    </div>
</body>
</html>
"""

    def _ensure_template_exists(self) -> None:
        """Ensure default template exists."""
        template_path = self.template_dir / "invoice.html"
        if not template_path.exists():
            template_path.write_text(self._get_default_template())

    def generate_invoice_html(self, invoice: Invoice, tenant, plan) -> str:
        """Generate HTML for an invoice."""
        self._ensure_template_exists()

        template = self.env.get_template("invoice.html")

        # Company info from settings (could be configurable per tenant)
        company_name = os.getenv("INVOICE_COMPANY_NAME", "Luck Vedic Astrology")
        company_address = os.getenv("INVOICE_COMPANY_ADDRESS", "123 Astrology Lane, Mumbai, India")
        company_email = os.getenv("INVOICE_COMPANY_EMAIL", "billing@luck.example.com")
        company_phone = os.getenv("INVOICE_COMPANY_PHONE", "+91 22 1234 5678")

        return template.render(
            invoice=invoice,
            tenant=tenant,
            plan=plan,
            company_name=company_name,
            company_address=company_address,
            company_email=company_email,
            company_phone=company_phone,
            now=datetime.now(),
            format_currency=self._format_currency,
        )

    def _format_currency(self, amount: Decimal, currency: Currency) -> str:
        """Format currency amount with symbol."""
        symbols = {
            Currency.usd: "$",
            Currency.eur: "€",
            Currency.inr: "₹",
            Currency.gbp: "£",
            Currency.cad: "CA$",
            Currency.aud: "A$",
            Currency.jpy: "¥",
            Currency.sgd: "S$",
        }
        symbol = symbols.get(currency, currency.upper() + " ")
        if currency == Currency.jpy:
            return f"{symbol}{amount:,.0f}"
        return f"{symbol}{amount:,.2f}"

    def generate_pdf(self, invoice: Invoice, tenant, plan) -> bytes:
        """Generate PDF bytes for an invoice."""
        try:
            from weasyprint import CSS, HTML
            from weasyprint.text.fonts import FontConfiguration
        except ImportError as e:
            raise RuntimeError("WeasyPrint is not installed. Run: pip install weasyprint") from e

        html_content = self.generate_invoice_html(invoice, tenant, plan)

        font_config = FontConfiguration()
        html = HTML(string=html_content, base_url=str(self.template_dir))
        css = CSS(string="""
            @font-face {
                font-family: 'DejaVu Sans';
                src: url(
                    'https://fonts.gstatic.com/s/dejavusans/v25/'
                    '0YwdF9Tj3S2uQcM5sffJTBjpKQ.woff2'
                ) format('woff2');
            }
        """, font_config=font_config)

        pdf_bytes = html.write_pdf(
            stylesheets=[css],
            font_config=font_config,
        )

        return pdf_bytes

    def save_pdf(self, invoice: Invoice, tenant, plan, output_path: str) -> str:
        """Generate and save PDF to file."""
        pdf_bytes = self.generate_pdf(invoice, tenant, plan)
        Path(output_path).write_bytes(pdf_bytes)
        return output_path


# Global instance
pdf_generator = InvoicePDFGenerator()
