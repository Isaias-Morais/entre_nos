"""Esquema inicial do banco Entre Nós (10 tabelas, PostgreSQL 16).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Cria as 10 tabelas, CHECK constraints, FKs e índices parciais."""
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("display_name", sa.String(length=30), nullable=False),
        sa.Column("timezone_iana", sa.String(length=64), nullable=True),
        sa.Column("privacy_policy_version", sa.String(length=20), nullable=False),
        sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("privacy_accepted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "email = LOWER(BTRIM(email))",
            name=op.f("ck_users_email_normalized"),
        ),
        sa.CheckConstraint(
            "CHAR_LENGTH(BTRIM(display_name)) BETWEEN 2 AND 30",
            name=op.f("ck_users_display_name_length"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )

    op.create_table(
        "user_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", postgresql.CHAR(length=64), nullable=False),
        sa.Column("csrf_token_hash", postgresql.CHAR(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "expires_at > created_at",
            name=op.f("ck_user_sessions_expires_after_created"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index(
        "ix_user_sessions_active_user",
        "user_sessions",
        ["user_id"],
        unique=False,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(
        "ix_user_sessions_expires_at",
        "user_sessions",
        ["expires_at"],
        unique=False,
    )

    op.create_table(
        "pairs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("last_reunion_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'ENDED', 'ANONYMIZED_PARTIAL')",
            name=op.f("ck_pairs_status_valid"),
        ),
        sa.CheckConstraint(
            "(status = 'ACTIVE' AND ended_at IS NULL) "
            "OR (status IN ('ENDED', 'ANONYMIZED_PARTIAL') AND ended_at IS NOT NULL)",
            name=op.f("ck_pairs_status_ended_at_consistency"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pairs")),
    )

    op.create_table(
        "pair_members",
        sa.Column("pair_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slot", sa.SmallInteger(), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("membership_status", sa.String(length=20), nullable=False),
        sa.Column(
            "joined_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "slot IN (1, 2)",
            name=op.f("ck_pair_members_slot_valid"),
        ),
        sa.CheckConstraint(
            "membership_status IN ('ACTIVE', 'ENDED', 'ANONYMIZED')",
            name=op.f("ck_pair_members_status_valid"),
        ),
        sa.CheckConstraint(
            "(membership_status = 'ANONYMIZED' AND user_id IS NULL) "
            "OR (membership_status <> 'ANONYMIZED' AND user_id IS NOT NULL)",
            name=op.f("ck_pair_members_anonymized_user_null"),
        ),
        sa.CheckConstraint(
            "(membership_status = 'ACTIVE' AND left_at IS NULL) "
            "OR (membership_status <> 'ACTIVE' AND left_at IS NOT NULL)",
            name=op.f("ck_pair_members_active_left_at_null"),
        ),
        sa.ForeignKeyConstraint(
            ["pair_id"],
            ["pairs.id"],
            name=op.f("fk_pair_members_pair_id_pairs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_pair_members_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("pair_id", "slot", name=op.f("pk_pair_members")),
        sa.UniqueConstraint("pair_id", "user_id", name=op.f("uq_pair_members_pair_user")),
    )
    op.create_index(
        "uq_pair_members_active_user",
        "pair_members",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("membership_status = 'ACTIVE' AND user_id IS NOT NULL"),
    )
    op.create_index(
        "ix_pair_members_user_status",
        "pair_members",
        ["user_id", "membership_status"],
        unique=False,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )

    op.create_table(
        "planned_meetings",
        sa.Column("pair_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timezone_iana", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "version >= 1",
            name=op.f("ck_planned_meetings_version_positive"),
        ),
        sa.CheckConstraint(
            "(scheduled_for IS NULL AND timezone_iana IS NULL) "
            "OR (scheduled_for IS NOT NULL AND timezone_iana IS NOT NULL)",
            name=op.f("ck_planned_meetings_schedule_tz_pair"),
        ),
        sa.ForeignKeyConstraint(
            ["pair_id"],
            ["pairs.id"],
            name=op.f("fk_planned_meetings_pair_id_pairs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_planned_meetings_updated_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("pair_id", name=op.f("pk_planned_meetings")),
    )

    op.create_table(
        "invites",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("creator_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("accepted_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pair_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_hash", postgresql.CHAR(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'CANCELLED', 'EXPIRED')",
            name=op.f("ck_invites_status_valid"),
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name=op.f("ck_invites_expires_after_created"),
        ),
        sa.CheckConstraint(
            "accepted_by_id IS NULL OR creator_id IS NULL OR accepted_by_id <> creator_id",
            name=op.f("ck_invites_no_self_accept"),
        ),
        sa.CheckConstraint(
            "(status = 'ACCEPTED' AND pair_id IS NOT NULL) OR status <> 'ACCEPTED'",
            name=op.f("ck_invites_accepted_requires_pair"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_id"],
            ["users.id"],
            name=op.f("fk_invites_creator_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_by_id"],
            ["users.id"],
            name=op.f("fk_invites_accepted_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["pair_id"],
            ["pairs.id"],
            name=op.f("fk_invites_pair_id_pairs"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invites")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_invites_token_hash")),
    )
    op.create_index(
        "uq_invites_pending_creator",
        "invites",
        ["creator_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING' AND creator_id IS NOT NULL"),
    )
    op.create_index(
        "ix_invites_status_resolved_expires",
        "invites",
        ["status", "resolved_at", "expires_at"],
        unique=False,
    )

    op.create_table(
        "reunion_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("pair_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("initiator_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("confirmer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("short_code_hmac", postgresql.CHAR(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("close_reason", sa.String(length=24), nullable=True),
        sa.Column(
            "failed_attempts",
            sa.SmallInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('CHALLENGE_OPEN', 'BOTH_CONFIRMED', 'EXPIRED', 'CANCELLED')",
            name=op.f("ck_reunion_sessions_status_valid"),
        ),
        sa.CheckConstraint(
            "close_reason IS NULL OR close_reason IN ("
            "'CONFIRMED', 'USER_CANCELLED', 'PAIR_ENDED', "
            "'ACCOUNT_DELETED', 'MAX_ATTEMPTS', 'TTL_EXPIRED'"
            ")",
            name=op.f("ck_reunion_sessions_close_reason_valid"),
        ),
        sa.CheckConstraint(
            "failed_attempts BETWEEN 0 AND 5",
            name=op.f("ck_reunion_sessions_failed_attempts_range"),
        ),
        sa.CheckConstraint(
            "confirmer_id IS NULL OR initiator_id IS NULL OR confirmer_id <> initiator_id",
            name=op.f("ck_reunion_sessions_initiator_ne_confirmer"),
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name=op.f("ck_reunion_sessions_expires_after_created"),
        ),
        sa.ForeignKeyConstraint(
            ["pair_id"],
            ["pairs.id"],
            name=op.f("fk_reunion_sessions_pair_id_pairs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["initiator_id"],
            ["users.id"],
            name=op.f("fk_reunion_sessions_initiator_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["confirmer_id"],
            ["users.id"],
            name=op.f("fk_reunion_sessions_confirmer_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reunion_sessions")),
    )
    op.create_index(
        "uq_reunion_sessions_open_pair",
        "reunion_sessions",
        ["pair_id"],
        unique=True,
        postgresql_where=sa.text("status = 'CHALLENGE_OPEN'"),
    )
    op.create_index(
        "ix_reunion_sessions_status_closed_expires",
        "reunion_sessions",
        ["status", "closed_at", "expires_at"],
        unique=False,
    )

    op.create_table(
        "reunion_qr_tokens",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("reunion_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("token_hmac", postgresql.CHAR(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("grace_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "sequence_no >= 1",
            name=op.f("ck_reunion_qr_tokens_sequence_no_positive"),
        ),
        sa.CheckConstraint(
            "grace_until >= expires_at AND expires_at > created_at",
            name=op.f("ck_reunion_qr_tokens_time_window"),
        ),
        sa.ForeignKeyConstraint(
            ["reunion_session_id"],
            ["reunion_sessions.id"],
            name=op.f("fk_reunion_qr_tokens_reunion_session_id_reunion_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reunion_qr_tokens")),
        sa.UniqueConstraint("token_hmac", name=op.f("uq_reunion_qr_tokens_token_hmac")),
        sa.UniqueConstraint(
            "reunion_session_id",
            "sequence_no",
            name=op.f("uq_reunion_qr_tokens_session_seq"),
        ),
    )
    op.create_index(
        "ix_reunion_qr_tokens_session_seq_desc",
        "reunion_qr_tokens",
        ["reunion_session_id", sa.text("sequence_no DESC")],
        unique=False,
    )

    op.create_table(
        "reunions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("pair_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reunion_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("origin_type", sa.String(length=16), nullable=False),
        sa.Column("planned_for_snapshot", sa.DateTime(timezone=True), nullable=True),
        sa.Column("planned_tz_snapshot", sa.String(length=64), nullable=True),
        sa.CheckConstraint(
            "origin_type IN ('PLANNED', 'SURPRISE')",
            name=op.f("ck_reunions_origin_type_valid"),
        ),
        sa.CheckConstraint(
            "(origin_type = 'PLANNED' AND planned_for_snapshot IS NOT NULL) "
            "OR (origin_type = 'SURPRISE' AND planned_for_snapshot IS NULL)",
            name=op.f("ck_reunions_origin_snapshot_consistency"),
        ),
        sa.ForeignKeyConstraint(
            ["pair_id"],
            ["pairs.id"],
            name=op.f("fk_reunions_pair_id_pairs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reunion_session_id"],
            ["reunion_sessions.id"],
            name=op.f("fk_reunions_reunion_session_id_reunion_sessions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reunions")),
        sa.UniqueConstraint("reunion_session_id", name=op.f("uq_reunions_reunion_session_id")),
    )
    op.create_index(
        "ix_reunions_pair_confirmed_desc",
        "reunions",
        ["pair_id", sa.text("confirmed_at DESC")],
        unique=False,
    )

    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_hash", postgresql.CHAR(length=64), nullable=False),
        sa.Column("response_status", sa.SmallInteger(), nullable=True),
        sa.Column("response_body", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "expires_at > created_at",
            name=op.f("ck_idempotency_keys_expires_after_created"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_idempotency_keys_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_idempotency_keys")),
        sa.UniqueConstraint(
            "user_id",
            "operation",
            "idempotency_key",
            name=op.f("uq_idempotency_keys_user_operation_key"),
        ),
    )
    op.create_index(
        "ix_idempotency_keys_expires_at",
        "idempotency_keys",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    """Remove todas as tabelas e índices em ordem reversa de dependências."""
    op.drop_index("ix_idempotency_keys_expires_at", table_name="idempotency_keys")
    op.drop_table("idempotency_keys")

    op.drop_index("ix_reunions_pair_confirmed_desc", table_name="reunions")
    op.drop_table("reunions")

    op.drop_index("ix_reunion_qr_tokens_session_seq_desc", table_name="reunion_qr_tokens")
    op.drop_table("reunion_qr_tokens")

    op.drop_index("ix_reunion_sessions_status_closed_expires", table_name="reunion_sessions")
    op.drop_index(
        "uq_reunion_sessions_open_pair",
        table_name="reunion_sessions",
        postgresql_where=sa.text("status = 'CHALLENGE_OPEN'"),
    )
    op.drop_table("reunion_sessions")

    op.drop_index("ix_invites_status_resolved_expires", table_name="invites")
    op.drop_index(
        "uq_invites_pending_creator",
        table_name="invites",
        postgresql_where=sa.text("status = 'PENDING' AND creator_id IS NOT NULL"),
    )
    op.drop_table("invites")

    op.drop_table("planned_meetings")

    op.drop_index(
        "ix_pair_members_user_status",
        table_name="pair_members",
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )
    op.drop_index(
        "uq_pair_members_active_user",
        table_name="pair_members",
        postgresql_where=sa.text("membership_status = 'ACTIVE' AND user_id IS NOT NULL"),
    )
    op.drop_table("pair_members")

    op.drop_table("pairs")

    op.drop_index("ix_user_sessions_expires_at", table_name="user_sessions")
    op.drop_index(
        "ix_user_sessions_active_user",
        table_name="user_sessions",
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.drop_table("user_sessions")

    op.drop_table("users")
