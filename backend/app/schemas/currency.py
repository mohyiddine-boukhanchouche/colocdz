from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class CurrencyRateRead(BaseModel):
    date: date
    base: str
    quote: str
    rate: Decimal
    rate_date: date
    source_date: date
