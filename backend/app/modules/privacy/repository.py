"""Repositório SQLAlchemy síncrono do módulo de privacidade (apenas `flush`, zero `commit`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User, UserSession
from app.modules.meetings.models import PlannedMeeting
from app.modules.pairs.models import Invite, Pair, PairMember
from app.modules.reunions.models import Reunion


def get_user_by_id(db: Session, user_id: UUID) -> User | None:
    """Busca usuário pelo ID."""
    stmt = select(User).where(User.id == user_id)
    return db.execute(stmt).scalar_one_or_none()


def get_active_session_by_token_hash(
    db: Session,
    *,
    token_hash: str,
    now_utc: datetime,
) -> UserSession | None:
    """Busca sessão ativa e não expirada pelo `SHA-256` do cookie."""
    stmt = select(UserSession).where(
        UserSession.token_hash == token_hash,
        UserSession.revoked_at.is_(None),
        UserSession.expires_at > now_utc,
    )
    return db.execute(stmt).scalar_one_or_none()


def get_user_pair_memberships(db: Session, user_id: UUID) -> list[PairMember]:
    """Lista todas as participações do usuário em vínculos."""
    stmt = select(PairMember).where(PairMember.user_id == user_id)
    return list(db.execute(stmt).scalars().all())


def lock_pairs_by_ids(db: Session, pair_ids: list[UUID]) -> list[Pair]:
    """Trava vínculos ordenados por ID (`SELECT ... FOR UPDATE`) para evitar deadlocks."""
    if not pair_ids:
        return []
    ordered_ids = sorted(set(pair_ids))
    stmt = (
        select(Pair)
        .where(Pair.id.in_(ordered_ids))
        .order_by(Pair.id.asc())
        .with_for_update()
    )
    return list(db.execute(stmt).scalars().all())


def get_pair_members_for_pair(
    db: Session,
    pair_id: UUID,
    *,
    for_update: bool = False,
) -> list[PairMember]:
    """Retorna os membros de um vínculo ordenados por `slot`."""
    stmt = (
        select(PairMember)
        .where(PairMember.pair_id == pair_id)
        .order_by(PairMember.slot.asc())
    )
    if for_update:
        stmt = stmt.with_for_update()
    return list(db.execute(stmt).scalars().all())


def get_planned_meeting(
    db: Session,
    pair_id: UUID,
    *,
    for_update: bool = False,
) -> PlannedMeeting | None:
    """Busca `planned_meetings` do vínculo."""
    stmt = select(PlannedMeeting).where(PlannedMeeting.pair_id == pair_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_reunions_for_pair(db: Session, pair_id: UUID) -> list[Reunion]:
    """Retorna todos os reencontros do vínculo ordenados do mais recente ao mais antigo."""
    stmt = (
        select(Reunion)
        .where(Reunion.pair_id == pair_id)
        .order_by(Reunion.confirmed_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def delete_invites_for_user(db: Session, user_id: UUID) -> int:
    """Executa DELETE físico em todos os convites criados ou aceitos pelo titular."""
    stmt = delete(Invite).where(
        or_(Invite.creator_id == user_id, Invite.accepted_by_id == user_id)
    )
    result = db.execute(stmt)
    db.flush()
    return int(result.rowcount or 0)


def delete_pair(db: Session, pair: Pair) -> None:
    """Executa DELETE físico do vínculo (cascateando membros, sessões, QRs e reencontros)."""
    db.delete(pair)
    db.flush()


def delete_user(db: Session, user: User) -> None:
    """Executa DELETE físico da conta (cascateando sessões e chaves de idempotência)."""
    db.delete(user)
    db.flush()
