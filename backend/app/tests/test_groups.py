from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Expense, ExpenseShare, GroupMember, Settlement

PASSWORD = "Secret123!"


def register_and_login(client: TestClient, username: str, email: str) -> tuple[int, dict[str, str]]:
    registered = client.post(
        "/auth/register",
        json={"username": username, "email": email, "password": PASSWORD},
    )
    assert registered.status_code == 201
    user_id = registered.json()["id"]

    login = client.post(
        "/auth/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return user_id, {"Authorization": f"Bearer {token}"}


def create_group(
    client: TestClient,
    headers: dict[str, str],
    name: str = "Coloc",
    description: str = "Notre appartement",
) -> dict:
    response = client.post(
        "/groups",
        json={"name": name, "description": description},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


def add_member(client: TestClient, group_id: int, email: str, headers: dict[str, str]):
    return client.post(
        f"/groups/{group_id}/members",
        json={"email": email},
        headers=headers,
    )


def insert_expense(
    db_session: Session,
    group_id: int,
    paid_by: int,
    created_by: int,
    shares: dict[int, Decimal],
) -> None:
    total = sum(shares.values(), Decimal("0.00"))
    expense = Expense(
        group_id=group_id,
        paid_by=paid_by,
        created_by=created_by,
        description="Courses",
        amount=total,
        currency="DZD",
        exchange_rate=Decimal("1.00000000"),
        amount_dzd=total,
        split_type="equal",
        expense_date=date(2026, 12, 29),
    )
    db_session.add(expense)
    db_session.flush()
    for user_id, share in shares.items():
        db_session.add(
            ExpenseShare(
                expense_id=expense.id,
                user_id=user_id,
                share_original=share,
                share_dzd=share,
            )
        )
    db_session.commit()


def insert_settlement(
    db_session: Session,
    group_id: int,
    from_user_id: int,
    to_user_id: int,
    amount: Decimal,
    status: str,
) -> None:
    db_session.add(
        Settlement(
            group_id=group_id,
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            amount=amount,
            status=status,
        )
    )
    db_session.commit()


def test_create_group_adds_owner_and_detail_includes_members(client: TestClient) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")

    created = create_group(client, owner_headers)

    assert created["name"] == "Coloc"
    assert created["description"] == "Notre appartement"
    assert created["created_by"] == owner_id
    assert created["created_at"]
    assert "hashed_password" not in str(created)

    detail = client.get(f"/groups/{created['id']}", headers=owner_headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["id"] == created["id"]
    assert [member["user_id"] for member in body["members"]] == [owner_id]
    assert body["members"][0]["username"] == "owner"
    assert body["members"][0]["joined_at"]
    assert "hashed_password" not in detail.text


def test_list_groups_returns_only_my_active_groups(client: TestClient) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, member_headers = register_and_login(client, "member", "member@example.com")
    outsider_id, outsider_headers = register_and_login(client, "outsider", "outsider@example.com")

    owner_group = create_group(client, owner_headers, name="Groupe owner")
    outsider_group = create_group(client, outsider_headers, name="Groupe outsider")
    added = add_member(client, owner_group["id"], "member@example.com", owner_headers)
    assert added.status_code == 201

    owner_list = client.get("/groups", headers=owner_headers)
    assert owner_list.status_code == 200
    assert [group["id"] for group in owner_list.json()] == [owner_group["id"]]

    member_list = client.get("/groups", headers=member_headers)
    assert member_list.status_code == 200
    assert [group["id"] for group in member_list.json()] == [owner_group["id"]]

    outsider_list = client.get("/groups", headers=outsider_headers)
    assert outsider_list.status_code == 200
    assert [group["id"] for group in outsider_list.json()] == [outsider_group["id"]]

    assert member_id != outsider_id


def test_group_detail_owner_member_outsider_and_missing_group(client: TestClient) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, member_headers = register_and_login(client, "member", "member@example.com")
    _, outsider_headers = register_and_login(client, "outsider", "outsider@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201

    owner_detail = client.get(f"/groups/{group_id}", headers=owner_headers)
    assert owner_detail.status_code == 200
    assert [member["user_id"] for member in owner_detail.json()["members"]] == [
        owner_id,
        member_id,
    ]

    member_detail = client.get(f"/groups/{group_id}", headers=member_headers)
    assert member_detail.status_code == 200
    assert member_detail.json()["id"] == group_id

    outsider_detail = client.get(f"/groups/{group_id}", headers=outsider_headers)
    assert outsider_detail.status_code == 403

    missing_detail = client.get("/groups/999999", headers=owner_headers)
    assert missing_detail.status_code == 404


def test_member_routes_owner_vs_member_vs_outsider(client: TestClient) -> None:
    _, owner_headers = register_and_login(client, "owner", "owner@example.com")
    _, member_headers = register_and_login(client, "member", "member@example.com")
    _, outsider_headers = register_and_login(client, "outsider", "outsider@example.com")
    target_id, target_headers = register_and_login(client, "target", "target@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201
    assert add_member(client, group_id, "target@example.com", owner_headers).status_code == 201

    member_add = add_member(client, group_id, "outsider@example.com", member_headers)
    assert member_add.status_code == 403

    outsider_add = add_member(client, group_id, "outsider@example.com", outsider_headers)
    assert outsider_add.status_code == 403

    missing_group_add = add_member(client, 999999, "outsider@example.com", owner_headers)
    assert missing_group_add.status_code == 404

    member_remove = client.delete(
        f"/groups/{group_id}/members/{target_id}",
        headers=member_headers,
    )
    assert member_remove.status_code == 403

    outsider_remove = client.delete(
        f"/groups/{group_id}/members/{target_id}",
        headers=outsider_headers,
    )
    assert outsider_remove.status_code == 403

    missing_group_remove = client.delete(
        f"/groups/999999/members/{target_id}",
        headers=owner_headers,
    )
    assert missing_group_remove.status_code == 404

    removed = client.delete(f"/groups/{group_id}/members/{target_id}", headers=owner_headers)
    assert removed.status_code == 204
    assert removed.content == b""

    target_after_removal = client.get(f"/groups/{group_id}", headers=target_headers)
    assert target_after_removal.status_code == 403


def test_add_unknown_email_returns_404(client: TestClient) -> None:
    _, owner_headers = register_and_login(client, "owner", "owner@example.com")
    group = create_group(client, owner_headers)

    response = add_member(client, group["id"], "nobody@example.com", owner_headers)

    assert response.status_code == 404


def test_add_twice_returns_409(client: TestClient) -> None:
    _, owner_headers = register_and_login(client, "owner", "owner@example.com")
    register_and_login(client, "member", "member@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]

    first = add_member(client, group_id, "member@example.com", owner_headers)
    assert first.status_code == 201
    assert first.json()["username"] == "member"

    second = add_member(client, group_id, "MEMBER@EXAMPLE.COM", owner_headers)
    assert second.status_code == 409


def test_readd_former_member_reactivates_same_row(client: TestClient, db_session: Session) -> None:
    _, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, member_headers = register_and_login(client, "member", "member@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201

    removed = client.delete(f"/groups/{group_id}/members/{member_id}", headers=owner_headers)
    assert removed.status_code == 204

    assert client.get(f"/groups/{group_id}", headers=member_headers).status_code == 403
    assert client.get("/groups", headers=member_headers).json() == []

    readded = add_member(client, group_id, "member@example.com", owner_headers)
    assert readded.status_code == 201
    assert readded.json()["user_id"] == member_id

    detail = client.get(f"/groups/{group_id}", headers=owner_headers)
    assert member_id in [member["user_id"] for member in detail.json()["members"]]
    assert client.get(f"/groups/{group_id}", headers=member_headers).status_code == 200

    row_count = db_session.scalar(
        select(func.count())
        .select_from(GroupMember)
        .where(GroupMember.group_id == group_id, GroupMember.user_id == member_id)
    )
    assert row_count == 1
    membership = db_session.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.user_id == member_id,
        )
    )
    assert membership is not None
    assert membership.left_at is None


def test_cannot_remove_owner_returns_409(client: TestClient) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    group = create_group(client, owner_headers)

    response = client.delete(
        f"/groups/{group['id']}/members/{owner_id}",
        headers=owner_headers,
    )

    assert response.status_code == 409
    detail = client.get(f"/groups/{group['id']}", headers=owner_headers)
    assert [member["user_id"] for member in detail.json()["members"]] == [owner_id]


def test_remove_member_with_nonzero_balance_returns_409(
    client: TestClient, db_session: Session
) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, _ = register_and_login(client, "member", "member@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201
    insert_expense(
        db_session,
        group_id,
        paid_by=owner_id,
        created_by=owner_id,
        shares={owner_id: Decimal("500.00"), member_id: Decimal("500.00")},
    )

    response = client.delete(f"/groups/{group_id}/members/{member_id}", headers=owner_headers)

    assert response.status_code == 409
    detail = client.get(f"/groups/{group_id}", headers=owner_headers)
    assert member_id in [member["user_id"] for member in detail.json()["members"]]


def test_remove_member_with_pending_settlement_returns_409(
    client: TestClient, db_session: Session
) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, _ = register_and_login(client, "member", "member@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201
    insert_settlement(
        db_session,
        group_id,
        from_user_id=member_id,
        to_user_id=owner_id,
        amount=Decimal("100.00"),
        status="PENDING",
    )

    response = client.delete(f"/groups/{group_id}/members/{member_id}", headers=owner_headers)

    assert response.status_code == 409


def test_remove_member_receiving_pending_settlement_returns_409(
    client: TestClient, db_session: Session
) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, _ = register_and_login(client, "member", "member@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201
    insert_settlement(
        db_session,
        group_id,
        from_user_id=owner_id,
        to_user_id=member_id,
        amount=Decimal("100.00"),
        status="PENDING",
    )

    response = client.delete(f"/groups/{group_id}/members/{member_id}", headers=owner_headers)

    assert response.status_code == 409
    detail = client.get(f"/groups/{group_id}", headers=owner_headers)
    assert member_id in [member["user_id"] for member in detail.json()["members"]]


def test_former_member_cannot_add_or_remove_members(client: TestClient) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    former_id, former_headers = register_and_login(client, "former", "former@example.com")
    target_id, _ = register_and_login(client, "target", "target@example.com")
    outsider_id, _ = register_and_login(client, "outsider", "outsider@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "former@example.com", owner_headers).status_code == 201
    assert add_member(client, group_id, "target@example.com", owner_headers).status_code == 201

    removed = client.delete(f"/groups/{group_id}/members/{former_id}", headers=owner_headers)
    assert removed.status_code == 204

    add_response = add_member(client, group_id, "outsider@example.com", former_headers)
    assert add_response.status_code == 403

    remove_response = client.delete(
        f"/groups/{group_id}/members/{target_id}",
        headers=former_headers,
    )
    assert remove_response.status_code == 403

    detail = client.get(f"/groups/{group_id}", headers=owner_headers)
    assert [member["user_id"] for member in detail.json()["members"]] == [owner_id, target_id]
    assert outsider_id not in [member["user_id"] for member in detail.json()["members"]]


def test_owner_delete_already_removed_member_returns_404(client: TestClient) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, _ = register_and_login(client, "member", "member@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201

    first = client.delete(f"/groups/{group_id}/members/{member_id}", headers=owner_headers)
    assert first.status_code == 204

    second = client.delete(f"/groups/{group_id}/members/{member_id}", headers=owner_headers)
    assert second.status_code == 404
    detail = client.get(f"/groups/{group_id}", headers=owner_headers)
    assert [member["user_id"] for member in detail.json()["members"]] == [owner_id]


def test_remove_member_with_zero_balance_after_completed_settlement_succeeds(
    client: TestClient, db_session: Session
) -> None:
    owner_id, owner_headers = register_and_login(client, "owner", "owner@example.com")
    member_id, _ = register_and_login(client, "member", "member@example.com")
    group = create_group(client, owner_headers)
    group_id = group["id"]
    assert add_member(client, group_id, "member@example.com", owner_headers).status_code == 201
    insert_expense(
        db_session,
        group_id,
        paid_by=owner_id,
        created_by=owner_id,
        shares={owner_id: Decimal("500.00"), member_id: Decimal("500.00")},
    )
    insert_settlement(
        db_session,
        group_id,
        from_user_id=member_id,
        to_user_id=owner_id,
        amount=Decimal("500.00"),
        status="COMPLETED",
    )

    response = client.delete(f"/groups/{group_id}/members/{member_id}", headers=owner_headers)

    assert response.status_code == 204


def test_remove_non_member_returns_404(client: TestClient) -> None:
    _, owner_headers = register_and_login(client, "owner", "owner@example.com")
    outsider_id, _ = register_and_login(client, "outsider", "outsider@example.com")
    group = create_group(client, owner_headers)

    response = client.delete(
        f"/groups/{group['id']}/members/{outsider_id}",
        headers=owner_headers,
    )

    assert response.status_code == 404


@pytest.mark.parametrize("bad_id", [0, -1, 2147483648])
def test_group_and_member_path_ids_out_of_range_return_422(client: TestClient, bad_id: int) -> None:
    _, headers = register_and_login(client, "owner", "owner@example.com")
    group = create_group(client, headers)
    group_id = group["id"]

    responses = [
        client.get(f"/groups/{bad_id}", headers=headers),
        add_member(client, bad_id, "member@example.com", headers),
        client.delete(f"/groups/{bad_id}/members/{group_id}", headers=headers),
        client.delete(f"/groups/{group_id}/members/{bad_id}", headers=headers),
    ]

    for response in responses:
        assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "json_body"),
    [
        ("post", "/groups", {"name": "Coloc", "description": ""}),
        ("get", "/groups", None),
        ("get", "/groups/1", None),
        ("post", "/groups/1/members", {"email": "member@example.com"}),
        ("delete", "/groups/1/members/1", None),
    ],
)
def test_group_routes_require_authentication(
    client: TestClient,
    method: str,
    path: str,
    json_body: dict | None,
) -> None:
    response = client.request(method, path, json=json_body)

    assert response.status_code == 401
