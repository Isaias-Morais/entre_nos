"""Serviço de autenticação e perfil (Argon2id sempre fora da sessão de banco!)."""

import re
from datetime import datetime
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import SESSION_TTL, validate_timezone_iana
from app.core.errors import AppError, ErrorCode
from app.core.rate_limit import (
    LOGIN_FAIL_LIMIT,
    LOGIN_IP_LIMIT,
    REGISTER_IP_LIMIT,
    rate_limiter,
)
from app.core.security import (
    derive_csrf_token,
    generate_opaque_token,
    hash_password,
    sha256_hex,
    validate_password_policy,
    verify_dummy_password,
    verify_password,
)
from app.db.session import SessionLocal, get_engine, server_now
from app.modules.auth import repository
from app.modules.auth.models import User, UserSession
from app.modules.auth.schemas import (
    AuthSessionResponse,
    LoginRequest,
    ProfileResponse,
    RegisterRequest,
    UpdateProfileRequest,
    UserResponse,
)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MIN_DISPLAY_NAME_LEN = 2
_MAX_DISPLAY_NAME_LEN = 30
_NEUTRAL_REGISTRATION_ERROR = "Não foi possível concluir o cadastro com os dados informados."
_NEUTRAL_LOGIN_ERROR = "E-mail ou senha incorretos."


def _normalize_email(raw_email: str) -> str:
    email = raw_email.strip().lower()
    if len(email) > 254 or not _EMAIL_RE.match(email):
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Informe um e-mail válido.",
        )
    return email


def _normalize_display_name(raw_name: str) -> str:
    name = raw_name.strip()
    if not (_MIN_DISPLAY_NAME_LEN <= len(name) <= _MAX_DISPLAY_NAME_LEN):
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message=(
                f"O nome de exibição deve ter entre {_MIN_DISPLAY_NAME_LEN} e "
                f"{_MAX_DISPLAY_NAME_LEN} caracteres."
            ),
        )
    return name


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        timezone_iana=user.timezone_iana,
        privacy_policy_version=user.privacy_policy_version,
        terms_accepted_at_utc=user.terms_accepted_at,
        privacy_accepted_at_utc=user.privacy_accepted_at,
        created_at_utc=user.created_at,
    )


def _issue_session(db: Session, user: User, now: datetime) -> tuple[str, str]:
    settings = get_settings()
    raw_token = generate_opaque_token()
    session_id = uuid4()
    csrf_token = derive_csrf_token(settings.secret_key, session_id)
    repository.create_session(
        db,
        session_id=session_id,
        user_id=user.id,
        token_hash=sha256_hex(raw_token),
        csrf_token_hash=sha256_hex(csrf_token),
        now_utc=now,
        expires_at=now + SESSION_TTL,
    )
    return raw_token, csrf_token


def register_user(
    payload: RegisterRequest,
    client_ip: str,
) -> tuple[AuthSessionResponse, str]:
    """Cadastra conta com Argon2id fora do pool e cria sessão inicial."""
    rate_limiter.hit_or_raise(client_ip, REGISTER_IP_LIMIT)

    if not payload.accept_terms or not payload.accept_privacy:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="É necessário aceitar os Termos de Uso e o Aviso de Privacidade.",
        )

    email = _normalize_email(payload.email)
    display_name = _normalize_display_name(payload.display_name)
    timezone_iana = validate_timezone_iana(payload.timezone_iana)
    policy_version = payload.privacy_policy_version.strip()
    if not policy_version or len(policy_version) > 20:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Versão da política de privacidade inválida.",
        )

    # Política validada ANTES de adquirir semáforo Argon2id.
    validate_password_policy(payload.password)
    # Hash calculado SEM conexão de banco aberta (pool <= 8).
    password_hash = hash_password(payload.password)

    get_engine()
    with SessionLocal() as db:
        try:
            now = server_now(db)
            existing = repository.get_user_by_email(db, email)
            if existing is not None:
                raise AppError(
                    status_code=400,
                    code=ErrorCode.REGISTRATION_FAILED,
                    message=_NEUTRAL_REGISTRATION_ERROR,
                )

            user = repository.create_user(
                db,
                email=email,
                password_hash=password_hash,
                display_name=display_name,
                timezone_iana=timezone_iana,
                privacy_policy_version=policy_version,
                now_utc=now,
            )
            raw_token, csrf_token = _issue_session(db, user, now)
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AppError(
                status_code=400,
                code=ErrorCode.REGISTRATION_FAILED,
                message=_NEUTRAL_REGISTRATION_ERROR,
            ) from exc
        except Exception:
            db.rollback()
            raise

    response = AuthSessionResponse(
        user=_to_user_response(user),
        csrf_token=csrf_token,
        server_now_utc=now,
    )
    return response, raw_token


