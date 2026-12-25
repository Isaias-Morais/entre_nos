"""Rotas REST do módulo `auth` (`/api/v1/auth/*`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.dependencies import (
    clear_session_cookie,
    get_client_ip,
    get_current_session,
    get_current_user,
    require_csrf,
    set_session_cookie,
    verify_origin_header,
)
from app.db.session import get_db
from app.modules.auth import service
from app.modules.auth.models import User, UserSession
from app.modules.auth.schemas import (
    AuthSessionResponse,
    LoginRequest,
    ProfileResponse,
    RegisterRequest,
    UpdateProfileRequest,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=AuthSessionResponse)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
) -> AuthSessionResponse:
    """Cria nova conta sem usar `Depends(get_db)` (pool livre durante Argon2id)."""
    verify_origin_header(request)
    client_ip = get_client_ip(request)
    auth_response, raw_token = service.register_user(payload, client_ip)
    set_session_cookie(response, raw_token)
    return auth_response


@router.post("/login", status_code=200, response_model=AuthSessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
) -> AuthSessionResponse:
    """Autentica conta sem usar `Depends(get_db)` (pool livre durante Argon2id)."""
    verify_origin_header(request)
    client_ip = get_client_ip(request)
    auth_response, raw_token = service.login_user(payload, client_ip)
    set_session_cookie(response, raw_token)
    return auth_response


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    session: Annotated[UserSession, Depends(require_csrf)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Revoga a sessão atual no PostgreSQL e limpa o cookie."""
    service.logout_user(db, session)
    clear_session_cookie(response)
    response.status_code = 204
    return response


@router.get("/me", status_code=200, response_model=AuthSessionResponse)
def get_me(
    session: Annotated[UserSession, Depends(get_current_session)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthSessionResponse:
    """Retorna usuário autenticado e `csrf_token` derivado para bootstrap/F5."""
    return service.get_me(db, user, session)


@router.patch("/me", status_code=200, response_model=ProfileResponse)
def update_me(
    payload: UpdateProfileRequest,
    _session: Annotated[UserSession, Depends(require_csrf)],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProfileResponse:
    """Atualiza nome de exibição e/ou fuso horário IANA."""
    return service.update_me(db, user, payload)
