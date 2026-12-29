from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import httpx


class FrankfurterError(Exception):
    """Raised when Frankfurter cannot provide a valid rate."""


@dataclass(frozen=True, slots=True)
class FetchedRate:
    date: date
    base: str
    quote: str
    rate: Decimal


class FrankfurterClient:
    """Synchronous client for the Frankfurter v2 EUR/USD/DZD rate endpoint."""

    def __init__(self, base_url: str, providers: str = "", timeout_seconds: float = 5) -> None:
        self.base_url = base_url.rstrip("/")
        self.providers = providers.strip()
        self.timeout = timeout_seconds

    def fetch_rate(self, base: str, quote: str, rate_date: date) -> FetchedRate:
        params: dict[str, str] = {"date": rate_date.isoformat()}
        if self.providers:
            params["providers"] = self.providers
        url = f"{self.base_url}/rate/{base}/{quote}"
        try:
            response = httpx.get(url, params=params, timeout=self.timeout)
        except httpx.HTTPError as exc:
            raise FrankfurterError("Frankfurter request failed") from exc

        if response.status_code != 200:
            raise FrankfurterError(f"Frankfurter returned HTTP {response.status_code}")

        try:
            payload = response.json(parse_float=Decimal, parse_int=Decimal)
        except ValueError as exc:
            raise FrankfurterError("Frankfurter returned malformed JSON") from exc

        if not isinstance(payload, dict):
            raise FrankfurterError("Frankfurter returned a non-object body")

        base_value = payload.get("base")
        quote_value = payload.get("quote")
        date_value = payload.get("date")
        rate_value = payload.get("rate")
        if base_value != base or quote_value != quote:
            raise FrankfurterError("Frankfurter returned an unexpected currency pair")
        if not isinstance(date_value, str):
            raise FrankfurterError("Frankfurter returned an invalid date")
        try:
            source_date = date.fromisoformat(date_value)
        except ValueError as exc:
            raise FrankfurterError("Frankfurter returned an invalid date") from exc
        if not isinstance(rate_value, Decimal) or not rate_value.is_finite() or rate_value <= 0:
            raise FrankfurterError("Frankfurter returned an invalid rate")

        return FetchedRate(
            date=source_date,
            base=base_value,
            quote=quote_value,
            rate=rate_value,
        )
