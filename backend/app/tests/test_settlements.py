import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import Expense, Group, Settlement
from app.repositories import group_repository, settlement_repository
from app.services import balance_service
from app.tests.conftest import TestSessionLocal, test_engine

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


def create_group(client: TestClient, headers: dict[str, str], name: str = "Coloc") -> int:
    response = client.post(
        "/groups",
        json={"name": name, "description": "Appartement"},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def add_member(client: TestClient, group_id: int, email: str, headers: dict[str, str]) -> None:
    response = client.post(
        f"/groups/{group_id}/members",
        json={"email": email},
        headers=headers,
    )
    assert response.status_code == 201


def setup_group(
    client: TestClient, member_count: int = 3
) -> tuple[list[int], list[dict[str, str]], int]:
    names = ["owner", "member", "third", "fourth"]
    user_ids: list[int] = []
    header_list: list[dict[str, str]] = []
    for index in range(member_count):
        name = names[index]
        user_id, headers = register_and_login(client, name, f"{name}@example.com")
        user_ids.append(user_id)
        header_list.append(headers)
    group_id = create_group(client, header_list[0])
    for index in range(1, member_count):
        add_member(client, group_id, f"{names[index]}@example.com", header_list[0])
    return user_ids, header_list, group_id


def post_expense(
    client: TestClient,
    group_id: int,
    user_ids: list[int],
    paid_by: int,
    amount: str,
    headers: dict[str, str],
) -> dict:
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "description": "Courses",
            "amount": amount,
            "currency": "DZD",
            "paid_by": paid_by,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [{"user_id": user_id} for user_id in user_ids],
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


def create_t3_expenses(
    client: TestClient,
    group_id: int,
    user_ids: list[int],
    headers: dict[str, str],
) -> None:
    post_expense(client, group_id, user_ids, user_ids[0], "5000.00", headers)
    post_expense(client, group_id, user_ids, user_ids[1], "3000.00", headers)


def post_settlement(
    client: TestClient,
    group_id: int,
    from_user_id: int,
    to_user_id: int,
    amount: str,
    headers: dict[str, str],
):
    return client.post(
        "/settlements",
        json={
            "group_id": group_id,
            "from_user_id": from_user_id,
            "to_user_id": to_user_id,
            "amount": amount,
        },
        headers=headers,
    )


def insert_pending_settlement(
    db_session: Session,
    group_id: int,
    from_user_id: int,
    to_user_id: int,
    amount: Decimal,
) -> int:
    settlement = Settlement(
        group_id=group_id,
        from_user_id=from_user_id,
        to_user_id=to_user_id,
        amount=amount,
        status="PENDING",
    )
    db_session.add(settlement)
    db_session.commit()
    return settlement.id


def balances_by_user(client: TestClient, group_id: int, headers: dict[str, str]) -> dict:
    response = client.get(f"/groups/{group_id}/balances", headers=headers)
    assert response.status_code == 200
    return {item["user_id"]: item for item in response.json()}


def suggested_by_pair(client: TestClient, group_id: int, headers: dict[str, str]) -> list[dict]:
    response = client.get(f"/groups/{group_id}/settlements/suggested", headers=headers)
    assert response.status_code == 200
    return response.json()


def start_request(
    request_fn: Callable[[], object],
) -> tuple[threading.Thread, list, list[BaseException]]:
    response_holder: list = []
    error_holder: list[BaseException] = []
    started = threading.Event()

    def run() -> None:
        started.set()
        try:
            response_holder.append(request_fn())
        except BaseException as exc:  # pragma: no cover - surfaced by assertion below
            error_holder.append(exc)

    thread = threading.Thread(target=run)
    thread.start()
    assert started.wait(timeout=5)
    return thread, response_holder, error_holder


def wait_for_blocked_group_lock(blocker_pid: int, thread: threading.Thread) -> None:
    statement = text(
        "SELECT count(*) FROM pg_stat_activity "
        "WHERE datname = current_database() "
        "AND pid <> pg_backend_pid() "
        "AND lower(query) LIKE '%for update%' "
        "AND lower(query) LIKE '%from%groups%' "
        "AND :blocker_pid = ANY(pg_blocking_pids(pid))"
    )
    deadline = time.monotonic() + 5
    with test_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        while time.monotonic() < deadline:
            if not thread.is_alive():
                pytest.fail(
                    "second request finished before session A committed; it did not wait on "
                    "the group row lock"
                )
            waiting = connection.scalar(statement, {"blocker_pid": blocker_pid})
            if waiting:
                return
            time.sleep(0.01)
    pytest.fail("second request was never observed waiting on the group row lock")


def test_t3_balances_and_suggestions_through_api(client: TestClient, db_session: Session) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    balances = balances_by_user(client, group_id, headers[0])
    assert balances[1]["username"] == "owner"
    assert balances[1]["balance"] == "2333.33"
    assert balances[2]["balance"] == "333.33"
    assert balances[3]["balance"] == "-2666.66"

    suggested = suggested_by_pair(client, group_id, headers[1])
    assert suggested == [
        {"from_user_id": 3, "to_user_id": 1, "amount": "2333.33"},
        {"from_user_id": 3, "to_user_id": 2, "amount": "333.33"},
    ]
    assert db_session.scalar(select(func.count()).select_from(Settlement)) == 0


def test_t8_pending_and_completed_settlement_through_api(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "2333.33", headers[2])
    assert created.status_code == 201
    settlement = created.json()
    assert settlement["group_id"] == group_id
    assert settlement["from_user_id"] == user_ids[2]
    assert settlement["to_user_id"] == user_ids[0]
    assert settlement["amount"] == "2333.33"
    assert settlement["status"] == "PENDING"
    assert settlement["settled_at"] is None

    balances_pending = balances_by_user(client, group_id, headers[0])
    assert balances_pending[1]["balance"] == "2333.33"
    assert balances_pending[2]["balance"] == "333.33"
    assert balances_pending[3]["balance"] == "-2666.66"

    confirmed = client.post(
        f"/settlements/{settlement['id']}/confirm",
        headers=headers[0],
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "COMPLETED"
    assert confirmed.json()["settled_at"] is not None

    balances_completed = balances_by_user(client, group_id, headers[0])
    assert balances_completed[1]["balance"] == "0.00"
    assert balances_completed[2]["balance"] == "333.33"
    assert balances_completed[3]["balance"] == "-333.33"

    suggested = suggested_by_pair(client, group_id, headers[0])
    assert suggested == [
        {"from_user_id": 3, "to_user_id": 2, "amount": "333.33"},
    ]


def test_over_limit_settlement_returns_409(client: TestClient, db_session: Session) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    response = post_settlement(client, group_id, user_ids[2], user_ids[0], "2333.34", headers[2])

    assert response.status_code == 409
    assert db_session.scalar(select(func.count()).select_from(Settlement)) == 0


def test_two_pending_settlements_cannot_exceed_the_debt(
    client: TestClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    first = post_settlement(client, group_id, user_ids[2], user_ids[0], "2000.00", headers[2])
    assert first.status_code == 201

    second = post_settlement(client, group_id, user_ids[2], user_ids[0], "500.00", headers[2])
    assert second.status_code == 409

    exact = post_settlement(client, group_id, user_ids[2], user_ids[0], "333.33", headers[2])
    assert exact.status_code == 201

    one_cent_too_much = post_settlement(
        client, group_id, user_ids[2], user_ids[0], "0.01", headers[2]
    )
    assert one_cent_too_much.status_code == 409
    assert db_session.scalar(select(func.count()).select_from(Settlement)) == 2


def test_only_the_receiver_confirms_and_other_members_cannot_cancel(
    client: TestClient,
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    assert created.status_code == 201
    settlement_id = created.json()["id"]

    sender_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[2])
    assert sender_confirm.status_code == 403

    other_member_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[1])
    assert other_member_confirm.status_code == 403

    other_member_cancel = client.post(f"/settlements/{settlement_id}/cancel", headers=headers[1])
    assert other_member_cancel.status_code == 403

    listed = client.get(f"/groups/{group_id}/settlements", headers=headers[0])
    assert listed.status_code == 200
    assert listed.json()[0]["status"] == "PENDING"

    receiver_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[0])
    assert receiver_confirm.status_code == 200
    assert receiver_confirm.json()["status"] == "COMPLETED"


def test_double_confirm_returns_409(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    settlement_id = created.json()["id"]

    first = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[0])
    assert first.status_code == 200
    settled_at = first.json()["settled_at"]

    second = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[0])
    assert second.status_code == 409

    listed = client.get(f"/groups/{group_id}/settlements", headers=headers[0])
    assert listed.json()[0]["status"] == "COMPLETED"
    assert listed.json()[0]["settled_at"] == settled_at


