"""Rotas HTTP síncronas do módulo de reencontros (zero SQL, zero regra de negócio)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import (
    check_user_and_ip_rate_limit,
    get_client_ip,
    get_current_user,
    get_idempotency_key,
    require_csrf,
)
from app.core.rate_limit import (
    GENERAL_READ_IP_LIMIT,
    GENERAL_READ_USER_LIMIT,
    REUNION_CONFIRM_CODE_IP_LIMIT,
    REUNION_CONFIRM_QR_IP_LIMIT,
    REUNION_CONFIRM_QR_USER_LIMIT,
    REUNION_POLL_IP_LIMIT,
    REUNION_POLL_USER_LIMIT,
    REUNION_START_IP_LIMIT,
    REUNION_START_USER_LIMIT,
    rate_limiter,
)
from app.db.session import get_db
from app.modules.auth.models import User
from app.modules.reunions import service
from app.modules.reunions.schemas import (
    ReunionCancelResponse,
    ReunionConfirmRequest,
    ReunionConfirmResponse,
    ReunionListResponse,
    ReunionSessionStartResponse,
    ReunionSessionStatusResponse,
)

router = APIRouter(prefix="/api/v1", tags=["reunions"])

CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]
IdempotencyKeyHeader = Annotated[str, Depends(get_idempotency_key)]


@router.post(
    "/reunion-sessions",
    response_model=ReunionSessionStartResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
def start_reunion_session(
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
    current_user: CurrentUser,
    db: DbSession,
) -> JSONResponse:
    """Inicia uma sessão de reencontro (201) ou reaproveita a aberta (200)."""
    check_user_and_ip_rate_limit(
        request,
        current_user.id,
        REUNION_START_USER_LIMIT,
        REUNION_START_IP_LIMIT,
    )

    status_code, payload = service.start_session(
        db,
        user_id=current_user.id,
        idempotency_key=idempotency_key,
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


@router.get(
    "/reunion-sessions/{session_id}",
    response_model=ReunionSessionStatusResponse,
)
def get_reunion_session(
    session_id: UUID,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
) -> ReunionSessionStatusResponse:
    """Consulta o estado da sessão e rotaciona o QR Code para o iniciador."""
    check_user_and_ip_rate_limit(
        request,
        current_user.id,
        REUNION_POLL_USER_LIMIT,
        REUNION_POLL_IP_LIMIT,
    )

    return service.get_session_status(
        db,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.post(
    "/reunion-sessions/{session_id}/confirm",
    response_model=ReunionConfirmResponse,
    dependencies=[Depends(require_csrf)],
)
def confirm_reunion_session(
    session_id: UUID,
    body: ReunionConfirmRequest,
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
    current_user: CurrentUser,
    db: DbSession,
) -> ReunionConfirmResponse:
    """Confirma bilateralmente o reencontro via QR dinâmico ou código curto."""
    if body.evidence_type == "short_code":
        rate_limiter.hit_or_raise(get_client_ip(request), REUNION_CONFIRM_CODE_IP_LIMIT)
    else:
        check_user_and_ip_rate_limit(
            request,
            current_user.id,
            REUNION_CONFIRM_QR_USER_LIMIT,
            REUNION_CONFIRM_QR_IP_LIMIT,
        )

    return service.confirm_session(
        db,
        user_id=current_user.id,
        session_id=session_id,
        body=body,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/reunion-sessions/{session_id}/cancel",
    response_model=ReunionCancelResponse,
    dependencies=[Depends(require_csrf)],
)
def cancel_reunion_session(
    session_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> ReunionCancelResponse:
    """Cancela a sessão de reencontro aberta em 1 toque."""
    return service.cancel_session(
        db,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.get(
    "/pairs/{pair_id}/reunions",
    response_model=ReunionListResponse,
)
def list_reunions(
    pair_id: UUID,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ReunionListResponse:
    """Retorna o histórico append-only de reencontros de um vínculo."""
    check_user_and_ip_rate_limit(
        request,
        current_user.id,
        GENERAL_READ_USER_LIMIT,
        GENERAL_READ_IP_LIMIT,
    )

    return service.list_pair_reunions(
        db,
        user_id=current_user.id,
        pair_id=pair_id,
        page=page,
        limit=limit,
    )
