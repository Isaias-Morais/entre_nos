"""Repositório SQLAlchemy síncrono do módulo `meetings` (apenas `flush()`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.meetings.models import PlannedMeeting
from app.modules.pairs.models import Pair, PairMember
from app.modules.reunions.models import ReunionSession


def get_active_pair_for_user(db: Session, user_id: UUID) -> Pair | None:
    """Retorna o vínculo `ACTIVE` do usuário, se existir."""
    stmt = (
        select(Pair)
        .join(PairMember, PairMember.pair_id == Pair.id)
        .where(
            PairMember.user_id == user_id,
            PairMember.membership_status == "ACTIVE",
            Pair.status == "ACTIVE",
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def get_partner_for_pair(
    db: Session,
    pair_id: UUID,
    user_id: UUID,
) -> tuple[PairMember | None, User | None]:
    """Retorna o membro parceiro e seu usuário associado (quando não anonimizado)."""
    partner_member = db.execute(
        select(PairMember).where(
            PairMember.pair_id == pair_id,
            PairMember.user_id.is_distinct_from(user_id),
        )
    ).scalar_one_or_none()
    if partner_member is None or partner_member.user_id is None:
        return partner_member, None
    partner_user = db.execute(
        select(User).where(User.id == partner_member.user_id)
    ).scalar_one_or_none()
    return partner_member, partner_user


def get_planned_meeting(db: Session, pair_id: UUID) -> PlannedMeeting | None:
    """Busca o registro atual de `planned_meetings` do vínculo."""
    return db.execute(
        select(PlannedMeeting).where(PlannedMeeting.pair_id == pair_id)
    ).scalar_one_or_none()


def create_planned_meeting(
    db: Session,
    *,
    pair_id: UUID,
    scheduled_for_utc: datetime,
    timezone_iana: str,
    updated_by_user_id: UUID,
    now_utc: datetime,
) -> PlannedMeeting:
    """Cria a primeira linha em `planned_meetings` com `version = 1`."""
    meeting = PlannedMeeting(
        pair_id=pair_id,
        scheduled_for=scheduled_for_utc,
        timezone_iana=timezone_iana,
        version=1,
        updated_by_user_id=updated_by_user_id,
        updated_at=now_utc,
    )
    db.add(meeting)
    db.flush()
    return meeting


def update_planned_meeting_optimistic(
    db: Session,
    *,
    pair_id: UUID,
    expected_version: int,
    scheduled_for_utc: datetime | None,
    timezone_iana: str | None,
    updated_by_user_id: UUID,
    now_utc: datetime,
) -> int:
    """Atualiza `planned_meetings` atomicamente exigindo `version == expected_version`."""
    result = db.execute(
        update(PlannedMeeting)
        .where(
            PlannedMeeting.pair_id == pair_id,
            PlannedMeeting.version == expected_version,
        )
        .values(
            scheduled_for=scheduled_for_utc,
            timezone_iana=timezone_iana,
            version=PlannedMeeting.version + 1,
            updated_by_user_id=updated_by_user_id,
            updated_at=now_utc,
        )
    )
    db.flush()
    return int(result.rowcount or 0)


def get_open_reunion_session(db: Session, pair_id: UUID) -> ReunionSession | None:
    """Retorna a sessão `CHALLENGE_OPEN` atual do vínculo, se houver."""
    return db.execute(
        select(ReunionSession).where(
            ReunionSession.pair_id == pair_id,
            ReunionSession.status == "CHALLENGE_OPEN",
        )
    ).scalar_one_or_none()
