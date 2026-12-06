"""Tax calculation service for GST, VAT, and other tax regimes."""

from dataclasses import dataclass
from decimal import Decimal

from apps.tenant.models import Tenant


@dataclass
class TaxRate:
    """Tax rate information."""
    rate: Decimal  # e.g., Decimal("0.18") for 18%
    tax_type: str  # gst, vat, sales_tax
    country: str   # ISO country code
    region: str | None = None  # State/province
    description: str | None = None


@dataclass
class TaxBreakdown:
    """Detailed tax breakdown."""
    subtotal: Decimal
    tax_amount: Decimal
    total: Decimal
    rates: list[TaxRate]
    tax_number: str | None = None


# Default tax rates by country (can be overridden by tenant settings)
DEFAULT_TAX_RATES: dict[str, list[TaxRate]] = {
    "IN": [  # India - GST
        TaxRate(rate=Decimal("0.18"), tax_type="gst", country="IN", description="Standard GST 18%"),
        TaxRate(rate=Decimal("0.12"), tax_type="gst", country="IN", description="GST 12%"),
        TaxRate(rate=Decimal("0.05"), tax_type="gst", country="IN", description="GST 5%"),
        TaxRate(rate=Decimal("0.28"), tax_type="gst", country="IN", description="GST 28%"),
    ],
    "GB": [  # UK - VAT
        TaxRate(rate=Decimal("0.20"), tax_type="vat", country="GB", description="Standard VAT 20%"),
        TaxRate(rate=Decimal("0.05"), tax_type="vat", country="GB", description="Reduced VAT 5%"),
    ],
    "DE": [  # Germany - VAT
        TaxRate(
            rate=Decimal("0.19"),
            tax_type="vat",
            country="DE",
            description="Standard VAT 19%",
        ),
        TaxRate(
            rate=Decimal("0.07"),
            tax_type="vat",
            country="DE",
            description="Reduced VAT 7%",
        ),
    ],
    "FR": [  # France - VAT
        TaxRate(
            rate=Decimal("0.20"),
            tax_type="vat",
            country="FR",
            description="Standard VAT 20%",
        ),
        TaxRate(
            rate=Decimal("0.10"),
            tax_type="vat",
            country="FR",
            description="Reduced VAT 10%",
        ),
        TaxRate(
            rate=Decimal("0.055"),
            tax_type="vat",
            country="FR",
            description="Super reduced VAT 5.5%",
        ),
    ],
    "US": [  # US - Sales Tax (varies by state)
        TaxRate(
            rate=Decimal("0.00"),
            tax_type="sales_tax",
            country="US",
            description="No tax (default)",
        ),
    ],
    "CA": [  # Canada - GST/HST
        TaxRate(
            rate=Decimal("0.05"),
            tax_type="gst",
            country="CA",
            description="Federal GST 5%",
        ),
        TaxRate(
            rate=Decimal("0.13"),
            tax_type="hst",
            country="CA",
            region="ON",
            description="HST Ontario 13%",
        ),
        TaxRate(
            rate=Decimal("0.15"),
            tax_type="hst",
            country="CA",
            region="NS,NB,NL,PE",
            description="HST Atlantic 15%",
        ),
    ],
    "AU": [  # Australia - GST
        TaxRate(
            rate=Decimal("0.10"),
            tax_type="gst",
            country="AU",
            description="GST 10%",
        ),
    ],
    "SG": [  # Singapore - GST
        TaxRate(
            rate=Decimal("0.09"),
            tax_type="gst",
            country="SG",
            description="GST 9%",
        ),
    ],
    "AE": [  # UAE - VAT
        TaxRate(
            rate=Decimal("0.05"),
            tax_type="vat",
            country="AE",
            description="VAT 5%",
        ),
    ],
    "ZA": [  # South Africa - VAT
        TaxRate(
            rate=Decimal("0.15"),
            tax_type="vat",
            country="ZA",
            description="VAT 15%",
        ),
    ],
}


