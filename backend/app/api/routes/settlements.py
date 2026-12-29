from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.common import Id
from app.schemas.settlement import (
    BalanceRead,
    SettlementCreate,
    SettlementRead,
    SuggestedSettlementRead,
)
from app.services import group_service, settlement_service

router = APIRouter(tags=["settlements"])


@router.get("/groups/{group_id}/balances", response_model=list[BalanceRead])
def get_balances(
    group_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[BalanceRead]:
    try:
        return settlement_service.get_balances(db, group_id, current_user.id)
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


@router.get(
    "/groups/{group_id}/settlements/suggested",
    response_model=list[SuggestedSettlementRead],
)
def get_suggested_settlements(
    group_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SuggestedSettlementRead]:
    try:
        return settlement_service.get_suggested_settlements(db, group_id, current_user.id)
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


@router.get("/groups/{group_id}/settlements", response_model=list[SettlementRead])
def list_settlements(
    group_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SettlementRead]:
    try:
        return settlement_service.list_settlements(db, group_id, current_user.id)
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


@router.post(
    "/settlements",
    response_model=SettlementRead,
    status_code=status.HTTP_201_CREATED,
)
def create_settlement(
    payload: SettlementCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SettlementRead:
    try:
        return settlement_service.create_settlement(db, payload, current_user.id)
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
    except settlement_service.SettlementValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from None
    except settlement_service.SettlementAccessDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from None
    except settlement_service.SettlementLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None


@router.post("/settlements/{settlement_id}/confirm", response_model=SettlementRead)
def confirm_settlement(
    settlement_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SettlementRead:
    try:
        return settlement_service.confirm_settlement(db, settlement_id, current_user.id)
    except settlement_service.SettlementNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Settlement not found",
        ) from None
    except settlement_service.SettlementAccessDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from None
    except settlement_service.SettlementConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None


@router.post("/settlements/{settlement_id}/cancel", response_model=SettlementRead)
def cancel_settlement(
    settlement_id: Id,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SettlementRead:
    try:
        return settlement_service.cancel_settlement(db, settlement_id, current_user.id)
    except settlement_service.SettlementNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Settlement not found",
        ) from None
    except settlement_service.SettlementAccessDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from None
    except settlement_service.SettlementConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
