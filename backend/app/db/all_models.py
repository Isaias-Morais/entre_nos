"""Registro consolidado dos 10 modelos ORM para descoberta pelo Alembic."""

from app.db.idempotency_model import IdempotencyKey
from app.modules.auth.models import User, UserSession
from app.modules.meetings.models import PlannedMeeting
from app.modules.pairs.models import Invite, Pair, PairMember
from app.modules.reunions.models import Reunion, ReunionQrToken, ReunionSession

__all__ = [
    "IdempotencyKey",
    "Invite",
    "Pair",
    "PairMember",
    "PlannedMeeting",
    "Reunion",
    "ReunionQrToken",
    "ReunionSession",
    "User",
    "UserSession",
]
