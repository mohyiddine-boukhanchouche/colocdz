import jwt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models import User
from app.repositories import user_repository
from app.schemas.user import UserCreate, UserRead

_DUMMY_PASSWORD_HASH = hash_password("dummy-password-for-timing-equalisation")
_UNIQUE_VIOLATION_SQLSTATE = "23505"


class DuplicateUserError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


class InvalidTokenError(Exception):
    pass


def register_user(db: Session, payload: UserCreate) -> User:
    if user_repository.get_by_email(db, payload.email) is not None:
        raise DuplicateUserError
    if user_repository.get_by_username(db, payload.username) is not None:
        raise DuplicateUserError

    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )
    try:
        user_repository.add(db, user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == _UNIQUE_VIOLATION_SQLSTATE:
            raise DuplicateUserError from None
        raise
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = user_repository.get_by_email(db, email.strip().lower())
    if user is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        raise InvalidCredentialsError
    if not verify_password(password, user.hashed_password):
        raise InvalidCredentialsError
    return user


def create_token_for_user(user: User) -> str:
    return create_access_token(user.id)


def get_user_from_token(db: Session, token: str) -> User:
    try:
        user_id = decode_access_token(token)
    except jwt.PyJWTError as exc:
        raise InvalidTokenError from exc
    user = user_repository.get_by_id(db, user_id)
    if user is None:
        raise InvalidTokenError
    return user


def to_user_read(user: User) -> UserRead:
    return UserRead.model_validate(user)
