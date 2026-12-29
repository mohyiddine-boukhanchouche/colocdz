from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User
from app.repositories import user_repository
from app.schemas.user import UserCreate
from app.services import auth_service

REGISTER_PAYLOAD = {
    "username": "alice",
    "email": "Alice@Example.com",
    "password": "Secret123!",
}


def register_user(client: TestClient, **overrides: str):
    payload = dict(REGISTER_PAYLOAD)
    payload.update(overrides)
    return client.post("/auth/register", json=payload)


def login_user(client: TestClient, email: str = "alice@example.com", password: str = "Secret123!"):
    return client.post("/auth/login", data={"username": email, "password": password})


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make_token(user_id: int, secret: str, expires_at: datetime) -> str:
    return jwt.encode(
        {"sub": str(user_id), "exp": expires_at},
        secret,
        algorithm="HS256",
    )


def test_register_creates_user_and_never_returns_password_hash(
    client: TestClient, db_session: Session
) -> None:
    response = register_user(client)

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "alice"
    assert body["email"] == "alice@example.com"
    assert "hashed_password" not in body
    assert "password" not in body
    assert "$argon2" not in response.text

    stored = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert stored is not None
    assert stored.hashed_password != "Secret123!"
    assert stored.hashed_password.startswith("$argon2")


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    assert register_user(client).status_code == 201

    duplicate_email = register_user(
        client, username="bob", email="ALICE@EXAMPLE.COM", password="Another123!"
    )

    assert duplicate_email.status_code == 409


def test_register_duplicate_username_returns_409(client: TestClient) -> None:
    assert register_user(client).status_code == 201

    duplicate_username = register_user(
        client, username="alice", email="other@example.com", password="Another123!"
    )

    assert duplicate_username.status_code == 409


def test_register_and_login_with_uppercase_email(client: TestClient) -> None:
    registered = register_user(client, email="ALICE@EXAMPLE.COM")

    assert registered.status_code == 201
    assert registered.json()["email"] == "alice@example.com"

    login = login_user(client, email="ALICE@EXAMPLE.COM")

    assert login.status_code == 200
    me = client.get("/users/me", headers=auth_header(login.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


def test_login_returns_bearer_token_and_me_returns_public_user(client: TestClient) -> None:
    assert register_user(client).status_code == 201

    login = login_user(client)

    assert login.status_code == 200
    token_body = login.json()
    assert token_body["token_type"] == "bearer"
    assert token_body["access_token"]
    assert "hashed_password" not in token_body
    assert "$argon2" not in login.text

    me = client.get("/users/me", headers=auth_header(token_body["access_token"]))
    assert me.status_code == 200
    assert me.json()["username"] == "alice"
    assert me.json()["email"] == "alice@example.com"
    assert "hashed_password" not in me.json()
    assert "$argon2" not in me.text


@pytest.mark.parametrize(
    ("length", "expected_status"),
    [(7, 422), (8, 201), (128, 201), (129, 422)],
)
def test_password_bounds(client: TestClient, length: int, expected_status: int) -> None:
    password = "p" * length
    response = register_user(
        client,
        email=f"password-{length}@example.com",
        password=password,
    )

    assert response.status_code == expected_status
    if expected_status == 422:
        assert password not in response.text
        errors = response.json()["detail"]
        assert errors
        assert all("input" not in error and "ctx" not in error for error in errors)


def test_short_password_422_does_not_echo_password(client: TestClient) -> None:
    password = "Short7!"
    response = register_user(client, password=password)

    assert response.status_code == 422
    assert password not in response.text
    errors = response.json()["detail"]
    assert all("input" not in error and "ctx" not in error for error in errors)


def test_missing_email_422_does_not_echo_valid_password(client: TestClient) -> None:
    password = "Secret123!"
    response = client.post(
        "/auth/register",
        json={"username": "alice", "password": password},
    )

    assert response.status_code == 422
    assert password not in response.text
    errors = response.json()["detail"]
    assert all("input" not in error and "ctx" not in error for error in errors)


def test_wrong_password_and_unknown_email_share_401_message(client: TestClient) -> None:
    assert register_user(client).status_code == 201

    wrong_password = login_user(client, password="WrongPass123!")
    unknown_email = login_user(client, email="nobody@example.com")

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json()["detail"] == unknown_email.json()["detail"]


def test_unknown_email_login_verifies_against_dummy_hash(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, str]] = []
    real_verify = auth_service.verify_password

    def spy_verify(password: str, hashed_password: str) -> bool:
        calls.append((password, hashed_password))
        return real_verify(password, hashed_password)

    monkeypatch.setattr(auth_service, "verify_password", spy_verify)

    response = login_user(client, email="nobody@example.com", password="Whatever123!")

    assert response.status_code == 401
    assert len(calls) == 1
    assert calls[0][0] == "Whatever123!"
    assert calls[0][1] == auth_service._DUMMY_PASSWORD_HASH


def test_missing_token_returns_401(client: TestClient) -> None:
    response = client.get("/users/me")

    assert response.status_code == 401


def test_tampered_token_returns_401(client: TestClient) -> None:
    assert register_user(client).status_code == 201
    token = login_user(client).json()["access_token"]

    response = client.get("/users/me", headers=auth_header(f"{token}tampered"))

    assert response.status_code == 401


def test_expired_token_returns_401(client: TestClient) -> None:
    registered = register_user(client)
    user_id = registered.json()["id"]
    token = make_token(
        user_id,
        get_settings().jwt_secret,
        datetime.now(UTC) - timedelta(seconds=1),
    )

    response = client.get("/users/me", headers=auth_header(token))

    assert response.status_code == 401


def test_wrong_secret_token_returns_401(client: TestClient) -> None:
    registered = register_user(client)
    user_id = registered.json()["id"]
    token = make_token(
        user_id,
        "wrong-secret-that-is-long-enough-0123456789",
        datetime.now(UTC) + timedelta(minutes=5),
    )

    response = client.get("/users/me", headers=auth_header(token))

    assert response.status_code == 401


def test_deleted_user_token_returns_401(client: TestClient, db_session: Session) -> None:
    registered = register_user(client)
    user_id = registered.json()["id"]
    token = login_user(client).json()["access_token"]
    user = db_session.get(User, user_id)
    assert user is not None
    db_session.delete(user)
    db_session.commit()

    response = client.get("/users/me", headers=auth_header(token))

    assert response.status_code == 401


def test_register_maps_unique_integrity_error_to_duplicate(
    monkeypatch: pytest.MonkeyPatch, db_session: Session
) -> None:
    class FakeUniqueViolation(Exception):
        sqlstate = "23505"

    def fail_add(db: Session, user: User) -> User:
        raise IntegrityError("INSERT", {}, FakeUniqueViolation("duplicate key"))

    monkeypatch.setattr(user_repository, "add", fail_add)
    payload = UserCreate(
        username="alice",
        email="alice@example.com",
        password="Secret123!",
    )

    with pytest.raises(auth_service.DuplicateUserError):
        auth_service.register_user(db_session, payload)


def test_register_re_raises_non_unique_integrity_error(
    monkeypatch: pytest.MonkeyPatch, db_session: Session
) -> None:
    class FakeForeignKeyViolation(Exception):
        sqlstate = "23503"

    def fail_add(db: Session, user: User) -> User:
        raise IntegrityError("INSERT", {}, FakeForeignKeyViolation("foreign key"))

    monkeypatch.setattr(user_repository, "add", fail_add)
    payload = UserCreate(
        username="alice",
        email="alice@example.com",
        password="Secret123!",
    )

    with pytest.raises(IntegrityError):
        auth_service.register_user(db_session, payload)
