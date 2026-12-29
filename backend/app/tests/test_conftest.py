import pytest

from app.tests.conftest import ensure_test_database_url


def test_guard_accepts_a_database_name_ending_in_test() -> None:
    ensure_test_database_url("postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz_test")


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz",
        "postgresql+psycopg://colocdz:colocdz@localhost:5433/test_colocdz",
        "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz_test_backup",
        "postgresql+psycopg://colocdz:colocdz@localhost:5433/",
        "postgresql+psycopg://colocdz:colocdz@localhost:5433",
    ],
)
def test_guard_rejects_a_database_name_not_ending_in_test(url: str) -> None:
    with pytest.raises(RuntimeError, match="must end with '_test'"):
        ensure_test_database_url(url)
