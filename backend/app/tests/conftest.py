import os

# Tests must never depend on a developer's local .env file or network services.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz")
os.environ.setdefault(
    "TEST_DATABASE_URL", "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz_test"
)
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production")
