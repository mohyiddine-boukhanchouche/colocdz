from decimal import ROUND_HALF_UP, Decimal

from app.domain.money import CENT, validate_amount


def convert(amount: Decimal, rate: Decimal) -> Decimal:
    """Convert ``amount`` to DZD at ``rate``, rounded half up to the centime.

    The product is rounded once, at the end, to two decimal places. ROUND_HALF_UP
    is used because money must never keep fractional centimes and the spec
    requires half a centime to round away from zero consistently; deciding the
    rounding at the expense level (not per share) keeps the DZD total exact.
    """
    validate_amount(amount, name="amount")
    if not isinstance(rate, Decimal):
        raise TypeError("rate must be a Decimal")
    if not rate.is_finite() or rate <= 0:
        raise ValueError("rate must be a positive finite Decimal")
    return (amount * rate).quantize(CENT, rounding=ROUND_HALF_UP)
