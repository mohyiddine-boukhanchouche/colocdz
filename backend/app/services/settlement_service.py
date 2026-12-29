from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.domain import simplify_debts
from app.domain.money import ZERO
from app.models import Settlement
from app.repositories import group_repository, settlement_repository
from app.schemas.settlement import (
    BalanceRead,
    SettlementCreate,
    SettlementRead,
    SuggestedSettlementRead,
)
from app.services import balance_service, group_service

PENDING = "PENDING"
COMPLETED = "COMPLETED"
CANCELLED = "CANCELLED"


class SettlementNotFoundError(Exception):
    pass


class SettlementValidationError(Exception):
    pass


class SettlementLimitExceededError(Exception):
    pass


class SettlementAccessDeniedError(Exception):
    pass


class SettlementConflictError(Exception):
    pass


def _to_settlement_read(settlement: Settlement) -> SettlementRead:
    return SettlementRead(
        id=settlement.id,
        group_id=settlement.group_id,
        from_user_id=settlement.from_user_id,
        to_user_id=settlement.to_user_id,
        amount=settlement.amount,
        status=settlement.status,
        created_at=settlement.created_at,
        settled_at=settlement.settled_at,
    )


def get_balances(db: Session, group_id: int, actor_user_id: int) -> list[BalanceRead]:
    group_service.require_active_member(db, group_id, actor_user_id)
    members = group_repository.list_active_members_with_user(db, group_id)
    balances, _ = balance_service.load_group_balances(db, group_id)
    return [
        BalanceRead(
            user_id=member.user_id,
            username=member.user.username,
            balance=balances.get(member.user_id, ZERO),
        )
        for member in members
    ]


def get_suggested_settlements(
    db: Session, group_id: int, actor_user_id: int
) -> list[SuggestedSettlementRead]:
    group_service.require_active_member(db, group_id, actor_user_id)
    members = group_repository.list_active_members_with_user(db, group_id)
    balances, _ = balance_service.load_group_balances(db, group_id)
    active_balances = {member.user_id: balances.get(member.user_id, ZERO) for member in members}
    return [
        SuggestedSettlementRead(
            from_user_id=debtor,
            to_user_id=creditor,
            amount=amount,
        )
        for debtor, creditor, amount in simplify_debts(active_balances)
    ]


def list_settlements(db: Session, group_id: int, actor_user_id: int) -> list[SettlementRead]:
    group_service.require_active_member(db, group_id, actor_user_id)
    settlements = settlement_repository.list_by_group_newest(db, group_id)
    return [_to_settlement_read(settlement) for settlement in settlements]


def create_settlement(db: Session, payload: SettlementCreate, actor_user_id: int) -> SettlementRead:
    group = group_repository.get_for_update(db, payload.group_id)
    if group is None:
        db.rollback()
        raise group_service.GroupNotFoundError

    try:
        active_user_ids = set(group_repository.list_active_member_user_ids(db, payload.group_id))
        if actor_user_id not in active_user_ids:
            raise group_service.GroupAccessDeniedError
        if payload.from_user_id not in active_user_ids or payload.to_user_id not in active_user_ids:
            raise SettlementValidationError(
                "from_user_id and to_user_id must be active members of the group"
            )
        if actor_user_id not in (payload.from_user_id, payload.to_user_id):
            raise SettlementAccessDeniedError(
                "Only the sender or receiver can create this settlement"
            )

        balances, settlements = balance_service.load_group_balances(db, payload.group_id)
        pending_out: dict[int, Decimal] = {}
        pending_in: dict[int, Decimal] = {}
        for settlement in settlements:
            if settlement.status != PENDING:
                continue
            pending_out[settlement.from_user_id] = (
                pending_out.get(settlement.from_user_id, ZERO) + settlement.amount
            )
            pending_in[settlement.to_user_id] = (
                pending_in.get(settlement.to_user_id, ZERO) + settlement.amount
            )

        available_from = -balances.get(payload.from_user_id, ZERO) - pending_out.get(
            payload.from_user_id, ZERO
        )
        available_to = balances.get(payload.to_user_id, ZERO) - pending_in.get(
            payload.to_user_id, ZERO
        )
        limit = min(available_from, available_to)
        if payload.amount > limit:
            raise SettlementLimitExceededError("Settlement amount exceeds the available balance")

        settlement = Settlement(
            group_id=payload.group_id,
            from_user_id=payload.from_user_id,
            to_user_id=payload.to_user_id,
            amount=payload.amount,
            status=PENDING,
        )
        settlement_repository.add_settlement(db, settlement)
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(settlement)
    return _to_settlement_read(settlement)


def _load_locked_settlement(db: Session, settlement_id: int) -> Settlement:
    settlement = settlement_repository.get_by_id(db, settlement_id)
    if settlement is None:
        db.rollback()
        raise SettlementNotFoundError
    group = group_repository.get_for_update(db, settlement.group_id)
    if group is None:
        db.rollback()
        raise SettlementNotFoundError
    settlement = settlement_repository.get_by_id(db, settlement_id)
    if settlement is None:
        db.rollback()
        raise SettlementNotFoundError
    return settlement


def confirm_settlement(db: Session, settlement_id: int, actor_user_id: int) -> SettlementRead:
    settlement = _load_locked_settlement(db, settlement_id)
    try:
        if not group_service.is_active_member(db, settlement.group_id, actor_user_id):
            raise SettlementAccessDeniedError("Not an active member of this group")
        if settlement.to_user_id != actor_user_id:
            raise SettlementAccessDeniedError("Only the receiver can confirm this settlement")
        if settlement.status != PENDING:
            raise SettlementConflictError("Settlement is not pending")
        settlement.status = COMPLETED
        settlement.settled_at = datetime.now(UTC)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return _to_settlement_read(settlement)


def cancel_settlement(db: Session, settlement_id: int, actor_user_id: int) -> SettlementRead:
    settlement = _load_locked_settlement(db, settlement_id)
    try:
        if not group_service.is_active_member(db, settlement.group_id, actor_user_id):
            raise SettlementAccessDeniedError("Not an active member of this group")
        if actor_user_id not in (settlement.from_user_id, settlement.to_user_id):
            raise SettlementAccessDeniedError(
                "Only the sender or receiver can cancel this settlement"
            )
        if settlement.status != PENDING:
            raise SettlementConflictError("Settlement is not pending")
        settlement.status = CANCELLED
        db.commit()
    except Exception:
        db.rollback()
        raise
    return _to_settlement_read(settlement)
