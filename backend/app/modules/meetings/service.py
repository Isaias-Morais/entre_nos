"""Serviço da próxima data planejada (controle otimista) e resumo da Home."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import validate_timezone_iana
from app.core.errors import AppError, ErrorCode
from app.core.idempotency import IdempotencyManager, canonical_request_hash
from app.db.session import server_now
from app.modules.auth.models import User
from app.modules.meetings import repository
from app.modules.meetings.models import PlannedMeeting
from app.modules.meetings.schemas import (
    HomeOpenSessionSummary,
    HomePairSummary,
    HomePartnerSummary,
    HomeResponse,
    PlannedMeetingResponse,
    PutPlannedMeetingRequest,
)
from app.modules.pairs.models import Pair

ANONYMIZED_PARTNER_LABEL = "Parceiro anterior"
MAX_SHORT_CODE_ATTEMPTS = 5
_REUNION_TODAY_WINDOW = timedelta(hours=24)

_idempotency = IdempotencyManager()


def _parse_scheduled_datetime(scheduled_for_local: str, timezone_iana: str) -> datetime:
    cleaned = scheduled_for_local.strip()
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Data ou horário inválido. Use formato ISO.",
        ) from exc

    tz = ZoneInfo(timezone_iana)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=tz).astimezone(UTC)
    return parsed.astimezone(UTC)


def _to_planned_meeting_response(
    meeting: PlannedMeeting,
    *,
    current_user_id: object,
    partner_display_name: str | None,
    server_now_utc: datetime,
) -> PlannedMeetingResponse:
    if meeting.updated_by_user_id is None:
        updated_by_self = None
        updated_by_label = ANONYMIZED_PARTNER_LABEL
    elif meeting.updated_by_user_id == current_user_id:
        updated_by_self = True
        updated_by_label = "Você"
    else:
        updated_by_self = False
        updated_by_label = partner_display_name or ANONYMIZED_PARTNER_LABEL

    return PlannedMeetingResponse(
        pair_id=meeting.pair_id,
        scheduled_for_utc=meeting.scheduled_for,
        timezone_iana=meeting.timezone_iana,
        version=meeting.version,
        updated_by_self=updated_by_self,
        updated_by_label=updated_by_label,
        updated_at_utc=meeting.updated_at,
        server_now_utc=server_now_utc,
    )


def upsert_planned_meeting(
    db: Session,
    user: User,
    pair: Pair,
    payload: PutPlannedMeetingRequest,
    *,
    idempotency_key: str,
) -> PlannedMeetingResponse:
    """Cria ou atualiza a próxima data com controle otimista por `version`."""
    validated_tz = validate_timezone_iana(payload.timezone_iana)
    if validated_tz is None:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Informe um fuso horário IANA válido.",
        )
    scheduled_utc = _parse_scheduled_datetime(payload.scheduled_for_local, validated_tz)

    request_hash = canonical_request_hash(
        {
            "op": "meeting.put",
            "pair_id": str(pair.id),
            "scheduled_for_local": payload.scheduled_for_local.strip(),
            "timezone_iana": validated_tz,
            "version": payload.version,
        }
    )

    try:
        now = server_now(db)
        idem = _idempotency.begin(
            db,
            user_id=user.id,
            operation="meeting.put",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            now_utc=now,
        )
        if idem.is_replay and idem.response_body is not None:
            return PlannedMeetingResponse(**idem.response_body)

        existing = repository.get_planned_meeting(db, pair.id)
        if existing is None:
            if payload.version not in (0, 1):
                raise AppError(
                    status_code=409,
                    code=ErrorCode.MEETING_VERSION_CONFLICT,
                    message="A versão enviada está desatualizada. Recarregue antes de salvar.",
                    details={"current_version": 0},
                )
            try:
                with db.begin_nested():
                    meeting = repository.create_planned_meeting(
                        db,
                        pair_id=pair.id,
                        scheduled_for_utc=scheduled_utc,
                        timezone_iana=validated_tz,
                        updated_by_user_id=user.id,
                        now_utc=now,
                    )
            except IntegrityError as exc:
                current = repository.get_planned_meeting(db, pair.id)
                current_version = current.version if current is not None else 0
                raise AppError(
                    status_code=409,
                    code=ErrorCode.MEETING_VERSION_CONFLICT,
                    message="A data foi alterada por outra pessoa. Recarregue antes de salvar.",
                    details={"current_version": current_version},
                ) from exc
        else:
            updated_rows = repository.update_planned_meeting_optimistic(
                db,
                pair_id=pair.id,
                expected_version=payload.version,
                scheduled_for_utc=scheduled_utc,
                timezone_iana=validated_tz,
                updated_by_user_id=user.id,
                now_utc=now,
            )
            if updated_rows == 0:
                current = repository.get_planned_meeting(db, pair.id)
                current_version = current.version if current is not None else 0
                raise AppError(
                    status_code=409,
                    code=ErrorCode.MEETING_VERSION_CONFLICT,
                    message="A data foi alterada por outra pessoa. Recarregue antes de salvar.",
                    details={"current_version": current_version},
                )
            meeting = repository.get_planned_meeting(db, pair.id)
            if meeting is None:
                raise AppError(
                    status_code=409,
                    code=ErrorCode.MEETING_VERSION_CONFLICT,
                    message="A data foi alterada. Recarregue antes de salvar.",
                    details={"current_version": 0},
                )

        _, partner_user = repository.get_partner_for_pair(db, pair.id, user.id)
        response = _to_planned_meeting_response(
            meeting,
            current_user_id=user.id,
            partner_display_name=partner_user.display_name if partner_user else None,
            server_now_utc=now,
        )
        _idempotency.complete(
            db,
            idem.record,
            response_status=200,
            response_body=response.model_dump(mode="json"),
        )
        db.commit()
        return response
    except Exception:
        db.rollback()
        raise


def clear_planned_meeting(
    db: Session,
    user: User,
    pair: Pair,
    *,
    expected_version: int,
    idempotency_key: str,
) -> PlannedMeetingResponse:
    """Limpa a próxima data planejada preservando o registro (`version += 1`)."""
    request_hash = canonical_request_hash(
        {
            "op": "meeting.delete",
            "pair_id": str(pair.id),
            "version": expected_version,
        }
    )

    try:
        now = server_now(db)
        idem = _idempotency.begin(
            db,
            user_id=user.id,
            operation="meeting.delete",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            now_utc=now,
        )
        if idem.is_replay and idem.response_body is not None:
            return PlannedMeetingResponse(**idem.response_body)

        existing = repository.get_planned_meeting(db, pair.id)
        if existing is None:
            raise AppError(
                status_code=409,
                code=ErrorCode.MEETING_VERSION_CONFLICT,
                message="Não há data planejada para limpar.",
                details={"current_version": 0},
            )

        updated_rows = repository.update_planned_meeting_optimistic(
            db,
            pair_id=pair.id,
            expected_version=expected_version,
            scheduled_for_utc=None,
            timezone_iana=None,
            updated_by_user_id=user.id,
            now_utc=now,
        )
        if updated_rows == 0:
            current = repository.get_planned_meeting(db, pair.id)
            current_version = current.version if current is not None else 0
            raise AppError(
                status_code=409,
                code=ErrorCode.MEETING_VERSION_CONFLICT,
                message="A data foi alterada por outra pessoa. Recarregue antes de limpar.",
                details={"current_version": current_version},
            )

        meeting = repository.get_planned_meeting(db, pair.id)
        if meeting is None:
            raise AppError(
                status_code=409,
                code=ErrorCode.MEETING_VERSION_CONFLICT,
                message="A data foi alterada. Recarregue antes de limpar.",
                details={"current_version": 0},
            )

        _, partner_user = repository.get_partner_for_pair(db, pair.id, user.id)
        response = _to_planned_meeting_response(
            meeting,
            current_user_id=user.id,
            partner_display_name=partner_user.display_name if partner_user else None,
            server_now_utc=now,
        )
        _idempotency.complete(
            db,
            idem.record,
            response_status=200,
            response_body=response.model_dump(mode="json"),
        )
        db.commit()
        return response
    except Exception:
        db.rollback()
        raise


def get_home(db: Session, user: User) -> HomeResponse:
    """Compõe o resumo completo da tela inicial (`GET /api/v1/home`)."""
    now = server_now(db)
    pair = repository.get_active_pair_for_user(db, user.id)
    if pair is None:
        return HomeResponse(
            server_now_utc=now,
            state="unpaired",
            pair=None,
            partner=None,
            planned_meeting=None,
            last_reunion_at_utc=None,
            days_since_last=None,
            reunion_today=False,
            is_meeting_overdue=False,
            open_reunion_session=None,
        )

    partner_member, partner_user = repository.get_partner_for_pair(db, pair.id, user.id)
    is_partner_anonymized = (
        partner_member is None
        or partner_member.membership_status == "ANONYMIZED"
        or partner_member.user_id is None
        or partner_user is None
    )
    partner_summary = HomePartnerSummary(
        display_name=(
            ANONYMIZED_PARTNER_LABEL if is_partner_anonymized else partner_user.display_name
        ),
        timezone_iana=None if is_partner_anonymized else partner_user.timezone_iana,
        is_anonymized=is_partner_anonymized,
    )

    meeting = repository.get_planned_meeting(db, pair.id)
    planned_response = (
        _to_planned_meeting_response(
            meeting,
            current_user_id=user.id,
            partner_display_name=partner_summary.display_name,
            server_now_utc=now,
        )
        if meeting is not None
        else None
    )

    last_reunion_at = pair.last_reunion_at
    days_since_last: int | None = None
    reunion_today = False
    if last_reunion_at is not None:
        delta = now - last_reunion_at
        days_since_last = max(0, delta.days)
        reunion_today = delta < _REUNION_TODAY_WINDOW

    is_meeting_overdue = bool(
        meeting is not None
        and meeting.scheduled_for is not None
        and meeting.scheduled_for < now
    )

    open_session = repository.get_open_reunion_session(db, pair.id)
    open_session_summary: HomeOpenSessionSummary | None = None
    if open_session is not None and open_session.expires_at > now:
        role = "initiator" if open_session.initiator_id == user.id else "responder"
        open_session_summary = HomeOpenSessionSummary(
            id=open_session.id,
            role=role,
            status=open_session.status,
            expires_at_utc=open_session.expires_at,
            attempts_remaining=max(0, MAX_SHORT_CODE_ATTEMPTS - open_session.failed_attempts),
        )

    return HomeResponse(
        server_now_utc=now,
        state="active",
        pair=HomePairSummary(
            id=pair.id,
            status=pair.status,
            created_at_utc=pair.created_at,
            ended_at_utc=pair.ended_at,
        ),
        partner=partner_summary,
        planned_meeting=planned_response,
        last_reunion_at_utc=last_reunion_at,
        days_since_last=days_since_last,
        reunion_today=reunion_today,
        is_meeting_overdue=is_meeting_overdue,
        open_reunion_session=open_session_summary,
    )