class TaxService:
    """Service for calculating taxes based on tenant location and tax registration."""

    def __init__(self):
        # In production, this would load from database/tenant settings
        self.custom_rates: dict[int, list[TaxRate]] = {}

    def get_tax_rates_for_tenant(self, tenant: Tenant) -> list[TaxRate]:
        """Get applicable tax rates for a tenant."""
        # Check for custom rates first
        if tenant.id in self.custom_rates:
            return self.custom_rates[tenant.id]

        # Determine country from tenant
        country = tenant.country or "US"
        region = tenant.state or tenant.region

        # Get default rates for country
        rates = DEFAULT_TAX_RATES.get(country, DEFAULT_TAX_RATES["US"])

        # Filter by region if applicable
        if region:
            regional_rates = [r for r in rates if r.region and region in r.region.split(",")]
            if regional_rates:
                return regional_rates

        return rates

    def calculate_tax(
        self,
        subtotal: Decimal,
        tenant: Tenant,
        tax_rate: Decimal | None = None,
        tax_type: str | None = None,
    ) -> TaxBreakdown:
        """Calculate tax for an invoice subtotal."""
        rates = self.get_tax_rates_for_tenant(tenant)

        # Use provided rate or default to first applicable rate
        if tax_rate is not None:
            applied_rate = TaxRate(
                rate=tax_rate,
                tax_type=tax_type or rates[0].tax_type if rates else "vat",
                country=tenant.country or "US",
                region=tenant.state or tenant.region,
            )
        else:
            applied_rate = rates[0] if rates else TaxRate(
                rate=Decimal(0), tax_type="none", country="US"
            )

        tax_amount = (subtotal * applied_rate.rate).quantize(Decimal("0.01"))
        total = subtotal + tax_amount

        # Build breakdown dict for potential debugging
        breakdown = {
            "subtotal": str(subtotal),
            "tax_rate": str(applied_rate.rate),
            "tax_type": applied_rate.tax_type,
            "tax_amount": str(tax_amount),
            "total": str(total),
            "country": applied_rate.country,
            "region": applied_rate.region,
            "description": applied_rate.description,
        }

        if tenant.tax_number:
            breakdown["tax_number"] = tenant.tax_number

        # Use the breakdown to construct the return value
        return TaxBreakdown(
            subtotal=subtotal,
            tax_amount=tax_amount,
            total=total,
            rates=[applied_rate],
            tax_number=tenant.tax_number,
        )

    def calculate_gst_india(
        self,
        subtotal: Decimal,
        tenant: Tenant,
        gst_rate: Decimal = Decimal("0.18"),  # Default 18%
        is_interstate: bool = False,
    ) -> TaxBreakdown:
        """Calculate Indian GST (CGST + SGST for intra-state, IGST for inter-state)."""
        if is_interstate:
            # IGST (Integrated GST) for inter-state
            igst_amount = (subtotal * gst_rate).quantize(Decimal("0.01"))
            _breakdown = {
                "subtotal": str(subtotal),
                "gst_type": "igst",
                "igst_rate": str(gst_rate),
                "igst_amount": str(igst_amount),
                "total": str(subtotal + igst_amount),
                "country": "IN",
                "tax_number": tenant.tax_number,
            }
            # _breakdown kept for documentation/debugging
            return TaxBreakdown(
                subtotal=subtotal,
                tax_amount=igst_amount,
                total=subtotal + igst_amount,
                rates=[
                    TaxRate(
                        rate=gst_rate,
                        tax_type="igst",
                        country="IN",
                        description=f"IGST {gst_rate * 100}%",
                    )
                ],
                tax_number=tenant.tax_number,
            )
        else:
            # CGST + SGST for intra-state (split equally)
            half_rate = gst_rate / 2
            cgst_amount = (subtotal * half_rate).quantize(Decimal("0.01"))
            sgst_amount = (subtotal * half_rate).quantize(Decimal("0.01"))
            total_tax = cgst_amount + sgst_amount

            _breakdown = {
                "subtotal": str(subtotal),
                "gst_type": "cgst_sgst",
                "cgst_rate": str(half_rate),
                "cgst_amount": str(cgst_amount),
                "sgst_rate": str(half_rate),
                "sgst_amount": str(sgst_amount),
                "total_tax": str(total_tax),
                "total": str(subtotal + total_tax),
                "country": "IN",
                "tax_number": tenant.tax_number,
            }
            # _breakdown kept for documentation/debugging
            return TaxBreakdown(
                subtotal=subtotal,
                tax_amount=total_tax,
                total=subtotal + total_tax,
                rates=[
                    TaxRate(
                        rate=half_rate,
                        tax_type="cgst",
                        country="IN",
                        region=tenant.state,
                        description=f"CGST {half_rate * 100}%",
                    ),
                    TaxRate(
                        rate=half_rate,
                        tax_type="sgst",
                        country="IN",
                        region=tenant.state,
                        description=f"SGST {half_rate * 100}%",
                    ),
                ],
                tax_number=tenant.tax_number,
            )

    def calculate_vat_eu(
        self,
        subtotal: Decimal,
        tenant: Tenant,
        vat_rate: Decimal | None = None,
    ) -> TaxBreakdown:
        """Calculate EU VAT."""
        rates = self.get_tax_rates_for_tenant(tenant)
        applied_rate = vat_rate or (rates[0].rate if rates else Decimal(0))

        vat_amount = (subtotal * applied_rate).quantize(Decimal("0.01"))
        total = subtotal + vat_amount

        _breakdown = {
            "subtotal": str(subtotal),
            "vat_rate": str(applied_rate),
            "vat_amount": str(vat_amount),
            "total": str(total),
            "country": tenant.country,
            "tax_number": tenant.tax_number,  # VAT ID
            "reverse_charge": tenant.tax_number is not None,  # B2B reverse charge
        }
        # _breakdown kept for documentation/debugging
        return TaxBreakdown(
            subtotal=subtotal,
            tax_amount=vat_amount,
            total=total,
            rates=[
                TaxRate(
                    rate=applied_rate,
                    tax_type="vat",
                    country=tenant.country or "EU",
                    description=f"VAT {applied_rate * 100}%",
                )
            ],
            tax_number=tenant.tax_number,
        )

    def apply_tax_to_invoice(self, invoice, tenant: Tenant) -> None:
        """Apply tax calculation to an invoice model."""
        breakdown = self.calculate_tax(invoice.subtotal, tenant)

        invoice.tax = breakdown.tax_amount
        invoice.total = breakdown.total
        invoice.tax_rate = breakdown.rates[0].rate if breakdown.rates else Decimal(0)
        invoice.tax_type = breakdown.rates[0].tax_type if breakdown.rates else "none"
        invoice.tax_country = breakdown.rates[0].country if breakdown.rates else "US"
        invoice.tax_region = breakdown.rates[0].region
        invoice.tax_number = tenant.tax_number
        invoice.tax_breakdown = {
            "subtotal": str(breakdown.subtotal),
            "tax_amount": str(breakdown.tax_amount),
            "total": str(breakdown.total),
            "rates": [
                {
                    "rate": str(r.rate),
                    "type": r.tax_type,
                    "country": r.country,
                    "region": r.region,
                    "description": r.description,
                }
                for r in breakdown.rates
            ],
            "tax_number": breakdown.tax_number,
        }


# Global instance
tax_service = TaxService()
