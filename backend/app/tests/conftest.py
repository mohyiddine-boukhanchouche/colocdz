import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz_test"
BACKEND_DIR = Path(__file__).resolve().parents[2]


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
    "JWT_SECRET": "test-secret-not-for-production-0123456789",
    "JWT_EXPIRE_MINUTES": "60",
    "CORS_ORIGINS": "http://localhost:5173",
    "FRANKFURTER_BASE_URL": "https://api.frankfurter.dev/v2",
    "FX_PROVIDERS": "",
    "FX_TIMEOUT_SECONDS": "5",
}

for name, value in TEST_ENV.items():
    os.environ[name] = value

test_engine = create_engine(test_database_url, pool_pre_ping=True)
TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def apply_migrations() -> None:
    from alembic import command
    from alembic.config import Config

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def clean_database(apply_migrations: None) -> None:
    with test_engine.begin() as connection:
        table_names = (
            connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            )
            .scalars()
            .all()
        )
        if table_names:
            quoted = ", ".join(f'"{name}"' for name in table_names)
            connection.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db_session():
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.core.database import get_db
    from app.main import app

    def override_get_db():
        session = TestSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
