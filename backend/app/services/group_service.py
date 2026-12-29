from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.domain import ExpenseRecord, SettlementRecord, compute_balances
from app.domain.money import ZERO
from app.models import Group, GroupMember
from app.repositories import group_repository, user_repository
from app.schemas.group import GroupCreate, GroupDetail, GroupMemberRead, GroupRead

PENDING = "PENDING"


class GroupNotFoundError(Exception):
    pass


class GroupAccessDeniedError(Exception):
    pass


class UserNotFoundError(Exception):
    pass


class MemberNotFoundError(Exception):
    pass


class MemberAlreadyActiveError(Exception):
    pass


class MemberRemovalConflictError(Exception):
    pass


def is_active_member(db: Session, group_id: int, user_id: int) -> bool:
    """The single active-membership check used by every group-scoped operation."""
    return group_repository.get_active_member(db, group_id, user_id) is not None


def require_active_member(db: Session, group_id: int, user_id: int) -> Group:
    group = group_repository.get_by_id(db, group_id)
    if group is None:
        raise GroupNotFoundError
    if not is_active_member(db, group_id, user_id):
        raise GroupAccessDeniedError
    return group


def require_group_owner(db: Session, group_id: int, user_id: int) -> Group:
    group = require_active_member(db, group_id, user_id)
    if group.created_by != user_id:
        raise GroupAccessDeniedError
    return group


def _to_group_read(group: Group) -> GroupRead:
    return GroupRead.model_validate(group)


def _to_member_read(member: GroupMember) -> GroupMemberRead:
    return GroupMemberRead(
        user_id=member.user_id,
        username=member.user.username,
        joined_at=member.joined_at,
    )


def create_group(db: Session, payload: GroupCreate, owner_id: int) -> GroupRead:
    now = datetime.now(UTC)
    group = Group(
        name=payload.name,
        description=payload.description,
        created_by=owner_id,
    )
    group_repository.add_group(db, group)
    group_repository.add_member(
        db,
        GroupMember(
            group_id=group.id,
            user_id=owner_id,
            joined_at=now,
        ),
    )
    db.commit()
    db.refresh(group)
    return _to_group_read(group)


def list_groups(db: Session, user_id: int) -> list[GroupRead]:
    groups = group_repository.list_active_groups_for_user(db, user_id)
    return [_to_group_read(group) for group in groups]


def get_group_detail(db: Session, group_id: int, user_id: int) -> GroupDetail:
    group = require_active_member(db, group_id, user_id)
    members = group_repository.list_active_members_with_user(db, group_id)
    return GroupDetail(
        id=group.id,
        name=group.name,
        description=group.description,
        created_by=group.created_by,
        created_at=group.created_at,
        members=[_to_member_read(member) for member in members],
    )


def add_member(db: Session, group_id: int, email: str, actor_user_id: int) -> GroupMemberRead:
    require_group_owner(db, group_id, actor_user_id)
    user = user_repository.get_by_email(db, email)
    if user is None:
        raise UserNotFoundError
    if is_active_member(db, group_id, user.id):
        raise MemberAlreadyActiveError

    membership = group_repository.get_membership(db, group_id, user.id)
    now = datetime.now(UTC)
    if membership is None:
        membership = GroupMember(
            group_id=group_id,
            user_id=user.id,
            joined_at=now,
        )
        group_repository.add_member(db, membership)
    else:
        membership.joined_at = now
        membership.left_at = None
    db.commit()
    db.refresh(membership)
    return GroupMemberRead(
        user_id=user.id,
        username=user.username,
        joined_at=membership.joined_at,
    )


def remove_member(db: Session, group_id: int, target_user_id: int, actor_user_id: int) -> None:
    group = group_repository.get_for_update(db, group_id)
    if group is None:
        raise GroupNotFoundError
    if group.created_by != actor_user_id or not is_active_member(db, group_id, actor_user_id):
        db.rollback()
        raise GroupAccessDeniedError
    if not is_active_member(db, group_id, target_user_id):
        db.rollback()
        raise MemberNotFoundError
    if target_user_id == group.created_by:
        db.rollback()
        raise MemberRemovalConflictError("Cannot remove the group owner")

    expenses = group_repository.list_expenses_with_shares(db, group_id)
    settlements = group_repository.list_settlements(db, group_id)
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

    if balances.get(target_user_id, ZERO) != ZERO:
        db.rollback()
        raise MemberRemovalConflictError("Cannot remove a member with a non-zero balance")
    has_pending_settlement = any(
        settlement.status == PENDING
        and target_user_id in (settlement.from_user_id, settlement.to_user_id)
        for settlement in settlements
    )
    if has_pending_settlement:
        db.rollback()
        raise MemberRemovalConflictError("Cannot remove a member with a pending settlement")

    membership = group_repository.get_active_member(db, group_id, target_user_id)
    assert membership is not None
    membership.left_at = datetime.now(UTC)
    db.commit()
