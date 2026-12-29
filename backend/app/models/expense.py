from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_expenses_amount_positive"),
        CheckConstraint("amount_dzd > 0", name="ck_expenses_amount_dzd_positive"),
        CheckConstraint("exchange_rate > 0", name="ck_expenses_exchange_rate_positive"),
        CheckConstraint("currency IN ('DZD', 'EUR', 'USD')", name="ck_expenses_currency_allowed"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), nullable=False, index=True)
    paid_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    amount_dzd: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    split_type: Mapped[str] = mapped_column(String(20), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    shares: Mapped[list["ExpenseShare"]] = relationship(
        back_populates="expense",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ExpenseShare(Base):
    __tablename__ = "expense_shares"
    __table_args__ = (
        CheckConstraint("share_original >= 0", name="ck_expense_shares_original_non_negative"),
        CheckConstraint("share_dzd >= 0", name="ck_expense_shares_dzd_non_negative"),
        UniqueConstraint("expense_id", "user_id", name="uq_expense_shares_expense_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expenses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    share_original: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    share_dzd: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    expense: Mapped[Expense] = relationship(back_populates="shares")
