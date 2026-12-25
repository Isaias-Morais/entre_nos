"""Repositório SQLAlchemy síncrono do módulo `pairs` (apenas `flush()`, nunca `commit()`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, aliased

from app.modules.auth.models import User
from app.modules.meetings.models import PlannedMeeting
from app.modules.pairs.models import Invite, Pair, PairMember
from app.modules.reunions.models import ReunionQrToken, ReunionSession


def get_active_pair_member(db: Session, user_id: UUID) -> PairMember | None:
    """Retorna a linha `ACTIVE` de `pair_members` do usuário, se houver."""
    return db.execute(
        select(PairMember).where(
            PairMember.user_id == user_id,
            PairMember.membership_status == "ACTIVE",
        )
    ).scalar_one_or_none()


def get_pair_by_id(db: Session, pair_id: UUID, *, for_update: bool = False) -> Pair | None:
    """Busca vínculo por UUID com bloqueio opcional `FOR UPDATE`."""
    stmt = select(Pair).where(Pair.id == pair_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_pair_members(
    db: Session,
    pair_id: UUID,
    *,
    for_update: bool = False,
) -> list[PairMember]:
    """Lista os membros do vínculo ordenados por `slot`."""
    stmt = select(PairMember).where(PairMember.pair_id == pair_id).order_by(PairMember.slot)
    if for_update:
        stmt = stmt.with_for_update()
    return list(db.execute(stmt).scalars().all())


def lock_users_by_ids(db: Session, user_ids: list[UUID]) -> list[User]:
    """Trava múltiplos usuários em ordem crescente de `id` para evitar deadlock."""
    ordered_ids = sorted(set(user_ids))
    stmt = select(User).where(User.id.in_(ordered_ids)).order_by(User.id).with_for_update()
    return list(db.execute(stmt).scalars().all())


def get_user_by_id(db: Session, user_id: UUID) -> User | None:
    """Busca usuário por UUID."""
    return db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()


def get_pending_invite_by_creator(
    db: Session,
    creator_id: UUID,
    *,
    for_update: bool = False,
) -> Invite | None:
    """Busca o convite `PENDING` atual do criador."""
    stmt = select(Invite).where(
        Invite.creator_id == creator_id,
        Invite.status == "PENDING",
    )
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_invite_by_id(
    db: Session,
    invite_id: UUID,
    *,
    for_update: bool = False,
) -> Invite | None:
    """Busca convite por UUID."""
    stmt = select(Invite).where(Invite.id == invite_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_invite_by_token_hash(
    db: Session,
    token_hash: str,
    *,
    for_update: bool = False,
) -> Invite | None:
    """Busca convite pelo `SHA-256` do token."""
    stmt = select(Invite).where(Invite.token_hash == token_hash)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def create_invite(
    db: Session,
    *,
    creator_id: UUID,
    token_hash: str,
    now_utc: datetime,
    expires_at: datetime,
) -> Invite:
    """Insere novo convite `PENDING`."""
    invite = Invite(
        creator_id=creator_id,
        accepted_by_id=None,
        pair_id=None,
        token_hash=token_hash,
        status="PENDING",
        created_at=now_utc,
        expires_at=expires_at,
        resolved_at=None,
    )
    db.add(invite)
    db.flush()
    return invite


def create_pair_with_members(
    db: Session,
    *,
    creator_id: UUID,
    acceptor_id: UUID,
    now_utc: datetime,
) -> Pair:
    """Cria `Pair` e exatamente 2 linhas em `pair_members` (`slot` 1 e 2)."""
    pair = Pair(
        status="ACTIVE",
        last_reunion_at=None,
        created_at=now_utc,
        ended_at=None,
    )
    db.add(pair)
    db.flush()

    member_one = PairMember(
        pair_id=pair.id,
        slot=1,
        user_id=creator_id,
        membership_status="ACTIVE",
        joined_at=now_utc,
        left_at=None,
    )
    member_two = PairMember(
        pair_id=pair.id,
        slot=2,
        user_id=acceptor_id,
        membership_status="ACTIVE",
        joined_at=now_utc,
        left_at=None,
    )
    db.add_all([member_one, member_two])
    db.flush()
    return pair


def list_previous_pairs(
    db: Session,
    user_id: UUID,
    *,
    offset: int,
    limit: int,
) -> tuple[list[tuple[Pair, PairMember, User | None]], int]:
    """Lista vínculos `ENDED` ou `ANONYMIZED_PARTIAL` do usuário com o parceiro."""
    self_member = aliased(PairMember)
    partner_member = aliased(PairMember)

    count_stmt = (
        select(func.count(Pair.id))
        .join(self_member, self_member.pair_id == Pair.id)
        .where(
            self_member.user_id == user_id,
            Pair.status.in_(("ENDED", "ANONYMIZED_PARTIAL")),
        )
    )
    total = int(db.execute(count_stmt).scalar_one())

    rows_stmt = (
        select(Pair, partner_member, User)
        .join(self_member, self_member.pair_id == Pair.id)
        .join(
            partner_member,
            (partner_member.pair_id == Pair.id) & (partner_member.slot != self_member.slot),
        )
        .outerjoin(User, User.id == partner_member.user_id)
        .where(
            self_member.user_id == user_id,
            Pair.status.in_(("ENDED", "ANONYMIZED_PARTIAL")),
        )
        .order_by(Pair.ended_at.desc(), Pair.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = [(pair, partner, user) for pair, partner, user in db.execute(rows_stmt).all()]
    return rows, total


def cancel_open_reunion_sessions(
    db: Session,
    pair_id: UUID,
    now_utc: datetime,
    close_reason: str,
) -> None:
    """Cancela sessões `CHALLENGE_OPEN` do vínculo e apaga seus QR tokens."""
    open_session_ids = list(
        db.execute(
            select(ReunionSession.id)
            .where(
                ReunionSession.pair_id == pair_id,
                ReunionSession.status == "CHALLENGE_OPEN",
            )
            .with_for_update()
        )
        .scalars()
        .all()
    )
    if not open_session_ids:
        return

    db.execute(
        delete(ReunionQrToken).where(ReunionQrToken.reunion_session_id.in_(open_session_ids))
    )
    db.execute(
        update(ReunionSession)
        .where(ReunionSession.id.in_(open_session_ids))
        .values(status="CANCELLED", close_reason=close_reason, closed_at=now_utc)
    )
    db.flush()


def clear_planned_meeting_on_end(db: Session, pair_id: UUID, now_utc: datetime) -> None:
    """Limpa data futura pendente preservando `version` ao encerrar o vínculo."""
    meeting = db.execute(
        select(PlannedMeeting).where(PlannedMeeting.pair_id == pair_id).with_for_update()
    ).scalar_one_or_none()
    if meeting is None:
        return
    if meeting.scheduled_for is not None or meeting.updated_by_user_id is not None:
        meeting.scheduled_for = None
        meeting.timezone_iana = None
        meeting.updated_by_user_id = None
        meeting.version += 1
        meeting.updated_at = now_utc
        db.flush()
