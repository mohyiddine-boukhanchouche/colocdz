from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.domain.money import MAX_DZD_AMOUNT
from app.schemas.common import Id, parse_money_string


class BalanceRead(BaseModel):
    user_id: int
    username: str
    balance: Decimal


class SuggestedSettlementRead(BaseModel):
    from_user_id: int
    to_user_id: int
    amount: Decimal


class SettlementCreate(BaseModel):
    group_id: Id
    from_user_id: Id
    to_user_id: Id
    amount: Decimal

    @field_validator("amount", mode="before")
    @classmethod
    def parse_amount(cls, value: object) -> Decimal:
        return parse_money_string(value, name="amount", max_amount=MAX_DZD_AMOUNT)

    @model_validator(mode="after")
    def validate_distinct_users(self) -> "SettlementCreate":
        if self.from_user_id == self.to_user_id:
            raise ValueError("from_user_id and to_user_id must differ")
        return self


class SettlementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    group_id: int
    from_user_id: int
    to_user_id: int
    amount: Decimal
    status: str
    created_at: datetime
    settled_at: datetime | None