def test_cancel_then_confirm_returns_409_and_cancel_keeps_settled_at_null(
    client: TestClient,
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    settlement_id = created.json()["id"]

    cancelled = client.post(f"/settlements/{settlement_id}/cancel", headers=headers[2])
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["settled_at"] is None

    confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[0])
    assert confirm.status_code == 409

    listed = client.get(f"/groups/{group_id}/settlements", headers=headers[0])
    assert listed.json()[0]["status"] == "CANCELLED"
    assert listed.json()[0]["settled_at"] is None


def test_create_settlement_requires_actor_to_be_a_party(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    response = post_settlement(client, group_id, user_ids[2], user_ids[0], "100.00", headers[1])

    assert response.status_code == 403


def test_receiver_can_create_and_cancel_settlement(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "100.00", headers[0])
    assert created.status_code == 201

    cancelled = client.post(
        f"/settlements/{created.json()['id']}/cancel",
        headers=headers[0],
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"


def test_outsider_gets_403_on_every_settlement_and_balance_route(
    client: TestClient,
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "100.00", headers[2])
    assert created.status_code == 201
    settlement_id = created.json()["id"]
    _, outsider_headers = register_and_login(client, "outsider", "outsider@example.com")

    responses = [
        client.get(f"/groups/{group_id}/balances", headers=outsider_headers),
        client.get(f"/groups/{group_id}/settlements/suggested", headers=outsider_headers),
        client.get(f"/groups/{group_id}/settlements", headers=outsider_headers),
        post_settlement(client, group_id, user_ids[2], user_ids[0], "1.00", outsider_headers),
        client.post(f"/settlements/{settlement_id}/confirm", headers=outsider_headers),
        client.post(f"/settlements/{settlement_id}/cancel", headers=outsider_headers),
    ]

    for response in responses:
        assert response.status_code == 403


def test_former_member_gets_403_on_every_settlement_and_balance_route(
    client: TestClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    former_id = user_ids[1]
    removed = client.delete(f"/groups/{group_id}/members/{former_id}", headers=headers[0])
    assert removed.status_code == 204
    settlement_id = insert_pending_settlement(
        db_session,
        group_id,
        from_user_id=user_ids[0],
        to_user_id=former_id,
        amount=Decimal("10.00"),
    )

    responses = [
        client.get(f"/groups/{group_id}/balances", headers=headers[1]),
        client.get(f"/groups/{group_id}/settlements/suggested", headers=headers[1]),
        client.get(f"/groups/{group_id}/settlements", headers=headers[1]),
        post_settlement(client, group_id, former_id, user_ids[0], "1.00", headers[1]),
        client.post(f"/settlements/{settlement_id}/confirm", headers=headers[1]),
        client.post(f"/settlements/{settlement_id}/cancel", headers=headers[1]),
    ]

    for response in responses:
        assert response.status_code == 403

    balances = client.get(f"/groups/{group_id}/balances", headers=headers[0])
    assert balances.status_code == 200
    assert former_id not in [item["user_id"] for item in balances.json()]


def test_list_settlements_is_newest_first(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    first = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    second = post_settlement(client, group_id, user_ids[2], user_ids[1], "300.00", headers[2])
    assert first.status_code == 201
    assert second.status_code == 201

    listed = client.get(f"/groups/{group_id}/settlements", headers=headers[0])

    assert listed.status_code == 200
    body = listed.json()
    assert [item["id"] for item in body] == [
        second.json()["id"],
        first.json()["id"],
    ]
    assert all(item["status"] == "PENDING" for item in body)
    assert all(item["settled_at"] is None for item in body)


def test_pending_out_is_subtracted_from_the_available_limit(
    client: TestClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=4)
    post_expense(
        client,
        group_id,
        [user_ids[2], user_ids[3]],
        user_ids[0],
        "1000.00",
        headers[0],
    )
    post_expense(client, group_id, [user_ids[3]], user_ids[1], "500.00", headers[1])

    first = post_settlement(client, group_id, user_ids[3], user_ids[1], "500.00", headers[3])
    assert first.status_code == 201

    second = post_settlement(client, group_id, user_ids[3], user_ids[0], "600.00", headers[3])
    assert second.status_code == 409
    assert db_session.scalar(select(func.count()).select_from(Settlement)) == 1


def test_cancelled_settlement_does_not_reduce_limit(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "2000.00", headers[2])
    assert created.status_code == 201
    cancelled = client.post(f"/settlements/{created.json()['id']}/cancel", headers=headers[2])
    assert cancelled.status_code == 200

    full = post_settlement(client, group_id, user_ids[2], user_ids[0], "2333.33", headers[2])
    assert full.status_code == 201


def test_completed_settlement_does_not_reduce_limit(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    assert created.status_code == 201
    confirmed = client.post(f"/settlements/{created.json()['id']}/confirm", headers=headers[0])
    assert confirmed.status_code == 200

    first_remaining = post_settlement(
        client, group_id, user_ids[2], user_ids[0], "1333.33", headers[2]
    )
    assert first_remaining.status_code == 201
    second_remaining = post_settlement(
        client, group_id, user_ids[2], user_ids[1], "333.33", headers[2]
    )
    assert second_remaining.status_code == 201


def test_completed_settlement_checks_permission_before_status(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    settlement_id = created.json()["id"]
    confirmed = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[0])
    assert confirmed.status_code == 200
    settled_at = confirmed.json()["settled_at"]

    sender_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[2])
    assert sender_confirm.status_code == 403
    other_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[1])
    assert other_confirm.status_code == 403
    other_cancel = client.post(f"/settlements/{settlement_id}/cancel", headers=headers[1])
    assert other_cancel.status_code == 403
    cancel_after_confirm = client.post(f"/settlements/{settlement_id}/cancel", headers=headers[0])
    assert cancel_after_confirm.status_code == 409

    listed = client.get(f"/groups/{group_id}/settlements", headers=headers[0])
    assert listed.json()[0]["status"] == "COMPLETED"
    assert listed.json()[0]["settled_at"] == settled_at


def test_cancelled_settlement_checks_permission_before_status(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    settlement_id = created.json()["id"]
    cancelled = client.post(f"/settlements/{settlement_id}/cancel", headers=headers[2])
    assert cancelled.status_code == 200

    sender_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[2])
    assert sender_confirm.status_code == 403
    other_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[1])
    assert other_confirm.status_code == 403
    other_cancel = client.post(f"/settlements/{settlement_id}/cancel", headers=headers[1])
    assert other_cancel.status_code == 403
    receiver_confirm = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[0])
    assert receiver_confirm.status_code == 409
    cancel_after_cancel = client.post(f"/settlements/{settlement_id}/cancel", headers=headers[2])
    assert cancel_after_cancel.status_code == 409

    listed = client.get(f"/groups/{group_id}/settlements", headers=headers[0])
    assert listed.json()[0]["status"] == "CANCELLED"
    assert listed.json()[0]["settled_at"] is None


def test_load_group_balances_refreshes_stale_settlement_status(
    client: TestClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    assert created.status_code == 201
    settlement_id = created.json()["id"]

    loaded = settlement_repository.list_by_group(db_session, group_id)
    assert [settlement.id for settlement in loaded] == [settlement_id]
    assert loaded[0].status == "PENDING"

    confirmed = client.post(f"/settlements/{settlement_id}/confirm", headers=headers[0])
    assert confirmed.status_code == 200

    balances, settlements = balance_service.load_group_balances(db_session, group_id)
    assert settlements[0].status == "COMPLETED"
    assert balances[user_ids[0]] == Decimal("1333.33")
    assert balances[user_ids[2]] == Decimal("-1666.66")


def test_load_group_balances_refreshes_stale_expense_rows(
    client: TestClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    expense = post_expense(client, group_id, user_ids, user_ids[0], "300.00", headers[0])

    loaded = group_repository.list_expenses_with_shares(db_session, group_id)
    assert [item.id for item in loaded] == [expense["id"]]
    assert loaded[0].paid_by == user_ids[0]

    with TestSessionLocal() as other_session:
        row = other_session.get(Expense, expense["id"])
        assert row is not None
        row.paid_by = user_ids[1]
        other_session.commit()

    balances, _ = balance_service.load_group_balances(db_session, group_id)
    assert balances[user_ids[0]] == Decimal("-100.00")
    assert balances[user_ids[1]] == Decimal("200.00")
    assert balances[user_ids[2]] == Decimal("-100.00")


@pytest.mark.parametrize(
    "override",
    [
        {"amount": 10},
        {"amount": 10.0},
        {"amount": "0.00"},
        {"amount": "-1.00"},
        {"amount": "1.234"},
        {"amount": "not-a-number"},
        {"from_user_id": 1, "to_user_id": 1},
    ],
)
def test_create_settlement_validation_errors_return_422(
    client: TestClient,
    db_session: Session,
    override: dict,
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    payload = {
        "group_id": group_id,
        "from_user_id": user_ids[2],
        "to_user_id": user_ids[0],
        "amount": "100.00",
    }
    payload.update(override)

    response = client.post("/settlements", json=payload, headers=headers[2])

    assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Settlement)) == 0


@pytest.mark.parametrize("bad_id", [0, -1, 2147483648])
def test_settlement_path_and_body_ids_out_of_range_return_422(
    client: TestClient, bad_id: int
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    responses = [
        client.get(f"/groups/{bad_id}/balances", headers=headers[0]),
        client.get(f"/groups/{bad_id}/settlements/suggested", headers=headers[0]),
        client.get(f"/groups/{bad_id}/settlements", headers=headers[0]),
        client.post(f"/settlements/{bad_id}/confirm", headers=headers[0]),
        client.post(f"/settlements/{bad_id}/cancel", headers=headers[0]),
        post_settlement(client, bad_id, user_ids[2], user_ids[0], "1.00", headers[2]),
        post_settlement(client, group_id, bad_id, user_ids[0], "1.00", headers[2]),
        post_settlement(client, group_id, user_ids[2], bad_id, "1.00", headers[2]),
    ]

    for response in responses:
        assert response.status_code == 422


def test_missing_group_or_settlement_returns_404(client: TestClient) -> None:
    user_ids, headers, _ = setup_group(client, member_count=2)

    assert client.get("/groups/999999/balances", headers=headers[0]).status_code == 404
    assert client.get("/groups/999999/settlements/suggested", headers=headers[0]).status_code == 404
    assert client.get("/groups/999999/settlements", headers=headers[0]).status_code == 404
    assert (
        post_settlement(client, 999999, user_ids[1], user_ids[0], "1.00", headers[0]).status_code
        == 404
    )
    assert client.post("/settlements/999999/confirm", headers=headers[0]).status_code == 404
    assert client.post("/settlements/999999/cancel", headers=headers[0]).status_code == 404


def test_from_or_to_must_be_an_active_member(client: TestClient) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    outsider_id, _ = register_and_login(client, "outsider", "outsider@example.com")
    create_t3_expenses(client, group_id, user_ids, headers[0])

    from_outside = post_settlement(client, group_id, outsider_id, user_ids[0], "1.00", headers[0])
    to_outside = post_settlement(client, group_id, user_ids[0], outsider_id, "1.00", headers[0])

    assert from_outside.status_code == 422
    assert to_outside.status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "json_body"),
    [
        ("get", "/groups/1/balances", None),
        ("get", "/groups/1/settlements/suggested", None),
        ("get", "/groups/1/settlements", None),
        (
            "post",
            "/settlements",
            {"group_id": 1, "from_user_id": 1, "to_user_id": 2, "amount": "10.00"},
        ),
        ("post", "/settlements/1/confirm", None),
        ("post", "/settlements/1/cancel", None),
    ],
)
def test_settlement_and_balance_routes_require_authentication(
    client: TestClient,
    method: str,
    path: str,
    json_body: dict | None,
) -> None:
    response = client.request(method, path, json=json_body)

    assert response.status_code == 401


def test_concurrent_settlement_creation_waits_for_group_lock_then_returns_409(
    client: TestClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])

    # Session A (real, separate transaction): hold the group row lock and insert a PENDING
    # settlement worth 2000.00, leaving only 333.33 of user 3's debt to user 1 available.
    group = group_repository.get_for_update(db_session, group_id)
    assert isinstance(group, Group)
    pending_a = Settlement(
        group_id=group_id,
        from_user_id=user_ids[2],
        to_user_id=user_ids[0],
        amount=Decimal("2000.00"),
        status="PENDING",
    )
    db_session.add(pending_a)
    db_session.flush()
    blocker_pid = db_session.scalar(text("SELECT pg_backend_pid()"))
    assert blocker_pid is not None

    def make_request():
        return post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])

    thread, response_holder, error_holder = start_request(make_request)
    try:
        wait_for_blocked_group_lock(blocker_pid, thread)
    finally:
        db_session.commit()

    thread.join(timeout=5)
    assert not thread.is_alive()
    assert not error_holder, error_holder
    assert response_holder[0].status_code == 409
    assert db_session.scalar(select(func.count()).select_from(Settlement)) == 1
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 2
    assert db_session.scalar(select(func.count()).select_from(Group)) == 1


