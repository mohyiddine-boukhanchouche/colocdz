from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_frankfurter_client
from app.clients import frankfurter as frankfurter_module
from app.clients.frankfurter import FetchedRate, FrankfurterClient, FrankfurterError
from app.main import app
from app.models import ExchangeRate, Expense, ExpenseShare, GroupMember
from app.repositories import group_repository
from app.schemas.expense import today_algiers

PASSWORD = "Secret123!"


def register_and_login(client: TestClient, username: str, email: str) -> tuple[int, dict[str, str]]:
    registered = client.post(
        "/auth/register",
        json={"username": username, "email": email, "password": PASSWORD},
    )
    assert registered.status_code == 201
    user_id = registered.json()["id"]

    login = client.post("/auth/login", data={"username": email, "password": PASSWORD})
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


class FakeFrankfurterClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, date]] = []
        self.rate = Decimal("150.25")
        self.source_date: date | None = None
        self.error: Exception | None = None

    def fetch_rate(self, base: str, quote: str, rate_date: date) -> FetchedRate:
        self.calls.append((base, quote, rate_date))
        if self.error is not None:
            raise self.error
        return FetchedRate(
            date=self.source_date or rate_date,
            base=base,
            quote=quote,
            rate=self.rate,
        )


@pytest.fixture
def fake_fx(client: TestClient) -> FakeFrankfurterClient:
    fake = FakeFrankfurterClient()
    app.dependency_overrides[get_frankfurter_client] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_frankfurter_client, None)


def make_payload(
    user_ids: list[int],
    *,
    paid_by: int | None = None,
    amount: str = "100.00",
    currency: str = "EUR",
    split_type: str = "equal",
    expense_date: str = "2026-12-29",
    participants: list[dict] | None = None,
) -> dict:
    if participants is None:
        participants = [{"user_id": user_id} for user_id in user_ids]
    return {
        "description": "Courses",
        "amount": amount,
        "currency": currency,
        "paid_by": paid_by if paid_by is not None else user_ids[0],
        "expense_date": expense_date,
        "split_type": split_type,
        "participants": participants,
    }


def post_expense(client: TestClient, group_id: int, payload: dict, headers: dict[str, str]):
    return client.post(f"/groups/{group_id}/expenses", json=payload, headers=headers)


