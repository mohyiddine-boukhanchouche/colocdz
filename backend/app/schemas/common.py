from decimal import Decimal, InvalidOperation
from typing import Annotated

from pydantic import Field

from app.domain.money import MAX_ORIGINAL_AMOUNT, validate_amount

MAX_ID = 2_147_483_647
Id = Annotated[int, Field(ge=1, le=MAX_ID)]


def parse_money_string(
    value: object,
    *,
    name: str,
    max_amount: Decimal = MAX_ORIGINAL_AMOUNT,
) -> Decimal:
    if isinstance(value, bool) or isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a decimal string")
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, str):
        try:
            amount = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError(f"{name} must be a valid decimal") from exc
    else:
        raise ValueError(f"{name} must be a decimal string")
    try:
        validate_amount(amount, name=name)
    except (TypeError, ValueError) as exc:
        raise ValueError(str(exc)) from exc
    if amount > max_amount:
        raise ValueError(f"{name} must not exceed {max_amount}")
    return amount
