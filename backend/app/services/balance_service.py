from decimal import Decimal

from sqlalchemy.orm import Session

from app.domain import ExpenseRecord, SettlementRecord, compute_balances
from app.models import Settlement
from app.repositories import group_repository, settlement_repository


def load_group_balances(db: Session, group_id: int) -> tuple[dict[int, Decimal], list[Settlement]]:
    """Load group facts and compute balances through the pure domain function."""
    expenses = group_repository.list_expenses_with_shares(db, group_id)
    settlements = settlement_repository.list_by_group(db, group_id)
    balances = compute_balances(
        [
            ExpenseRecord(
                paid_by=expense.paid_by,
                amount_dzd=expense.amount_dzd,
                shares={share.user_id: share.share_dzd for share in expense.shares},
            )
            for expense in expenses
        ],
        [
            SettlementRecord(
                from_user_id=settlement.from_user_id,
                to_user_id=settlement.to_user_id,
                amount=settlement.amount,
                status=settlement.status,
            )
            for settlement in settlements
        ],
    )
    return balances, settlements
