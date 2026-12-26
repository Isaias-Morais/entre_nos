"""Repositório SQLAlchemy síncrono para `push_subscriptions` (apenas `flush()`)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.modules.affection.models import PushSubscription
from app.modules.auth.models import User
from app.modules.pairs.models import PairMember

MAX_DEVICES_PER_USER = 5


def count_user_subscriptions(db: Session, user_id: UUID) -> int:
    """Retorna quantos dispositivos do usuário possuem push ativo."""
    stmt = select(func.count(PushSubscription.id)).where(PushSubscription.user_id == user_id)
    return int(db.execute(stmt).scalar_one())


def list_user_subscriptions(db: Session, user_id: UUID) -> list[PushSubscription]:
    """Lista inscrições push do usuário ordenadas da mais recente para a mais antiga."""
    stmt = (
        select(PushSubscription)
        .where(PushSubscription.user_id == user_id)
        .order_by(PushSubscription.updated_at.desc(), PushSubscription.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_subscription_by_endpoint(db: Session, endpoint: str) -> PushSubscription | None:
    """Busca inscrição existente pelo `endpoint` único."""
    return db.execute(
        select(PushSubscription).where(PushSubscription.endpoint == endpoint)
    ).scalar_one_or_none()


def upsert_subscription(
    db: Session,
    *,
    user_id: UUID,
    endpoint: str,
    p256dh: str,
    auth: str,
    discreet_mode: bool,
    now_utc: datetime,
) -> PushSubscription:
    """Cria ou atualiza inscrição, transferindo posse se o mesmo aparelho trocou de conta."""
    existing = get_subscription_by_endpoint(db, endpoint)
    if existing is not None:
        existing.user_id = user_id
        existing.p256dh = p256dh
        existing.auth = auth
        existing.discreet_mode = discreet_mode
        existing.updated_at = now_utc
        db.flush()
        sub = existing
    else:
        sub = PushSubscription(
            user_id=user_id,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            discreet_mode=discreet_mode,
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(sub)
        db.flush()

    # Teto rígido de dispositivos por usuário para manter o banco minúsculo.
    user_subs = list_user_subscriptions(db, user_id)
    if len(user_subs) > MAX_DEVICES_PER_USER:
        stale_ids = [item.id for item in user_subs[MAX_DEVICES_PER_USER:]]
        db.execute(delete(PushSubscription).where(PushSubscription.id.in_(stale_ids)))
        db.flush()

    return sub


def update_user_discreet_mode(
    db: Session,
    *,
    user_id: UUID,
    discreet_mode: bool,
    now_utc: datetime,
) -> int:
    """Atualiza `discreet_mode` em todos os dispositivos do usuário."""
    result = db.execute(
        update(PushSubscription)
        .where(PushSubscription.user_id == user_id)
        .values(discreet_mode=discreet_mode, updated_at=now_utc)
    )
    db.flush()
    return max(0, int(result.rowcount or 0))


def delete_user_subscriptions(
    db: Session,
    *,
    user_id: UUID,
    endpoint: str | None = None,
) -> int:
    """Remove uma inscrição específica ou todas as inscrições do usuário."""
    stmt = delete(PushSubscription).where(PushSubscription.user_id == user_id)
    if endpoint is not None:
        stmt = stmt.where(PushSubscription.endpoint == endpoint)
    result = db.execute(stmt)
    db.flush()
    return max(0, int(result.rowcount or 0))


def delete_subscriptions_by_ids(db: Session, subscription_ids: list[UUID]) -> int:
    """Remove inscrições expiradas (`404`/`410 Gone`) retornadas pelo serviço de push."""
    if not subscription_ids:
        return 0
    result = db.execute(
        delete(PushSubscription).where(PushSubscription.id.in_(subscription_ids))
    )
    db.flush()
    return max(0, int(result.rowcount or 0))


def get_active_partner_id(db: Session, pair_id: UUID, caller_id: UUID) -> UUID | None:
    """Obtém o UUID do parceiro ativo no vínculo (anti-IDOR)."""
    stmt = select(PairMember.user_id).where(
        PairMember.pair_id == pair_id,
        PairMember.membership_status == "ACTIVE",
        PairMember.user_id.is_not(None),
        PairMember.user_id != caller_id,
    )
    return db.execute(stmt).scalar_one_or_none()


def get_user_display_name(db: Session, user_id: UUID) -> str | None:
    """Obtém apenas `display_name` do remetente."""
    return db.execute(select(User.display_name).where(User.id == user_id)).scalar_one_or_none()
