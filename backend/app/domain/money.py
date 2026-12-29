from decimal import Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_ORIGINAL_AMOUNT = Decimal("9999999999.99")
MAX_DZD_AMOUNT = Decimal("9999999999999999.99")


def validate_money(value: Decimal, *, name: str = "amount") -> None:
    """Require a finite Decimal with at most two decimal places.

    Money never goes through binary floating point, and a third decimal place is
    rejected instead of silently rounded: the caller must decide how to round.
    """
    if not isinstance(value, Decimal):
        raise TypeError(f"{name} must be a Decimal")
    if not value.is_finite():
        raise ValueError(f"{name} must be finite")
    if value.as_tuple().exponent < -2:
        raise ValueError(f"{name} must have at most 2 decimal places")


def validate_amount(value: Decimal, *, allow_zero: bool = False, name: str = "amount") -> None:
    """Require a valid money value that is positive (or non-negative if allowed)."""
    validate_money(value, name=name)
    if value < 0:
        raise ValueError(f"{name} must not be negative")
    if value == 0 and not allow_zero:
        raise ValueError(f"{name} must be positive")


def to_centimes(value: Decimal, *, allow_zero: bool = False, name: str = "amount") -> int:
    """Convert a validated 2-decimal amount into exact integer centimes."""
    validate_amount(value, allow_zero=allow_zero, name=name)
    return int(value * 100)


def from_centimes(centimes: int) -> Decimal:
    """Render integer centimes as a Decimal that always has two decimal places."""
    return Decimal(centimes) * CENT
