from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Settlement


def get_by_id(db: Session, settlement_id: int) -> Settlement | None:
    statement = (
        select(Settlement)
        .where(Settlement.id == settlement_id)
        .execution_options(populate_existing=True)
    )
    return db.scalar(statement)


def list_by_group(db: Session, group_id: int) -> list[Settlement]:
    statement = (
        select(Settlement)
        .where(Settlement.group_id == group_id)
        .order_by(Settlement.id)
        .execution_options(populate_existing=True)
    )
    return list(db.scalars(statement))


def list_by_group_newest(db: Session, group_id: int) -> list[Settlement]:
    statement = (
        select(Settlement)
        .where(Settlement.group_id == group_id)
        .order_by(Settlement.created_at.desc(), Settlement.id.desc())
    )
    return list(db.scalars(statement))


def add_settlement(db: Session, settlement: Settlement) -> Settlement:
    db.add(settlement)
    db.flush()
    return settlement
