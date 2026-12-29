from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Expense


def get_group_id(db: Session, expense_id: int) -> int | None:
    return db.scalar(select(Expense.group_id).where(Expense.id == expense_id))


def get_by_id_with_shares(db: Session, expense_id: int) -> Expense | None:
    statement = (
        select(Expense)
        .where(Expense.id == expense_id)
        .options(selectinload(Expense.shares))
        .execution_options(populate_existing=True)
    )
    return db.scalar(statement)


def list_by_group_newest_with_shares(db: Session, group_id: int) -> list[Expense]:
    statement = (
        select(Expense)
        .where(Expense.group_id == group_id)
        .options(selectinload(Expense.shares))
        .order_by(Expense.created_at.desc(), Expense.id.desc())
    )
    return list(db.scalars(statement))


def add_expense(db: Session, expense: Expense) -> Expense:
    db.add(expense)
    db.flush()
    return expense


def delete_expense(db: Session, expense: Expense) -> None:
    db.delete(expense)
