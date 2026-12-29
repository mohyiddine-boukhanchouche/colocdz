from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.clients.frankfurter import FrankfurterClient
from app.core.config import get_settings
from app.core.database import get_db
from app.models import User
from app.services import auth_service

bearer_scheme = HTTPBearer(auto_error=False)


def get_frankfurter_client() -> FrankfurterClient:
    settings = get_settings()
    return FrankfurterClient(
        base_url=settings.frankfurter_base_url,
        providers=settings.fx_providers,
        timeout_seconds=settings.fx_timeout_seconds,
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return auth_service.get_user_from_token(db, credentials.credentials)
    except auth_service.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
