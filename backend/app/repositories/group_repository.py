from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Expense, Group, GroupMember, Settlement


def get_by_id(db: Session, group_id: int) -> Group | None:
    return db.get(Group, group_id)


def get_for_update(db: Session, group_id: int) -> Group | None:
    return db.scalar(
        select(Group)
        .where(Group.id == group_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def add_group(db: Session, group: Group) -> Group:
    db.add(group)
    db.flush()
    return group


def list_active_groups_for_user(db: Session, user_id: int) -> list[Group]:
    statement = (
        select(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(
            GroupMember.user_id == user_id,
            GroupMember.left_at.is_(None),
        )
        .order_by(Group.id)
    )
    return list(db.scalars(statement))


def get_membership(db: Session, group_id: int, user_id: int) -> GroupMember | None:
    statement = select(GroupMember).where(
        GroupMember.group_id == group_id,
        GroupMember.user_id == user_id,
    )
    return db.scalar(statement)


def get_active_member(db: Session, group_id: int, user_id: int) -> GroupMember | None:
    statement = (
        select(GroupMember)
        .where(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id,
            GroupMember.left_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )
    return db.scalar(statement)


def list_active_member_user_ids(db: Session, group_id: int) -> list[int]:
    statement = (
        select(GroupMember.user_id)
        .where(
            GroupMember.group_id == group_id,
            GroupMember.left_at.is_(None),
        )
        .order_by(GroupMember.user_id)
    )
    return list(db.scalars(statement))


def list_active_members_with_user(db: Session, group_id: int) -> list[GroupMember]:
    statement = (
        select(GroupMember)
        .where(
            GroupMember.group_id == group_id,
            GroupMember.left_at.is_(None),
        )
        .options(selectinload(GroupMember.user))
        .order_by(GroupMember.id)
    )
    return list(db.scalars(statement))


def add_member(db: Session, member: GroupMember) -> GroupMember:
    db.add(member)
    db.flush()
    return member


def list_expenses_with_shares(db: Session, group_id: int) -> list[Expense]:
    statement = (
        select(Expense)
        .where(Expense.group_id == group_id)
        .options(selectinload(Expense.shares))
        .order_by(Expense.id)
        .execution_options(populate_existing=True)
    )
    return list(db.scalars(statement))


def list_settlements(db: Session, group_id: int) -> list[Settlement]:
    statement = select(Settlement).where(Settlement.group_id == group_id).order_by(Settlement.id)
    return list(db.scalars(statement))
