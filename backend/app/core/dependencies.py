"""Dependências FastAPI das camadas 7–10 (`SECURITY.md` seção 5.1)."""

from datetime import timedelta
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode
from app.core.idempotency import validate_idempotency_key
from app.core.middleware import get_client_ip
from app.core.rate_limit import RateLimitRule, rate_limiter
from app.core.security import constant_time_equals, sha256_hex
from app.db.session import get_db, server_now
from app.modules.auth.models import User, UserSession
from app.modules.pairs.models import Pair, PairMember

SESSION_COOKIE_NAME = "session_id"
SESSION_TTL = timedelta(days=14)
SESSION_MAX_AGE_SECONDS = int(SESSION_TTL.total_seconds())
CSRF_HEADER_NAME = "X-CSRF-Token"
IDEMPOTENCY_HEADER_NAME = "Idempotency-Key"

__all__ = [
    "CSRF_HEADER_NAME",
    "IDEMPOTENCY_HEADER_NAME",
    "SESSION_COOKIE_NAME",
    "SESSION_MAX_AGE_SECONDS",
    "SESSION_TTL",
    "check_user_and_ip_rate_limit",
    "clear_session_cookie",
    "get_active_pair_for_user",
    "get_client_ip",
    "get_current_session",
    "get_current_user",
    "get_idempotency_key",
    "get_optional_idempotency_key",
    "get_pair_for_member",
    "require_active_pair",
    "require_csrf",
    "require_pair_member",
    "resolve_active_session",
    "resolve_active_user",
    "set_session_cookie",
    "validate_timezone_iana",
    "verify_csrf_for_session",
    "verify_origin_header",
]


def _normalize_origin(raw_origin: str) -> str | None:
    parsed = urlsplit(raw_origin.strip())
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def verify_origin_header(request: Request) -> None:
    """Valida `Origin`/`Referer` contra `APP_ORIGIN` (anti-CSRF e anti-Login CSRF)."""
    settings = get_settings()
    expected = _normalize_origin(settings.app_origin)
    if expected is None:
        raise AppError(
            status_code=500,
            code=ErrorCode.INTERNAL_ERROR,
            message="Configuração de origem inválida.",
        )

    origin_header = request.headers.get("origin")
    if origin_header is not None:
        normalized_origin = _normalize_origin(origin_header)
        if normalized_origin != expected:
            raise AppError(
                status_code=403,
                code=ErrorCode.CSRF_INVALID,
                message="Origem da requisição não permitida.",
            )
        return

    referer_header = request.headers.get("referer")
    if referer_header is not None:
        normalized_referer = _normalize_origin(referer_header)
        if normalized_referer != expected:
            raise AppError(
                status_code=403,
                code=ErrorCode.CSRF_INVALID,
                message="Origem da requisição não permitida.",
            )
        return

    if settings.env == "production":
        raise AppError(
            status_code=403,
            code=ErrorCode.CSRF_INVALID,
            message="Cabeçalho de origem obrigatório.",
        )


def set_session_cookie(response: Response, raw_token: str) -> None:
    """Grava o cookie opaco `session_id` com atributos rígidos de segurança."""
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=SESSION_MAX_AGE_SECONDS,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    """Remove o cookie `session_id` no logout ou exclusão de conta."""
    settings = get_settings()
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="lax",
    )


def resolve_active_session(db: Session, raw_token: str | None) -> UserSession:
    """Valida token opaco de sessão contra PostgreSQL usando `NOW()` UTC."""
    if not raw_token:
        raise AppError(
            status_code=401,
            code=ErrorCode.UNAUTHENTICATED,
            message="Sua sessão expirou. Entre novamente para continuar.",
        )
    token_hash = sha256_hex(raw_token)
    now = server_now(db)
    stmt = select(UserSession).where(
        UserSession.token_hash == token_hash,
        UserSession.revoked_at.is_(None),
        UserSession.expires_at > now,
    )
    session = db.execute(stmt).scalar_one_or_none()
    if session is None:
        raise AppError(
            status_code=401,
            code=ErrorCode.UNAUTHENTICATED,
            message="Sua sessão expirou. Entre novamente para continuar.",
        )
    return session


def resolve_active_user(db: Session, session: UserSession) -> User:
    """Carrega o usuário dono da sessão validada."""
    stmt = select(User).where(User.id == session.user_id)
    user = db.execute(stmt).scalar_one_or_none()
    if user is None:
        raise AppError(
            status_code=401,
            code=ErrorCode.UNAUTHENTICATED,
            message="Sua sessão expirou. Entre novamente para continuar.",
        )
    return user


