"""Rotas REST de convites e vínculos (`/api/v1/invites/*` e `/api/v1/pairs/*`)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.dependencies import (
    check_user_and_ip_rate_limit,
    get_current_user,
    get_idempotency_key,
    require_csrf,
)
from app.core.rate_limit import (
    GENERAL_READ_IP_LIMIT,
    GENERAL_READ_USER_LIMIT,
    INVITE_PREVIEW_ACCEPT_IP_LIMIT,
    INVITE_PREVIEW_ACCEPT_USER_LIMIT,
    INVITE_WRITE_IP_LIMIT,
    INVITE_WRITE_USER_LIMIT,
    PAIR_END_IP_LIMIT,
    PAIR_END_USER_LIMIT,
)
from app.db.session import get_db
from app.modules.auth.models import User, UserSession
from app.modules.pairs import service
from app.modules.pairs.schemas import (
    AcceptInviteRequest,
    AcceptInviteResponse,
    CreateInviteResponse,
    CurrentInviteResponse,
    EndPairRequest,
    EndPairResponse,
    InvitePreviewResponse,
    InviteTokenRequest,
    PreviousPairsResponse,
)

router = APIRouter(prefix="/api/v1", tags=["pairs"])


@router.post("/invites", status_code=201, response_model=CreateInviteResponse)
def create_invite(
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    idempotency_key: Annotated[str, Depends(get_idempotency_key)],
    db: Annotated[Session, Depends(get_db)],
) -> CreateInviteResponse:
    """Gera link longo de convite (24 h, uso único)."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        INVITE_WRITE_USER_LIMIT,
        INVITE_WRITE_IP_LIMIT,
    )
    return service.create_invite(db, user, idempotency_key=idempotency_key)


@router.get("/invites/current", status_code=200, response_model=CurrentInviteResponse)
def get_current_invite(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CurrentInviteResponse:
    """Retorna convite `PENDING` atual sem expor o token."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        GENERAL_READ_USER_LIMIT,
        GENERAL_READ_IP_LIMIT,
    )
    return service.get_current_invite(db, user)


@router.delete("/invites/{invite_id}", status_code=204)
def cancel_invite(
    invite_id: UUID,
    request: Request,
    response: Response,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Cancela convite `PENDING` do criador."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        INVITE_WRITE_USER_LIMIT,
        INVITE_WRITE_IP_LIMIT,
    )
    service.cancel_invite(db, user, invite_id)
    response.status_code = 204
    return response


@router.post("/invites/preview", status_code=200, response_model=InvitePreviewResponse)
def preview_invite(
    payload: InviteTokenRequest,
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InvitePreviewResponse:
    """Prévia segura de convite com `{token}` no corpo (nunca em URL)."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        INVITE_PREVIEW_ACCEPT_USER_LIMIT,
        INVITE_PREVIEW_ACCEPT_IP_LIMIT,
    )
    return service.preview_invite(db, user, payload.token)


@router.post("/invites/accept", status_code=201, response_model=AcceptInviteResponse)
def accept_invite(
    payload: AcceptInviteRequest,
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    idempotency_key: Annotated[str, Depends(get_idempotency_key)],
    db: Annotated[Session, Depends(get_db)],
) -> AcceptInviteResponse:
    """Aceita convite atomicamente criando o vínculo exclusivo de 2 contas."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        INVITE_PREVIEW_ACCEPT_USER_LIMIT,
        INVITE_PREVIEW_ACCEPT_IP_LIMIT,
    )
    return service.accept_invite(
        db,
        user,
        raw_token=payload.token,
        consent_accepted=payload.consent_accepted,
        idempotency_key=idempotency_key,
    )


@router.get("/pairs/previous", status_code=200, response_model=PreviousPairsResponse)
def list_previous_pairs(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PreviousPairsResponse:
    """Lista vínculos anteriores (`ENDED` / `ANONYMIZED_PARTIAL`)."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        GENERAL_READ_USER_LIMIT,
        GENERAL_READ_IP_LIMIT,
    )
    return service.list_previous_pairs(db, user, page=page, limit=limit)


@router.post("/pairs/{pair_id}/end", status_code=200, response_model=EndPairResponse)
def end_pair(
    pair_id: UUID,
    payload: EndPairRequest,
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    idempotency_key: Annotated[str, Depends(get_idempotency_key)],
    db: Annotated[Session, Depends(get_db)],
) -> EndPairResponse:
    """Encerra vínculo ativo preservando histórico em modo leitura."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        PAIR_END_USER_LIMIT,
        PAIR_END_IP_LIMIT,
    )
    return service.end_pair(
        db,
        user,
        pair_id=pair_id,
        confirm=payload.confirm,
        idempotency_key=idempotency_key,
    )
