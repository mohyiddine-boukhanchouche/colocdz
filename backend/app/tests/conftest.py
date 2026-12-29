import os

from app.core.config import Settings

# Tests must never depend on a developer's local backend/.env or network services.
# Disable the dotenv source for the whole test session and provide every Settings
# value explicitly (setdefault lets CI override, e.g. TEST_DATABASE_URL).
Settings.model_config["env_file"] = None

TEST_ENV = {
    "DATABASE_URL": "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz",
    "TEST_DATABASE_URL": "postgresql+psycopg://colocdz:colocdz@localhost:5433/colocdz_test",
    "JWT_SECRET": "test-secret-not-for-production",
    "JWT_EXPIRE_MINUTES": "60",
    "CORS_ORIGINS": "http://localhost:5173",
    "FRANKFURTER_BASE_URL": "https://api.frankfurter.dev/v2",
    "FX_PROVIDERS": "",
    "FX_TIMEOUT_SECONDS": "5",
}

for name, value in TEST_ENV.items():
    os.environ.setdefault(name, value)
