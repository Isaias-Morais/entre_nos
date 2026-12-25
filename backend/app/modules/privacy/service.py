"""Serviço de privacidade, exportação JSON (allowlist) e Alternativa D (LGPD)."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.dependencies import resolve_active_session, resolve_active_user
from app.core.errors import AppError, ErrorCode
from app.core.idempotency import validate_idempotency_key
from app.core.rate_limit import ACCOUNT_DELETE_FAIL_USER_LIMIT, rate_limiter
from app.core.security import constant_time_equals, sha256_hex, verify_password
from app.db.session import SessionLocal, get_engine, server_now
from app.modules.auth.models import User
from app.modules.privacy import repository as repo
from app.modules.privacy.schemas import (
    ExportAccount,
    ExportPair,
    ExportPartnerSummary,
    ExportPlannedMeeting,
    ExportReunion,
    PrivacyExportResponse,
)
from app.modules.reunions import repository as reunion_repo

ANONYMIZED_PARTNER_LABEL = "Parceiro anterior"


def export_user_data(db: Session, *, user: User) -> PrivacyExportResponse:
    """Monta exportação JSON estritamente via allowlist (`SECURITY.md` §6.3)."""
    now = server_now(db)
    memberships = repo.get_user_pair_memberships(db, user.id)

    exported_pairs: list[ExportPair] = []
    seen_pair_ids: set[UUID] = set()
    for membership in memberships:
        if membership.pair_id in seen_pair_ids:
            continue
        seen_pair_ids.add(membership.pair_id)

        pair = reunion_repo.get_pair_by_id(db, membership.pair_id)
        if pair is None:
            continue

        members = repo.get_pair_members_for_pair(db, pair.id)
        partner_member = next((m for m in members if m.user_id != user.id), None)

        if partner_member is None or partner_member.user_id is None:
            partner_summary = ExportPartnerSummary(
                display_name=ANONYMIZED_PARTNER_LABEL,
                is_anonymized=True,
                timezone_iana=None,
            )
        else:
            partner_user = repo.get_user_by_id(db, partner_member.user_id)
            if partner_user is None:
                partner_summary = ExportPartnerSummary(
                    display_name=ANONYMIZED_PARTNER_LABEL,
                    is_anonymized=True,
                    timezone_iana=None,
                )
            else:
                partner_summary = ExportPartnerSummary(
                    display_name=partner_user.display_name,
                    is_anonymized=False,
                    timezone_iana=partner_user.timezone_iana if pair.status == "ACTIVE" else None,
                )

        planned_meeting_export: ExportPlannedMeeting | None = None
        if pair.status == "ACTIVE":
            meeting = repo.get_planned_meeting(db, pair.id)
            if meeting is not None and meeting.updated_by_user_id == user.id:
                planned_meeting_export = ExportPlannedMeeting(
                    scheduled_for_utc=meeting.scheduled_for,
                    timezone_iana=meeting.timezone_iana,
                    version=int(meeting.version),
                    updated_at_utc=meeting.updated_at,
                )

        reunions = repo.get_reunions_for_pair(db, pair.id)
        reunion_items = [
            ExportReunion(
                reunion_id=row.id,
                confirmed_at_utc=row.confirmed_at,
                origin_type="PLANNED" if row.origin_type == "PLANNED" else "SURPRISE",
                planned_for_snapshot_utc=row.planned_for_snapshot,
                planned_tz_snapshot=row.planned_tz_snapshot,
            )
            for row in reunions
        ]

        exported_pairs.append(
            ExportPair(
                pair_id=pair.id,
                status=pair.status,
                created_at_utc=pair.created_at,
                ended_at_utc=pair.ended_at,
                partner_summary=partner_summary,
                planned_meeting=planned_meeting_export,
                reunions=reunion_items,
            )
        )

    return PrivacyExportResponse(
        exported_at_utc=now,
        format_version="1.0",
        account=ExportAccount(
            email=user.email,
            display_name=user.display_name,
            timezone_iana=user.timezone_iana,
            created_at_utc=user.created_at,
            terms_accepted_at_utc=user.terms_accepted_at,
            privacy_accepted_at_utc=user.privacy_accepted_at,
            privacy_policy_version=user.privacy_policy_version,
        ),
        pairs=exported_pairs,
    )


def _authenticate_and_fetch_password_hash(
    *,
    session_cookie: str | None,
    csrf_header: str | None,
) -> tuple[UUID, str]:
    """Autentica sessão/CSRF e lê `password_hash` em conexão curta antes do Argon2id."""
    get_engine()
    with SessionLocal() as db:
        session = resolve_active_session(db, session_cookie)
        cleaned_csrf = csrf_header.strip() if isinstance(csrf_header, str) else ""
        if (
            not cleaned_csrf
            or not session.csrf_token_hash
            or not constant_time_equals(sha256_hex(cleaned_csrf), session.csrf_token_hash)
        ):
            raise AppError(
                status_code=403,
                code=ErrorCode.CSRF_INVALID,
                message="Token de segurança ausente ou inválido. Recarregue a página.",
            )

        user = resolve_active_user(db, session)
        return user.id, user.password_hash


def delete_account(
    *,
    session_cookie: str | None,
    csrf_header: str | None,
    current_password: str,
    idempotency_key: str,
) -> None:
    """Executa exclusão de conta (Alternativa D) sem segurar conexão durante Argon2id."""
    validate_idempotency_key(idempotency_key)

    user_id, stored_password_hash = _authenticate_and_fetch_password_hash(
        session_cookie=session_cookie,
        csrf_header=csrf_header,
    )

    rate_limiter.assert_not_limited(str(user_id), ACCOUNT_DELETE_FAIL_USER_LIMIT)

    # Argon2id roda fora de qualquer sessão/conexão do pool PostgreSQL.
    if not verify_password(current_password, stored_password_hash):
        rate_limiter.record(str(user_id), ACCOUNT_DELETE_FAIL_USER_LIMIT)
        raise AppError(
            status_code=401,
            code=ErrorCode.REAUTHENTICATION_FAILED,
            message="Senha atual incorreta.",
        )

    get_engine()
    with SessionLocal() as db:
        try:
            user = repo.get_user_by_id(db, user_id)
            if user is None:
                raise AppError(
                    status_code=401,
                    code=ErrorCode.UNAUTHENTICATED,
                    message="Sua sessão expirou ou é necessária autenticação.",
                )

            now = server_now(db)
            memberships = repo.get_user_pair_memberships(db, user_id)
            pair_ids = [m.pair_id for m in memberships]
            locked_pairs = repo.lock_pairs_by_ids(db, pair_ids)

            repo.delete_invites_for_user(db, user_id)

            for pair in locked_pairs:
                reunion_repo.cancel_open_sessions_for_pair(
                    db,
                    pair.id,
                    close_reason="ACCOUNT_DELETED",
                    closed_at=now,
                )
                members = repo.get_pair_members_for_pair(db, pair.id, for_update=True)
                remaining_members = [
                    m for m in members if m.user_id is not None and m.user_id != user_id
                ]

                if not remaining_members:
                    # Exclusão bilateral: hard delete físico em cascata (0 PII, 0 reunions).
                    repo.delete_pair(db, pair)
                    continue

                # Saída unilateral: anonimização irreversível preservando apenas datas sem PII.
                was_active = pair.status == "ACTIVE"
                pair.status = "ANONYMIZED_PARTIAL"
                if was_active or pair.ended_at is None:
                    pair.ended_at = now

                meeting = repo.get_planned_meeting(db, pair.id, for_update=True)
                if meeting is not None:
                    if was_active:
                        meeting.scheduled_for = None
                        meeting.timezone_iana = None
                        meeting.version = int(meeting.version) + 1
                        meeting.updated_by_user_id = None
                        meeting.updated_at = now
                    elif meeting.updated_by_user_id == user_id:
                        meeting.updated_by_user_id = None

                for member in members:
                    if member.user_id == user_id:
                        member.membership_status = "ANONYMIZED"
                        member.user_id = None
                        if member.left_at is None:
                            member.left_at = now
                    elif member.membership_status == "ACTIVE":
                        member.membership_status = "ENDED"
                        member.left_at = now

            db.flush()
            repo.delete_user(db, user)
            db.commit()
        except Exception:
            db.rollback()
            raise
