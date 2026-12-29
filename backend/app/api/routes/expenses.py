from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_frankfurter_client
from app.clients.frankfurter import FrankfurterClient
from app.core.database import get_db
from app.models import User
from app.schemas.common import Id
from app.schemas.expense import ExpenseCreate, ExpenseRead
from app.services import currency_service, expense_service, group_service

router = APIRouter(tags=["expenses"])


@router.post(
    "/groups/{group_id}/expenses",
    response_model=ExpenseRead,
    status_code=status.HTTP_201_CREATED,
)
def create_expense(
    group_id: Id,
    payload: ExpenseCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[FrankfurterClient, Depends(get_frankfurter_client)],
) -> ExpenseRead:
    try:
        return expense_service.create_expense(db, group_id, payload, current_user.id, client)
    except group_service.GroupNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found",
        ) from None
    except group_service.GroupAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not an active member of this group",
        ) from None
    except expense_service.ExpenseValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from None
    except currency_service.ExchangeRateUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Exchange rate unavailable, try again or enter the amount in DZD",
        ) from None


@router.get("/groups/{group_id}/expenses", response_model=list[ExpenseRead])
def list_expenses(
    group_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ExpenseRead]:
    try:
        return expense_service.list_group_expenses(db, group_id, current_user.id)
    except group_service.GroupNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found",
        ) from None
    except group_service.GroupAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not an active member of this group",
        ) from None


@router.get("/expenses/{expense_id}", response_model=ExpenseRead)
def get_expense(
    expense_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseRead:
    try:
        return expense_service.get_expense(db, expense_id, current_user.id)
    except expense_service.ExpenseNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expense not found",
        ) from None
    except group_service.GroupAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not an active member of this group",
        ) from None


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        expense_service.delete_expense(db, expense_id, current_user.id)
    except expense_service.ExpenseNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expense not found",
        ) from None
    except group_service.GroupAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the expense creator or group owner can delete it",
        ) from None
    except expense_service.ExpenseDeleteConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