@pytest.mark.parametrize(
    ("a_final_status", "b_action", "b_actor_index"),
    [
        pytest.param("COMPLETED", "confirm", 0, id="a-completes-b-confirms"),
        pytest.param("COMPLETED", "cancel", 2, id="a-completes-b-cancels"),
        pytest.param("CANCELLED", "confirm", 0, id="a-cancels-b-confirms"),
    ],
)
def test_concurrent_settlement_status_change_waits_for_group_lock(
    client: TestClient,
    db_session: Session,
    a_final_status: str,
    b_action: str,
    b_actor_index: int,
) -> None:
    user_ids, headers, group_id = setup_group(client)
    create_t3_expenses(client, group_id, user_ids, headers[0])
    created = post_settlement(client, group_id, user_ids[2], user_ids[0], "1000.00", headers[2])
    assert created.status_code == 201
    settlement_id = created.json()["id"]

    group = group_repository.get_for_update(db_session, group_id)
    assert isinstance(group, Group)
    settlement = settlement_repository.get_by_id(db_session, settlement_id)
    assert settlement is not None
    status_a = a_final_status
    settled_at_a = datetime.now(UTC) if a_final_status == "COMPLETED" else None
    settlement.status = status_a
    settlement.settled_at = settled_at_a
    db_session.flush()
    blocker_pid = db_session.scalar(text("SELECT pg_backend_pid()"))
    assert blocker_pid is not None

    def make_request():
        return client.post(
            f"/settlements/{settlement_id}/{b_action}",
            headers=headers[b_actor_index],
        )

    thread, response_holder, error_holder = start_request(make_request)
    try:
        wait_for_blocked_group_lock(blocker_pid, thread)
    finally:
        db_session.commit()

    thread.join(timeout=5)
    assert not thread.is_alive()
    assert not error_holder, error_holder
    assert response_holder[0].status_code == 409
    db_session.refresh(settlement)
    assert settlement.status == status_a
    assert settlement.settled_at == settled_at_a
