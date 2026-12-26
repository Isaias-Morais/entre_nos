"""Rotas REST de Web Push e envio efêmero de carinhos (`/api/v1/push/*`, `/api/v1/affection/*`)."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.dependencies import (
    CSRF_HEADER_NAME,
    SESSION_COOKIE_NAME,
    check_user_and_ip_rate_limit,
    get_client_ip,
    get_current_user,
    require_csrf,
    verify_origin_header,
)
from app.core.rate_limit import (
    GENERAL_READ_IP_LIMIT,
    GENERAL_READ_USER_LIMIT,
    PUSH_WRITE_IP_LIMIT,
    PUSH_WRITE_USER_LIMIT,
)
from app.db.session import get_db
from app.modules.affection import service
from app.modules.affection.schemas import (
    PushConfigResponse,
    PushPreferencesRequest,
    PushPreferencesResponse,
    PushStatusResponse,
    PushSubscriptionRequest,
    PushSubscriptionResponse,
    PushUnsubscribeRequest,
    SendAffectionRequest,
    SendAffectionResponse,
)
from app.modules.auth.models import User, UserSession

router = APIRouter(prefix="/api/v1", tags=["affection"])


@router.get("/push/config", status_code=200, response_model=PushConfigResponse)
def get_push_config(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
) -> PushConfigResponse:
    """Retorna se Web Push está ativo no servidor e a chave pública VAPID."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        GENERAL_READ_USER_LIMIT,
        GENERAL_READ_IP_LIMIT,
    )
    return service.get_push_config()


@router.get("/push/status", status_code=200, response_model=PushStatusResponse)
def get_push_status(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PushStatusResponse:
    """Retorna estado resumido de push do usuário e se o parceiro possui push ativo."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        GENERAL_READ_USER_LIMIT,
        GENERAL_READ_IP_LIMIT,
    )
    return service.get_push_status(db, user)


@router.post(
    "/push/subscriptions",
    status_code=200,
    response_model=PushSubscriptionResponse,
)
def register_push_subscription(
    payload: PushSubscriptionRequest,
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PushSubscriptionResponse:
    """Cadastra ou atualiza a inscrição Web Push do dispositivo atual."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        PUSH_WRITE_USER_LIMIT,
        PUSH_WRITE_IP_LIMIT,
    )
    return service.register_subscription(db, user, payload)


@router.patch(
    "/push/preferences",
    status_code=200,
    response_model=PushPreferencesResponse,
)
def update_push_preferences(
    payload: PushPreferencesRequest,
    request: Request,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PushPreferencesResponse:
    """Atualiza preferência de modo discreto nas notificações."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        PUSH_WRITE_USER_LIMIT,
        PUSH_WRITE_IP_LIMIT,
    )
    return service.update_preferences(db, user, discreet_mode=payload.discreet_mode)


@router.delete("/push/subscriptions", status_code=204)
def delete_push_subscription(
    request: Request,
    response: Response,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: Annotated[PushUnsubscribeRequest | None, Body()] = None,
) -> Response:
    """Remove a inscrição deste dispositivo ou todas as inscrições da conta."""
    check_user_and_ip_rate_limit(
        request,
        user.id,
        PUSH_WRITE_USER_LIMIT,
        PUSH_WRITE_IP_LIMIT,
    )
    endpoint = payload.endpoint if payload is not None else None
    service.delete_subscription(db, user, endpoint=endpoint)
    response.status_code = 204
    return response


@router.post("/affection/send", status_code=200, response_model=SendAffectionResponse)
def send_affection(
    payload: SendAffectionRequest,
    request: Request,
) -> SendAffectionResponse:
    """Dispara recado efêmero via Web Push sem `Depends(get_db)` (HTTP fora do pool)."""
    verify_origin_header(request)
    return service.send_affection(
        session_cookie=request.cookies.get(SESSION_COOKIE_NAME),
        csrf_header=request.headers.get(CSRF_HEADER_NAME),
        client_ip=get_client_ip(request),
        raw_message=payload.message,
    )