def test_t6_equal_eur_expense_through_api(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    assert user_ids == [1, 2, 3]
    fake_fx.rate = Decimal("150.25")
    fake_fx.source_date = date(2026, 12, 29)

    response = post_expense(client, group_id, make_payload(user_ids), headers[0])

    assert response.status_code == 201
    body = response.json()
    assert body["amount"] == "100.00"
    assert body["currency"] == "EUR"
    assert body["exchange_rate"] == "150.25000000"
    assert body["amount_dzd"] == "15025.00"
    assert body["split_type"] == "equal"
    assert body["created_by"] == user_ids[0]
    shares = {share["user_id"]: share for share in body["shares"]}
    assert shares[1]["share_original"] == "33.34"
    assert shares[2]["share_original"] == "33.33"
    assert shares[3]["share_original"] == "33.33"
    assert shares[1]["share_dzd"] == "5008.34"
    assert shares[2]["share_dzd"] == "5008.33"
    assert shares[3]["share_dzd"] == "5008.33"
    assert sum(Decimal(share["share_dzd"]) for share in body["shares"]) == Decimal("15025.00")
    assert fake_fx.calls == [("EUR", "DZD", date(2026, 12, 29))]

    stored_expense = db_session.scalar(select(Expense).where(Expense.id == body["id"]))
    assert stored_expense is not None
    assert stored_expense.amount_dzd == Decimal("15025.00")
    assert stored_expense.exchange_rate == Decimal("150.25000000")
    share_count = db_session.scalar(
        select(func.count()).select_from(ExpenseShare).where(ExpenseShare.expense_id == body["id"])
    )
    assert share_count == 3
    cached = db_session.scalar(select(ExchangeRate))
    assert cached is not None
    assert cached.base_currency == "EUR"
    assert cached.target_currency == "DZD"
    assert cached.rate_date == date(2026, 12, 29)
    assert cached.source_date == date(2026, 12, 29)
    assert cached.rate == Decimal("150.25000000")


def test_t7_custom_eur_expense_through_api(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    fake_fx.rate = Decimal("150.1234")
    payload = make_payload(
        user_ids,
        amount="10.00",
        split_type="custom",
        participants=[
            {"user_id": user_ids[0], "amount": "3.33"},
            {"user_id": user_ids[1], "amount": "3.33"},
            {"user_id": user_ids[2], "amount": "3.34"},
        ],
    )

    response = post_expense(client, group_id, payload, headers[0])

    assert response.status_code == 201
    body = response.json()
    assert body["exchange_rate"] == "150.12340000"
    assert body["amount_dzd"] == "1501.23"
    shares = {share["user_id"]: share for share in body["shares"]}
    assert shares[1]["share_original"] == "3.33"
    assert shares[2]["share_original"] == "3.33"
    assert shares[3]["share_original"] == "3.34"
    assert shares[1]["share_dzd"] == "499.91"
    assert shares[2]["share_dzd"] == "499.91"
    assert shares[3]["share_dzd"] == "501.41"
    assert sum(Decimal(share["share_dzd"]) for share in body["shares"]) == Decimal("1501.23")
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 1
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 3


def test_rate_is_quantized_before_conversion_and_storage(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    fake_fx.rate = Decimal("150.123456785")

    response = post_expense(
        client,
        group_id,
        make_payload(user_ids, amount="123.45", paid_by=user_ids[0]),
        headers[0],
    )

    assert response.status_code == 201
    expected_rate = Decimal("150.12345679")
    expected_amount_dzd = Decimal("18532.74")
    body = response.json()
    assert body["exchange_rate"] == "150.12345679"
    assert body["amount_dzd"] == "18532.74"
    assert body["amount_dzd"] == str(expected_amount_dzd)
    stored = db_session.scalar(select(Expense))
    assert stored is not None
    assert stored.exchange_rate == expected_rate
    assert stored.amount_dzd == expected_amount_dzd
    cached = db_session.scalar(select(ExchangeRate))
    assert cached is not None
    assert cached.rate == expected_rate


def test_dzd_expense_makes_no_http_call(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    fake_fx.error = FrankfurterError("must not be called")

    response = post_expense(
        client,
        group_id,
        make_payload(user_ids, amount="3000.00", currency="DZD"),
        headers[0],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["exchange_rate"] == "1.00000000"
    assert body["amount_dzd"] == "3000.00"
    shares = {share["user_id"]: share for share in body["shares"]}
    assert shares[1]["share_original"] == "1000.00"
    assert shares[1]["share_dzd"] == "1000.00"
    assert len({share["share_dzd"] for share in body["shares"]}) == 1
    assert fake_fx.calls == []
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0

    rates = client.get("/currencies/rates?base=DZD&date=2026-12-29", headers=headers[0])
    assert rates.status_code == 200
    assert rates.json()["rate"] == "1.00000000"
    assert fake_fx.calls == []


def test_cache_hit_makes_no_http_call(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    fake_fx.rate = Decimal("150.25")
    fake_fx.source_date = date(2026, 12, 25)

    first = post_expense(
        client,
        group_id,
        make_payload(user_ids, expense_date="2026-12-26"),
        headers[0],
    )
    assert first.status_code == 201
    assert len(fake_fx.calls) == 1

    fake_fx.error = FrankfurterError("cache should be used")
    second = post_expense(
        client,
        group_id,
        make_payload(user_ids, amount="20.00", expense_date="2026-12-26"),
        headers[0],
    )
    assert second.status_code == 201
    assert second.json()["amount_dzd"] == "3005.00"
    assert len(fake_fx.calls) == 1

    rates = client.get("/currencies/rates?base=EUR&date=2026-12-26", headers=headers[0])
    assert rates.status_code == 200
    assert rates.json()["rate"] == "150.25000000"
    assert rates.json()["source_date"] == "2026-12-25"
    assert len(fake_fx.calls) == 1
    cached = db_session.scalar(select(ExchangeRate))
    assert cached is not None
    assert cached.rate_date == date(2026, 12, 26)
    assert cached.source_date == date(2026, 12, 25)


def test_currency_rates_endpoint_fetches_then_caches(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    _, headers = register_and_login(client, "owner", "owner@example.com")
    fake_fx.rate = Decimal("149.5931")

    first = client.get("/currencies/rates?base=eur&date=2026-12-29", headers=headers)
    assert first.status_code == 200
    body = first.json()
    assert body["base"] == "EUR"
    assert body["quote"] == "DZD"
    assert body["rate"] == "149.59310000"
    assert body["date"] == "2026-12-29"
    assert body["rate_date"] == "2026-12-29"
    assert body["source_date"] == "2026-12-29"
    assert len(fake_fx.calls) == 1

    fake_fx.error = FrankfurterError("cache should be used")
    cached = client.get("/currencies/rates?base=EUR&date=2026-12-29", headers=headers)
    assert cached.status_code == 200
    assert cached.json()["rate"] == "149.59310000"
    assert len(fake_fx.calls) == 1
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 1


def test_currency_rates_rejects_future_date_without_call_or_cache(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    _, headers = register_and_login(client, "owner", "owner@example.com")
    future = (today_algiers() + timedelta(days=1)).isoformat()

    response = client.get(f"/currencies/rates?base=EUR&date={future}", headers=headers)

    assert response.status_code == 422
    assert fake_fx.calls == []
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0


def test_create_expense_checks_active_members_from_one_query_after_lock(
    client: TestClient, fake_fx: FakeFrankfurterClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_ids, headers, group_id = setup_group(client)
    list_calls = 0
    get_calls = 0
    original_list = group_repository.list_active_member_user_ids
    original_get = group_repository.get_active_member

    def spy_list(db: Session, group_id: int) -> list[int]:
        nonlocal list_calls
        list_calls += 1
        return original_list(db, group_id)

    def spy_get(db: Session, group_id: int, user_id: int):
        nonlocal get_calls
        get_calls += 1
        return original_get(db, group_id, user_id)

    monkeypatch.setattr(group_repository, "list_active_member_user_ids", spy_list)
    monkeypatch.setattr(group_repository, "get_active_member", spy_get)

    response = post_expense(client, group_id, make_payload(user_ids), headers[0])

    assert response.status_code == 201
    assert list_calls == 1
    assert get_calls == 1


@pytest.mark.parametrize(
    "payload",
    [
        {
            "description": "Courses",
            "amount": "10.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "custom",
            "participants": [
                {"user_id": 1, "amount": "3.33"},
                {"user_id": 2, "amount": "3.33"},
                {"user_id": 3, "amount": "3.33"},
            ],
        },
        {
            "description": "Courses",
            "amount": "10.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [
                {"user_id": 1, "amount": "5.00"},
                {"user_id": 2, "amount": "5.00"},
            ],
        },
        {
            "description": "Courses",
            "amount": "10.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [{"user_id": 1}, {"user_id": 1}],
        },
        {
            "description": "Courses",
            "amount": "10.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [],
        },
        {
            "description": "Courses",
            "amount": "10.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "custom",
            "participants": [{"user_id": 1}, {"user_id": 2}],
        },
        {
            "description": "Courses",
            "amount": "0.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [{"user_id": 1}],
        },
        {
            "description": "Courses",
            "amount": "-1.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [{"user_id": 1}],
        },
        {
            "description": "Courses",
            "amount": "1.234",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [{"user_id": 1}],
        },
        {
            "description": "Courses",
            "amount": 10,
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [{"user_id": 1}],
        },
        {
            "description": "Courses",
            "amount": 10.0,
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "equal",
            "participants": [{"user_id": 1}],
        },
        {
            "description": "Courses",
            "amount": "10.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "custom",
            "participants": [
                {"user_id": 1, "amount": 5},
                {"user_id": 2, "amount": "5.00"},
            ],
        },
        {
            "description": "Courses",
            "amount": "10.00",
            "currency": "DZD",
            "paid_by": 1,
            "expense_date": "2026-12-29",
            "split_type": "custom",
            "participants": [
                {"user_id": 1, "amount": 5.0},
                {"user_id": 2, "amount": "5.00"},
            ],
        },
    ],
)
def test_expense_validation_errors_return_422(
    client: TestClient,
    fake_fx: FakeFrankfurterClient,
    db_session: Session,
    payload: dict,
) -> None:
    _, headers, group_id = setup_group(client)

    response = post_expense(client, group_id, payload, headers[0])

    assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 0
    assert fake_fx.calls == []


@pytest.mark.parametrize(
    "payload_factory",
    [
        lambda user_ids: make_payload(user_ids, amount="10000000000.00", currency="DZD"),
        lambda user_ids: make_payload(
            user_ids,
            amount="10000000000.00",
            currency="DZD",
            split_type="custom",
            participants=[{"user_id": user_ids[0], "amount": "10000000000.00"}],
        ),
    ],
)
def test_original_amount_or_share_above_limit_returns_422_and_saves_nothing(
    client: TestClient,
    fake_fx: FakeFrankfurterClient,
    db_session: Session,
    payload_factory,
) -> None:
    user_ids, headers, group_id = setup_group(client)

    response = post_expense(client, group_id, payload_factory(user_ids), headers[0])

    assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0
    assert fake_fx.calls == []


def test_converted_amount_dzd_above_limit_returns_422_and_saves_nothing(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    fake_fx.rate = Decimal("10000000")
    payload = make_payload(
        user_ids,
        amount="1000000000.00",
        currency="EUR",
    )

    response = post_expense(client, group_id, payload, headers[0])

    assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0
    assert len(fake_fx.calls) == 1


def test_future_expense_date_returns_422(
    client: TestClient, fake_fx: FakeFrankfurterClient
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=1)
    future = (today_algiers() + timedelta(days=1)).isoformat()

    response = post_expense(
        client,
        group_id,
        make_payload(user_ids, currency="DZD", expense_date=future),
        headers[0],
    )

    assert response.status_code == 422


def test_payer_or_participant_outside_group_returns_422(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    outsider_id, _ = register_and_login(client, "outsider", "outsider@example.com")

    payer_outside = post_expense(
        client,
        group_id,
        make_payload(
            user_ids,
            paid_by=outsider_id,
            currency="DZD",
            participants=[{"user_id": user_ids[0]}, {"user_id": user_ids[1]}],
        ),
        headers[0],
    )
    assert payer_outside.status_code == 422

    participant_outside = post_expense(
        client,
        group_id,
        make_payload(
            user_ids,
            paid_by=user_ids[0],
            currency="DZD",
            participants=[{"user_id": user_ids[0]}, {"user_id": outsider_id}],
        ),
        headers[0],
    )
    assert participant_outside.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0


def test_outsider_cannot_create_expense_or_trigger_http_call(
    client: TestClient, fake_fx: FakeFrankfurterClient
) -> None:
    user_ids, _, group_id = setup_group(client, member_count=2)
    _, outsider_headers = register_and_login(client, "outsider", "outsider@example.com")

    response = post_expense(client, group_id, make_payload(user_ids), outsider_headers)

    assert response.status_code == 403
    assert fake_fx.calls == []


def test_former_member_is_forbidden_and_triggers_no_http_call(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    former_id = user_ids[1]
    owner_only_expense = post_expense(
        client,
        group_id,
        make_payload([user_ids[0]], currency="DZD"),
        headers[0],
    )
    assert owner_only_expense.status_code == 201
    expense_id = owner_only_expense.json()["id"]

    removed = client.delete(f"/groups/{group_id}/members/{former_id}", headers=headers[0])
    assert removed.status_code == 204
    fake_fx.calls.clear()

    create = post_expense(client, group_id, make_payload(user_ids), headers[1])
    assert create.status_code == 403
    assert fake_fx.calls == []
    assert client.get(f"/groups/{group_id}/expenses", headers=headers[1]).status_code == 403
    assert client.get(f"/expenses/{expense_id}", headers=headers[1]).status_code == 403
    assert client.delete(f"/expenses/{expense_id}", headers=headers[1]).status_code == 403

    as_payer = post_expense(
        client,
        group_id,
        make_payload(user_ids, paid_by=former_id, currency="DZD"),
        headers[0],
    )
    assert as_payer.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 1


def test_former_member_who_created_expense_gets_403_on_read_and_delete(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    former_id = user_ids[1]
    created = post_expense(
        client,
        group_id,
        make_payload([former_id], paid_by=former_id, currency="DZD"),
        headers[1],
    )
    assert created.status_code == 201
    assert created.json()["created_by"] == former_id
    expense_id = created.json()["id"]

    removed = client.delete(f"/groups/{group_id}/members/{former_id}", headers=headers[0])
    assert removed.status_code == 204

    assert client.get(f"/expenses/{expense_id}", headers=headers[1]).status_code == 403
    assert client.delete(f"/expenses/{expense_id}", headers=headers[1]).status_code == 403
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 1


def _fx_failure_get(scenario: str):
    request = httpx.Request("GET", "https://api.frankfurter.dev/v2/rate/EUR/DZD")

    def fake_get(url: str, *, params: dict, timeout: float):
        assert url == "https://api.frankfurter.dev/v2/rate/EUR/DZD"
        assert timeout == 1
        if scenario == "timeout":
            raise httpx.ReadTimeout("timed out")
        if scenario == "non_200":
            return httpx.Response(500, request=request)
        if scenario == "malformed_json":
            return httpx.Response(
                200,
                content=b"not-json",
                headers={"content-type": "application/json"},
                request=request,
            )
        if scenario == "wrong_quote":
            return httpx.Response(
                200,
                json={"date": "2026-12-29", "base": "EUR", "quote": "USD", "rate": 150.25},
                request=request,
            )
        return httpx.Response(
            200,
            json={"date": "2026-12-29", "base": "EUR", "quote": "DZD", "rate": "150.25"},
            request=request,
        )

    return fake_get


@pytest.mark.parametrize(
    "scenario",
    ["timeout", "non_200", "malformed_json", "wrong_quote", "rate_as_string"],
)
def test_fx_failure_returns_503_and_saves_nothing(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    real_client = FrankfurterClient(
        base_url="https://api.frankfurter.dev/v2",
        timeout_seconds=1,
    )
    app.dependency_overrides[get_frankfurter_client] = lambda: real_client
    monkeypatch.setattr(frankfurter_module.httpx, "get", _fx_failure_get(scenario))

    response = post_expense(client, group_id, make_payload(user_ids), headers[0])

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Exchange rate unavailable, try again or enter the amount in DZD"
    )
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0

    rates = client.get("/currencies/rates?base=EUR&date=2026-12-29", headers=headers[0])
    assert rates.status_code == 503
    assert rates.json()["detail"] == (
        "Exchange rate unavailable, try again or enter the amount in DZD"
    )
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0


@pytest.mark.parametrize(
    "bad_rate",
    [Decimal("1e30"), Decimal("1e11"), Decimal("0.000000001")],
)
def test_invalid_quantized_rate_returns_503_and_caches_nothing(
    client: TestClient,
    fake_fx: FakeFrankfurterClient,
    db_session: Session,
    bad_rate: Decimal,
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    fake_fx.rate = bad_rate

    response = post_expense(client, group_id, make_payload(user_ids), headers[0])

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Exchange rate unavailable, try again or enter the amount in DZD"
    )
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0
    assert len(fake_fx.calls) == 1

    rates = client.get("/currencies/rates?base=EUR&date=2026-12-29", headers=headers[0])
    assert rates.status_code == 503
    assert rates.json()["detail"] == (
        "Exchange rate unavailable, try again or enter the amount in DZD"
    )
    assert len(fake_fx.calls) == 2
    assert db_session.scalar(select(func.count()).select_from(ExchangeRate)) == 0


def test_outsider_cannot_read_or_delete_expense_by_id(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    created = post_expense(
        client,
        group_id,
        make_payload([user_ids[0]], currency="DZD"),
        headers[0],
    )
    expense_id = created.json()["id"]
    _, outsider_headers = register_and_login(client, "outsider", "outsider@example.com")

    assert client.get(f"/expenses/{expense_id}", headers=outsider_headers).status_code == 403
    assert client.delete(f"/expenses/{expense_id}", headers=outsider_headers).status_code == 403
    assert client.get(f"/groups/{group_id}/expenses", headers=outsider_headers).status_code == 403
    assert client.get(f"/expenses/{expense_id}", headers=headers[0]).status_code == 200
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 1
    assert client.get("/expenses/999999", headers=headers[0]).status_code == 404


def test_delete_expense_by_creator_or_owner_but_not_another_member(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    creator_id = user_ids[1]

    first = post_expense(
        client,
        group_id,
        make_payload(user_ids, paid_by=creator_id, currency="DZD"),
        headers[1],
    )
    assert first.status_code == 201
    first_id = first.json()["id"]
    assert first.json()["created_by"] == creator_id

    another_member = client.delete(f"/expenses/{first_id}", headers=headers[2])
    assert another_member.status_code == 403
    assert client.get(f"/expenses/{first_id}", headers=headers[0]).status_code == 200

    by_creator = client.delete(f"/expenses/{first_id}", headers=headers[1])
    assert by_creator.status_code == 204
    assert by_creator.content == b""
    assert client.get(f"/expenses/{first_id}", headers=headers[0]).status_code == 404

    second = post_expense(
        client,
        group_id,
        make_payload(user_ids, paid_by=creator_id, currency="DZD"),
        headers[1],
    )
    assert second.status_code == 201
    second_id = second.json()["id"]

    by_owner = client.delete(f"/expenses/{second_id}", headers=headers[0])
    assert by_owner.status_code == 204
    assert client.get(f"/expenses/{second_id}", headers=headers[0]).status_code == 404
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 0


def test_delete_expense_returns_409_when_a_participant_has_left(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    created = post_expense(client, group_id, make_payload(user_ids, currency="DZD"), headers[0])
    assert created.status_code == 201
    expense_id = created.json()["id"]

    membership = db_session.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_ids[2],
        )
    )
    assert membership is not None
    membership.left_at = datetime.now(UTC)
    db_session.commit()

    response = client.delete(f"/expenses/{expense_id}", headers=headers[0])

    assert response.status_code == 409
    assert client.get(f"/expenses/{expense_id}", headers=headers[0]).status_code == 200


def test_delete_expense_returns_409_when_payer_has_left(
    client: TestClient, fake_fx: FakeFrankfurterClient, db_session: Session
) -> None:
    user_ids, headers, group_id = setup_group(client)
    payload = make_payload(
        user_ids,
        paid_by=user_ids[1],
        amount="10.00",
        currency="DZD",
        split_type="custom",
        participants=[
            {"user_id": user_ids[0], "amount": "4.00"},
            {"user_id": user_ids[2], "amount": "6.00"},
        ],
    )
    created = post_expense(client, group_id, payload, headers[0])
    assert created.status_code == 201
    expense_id = created.json()["id"]

    membership = db_session.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_ids[1],
        )
    )
    assert membership is not None
    membership.left_at = datetime.now(UTC)
    db_session.commit()

    response = client.delete(f"/expenses/{expense_id}", headers=headers[0])

    assert response.status_code == 409


def test_list_expenses_is_newest_first_and_scoped_to_group(
    client: TestClient, fake_fx: FakeFrankfurterClient
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    first = post_expense(
        client,
        group_id,
        make_payload([user_ids[0]], amount="10.00", currency="DZD"),
        headers[0],
    )
    second = post_expense(
        client,
        group_id,
        make_payload([user_ids[0]], amount="20.00", currency="DZD"),
        headers[0],
    )
    assert first.status_code == 201
    assert second.status_code == 201
    other_group_id = create_group(client, headers[0], name="Autre")
    other = post_expense(
        client,
        other_group_id,
        make_payload([user_ids[0]], amount="30.00", currency="DZD"),
        headers[0],
    )
    assert other.status_code == 201

    listed = client.get(f"/groups/{group_id}/expenses", headers=headers[1])
    assert listed.status_code == 200
    listed_ids = [expense["id"] for expense in listed.json()]
    assert listed_ids == [
        second.json()["id"],
        first.json()["id"],
    ]
    assert other.json()["id"] not in listed_ids


@pytest.mark.parametrize("bad_id", [0, -1, 2147483648])
def test_expense_path_ids_out_of_range_return_422(
    client: TestClient,
    fake_fx: FakeFrankfurterClient,
    db_session: Session,
    bad_id: int,
) -> None:
    user_ids, headers, _ = setup_group(client, member_count=2)
    payload = make_payload([user_ids[0]], currency="DZD")

    responses = [
        client.post(f"/groups/{bad_id}/expenses", json=payload, headers=headers[0]),
        client.get(f"/groups/{bad_id}/expenses", headers=headers[0]),
        client.get(f"/expenses/{bad_id}", headers=headers[0]),
        client.delete(f"/expenses/{bad_id}", headers=headers[0]),
    ]

    for response in responses:
        assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert fake_fx.calls == []


@pytest.mark.parametrize("bad_id", [0, -1, 2147483648])
@pytest.mark.parametrize("field", ["paid_by", "participant"])
def test_expense_body_ids_out_of_range_return_422(
    client: TestClient,
    fake_fx: FakeFrankfurterClient,
    db_session: Session,
    bad_id: int,
    field: str,
) -> None:
    user_ids, headers, group_id = setup_group(client, member_count=2)
    if field == "paid_by":
        payload = make_payload(user_ids, paid_by=bad_id, currency="DZD")
    else:
        payload = make_payload(
            [user_ids[0]],
            currency="DZD",
            participants=[{"user_id": bad_id}],
        )

    response = post_expense(client, group_id, payload, headers[0])

    assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExpenseShare)) == 0
    assert fake_fx.calls == []


@pytest.mark.parametrize(
    ("method", "path", "json_body"),
    [
        ("post", "/groups/1/expenses", make_payload([1], currency="DZD")),
        ("get", "/groups/1/expenses", None),
        ("get", "/expenses/1", None),
        ("delete", "/expenses/1", None),
        ("get", "/currencies/rates?base=EUR&date=2026-12-29", None),
    ],
)
def test_expense_and_currency_routes_require_authentication(
    client: TestClient,
    method: str,
    path: str,
    json_body: dict | None,
) -> None:
    response = client.request(method, path, json=json_body)

    assert response.status_code == 401
