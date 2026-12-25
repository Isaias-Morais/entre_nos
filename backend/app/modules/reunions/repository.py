"""Repositório SQLAlchemy síncrono do módulo de reencontros (apenas `flush`, zero `commit`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.modules.meetings.models import PlannedMeeting
from app.modules.pairs.models import Pair, PairMember
from app.modules.reunions.models import Reunion, ReunionQrToken, ReunionSession


def get_active_pair_for_user(
    db: Session,
    user_id: UUID,
    *,
    for_update: bool = False,
) -> Pair | None:
    """Retorna o vínculo `ACTIVE` do usuário, opcionalmente travado com `FOR UPDATE`."""
    stmt = (
        select(Pair)
        .join(PairMember, PairMember.pair_id == Pair.id)
        .where(
            PairMember.user_id == user_id,
            PairMember.membership_status == "ACTIVE",
            Pair.status == "ACTIVE",
        )
    )
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_pair_by_id(
    db: Session,
    pair_id: UUID,
    *,
    for_update: bool = False,
) -> Pair | None:
    """Busca um vínculo pelo ID."""
    stmt = select(Pair).where(Pair.id == pair_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def user_is_member_of_pair(db: Session, pair_id: UUID, user_id: UUID) -> bool:
    """Verifica se o usuário pertence ao vínculo informado (anti-IDOR)."""
    stmt = select(PairMember.slot).where(
        PairMember.pair_id == pair_id,
        PairMember.user_id == user_id,
    )
    return db.execute(stmt).scalar_one_or_none() is not None


def get_open_session_for_pair(
    db: Session,
    pair_id: UUID,
    *,
    for_update: bool = False,
) -> ReunionSession | None:
    """Retorna a sessão `CHALLENGE_OPEN` de um vínculo, se existir."""
    stmt = select(ReunionSession).where(
        ReunionSession.pair_id == pair_id,
        ReunionSession.status == "CHALLENGE_OPEN",
    )
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_session_by_id(
    db: Session,
    session_id: UUID,
    *,
    for_update: bool = False,
) -> ReunionSession | None:
    """Busca sessão de reencontro pelo ID."""
    stmt = select(ReunionSession).where(ReunionSession.id == session_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def create_session(
    db: Session,
    *,
    session_id: UUID,
    pair_id: UUID,
    initiator_id: UUID,
    short_code_hmac: str,
    created_at: datetime,
    expires_at: datetime,
) -> ReunionSession:
    """Insere nova sessão `CHALLENGE_OPEN`."""
    session = ReunionSession(
        id=session_id,
        pair_id=pair_id,
        initiator_id=initiator_id,
        confirmer_id=None,
        short_code_hmac=short_code_hmac,
        status="CHALLENGE_OPEN",
        close_reason=None,
        failed_attempts=0,
        created_at=created_at,
        expires_at=expires_at,
        closed_at=None,
    )
    db.add(session)
    db.flush()
    return session


def get_latest_qr_token(
    db: Session,
    session_id: UUID,
    *,
    for_update: bool = False,
) -> ReunionQrToken | None:
    """Retorna o token QR de maior `sequence_no` da sessão."""
    stmt = (
        select(ReunionQrToken)
        .where(ReunionQrToken.reunion_session_id == session_id)
        .order_by(ReunionQrToken.sequence_no.desc())
        .limit(1)
    )
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def get_qr_token_by_id(
    db: Session,
    qr_token_id: UUID,
    *,
    for_update: bool = False,
) -> ReunionQrToken | None:
    """Busca um token QR pelo ID."""
    stmt = select(ReunionQrToken).where(ReunionQrToken.id == qr_token_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def create_qr_token(
    db: Session,
    *,
    session_id: UUID,
    sequence_no: int,
    token_hmac: str,
    created_at: datetime,
    expires_at: datetime,
    grace_until: datetime,
) -> ReunionQrToken:
    """Insere um novo token QR efêmero."""
    qr = ReunionQrToken(
        reunion_session_id=session_id,
        sequence_no=sequence_no,
        token_hmac=token_hmac,
        created_at=created_at,
        expires_at=expires_at,
        grace_until=grace_until,
        consumed_at=None,
    )
    db.add(qr)
    db.flush()
    return qr


def delete_qr_tokens_for_session(db: Session, session_id: UUID) -> int:
    """Remove fisicamente todos os tokens QR efêmeros de uma sessão."""
    stmt = delete(ReunionQrToken).where(ReunionQrToken.reunion_session_id == session_id)
    result = db.execute(stmt)
    db.flush()
    return int(result.rowcount or 0)


def cancel_open_sessions_for_pair(
    db: Session,
    pair_id: UUID,
    *,
    close_reason: str,
    closed_at: datetime,
) -> list[ReunionSession]:
    """Cancela atomicamente sessões abertas do vínculo e remove seus tokens QR."""
    stmt = (
        select(ReunionSession)
        .where(
            ReunionSession.pair_id == pair_id,
            ReunionSession.status == "CHALLENGE_OPEN",
        )
        .with_for_update()
    )
    sessions = list(db.execute(stmt).scalars().all())
    for session in sessions:
        session.status = "CANCELLED"
        session.close_reason = close_reason
        session.closed_at = closed_at
        delete_qr_tokens_for_session(db, session.id)
    db.flush()
    return sessions


def get_planned_meeting_for_update(db: Session, pair_id: UUID) -> PlannedMeeting | None:
    """Retorna `planned_meetings` do vínculo travada com `FOR UPDATE`."""
    stmt = (
        select(PlannedMeeting)
        .where(PlannedMeeting.pair_id == pair_id)
        .with_for_update()
    )
    return db.execute(stmt).scalar_one_or_none()


def create_reunion(
    db: Session,
    *,
    pair_id: UUID,
    session_id: UUID,
    confirmed_at: datetime,
    origin_type: str,
    planned_for_snapshot: datetime | None,
    planned_tz_snapshot: str | None,
) -> Reunion:
    """Insere registro append-only na tabela `reunions` (zero PII)."""
    reunion = Reunion(
        pair_id=pair_id,
        reunion_session_id=session_id,
        confirmed_at=confirmed_at,
        origin_type=origin_type,
        planned_for_snapshot=planned_for_snapshot,
        planned_tz_snapshot=planned_tz_snapshot,
    )
    db.add(reunion)
    db.flush()
    return reunion


def list_reunions(
    db: Session,
    pair_id: UUID,
    *,
    limit: int,
    offset: int,
) -> tuple[list[Reunion], int]:
    """Lista reencontros confirmados ordenados do mais recente ao mais antigo."""
    count_stmt = select(func.count(Reunion.id)).where(Reunion.pair_id == pair_id)
    total = int(db.execute(count_stmt).scalar_one())

    items_stmt = (
        select(Reunion)
        .where(Reunion.pair_id == pair_id)
        .order_by(Reunion.confirmed_at.desc())
        .limit(limit)
        .offset(offset)
    )
    items = list(db.execute(items_stmt).scalars().all())
    return items, total
