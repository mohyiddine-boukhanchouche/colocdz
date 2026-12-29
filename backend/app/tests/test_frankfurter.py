from datetime import date
from decimal import Decimal

import httpx
import pytest

from app.clients import frankfurter as frankfurter_module
from app.clients.frankfurter import FrankfurterClient, FrankfurterError


def make_response(status_code: int = 200, *, json=None, content: bytes | None = None):
    request = httpx.Request("GET", "https://api.frankfurter.dev/v2/rate/EUR/DZD")
    if content is not None:
        return httpx.Response(
            status_code,
            content=content,
            headers={"content-type": "application/json"},
            request=request,
        )
    return httpx.Response(status_code, json=json, request=request)


def test_client_uses_v2_rate_endpoint_providers_and_decimal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict] = []

    def fake_get(url: str, *, params: dict, timeout: float):
        calls.append({"url": url, "params": params, "timeout": timeout})
        return make_response(
            json={"date": "2026-12-29", "base": "EUR", "quote": "DZD", "rate": 149.65}
        )

    monkeypatch.setattr(frankfurter_module.httpx, "get", fake_get)
    client = FrankfurterClient(
        base_url="https://api.frankfurter.dev/v2/",
        providers="boa",
        timeout_seconds=2.5,
    )

    fetched = client.fetch_rate("EUR", "DZD", date(2026, 12, 29))

    assert calls == [
        {
            "url": "https://api.frankfurter.dev/v2/rate/EUR/DZD",
            "params": {"date": "2026-12-29", "providers": "boa"},
            "timeout": 2.5,
        }
    ]
    assert fetched.date == date(2026, 12, 29)
    assert fetched.base == "EUR"
    assert fetched.quote == "DZD"
    assert fetched.rate == Decimal("149.65")
    assert isinstance(fetched.rate, Decimal)


def test_client_parses_integer_rate_as_decimal_and_omits_empty_providers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    params_seen: dict = {}

    def fake_get(url: str, *, params: dict, timeout: float):
        params_seen.update(params)
        return make_response(
            json={"date": "2026-12-26", "base": "EUR", "quote": "DZD", "rate": 150}
        )

    monkeypatch.setattr(frankfurter_module.httpx, "get", fake_get)
    client = FrankfurterClient(base_url="https://api.frankfurter.dev/v2", providers="")

    fetched = client.fetch_rate("EUR", "DZD", date(2026, 12, 26))

    assert params_seen == {"date": "2026-12-26"}
    assert fetched.rate == Decimal("150")
    assert isinstance(fetched.rate, Decimal)


@pytest.mark.parametrize(
    "fake_get",
    [
        lambda url, *, params, timeout: (_ for _ in ()).throw(httpx.ReadTimeout("timeout")),
        lambda url, *, params, timeout: make_response(500, json={"detail": "down"}),
        lambda url, *, params, timeout: make_response(content=b"not-json"),
        lambda url, *, params, timeout: make_response(json=[1, 2, 3]),
        lambda url, *, params, timeout: make_response(
            json={"date": "2026-12-29", "base": "USD", "quote": "DZD", "rate": 150.25}
        ),
        lambda url, *, params, timeout: make_response(
            json={"date": "2026-12-29", "base": "EUR", "quote": "USD", "rate": 150.25}
        ),
        lambda url, *, params, timeout: make_response(
            json={"date": "not-a-date", "base": "EUR", "quote": "DZD", "rate": 150.25}
        ),
        lambda url, *, params, timeout: make_response(
            json={"date": "2026-12-29", "base": "EUR", "quote": "DZD"}
        ),
        lambda url, *, params, timeout: make_response(
            json={"date": "2026-12-29", "base": "EUR", "quote": "DZD", "rate": 0}
        ),
        lambda url, *, params, timeout: make_response(
            json={"date": "2026-12-29", "base": "EUR", "quote": "DZD", "rate": "150.25"}
        ),
    ],
)
def test_client_rejects_failures_and_malformed_bodies(
    monkeypatch: pytest.MonkeyPatch, fake_get
) -> None:
    monkeypatch.setattr(frankfurter_module.httpx, "get", fake_get)
    client = FrankfurterClient(base_url="https://api.frankfurter.dev/v2")

    with pytest.raises(FrankfurterError):
        client.fetch_rate("EUR", "DZD", date(2026, 12, 29))
