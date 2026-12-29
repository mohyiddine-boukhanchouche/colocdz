from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import ExchangeRate


def get_by_pair_and_date(
    db: Session,
    base_currency: str,
    target_currency: str,
    rate_date: date,
) -> ExchangeRate | None:
    statement = select(ExchangeRate).where(
        ExchangeRate.base_currency == base_currency,
        ExchangeRate.target_currency == target_currency,
        ExchangeRate.rate_date == rate_date,
    )
    return db.scalar(statement)


def insert_if_absent(
    db: Session,
    *,
    base_currency: str,
    target_currency: str,
    rate_date: date,
    source_date: date,
    rate: Decimal,
) -> None:
    statement = (
        pg_insert(ExchangeRate)
        .values(
            base_currency=base_currency,
            target_currency=target_currency,
            rate_date=rate_date,
            source_date=source_date,
            rate=rate,
        )
        .on_conflict_do_nothing(index_elements=["base_currency", "target_currency", "rate_date"])
    )
    db.execute(statement)
