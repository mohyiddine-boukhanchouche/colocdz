from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_frankfurter_client
from app.clients.frankfurter import FrankfurterClient
from app.core.database import get_db
from app.core.dates import today_algiers
from app.models import User
from app.schemas.currency import CurrencyRateRead
from app.services import currency_service

router = APIRouter(prefix="/currencies", tags=["currencies"])


@router.get("/rates", response_model=CurrencyRateRead)
def get_currency_rate(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[FrankfurterClient, Depends(get_frankfurter_client)],
    base: Annotated[str, Query()] = "EUR",
    rate_date: Annotated[date | None, Query(alias="date")] = None,
) -> CurrencyRateRead:
    target_date = rate_date or today_algiers()
    try:
        return currency_service.get_rate_for_api(db, base, target_date, client)
    except currency_service.UnsupportedCurrencyError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unsupported currency",
        ) from None
    except currency_service.FutureRateDateError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="date must not be in the future",
        ) from None
    except currency_service.ExchangeRateUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Exchange rate unavailable, try again or enter the amount in DZD",
        ) from None
