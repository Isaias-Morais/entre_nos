"""Modelos ORM de reencontros (`reunion_sessions`, `reunion_qr_tokens` e `reunions`)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    desc,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReunionSession(Base):
    """Sessão efêmera de confirmação bilateral (TTL 3 min, máx. 5 falhas de código curto)."""

    __tablename__ = "reunion_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('CHALLENGE_OPEN', 'BOTH_CONFIRMED', 'EXPIRED', 'CANCELLED')",
            name="status_valid",
        ),
        CheckConstraint(
            "close_reason IS NULL OR close_reason IN ("
            "'CONFIRMED', 'USER_CANCELLED', 'PAIR_ENDED', "
            "'ACCOUNT_DELETED', 'MAX_ATTEMPTS', 'TTL_EXPIRED'"
            ")",
            name="close_reason_valid",
        ),
        CheckConstraint("failed_attempts BETWEEN 0 AND 5", name="failed_attempts_range"),
        CheckConstraint(
            "confirmer_id IS NULL OR initiator_id IS NULL OR confirmer_id <> initiator_id",
            name="initiator_ne_confirmer",
        ),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        Index(
            "uq_reunion_sessions_open_pair",
            "pair_id",
            unique=True,
            postgresql_where=text("status = 'CHALLENGE_OPEN'"),
        ),
        Index("ix_reunion_sessions_status_closed_expires", "status", "closed_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    pair_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pairs.id", ondelete="CASCADE"),
        nullable=False,
    )
    initiator_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    confirmer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    short_code_hmac: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    close_reason: Mapped[str | None] = mapped_column(String(24), nullable=True)
    failed_attempts: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default=text("0"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ReunionQrToken(Base):
    """Token QR efêmero de uso único (rotação 20 s + 5 s de grace invisível)."""

    __tablename__ = "reunion_qr_tokens"
    __table_args__ = (
        CheckConstraint("sequence_no >= 1", name="sequence_no_positive"),
        CheckConstraint(
            "grace_until >= expires_at AND expires_at > created_at",
            name="time_window",
        ),
        UniqueConstraint(
            "reunion_session_id",
            "sequence_no",
            name="uq_reunion_qr_tokens_session_seq",
        ),
        Index(
            "ix_reunion_qr_tokens_session_seq_desc",
            "reunion_session_id",
            desc("sequence_no"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    reunion_session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reunion_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    token_hmac: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    grace_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Reunion(Base):
    """Histórico append-only de reencontros confirmados (zero PII)."""

    __tablename__ = "reunions"
    __table_args__ = (
        CheckConstraint("origin_type IN ('PLANNED', 'SURPRISE')", name="origin_type_valid"),
        CheckConstraint(
            "(origin_type = 'PLANNED' AND planned_for_snapshot IS NOT NULL) "
            "OR (origin_type = 'SURPRISE' AND planned_for_snapshot IS NULL)",
            name="origin_snapshot_consistency",
        ),
        Index("ix_reunions_pair_confirmed_desc", "pair_id", desc("confirmed_at")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    pair_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pairs.id", ondelete="CASCADE"),
        nullable=False,
    )
    reunion_session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reunion_sessions.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    origin_type: Mapped[str] = mapped_column(String(16), nullable=False)
    planned_for_snapshot: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    planned_tz_snapshot: Mapped[str | None] = mapped_column(String(64), nullable=True)
