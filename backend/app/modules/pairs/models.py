"""Modelos ORM do módulo de vínculos e convites (`pairs`, `pair_members` e `invites`)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Pair(Base):
    """Vínculo exclusivo entre exatamente duas contas (ADR-014)."""

    __tablename__ = "pairs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'ENDED', 'ANONYMIZED_PARTIAL')",
            name="status_valid",
        ),
        CheckConstraint(
            "(status = 'ACTIVE' AND ended_at IS NULL) "
            "OR (status IN ('ENDED', 'ANONYMIZED_PARTIAL') AND ended_at IS NOT NULL)",
            name="status_ended_at_consistency",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    last_reunion_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PairMember(Base):
    """Membro de um vínculo (`slot IN (1, 2)` — barreira física anti-trio)."""

    __tablename__ = "pair_members"
    __table_args__ = (
        CheckConstraint("slot IN (1, 2)", name="slot_valid"),
        CheckConstraint(
            "membership_status IN ('ACTIVE', 'ENDED', 'ANONYMIZED')",
            name="status_valid",
        ),
        CheckConstraint(
            "(membership_status = 'ANONYMIZED' AND user_id IS NULL) "
            "OR (membership_status <> 'ANONYMIZED' AND user_id IS NOT NULL)",
            name="anonymized_user_null",
        ),
        CheckConstraint(
            "(membership_status = 'ACTIVE' AND left_at IS NULL) "
            "OR (membership_status <> 'ACTIVE' AND left_at IS NOT NULL)",
            name="active_left_at_null",
        ),
        UniqueConstraint("pair_id", "user_id", name="uq_pair_members_pair_user"),
        Index(
            "uq_pair_members_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("membership_status = 'ACTIVE' AND user_id IS NOT NULL"),
        ),
        Index(
            "ix_pair_members_user_status",
            "user_id",
            "membership_status",
            postgresql_where=text("user_id IS NOT NULL"),
        ),
    )

    pair_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pairs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    slot: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    membership_status: Mapped[str] = mapped_column(String(20), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Invite(Base):
    """Convite de uso único (24 h) armazenado apenas via SHA-256."""

    __tablename__ = "invites"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'CANCELLED', 'EXPIRED')",
            name="status_valid",
        ),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        CheckConstraint(
            "accepted_by_id IS NULL OR creator_id IS NULL OR accepted_by_id <> creator_id",
            name="no_self_accept",
        ),
        CheckConstraint(
            "(status = 'ACCEPTED' AND pair_id IS NOT NULL) OR status <> 'ACCEPTED'",
            name="accepted_requires_pair",
        ),
        Index(
            "uq_invites_pending_creator",
            "creator_id",
            unique=True,
            postgresql_where=text("status = 'PENDING' AND creator_id IS NOT NULL"),
        ),
        Index("ix_invites_status_resolved_expires", "status", "resolved_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    creator_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    accepted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    pair_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pairs.id", ondelete="SET NULL"),
        nullable=True,
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
