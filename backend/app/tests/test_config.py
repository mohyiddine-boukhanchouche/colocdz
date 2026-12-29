import pytest
from pydantic import ValidationError

from app.core.config import Settings


def make_settings(**overrides: str) -> Settings:
    values = {
        "database_url": "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz",
        "test_database_url": "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz_test",
        "jwt_secret": "test-secret-not-for-production",
        "cors_origins": "http://localhost:5173",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize(
    "value",
    ["*", "", "   ", ",", "http://localhost:5173,*"],
)
def test_cors_origins_rejects_wildcard_and_empty_values(value: str) -> None:
    with pytest.raises(ValidationError):
        make_settings(cors_origins=value)


def test_cors_origins_accepts_an_explicit_comma_separated_list() -> None:
    settings = make_settings(cors_origins=" http://localhost:5173 , https://app.example ")

    assert settings.cors_origins_list == ["http://localhost:5173", "https://app.example"]