def verify_csrf_for_session(request: Request, session: UserSession) -> None:
    """Valida `Origin`/`Referer` e `X-CSRF-Token` em tempo constante."""
    verify_origin_header(request)
    raw_csrf = request.headers.get(CSRF_HEADER_NAME)
    if not raw_csrf or not session.csrf_token_hash:
        raise AppError(
            status_code=403,
            code=ErrorCode.CSRF_INVALID,
            message="Token de segurança ausente ou inválido. Recarregue a página.",
        )
    provided_hash = sha256_hex(raw_csrf.strip())
    if not constant_time_equals(provided_hash, session.csrf_token_hash):
        raise AppError(
            status_code=403,
            code=ErrorCode.CSRF_INVALID,
            message="Token de segurança ausente ou inválido. Recarregue a página.",
        )


def get_current_session(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> UserSession:
    """Dependência FastAPI (Camada 7): resolve sessão ativa a partir do cookie."""
    return resolve_active_session(db, request.cookies.get(SESSION_COOKIE_NAME))


def get_current_user(
    session: Annotated[UserSession, Depends(get_current_session)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Dependência FastAPI (Camada 7): retorna o usuário autenticado."""
    return resolve_active_user(db, session)


def require_csrf(
    request: Request,
    session: Annotated[UserSession, Depends(get_current_session)],
) -> UserSession:
    """Dependência FastAPI (Camada 8): exige `Origin` válido + `X-CSRF-Token`."""
    verify_csrf_for_session(request, session)
    return session


def get_pair_for_member(db: Session, pair_id: UUID, user_id: UUID) -> Pair:
    """Busca o vínculo e valida pertencimento do usuário (anti-IDOR/BOLA)."""
    pair = db.execute(select(Pair).where(Pair.id == pair_id)).scalar_one_or_none()
    if pair is None:
        raise AppError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message="Vínculo não encontrado.",
        )
    membership = db.execute(
        select(PairMember).where(
            PairMember.pair_id == pair_id,
            PairMember.user_id == user_id,
        )
    ).scalar_one_or_none()
    if membership is None:
        raise AppError(
            status_code=403,
            code=ErrorCode.FORBIDDEN,
            message="Você não tem acesso a este vínculo.",
        )
    return pair


def get_active_pair_for_user(db: Session, user_id: UUID) -> Pair:
    """Retorna o vínculo `ACTIVE` do usuário ou lança `409 PAIR_NOT_ACTIVE`."""
    stmt = (
        select(Pair)
        .join(PairMember, PairMember.pair_id == Pair.id)
        .where(
            PairMember.user_id == user_id,
            PairMember.membership_status == "ACTIVE",
            Pair.status == "ACTIVE",
        )
    )
    pair = db.execute(stmt).scalar_one_or_none()
    if pair is None:
        raise AppError(
            status_code=409,
            code=ErrorCode.PAIR_NOT_ACTIVE,
            message="Você não possui um vínculo ativo no momento.",
        )
    return pair


def require_pair_member(
    pair_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Pair:
    """Dependência FastAPI (Camada 10): valida posse do `pair_id`."""
    return get_pair_for_member(db, pair_id, current_user.id)


def require_active_pair(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Pair:
    """Dependência FastAPI (Camada 10): exige vínculo `ACTIVE`."""
    return get_active_pair_for_user(db, current_user.id)


def get_idempotency_key(request: Request) -> str:
    """Extrai e valida o cabeçalho obrigatório `Idempotency-Key`."""
    return validate_idempotency_key(request.headers.get(IDEMPOTENCY_HEADER_NAME))


def get_optional_idempotency_key(request: Request) -> str | None:
    """Extrai `Idempotency-Key` quando presente, validando formato."""
    raw = request.headers.get(IDEMPOTENCY_HEADER_NAME)
    if raw is None:
        return None
    return validate_idempotency_key(raw)


def validate_timezone_iana(tz_name: str | None) -> str | None:
    """Valida identificador de fuso horário IANA usando `zoneinfo`."""
    if tz_name is None:
        return None
    cleaned = tz_name.strip()
    if not cleaned:
        return None
    if len(cleaned) > 64:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Fuso horário IANA inválido.",
        )
    try:
        ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Fuso horário IANA inválido.",
        ) from exc
    return cleaned


def check_user_and_ip_rate_limit(
    request: Request,
    user_id: UUID,
    user_rule: RateLimitRule,
    ip_rule: RateLimitRule,
) -> None:
    """Aplica limites combinados por usuário e por IP real (Camada 9)."""
    client_ip = get_client_ip(request)
    rate_limiter.hit_or_raise(str(user_id), user_rule)
    rate_limiter.hit_or_raise(client_ip, ip_rule)
