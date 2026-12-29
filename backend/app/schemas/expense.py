from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.dates import today_algiers
from app.domain.money import MAX_ORIGINAL_AMOUNT, validate_amount
from app.schemas.common import Id


def _parse_money_value(value: object, *, name: str) -> Decimal:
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
    if amount > MAX_ORIGINAL_AMOUNT:
        raise ValueError(f"{name} must not exceed 9999999999.99")
    return amount


class ExpenseParticipantInput(BaseModel):
    user_id: Id
    amount: Decimal | None = None

    @field_validator("amount", mode="before")
    @classmethod
    def parse_amount(cls, value: object) -> Decimal | None:
        if value is None:
            return None
        return _parse_money_value(value, name="participant amount")


class ExpenseCreate(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal
    currency: Literal["DZD", "EUR", "USD"]
    paid_by: Id
    expense_date: date = Field(default_factory=today_algiers)
    split_type: Literal["equal", "custom"]
    participants: list[ExpenseParticipantInput] = Field(min_length=1)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("description must not be blank")
        return stripped

    @field_validator("amount", mode="before")
    @classmethod
    def parse_amount(cls, value: object) -> Decimal:
        return _parse_money_value(value, name="amount")

    @field_validator("expense_date")
    @classmethod
    def validate_expense_date(cls, value: date) -> date:
        if value > today_algiers():
            raise ValueError("expense_date must not be in the future")
        return value

    @model_validator(mode="after")
    def validate_split(self) -> "ExpenseCreate":
        user_ids = [participant.user_id for participant in self.participants]
        if len(set(user_ids)) != len(user_ids):
            raise ValueError("participants must not contain duplicate user ids")
        if self.split_type == "equal":
            if any(participant.amount is not None for participant in self.participants):
                raise ValueError("equal split does not allow participant amounts")
        else:
            if any(participant.amount is None for participant in self.participants):
                raise ValueError("custom split requires an amount for each participant")
            total = sum(
                (participant.amount for participant in self.participants if participant.amount),
                Decimal("0.00"),
            )
            if total != self.amount:
                raise ValueError("participant amounts must sum exactly to amount")
        return self


class ExpenseShareRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    share_original: Decimal
    share_dzd: Decimal


class ExpenseRead(BaseModel):
    id: int
    group_id: int
    paid_by: int
    created_by: int
    description: str
    amount: Decimal
    currency: str
    exchange_rate: Decimal
    amount_dzd: Decimal
    split_type: str
    expense_date: date
    created_at: datetime
    shares: list[ExpenseShareRead]
