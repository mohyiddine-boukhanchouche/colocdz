from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.auth import router as auth_router
from app.api.routes.currencies import router as currencies_router
from app.api.routes.expenses import router as expenses_router
from app.api.routes.groups import router as groups_router
from app.api.routes.health import router as health_router
from app.api.routes.settlements import router as settlements_router
from app.api.routes.users import router as users_router
from app.core.config import get_settings


def _safe_validation_errors(errors: list[dict]) -> list[dict]:
    return [
        {key: value for key, value in error.items() if key not in {"input", "ctx"}}
        for error in errors
    ]


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(title="ColocDZ API", version="0.1.0")

    @app.exception_handler(RequestValidationError)
    async def request_validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": _safe_validation_errors(list(exc.errors()))},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,  # Bearer tokens are sent explicitly, not cookies.
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(groups_router)
    app.include_router(expenses_router)
    app.include_router(settlements_router)
    app.include_router(currencies_router)
    return app


app = create_app()