def login_user(
    payload: LoginRequest,
    client_ip: str,
) -> tuple[AuthSessionResponse, str]:
    """Autentica em tempo constante sem segurar conexão do pool durante Argon2id."""
    email = payload.email.strip().lower()
    rate_limiter.hit_or_raise(client_ip, LOGIN_IP_LIMIT)

    fail_key = f"{client_ip}:{sha256_hex(email)}"
    rate_limiter.assert_not_limited(fail_key, LOGIN_FAIL_LIMIT)

    # Sessão curta #1: busca apenas hash e libera conexão imediatamente.
    get_engine()
    with SessionLocal() as db:
        user = repository.get_user_by_email(db, email)
        user_id = user.id if user is not None else None
        stored_hash = user.password_hash if user is not None else None

    # Argon2id executado FORA do pool do PostgreSQL.
    if stored_hash is None:
        verify_dummy_password(payload.password)
        is_valid = False
    else:
        is_valid = verify_password(payload.password, stored_hash)

    if not is_valid or user_id is None:
        rate_limiter.record(fail_key, LOGIN_FAIL_LIMIT)
        raise AppError(
            status_code=401,
            code=ErrorCode.INVALID_CREDENTIALS,
            message=_NEUTRAL_LOGIN_ERROR,
        )

    rate_limiter.reset(fail_key, LOGIN_FAIL_LIMIT)

    # Sessão curta #2: emite nova sessão opaca (anti-session fixation).
    with SessionLocal() as db:
        try:
            now = server_now(db)
            fresh_user = repository.get_user_by_id(db, user_id)
            if fresh_user is None:
                raise AppError(
                    status_code=401,
                    code=ErrorCode.INVALID_CREDENTIALS,
                    message=_NEUTRAL_LOGIN_ERROR,
                )
            raw_token, csrf_token = _issue_session(db, fresh_user, now)
            db.commit()
        except Exception:
            db.rollback()
            raise

    response = AuthSessionResponse(
        user=_to_user_response(fresh_user),
        csrf_token=csrf_token,
        server_now_utc=now,
    )
    return response, raw_token


def logout_user(db: Session, session: UserSession) -> None:
    """Revoga a sessão atual no PostgreSQL."""
    try:
        now = server_now(db)
        repository.revoke_session(db, session, now)
        db.commit()
    except Exception:
        db.rollback()
        raise


def get_me(db: Session, user: User, session: UserSession) -> AuthSessionResponse:
    """Retorna perfil atual e `csrf_token` derivado da sessão (bootstrap/F5)."""
    settings = get_settings()
    now = server_now(db)
    csrf_token = derive_csrf_token(settings.secret_key, session.id)
    return AuthSessionResponse(
        user=_to_user_response(user),
        csrf_token=csrf_token,
        server_now_utc=now,
    )


def update_me(
    db: Session,
    user: User,
    payload: UpdateProfileRequest,
) -> ProfileResponse:
    """Atualiza `display_name` e/ou `timezone_iana` do usuário autenticado."""
    update_display_name = "display_name" in payload.model_fields_set
    update_timezone = "timezone_iana" in payload.model_fields_set

    display_name: str | None = None
    if update_display_name:
        if payload.display_name is None:
            raise AppError(
                status_code=422,
                code=ErrorCode.VALIDATION_ERROR,
                message="O nome de exibição não pode ficar vazio.",
            )
        display_name = _normalize_display_name(payload.display_name)

    timezone_iana: str | None = None
    if update_timezone:
        timezone_iana = validate_timezone_iana(payload.timezone_iana)

    try:
        now = server_now(db)
        repository.update_user_profile(
            db,
            user,
            display_name=display_name,
            update_display_name=update_display_name,
            timezone_iana=timezone_iana,
            update_timezone=update_timezone,
            now_utc=now,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return ProfileResponse(
        user=_to_user_response(user),
        server_now_utc=now,
    )
