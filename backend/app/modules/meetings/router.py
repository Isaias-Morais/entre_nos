"""Rotas REST de próxima data planejada e resumo da Home (`meetings`)."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.dependencies import (
    check_user_and_ip_rate_limit,
    get_current_user,
    get_idempotency_key,
    require_active_pair,
    require_csrf,
)
from app.core.errors import AppError, ErrorCode
from app.core.rate_limit import (
    GENERAL_READ_IP_LIMIT,
    GENERAL_READ_USER_LIMIT,
    MEETING_WRITE_IP_LIMIT,
    MEETING_WRITE_USER_LIMIT,
)
from app.db.session import get_db
from app.modules.auth.models import User, UserSession
from app.modules.meetings import service
from app.modules.meetings.schemas import (
    DeletePlannedMeetingRequest,
    HomeResponse,
    PlannedMeetingResponse,
    PutPlannedMeetingRequest,
)
from app.modules.pairs.models import Pair

router = APIRouter(prefix="/api/v1", tags=["meetings"])


@router.get("/home", status_code=200, response_model=HomeResponse)
def get_home(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> HomeResponse:
    """Retorna estado consolidado da tela inicial."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        GENERAL_READ_USER_LIMIT,
        GENERAL_READ_IP_LIMIT,
    )
    return service.get_home(db, user)


@router.put(
    "/pairs/active/planned-meeting",
    status_code=200,
    response_model=PlannedMeetingResponse,
)
def put_planned_meeting(
    payload: PutPlannedMeetingRequest,
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    pair: Annotated[Pair, Depends(require_active_pair)],
    idempotency_key: Annotated[str, Depends(get_idempotency_key)],
    db: Annotated[Session, Depends(get_db)],
) -> PlannedMeetingResponse:
    """Cria ou edita a próxima data planejada com controle otimista."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        MEETING_WRITE_USER_LIMIT,
        MEETING_WRITE_IP_LIMIT,
    )
    return service.upsert_planned_meeting(
        db,
        user,
        pair,
        payload,
        idempotency_key=idempotency_key,
    )


@router.delete(
    "/pairs/active/planned-meeting",
    status_code=200,
    response_model=PlannedMeetingResponse,
)
def delete_planned_meeting(
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    pair: Annotated[Pair, Depends(require_active_pair)],
    idempotency_key: Annotated[str, Depends(get_idempotency_key)],
    db: Annotated[Session, Depends(get_db)],
    version: Annotated[int | None, Query(ge=1)] = None,
    payload: Annotated[DeletePlannedMeetingRequest | None, Body()] = None,
) -> PlannedMeetingResponse:
    """Limpa a próxima data planejada (`version` via query param ou body JSON)."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        MEETING_WRITE_USER_LIMIT,
        MEETING_WRITE_IP_LIMIT,
    )
    resolved_version = version if version is not None else (
        payload.version if payload is not None else None
    )
    if resolved_version is None:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Informe a versão atual da data planejada.",
        )
    return service.clear_planned_meeting(
        db,
        user,
        pair,
        expected_version=resolved_version,
        idempotency_key=idempotency_key,
    )
