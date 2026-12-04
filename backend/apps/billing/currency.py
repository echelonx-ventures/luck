"""Multi-currency support with exchange rate management."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from apps.billing.models import Currency, ExchangeRate


@dataclass
class ConversionResult:
    """Result of a currency conversion."""
    from_amount: Decimal
    from_currency: Currency
    to_amount: Decimal
    to_currency: Currency
    rate: Decimal
    rate_date: datetime
    rate_source: str


# Default exchange rates (fallback when no live rates available)
# These are approximate rates and should be updated regularly
DEFAULT_EXCHANGE_RATES: dict[str, dict[str, Decimal]] = {
    "USD": {
        "EUR": Decimal("0.92"),
        "INR": Decimal("83.12"),
        "GBP": Decimal("0.79"),
        "CAD": Decimal("1.36"),
        "AUD": Decimal("1.53"),
        "JPY": Decimal("151.50"),
        "SGD": Decimal("1.34"),
    },
    "EUR": {
        "USD": Decimal("1.09"),
        "INR": Decimal("90.35"),
        "GBP": Decimal("0.86"),
        "CAD": Decimal("1.48"),
        "AUD": Decimal("1.66"),
        "JPY": Decimal("164.67"),
        "SGD": Decimal("1.46"),
    },
    "INR": {
        "USD": Decimal("0.012"),
        "EUR": Decimal("0.011"),
        "GBP": Decimal("0.0095"),
        "CAD": Decimal("0.016"),
        "AUD": Decimal("0.018"),
        "JPY": Decimal("1.82"),
        "SGD": Decimal("0.016"),
    },
    "GBP": {
        "USD": Decimal("1.27"),
        "EUR": Decimal("1.16"),
        "INR": Decimal("105.00"),
        "CAD": Decimal("1.72"),
        "AUD": Decimal("1.94"),
        "JPY": Decimal("192.00"),
        "SGD": Decimal("1.70"),
    },
    "CAD": {
        "USD": Decimal("0.74"),
        "EUR": Decimal("0.68"),
        "INR": Decimal("61.00"),
        "GBP": Decimal("0.58"),
        "AUD": Decimal("1.13"),
        "JPY": Decimal("111.50"),
        "SGD": Decimal("0.99"),
    },
    "AUD": {
        "USD": Decimal("0.65"),
        "EUR": Decimal("0.60"),
        "INR": Decimal("54.20"),
        "GBP": Decimal("0.52"),
        "CAD": Decimal("0.89"),
        "JPY": Decimal("99.00"),
        "SGD": Decimal("0.88"),
    },
    "JPY": {
        "USD": Decimal("0.0066"),
        "EUR": Decimal("0.0061"),
        "INR": Decimal("0.55"),
        "GBP": Decimal("0.0052"),
        "CAD": Decimal("0.0090"),
        "AUD": Decimal("0.010"),
        "SGD": Decimal("0.0088"),
    },
    "SGD": {
        "USD": Decimal("0.75"),
        "EUR": Decimal("0.69"),
        "INR": Decimal("62.00"),
        "GBP": Decimal("0.59"),
        "CAD": Decimal("1.01"),
        "AUD": Decimal("1.14"),
        "JPY": Decimal("113.00"),
    },
}


class CurrencyService:
    """Service for currency conversion and exchange rate management."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_exchange_rate(
        self,
        from_currency: Currency,
        to_currency: Currency,
        date: Optional[datetime] = None,
    ) -> Optional[ExchangeRate]:
        """Get exchange rate from database."""
        if from_currency == to_currency:
            return None  # No conversion needed

        date = date or datetime.now(timezone.utc)
        # Get the most recent rate on or before the requested date
        result = await self.session.execute(
            select(ExchangeRate).where(
                and_(
                    ExchangeRate.base_currency == from_currency,
                    ExchangeRate.target_currency == to_currency,
                    ExchangeRate.date <= date,
                    ExchangeRate.is_active == True,
                )
            ).order_by(desc(ExchangeRate.date)).limit(1)
        )
        return result.scalar_one_or_none()

    async def convert(
        self,
        amount: Decimal,
        from_currency: Currency,
        to_currency: Currency,
        date: Optional[datetime] = None,
    ) -> ConversionResult:
        """Convert amount from one currency to another."""
        if from_currency == to_currency:
            return ConversionResult(
                from_amount=amount,
                from_currency=from_currency,
                to_amount=amount,
                to_currency=to_currency,
                rate=Decimal("1"),
                rate_date=date or datetime.now(timezone.utc),
                rate_source="same_currency",
            )

        # Try to get rate from database
        exchange_rate = await self.get_exchange_rate(from_currency, to_currency, date)

        if exchange_rate:
            rate = exchange_rate.rate
            rate_date = exchange_rate.date
            rate_source = exchange_rate.source
        else:
            # Fall back to default rates
            rate = self._get_default_rate(from_currency, to_currency)
            rate_date = date or datetime.now(timezone.utc)
            rate_source = "default"

        # Convert and round to 2 decimal places
        to_amount = (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return ConversionResult(
            from_amount=amount,
            from_currency=from_currency,
            to_amount=to_amount,
            to_currency=to_currency,
            rate=rate,
            rate_date=rate_date,
            rate_source=rate_source,
        )

    def _get_default_rate(self, from_currency: Currency, to_currency: Currency) -> Decimal:
        """Get default exchange rate from hardcoded values."""
        from_str = from_currency.value.upper()
        to_str = to_currency.value.upper()

        if from_str in DEFAULT_EXCHANGE_RATES and to_str in DEFAULT_EXCHANGE_RATES[from_str]:
            return DEFAULT_EXCHANGE_RATES[from_str][to_str]

        # Try inverse
        if to_str in DEFAULT_EXCHANGE_RATES and from_str in DEFAULT_EXCHANGE_RATES[to_str]:
            return Decimal("1") / DEFAULT_EXCHANGE_RATES[to_str][from_str]

        # Ultimate fallback
        return Decimal("1")

    async def set_exchange_rate(
        self,
        base_currency: Currency,
        target_currency: Currency,
        rate: Decimal,
        date: Optional[datetime] = None,
        source: str = "manual",
    ) -> ExchangeRate:
        """Set or update an exchange rate."""
        date = date or datetime.now(timezone.utc)

        # Check if rate exists for this date
        result = await self.session.execute(
            select(ExchangeRate).where(
                and_(
                    ExchangeRate.base_currency == base_currency,
                    ExchangeRate.target_currency == target_currency,
                    ExchangeRate.date == date.replace(hour=0, minute=0, second=0, microsecond=0),
                )
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.rate = rate
            existing.source = source
            existing.is_active = True
            await self.session.flush()
            return existing
        else:
            new_rate = ExchangeRate(
                base_currency=base_currency,
                target_currency=target_currency,
                rate=rate,
                source=source,
                date=date.replace(hour=0, minute=0, second=0, microsecond=0),
                is_active=True,
            )
            self.session.add(new_rate)
            await self.session.flush()
            return new_rate

    async def get_latest_rates(
        self,
        base_currency: Currency = Currency.usd,
        limit: int = 50,
    ) -> list[ExchangeRate]:
        """Get latest exchange rates for a base currency."""
        # Get latest date for each target currency
        subq = (
            select(
                ExchangeRate.target_currency,
                ExchangeRate.date.label("max_date")
            )
            .where(
                and_(
                    ExchangeRate.base_currency == base_currency,
                    ExchangeRate.is_active == True,
                )
            )
            .group_by(ExchangeRate.target_currency)
            .subquery()
        )

        result = await self.session.execute(
            select(ExchangeRate)
            .join(
                subq,
                and_(
                    ExchangeRate.target_currency == subq.c.target_currency,
                    ExchangeRate.date == subq.c.max_date,
                    ExchangeRate.base_currency == base_currency,
                )
            )
            .where(ExchangeRate.is_active == True)
            .order_by(ExchangeRate.target_currency)
            .limit(limit)
        )
        return result.scalars().all()

    async def convert_invoice_amounts(
        self,
        invoice,
        target_currency: Currency,
        date: Optional[datetime] = None,
    ) -> dict:
        """Convert all invoice amounts to target currency."""
        date = date or invoice.invoice_date

        subtotal_converted = await self.convert(invoice.subtotal, invoice.currency, target_currency, date)
        tax_converted = await self.convert(invoice.tax, invoice.currency, target_currency, date)
        total_converted = await self.convert(invoice.total, invoice.currency, target_currency, date)

        return {
            "original_currency": invoice.currency.value,
            "target_currency": target_currency.value,
            "conversion_date": date.isoformat(),
            "subtotal": {
                "original": str(invoice.subtotal),
                "converted": str(subtotal_converted.to_amount),
            },
            "tax": {
                "original": str(invoice.tax),
                "converted": str(tax_converted.to_amount),
            },
            "total": {
                "original": str(invoice.total),
                "converted": str(total_converted.to_amount),
            },
            "rate": str(subtotal_converted.rate),
            "rate_source": subtotal_converted.rate_source,
        }


# Currency display info
CURRENCY_INFO: dict[Currency, dict] = {
    Currency.usd: {"symbol": "$", "name": "US Dollar", "code": "USD", "decimal_places": 2},
    Currency.eur: {"symbol": "€", "name": "Euro", "code": "EUR", "decimal_places": 2},
    Currency.inr: {"symbol": "₹", "name": "Indian Rupee", "code": "INR", "decimal_places": 2},
    Currency.gbp: {"symbol": "£", "name": "British Pound", "code": "GBP", "decimal_places": 2},
    Currency.cad: {"symbol": "C$", "name": "Canadian Dollar", "code": "CAD", "decimal_places": 2},
    Currency.aud: {"symbol": "A$", "name": "Australian Dollar", "code": "AUD", "decimal_places": 2},
    Currency.jpy: {"symbol": "¥", "name": "Japanese Yen", "code": "JPY", "decimal_places": 0},
    Currency.sgd: {"symbol": "S$", "name": "Singapore Dollar", "code": "SGD", "decimal_places": 2},
}


def format_currency(amount: Decimal, currency: Currency) -> str:
    """Format amount with currency symbol."""
    info = CURRENCY_INFO.get(currency, {"symbol": currency.value.upper(), "decimal_places": 2})
    decimal_places = info["decimal_places"]
    symbol = info["symbol"]

    if decimal_places == 0:
        formatted = f"{amount.quantize(Decimal('1'), rounding=ROUND_HALF_UP):,}"
    else:
        formatted = f"{amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,}"

    return f"{symbol}{formatted}"