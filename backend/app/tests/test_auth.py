from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User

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


def test_register_duplicate_email_or_username_returns_409(client: TestClient) -> None:
    assert register_user(client).status_code == 201

    duplicate_email = register_user(
        client, username="bob", email="ALICE@example.com", password="Another123!"
    )
    assert duplicate_email.status_code == 409

    duplicate_username = register_user(
        client, username="alice", email="other@example.com", password="Another123!"
    )
    assert duplicate_username.status_code == 409


def test_login_returns_bearer_token_and_me_returns_public_user(client: TestClient) -> None:
    assert register_user(client).status_code == 201

    login = login_user(client)

    assert login.status_code == 200
    token_body = login.json()
    assert token_body["token_type"] == "bearer"
    assert token_body["access_token"]
    assert "hashed_password" not in token_body
    assert "$argon2" not in login.text

    me = client.get("/users/me", headers={"Authorization": f"Bearer {token_body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "alice"
    assert me.json()["email"] == "alice@example.com"
    assert "hashed_password" not in me.json()
    assert "$argon2" not in me.text


def test_wrong_password_and_unknown_email_share_401_message(client: TestClient) -> None:
    assert register_user(client).status_code == 201

    wrong_password = login_user(client, password="WrongPass123!")
    unknown_email = login_user(client, email="nobody@example.com")

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json()["detail"] == unknown_email.json()["detail"]


def test_missing_expired_and_tampered_tokens_return_401(client: TestClient) -> None:
    assert register_user(client).status_code == 201
    token = login_user(client).json()["access_token"]

    missing = client.get("/users/me")
    assert missing.status_code == 401

    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(UTC) - timedelta(seconds=1),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    expired = client.get("/users/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired.status_code == 401

    tampered = client.get("/users/me", headers={"Authorization": f"Bearer {token}tampered"})
    assert tampered.status_code == 401
