"""Repositório SQLAlchemy síncrono do módulo `auth` (apenas `flush()`, nunca `commit()`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import User, UserSession


def get_user_by_email(db: Session, normalized_email: str) -> User | None:
    """Busca usuário por e-mail normalizado."""
    return db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: UUID) -> User | None:
    """Busca usuário por UUID."""
    return db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()


def create_user(
    db: Session,
    *,
    email: str,
    password_hash: str,
    display_name: str,
    timezone_iana: str | None,
    privacy_policy_version: str,
    now_utc: datetime,
) -> User:
    """Insere novo usuário e realiza `flush()`."""
    user = User(
        email=email,
        password_hash=password_hash,
        display_name=display_name,
        timezone_iana=timezone_iana,
        privacy_policy_version=privacy_policy_version,
        terms_accepted_at=now_utc,
        privacy_accepted_at=now_utc,
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(user)
    db.flush()
    return user


def update_user_profile(
    db: Session,
    user: User,
    *,
    display_name: str | None = None,
    update_display_name: bool = False,
    timezone_iana: str | None = None,
    update_timezone: bool = False,
    now_utc: datetime,
) -> User:
    """Atualiza campos de perfil permitidos e realiza `flush()`."""
    if update_display_name and display_name is not None:
        user.display_name = display_name
    if update_timezone:
        user.timezone_iana = timezone_iana
    user.updated_at = now_utc
    db.flush()
    return user


def create_session(
    db: Session,
    *,
    session_id: UUID,
    user_id: UUID,
    token_hash: str,
    csrf_token_hash: str,
    now_utc: datetime,
    expires_at: datetime,
) -> UserSession:
    """Cria nova sessão persistindo apenas hashes (`SHA-256`)."""
    session = UserSession(
        id=session_id,
        user_id=user_id,
        token_hash=token_hash,
        csrf_token_hash=csrf_token_hash,
        created_at=now_utc,
        last_seen_at=now_utc,
        expires_at=expires_at,
        revoked_at=None,
    )
    db.add(session)
    db.flush()
    return session


def revoke_session(db: Session, session: UserSession, now_utc: datetime) -> None:
    """Revoga uma sessão específica."""
    session.revoked_at = now_utc
    db.flush()


def revoke_all_user_sessions(db: Session, user_id: UUID, now_utc: datetime) -> None:
    """Revoga todas as sessões ativas do usuário."""
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now_utc)
    )
    db.flush()
