from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, DecimalException

from sqlalchemy.orm import Session

from app.clients.frankfurter import FetchedRate, FrankfurterClient, FrankfurterError
from app.core.dates import today_algiers
from app.repositories import rate_repository
from app.schemas.currency import CurrencyRateRead

SUPPORTED_CURRENCIES = frozenset({"DZD", "EUR", "USD"})
RATE_QUANTUM = Decimal("0.00000001")
MAX_RATE = Decimal("9999999999.99999999")


class ExchangeRateUnavailableError(Exception):
    pass


class UnsupportedCurrencyError(Exception):
    pass


class FutureRateDateError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class RateQuote:
    base: str
    quote: str
    rate_date: date
    source_date: date
    rate: Decimal


def quantize_rate(rate: Decimal) -> Decimal:
    if not isinstance(rate, Decimal) or not rate.is_finite() or rate <= 0:
        raise ExchangeRateUnavailableError
    try:
        quantized = rate.quantize(RATE_QUANTUM, rounding=ROUND_HALF_UP)
    except DecimalException as exc:
        raise ExchangeRateUnavailableError from exc
    if quantized <= 0 or quantized > MAX_RATE:
        raise ExchangeRateUnavailableError
    return quantized


def _validate_fetched(fetched: FetchedRate, base: str, quote: str) -> None:
    if fetched.base != base or fetched.quote != quote:
        raise ExchangeRateUnavailableError
    if not isinstance(fetched.date, date):
        raise ExchangeRateUnavailableError


def get_rate(
    db: Session,
    base_currency: str,
    rate_date: date,
    client: FrankfurterClient,
) -> RateQuote:
    """Resolve DZD per 1 unit of ``base_currency`` for ``rate_date``.

    The DZD pair short-circuits to 1. Cache hits avoid any HTTP call. A fresh
    rate is quantized to 8 decimals before it is stored, and the same quantized
    value is returned so expense conversion always matches the stored rate.
    The caller owns the transaction boundary (no commit here).
    """
    base = base_currency.upper()
    quote = "DZD"
    if base == quote:
        return RateQuote(
            base=quote,
            quote=quote,
            rate_date=rate_date,
            source_date=rate_date,
            rate=Decimal("1.00000000"),
        )

    cached = rate_repository.get_by_pair_and_date(db, base, quote, rate_date)
    if cached is not None:
        return RateQuote(
            base=cached.base_currency,
            quote=cached.target_currency,
            rate_date=cached.rate_date,
            source_date=cached.source_date,
            rate=quantize_rate(cached.rate),
        )

    try:
        fetched = client.fetch_rate(base, quote, rate_date)
        _validate_fetched(fetched, base, quote)
        rate = quantize_rate(fetched.rate)
    except FrankfurterError as exc:
        raise ExchangeRateUnavailableError from exc

    rate_repository.insert_if_absent(
        db,
        base_currency=base,
        target_currency=quote,
        rate_date=rate_date,
        source_date=fetched.date,
        rate=rate,
    )
    return RateQuote(
        base=base,
        quote=quote,
        rate_date=rate_date,
        source_date=fetched.date,
        rate=rate,
    )


def get_rate_for_api(
    db: Session,
    base_currency: str,
    rate_date: date,
    client: FrankfurterClient,
) -> CurrencyRateRead:
    base = base_currency.strip().upper()
    if base not in SUPPORTED_CURRENCIES:
        raise UnsupportedCurrencyError
    if rate_date > today_algiers():
        raise FutureRateDateError
    try:
        quote = get_rate(db, base, rate_date, client)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return CurrencyRateRead(
        date=quote.source_date,
        base=quote.base,
        quote=quote.quote,
        rate=quote.rate,
        rate_date=quote.rate_date,
        source_date=quote.source_date,
    )
