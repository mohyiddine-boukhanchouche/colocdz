from sqlalchemy.orm import Session

from app.clients.frankfurter import FrankfurterClient
from app.domain import allocate, convert, split_equal
from app.domain.money import MAX_DZD_AMOUNT
from app.models import Expense, ExpenseShare
from app.repositories import expense_repository, group_repository
from app.schemas.expense import ExpenseCreate, ExpenseRead, ExpenseShareRead
from app.services import currency_service, group_service


class ExpenseNotFoundError(Exception):
    pass


class ExpenseValidationError(Exception):
    pass


class ExpenseDeleteConflictError(Exception):
    pass


def _to_expense_read(expense: Expense) -> ExpenseRead:
    shares = sorted(expense.shares, key=lambda share: share.user_id)
    return ExpenseRead(
        id=expense.id,
        group_id=expense.group_id,
        paid_by=expense.paid_by,
        created_by=expense.created_by,
        description=expense.description,
        amount=expense.amount,
        currency=expense.currency,
        exchange_rate=expense.exchange_rate,
        amount_dzd=expense.amount_dzd,
        split_type=expense.split_type,
        expense_date=expense.expense_date,
        created_at=expense.created_at,
        shares=[
            ExpenseShareRead(
                user_id=share.user_id,
                share_original=share.share_original,
                share_dzd=share.share_dzd,
            )
            for share in shares
        ],
    )


def create_expense(
    db: Session,
    group_id: int,
    payload: ExpenseCreate,
    actor_user_id: int,
    client: FrankfurterClient,
) -> ExpenseRead:
    # 1. Cheap membership gate without a lock so outsiders never trigger an HTTP call.
    group = group_repository.get_by_id(db, group_id)
    if group is None:
        raise group_service.GroupNotFoundError
    if not group_service.is_active_member(db, group_id, actor_user_id):
        raise group_service.GroupAccessDeniedError

    # 2. Resolve the rate outside any row lock.
    try:
        quote = currency_service.get_rate(db, payload.currency, payload.expense_date, client)
    except currency_service.ExchangeRateUnavailableError:
        db.rollback()
        raise

    # 3. Serialize the group mutation, then re-check every id against fresh membership.
    group = group_repository.get_for_update(db, group_id)
    if group is None:
        db.rollback()
        raise group_service.GroupNotFoundError
    active_user_ids = set(group_repository.list_active_member_user_ids(db, group_id))
    if actor_user_id not in active_user_ids:
        db.rollback()
        raise group_service.GroupAccessDeniedError
    if payload.paid_by not in active_user_ids:
        db.rollback()
        raise ExpenseValidationError("payer must be an active member of the group")
    participant_ids = [participant.user_id for participant in payload.participants]
    if any(user_id not in active_user_ids for user_id in participant_ids):
        db.rollback()
        raise ExpenseValidationError("all participants must be active members of the group")

    # 4. Compute shares in DZD using the quantized stored rate, then write once.
    rate = quote.rate
    amount_dzd = convert(payload.amount, rate)
    if amount_dzd > MAX_DZD_AMOUNT:
        db.rollback()
        raise ExpenseValidationError("converted amount exceeds the maximum allowed")
    if payload.split_type == "equal":
        share_original = split_equal(payload.amount, participant_ids)
        share_dzd = split_equal(amount_dzd, participant_ids)
    else:
        share_original = {
            participant.user_id: participant.amount
            for participant in payload.participants
            if participant.amount is not None
        }
        share_dzd = allocate(amount_dzd, share_original)

    expense = Expense(
        group_id=group_id,
        paid_by=payload.paid_by,
        created_by=actor_user_id,
        description=payload.description,
        amount=payload.amount,
        currency=payload.currency,
        exchange_rate=rate,
        amount_dzd=amount_dzd,
        split_type=payload.split_type,
        expense_date=payload.expense_date,
        shares=[
            ExpenseShare(
                user_id=user_id,
                share_original=share_original[user_id],
                share_dzd=share_dzd[user_id],
            )
            for user_id in sorted(share_original)
        ],
    )
    try:
        expense_repository.add_expense(db, expense)
        db.commit()
    except Exception:
        db.rollback()
        raise

    saved = expense_repository.get_by_id_with_shares(db, expense.id)
    assert saved is not None
    return _to_expense_read(saved)


def list_group_expenses(db: Session, group_id: int, actor_user_id: int) -> list[ExpenseRead]:
    group_service.require_active_member(db, group_id, actor_user_id)
    expenses = expense_repository.list_by_group_newest_with_shares(db, group_id)
    return [_to_expense_read(expense) for expense in expenses]


def get_expense(db: Session, expense_id: int, actor_user_id: int) -> ExpenseRead:
    expense = expense_repository.get_by_id_with_shares(db, expense_id)
    if expense is None:
        raise ExpenseNotFoundError
    if not group_service.is_active_member(db, expense.group_id, actor_user_id):
        raise group_service.GroupAccessDeniedError
    return _to_expense_read(expense)


def delete_expense(db: Session, expense_id: int, actor_user_id: int) -> None:
    group_id = expense_repository.get_group_id(db, expense_id)
    if group_id is None:
        raise ExpenseNotFoundError

    group = group_repository.get_for_update(db, group_id)
    if group is None:
        db.rollback()
        raise ExpenseNotFoundError

    # Re-read the expense after acquiring the group lock to avoid stale state.
    expense = expense_repository.get_by_id_with_shares(db, expense_id)
    if expense is None:
        db.rollback()
        raise ExpenseNotFoundError

    active_user_ids = set(group_repository.list_active_member_user_ids(db, group_id))
    if actor_user_id not in active_user_ids:
        db.rollback()
        raise group_service.GroupAccessDeniedError
    if expense.created_by != actor_user_id and group.created_by != actor_user_id:
        db.rollback()
        raise group_service.GroupAccessDeniedError

    participant_ids = {expense.paid_by} | {share.user_id for share in expense.shares}
    if any(user_id not in active_user_ids for user_id in participant_ids):
        db.rollback()
        raise ExpenseDeleteConflictError(
            "Cannot delete an expense whose payer or participant has left the group"
        )

    try:
        expense_repository.delete_expense(db, expense)
        db.commit()
    except Exception:
        db.rollback()
        raise
