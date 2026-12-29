import os

from sqlalchemy.engine import make_url

from app.core.config import Settings

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz_test"


def ensure_test_database_url(url: str) -> None:
    """Abort if a test run would target anything but a *_test database."""
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        raise RuntimeError(
            f"Refusing to run tests against database {database!r}: its name must end with '_test'"
        )


# Tests must never depend on a developer's local backend/.env or network services.
# Disable the dotenv source for the whole test session. Only TEST_DATABASE_URL may
# come from the environment (CI); every other value is forced to the values below.
Settings.model_config["env_file"] = None

test_database_url = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
ensure_test_database_url(test_database_url)

TEST_ENV = {
    "DATABASE_URL": test_database_url,
    "TEST_DATABASE_URL": test_database_url,
    "JWT_SECRET": "test-secret-not-for-production",
    "JWT_EXPIRE_MINUTES": "60",
    "CORS_ORIGINS": "http://localhost:5173",
    "FRANKFURTER_BASE_URL": "https://api.frankfurter.dev/v2",
    "FX_PROVIDERS": "",
    "FX_TIMEOUT_SECONDS": "5",
}

for name, value in TEST_ENV.items():
    os.environ[name] = value
