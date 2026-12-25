"""Serviço transacional de sessões de reencontro e histórico (`MVP-08`)."""

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode
from app.core.idempotency import (
    IdempotencyManager,
    canonical_request_hash,
    sanitize_idempotency_body,
)
from app.core.security import (
    compute_qr_token_hmac,
    compute_short_code_hmac,
    generate_opaque_token,
    generate_short_code,
)
from app.db.session import server_now
from app.modules.reunions import repository as repo
from app.modules.reunions.models import ReunionSession
from app.modules.reunions.schemas import (
    ReunionCancelResponse,
    ReunionConfirmRequest,
    ReunionConfirmResponse,
    ReunionItemResponse,
    ReunionListResponse,
    ReunionSessionStartResponse,
    ReunionSessionStatusResponse,
)
from app.modules.reunions.verifiers import (
    DEFAULT_VERIFIERS,
    PresenceEvidenceVerifier,
    VerificationStatus,
)

SESSION_TTL = timedelta(minutes=3)
QR_ROTATION_TTL = timedelta(seconds=20)
QR_GRACE_DURATION = timedelta(seconds=5)
MAX_SHORT_CODE_ATTEMPTS = 5
PLANNED_WINDOW = timedelta(hours=48)

idempotency_manager = IdempotencyManager()


def _expire_if_needed(db: Session, session: ReunionSession, now: datetime) -> bool:
    """Expira sessão aberta caso o TTL do servidor tenha sido atingido."""
    if session.status == "CHALLENGE_OPEN" and now >= session.expires_at:
        session.status = "EXPIRED"
        session.close_reason = "TTL_EXPIRED"
        session.closed_at = now
        repo.delete_qr_tokens_for_session(db, session.id)
        db.flush()
        return True
    return False


def _role_for(session: ReunionSession, user_id: UUID) -> Literal["initiator", "responder"]:
    return "initiator" if session.initiator_id == user_id else "responder"


def _attempts_remaining(session: ReunionSession) -> int:
    return max(0, MAX_SHORT_CODE_ATTEMPTS - int(session.failed_attempts))


def _build_already_open_response(
    session: ReunionSession,
    user_id: UUID,
    now: datetime,
) -> ReunionSessionStartResponse:
    """Monta resposta segura para sessão já aberta (nunca expõe QR nem código curto)."""
    return ReunionSessionStartResponse(
        session_id=session.id,
        pair_id=session.pair_id,
        status=session.status,
        role=_role_for(session, user_id),
        expires_at_utc=session.expires_at,
        qr_payload=None,
        qr_visual_expires_at_utc=None,
        short_code=None,
        attempts_remaining=_attempts_remaining(session),
        server_now_utc=now,
        already_open=True,
    )


def start_session(
    db: Session,
    *,
    user_id: UUID,
    idempotency_key: str,
) -> tuple[int, ReunionSessionStartResponse]:
    """Abre uma nova sessão `CHALLENGE_OPEN` (201) ou retorna a já aberta (200)."""
    now = server_now(db)
    req_hash = canonical_request_hash({"operation": "reunion.start"})
    idem = idempotency_manager.begin(
        db,
        user_id=user_id,
        operation="reunion.start",
        idempotency_key=idempotency_key,
        request_hash=req_hash,
        now_utc=now,
    )
    if idem.is_replay and idem.response_status is not None and idem.response_body is not None:
        return idem.response_status, ReunionSessionStartResponse.model_validate(idem.response_body)

    pair = repo.get_active_pair_for_user(db, user_id, for_update=True)
    if pair is None:
        db.rollback()
        raise AppError(
            status_code=409,
            code=ErrorCode.PAIR_NOT_ACTIVE,
            message="Você precisa de um vínculo ativo para registrar um reencontro.",
        )

    existing = repo.get_open_session_for_pair(db, pair.id, for_update=True)
    if existing is not None and not _expire_if_needed(db, existing, now):
        response = _build_already_open_response(existing, user_id, now)
        idempotency_manager.complete(
            db,
            idem.record,
            response_status=200,
            response_body=sanitize_idempotency_body(response.model_dump(mode="json")),
        )
        db.commit()
        return 200, response

    secret = get_settings().secret_key
    session_id = uuid4()
    short_code = generate_short_code()
    short_code_hmac = compute_short_code_hmac(secret, pair.id, session_id, short_code)
    expires_at = now + SESSION_TTL

    session = repo.create_session(
        db,
        session_id=session_id,
        pair_id=pair.id,
        initiator_id=user_id,
        short_code_hmac=short_code_hmac,
        created_at=now,
        expires_at=expires_at,
    )

    qr_raw = generate_opaque_token()
    qr_expires = min(now + QR_ROTATION_TTL, expires_at)
    repo.create_qr_token(
        db,
        session_id=session.id,
        sequence_no=1,
        token_hmac=compute_qr_token_hmac(secret, qr_raw),
        created_at=now,
        expires_at=qr_expires,
        grace_until=qr_expires + QR_GRACE_DURATION,
    )

    response = ReunionSessionStartResponse(
        session_id=session.id,
        pair_id=session.pair_id,
        status=session.status,
        role="initiator",
        expires_at_utc=session.expires_at,
        qr_payload=qr_raw,
        qr_visual_expires_at_utc=qr_expires,
        short_code=short_code,
        attempts_remaining=MAX_SHORT_CODE_ATTEMPTS,
        server_now_utc=now,
        already_open=False,
    )

    # Sanitização dupla: qr_payload e short_code nunca são gravados em idempotency_keys.
    idempotency_manager.complete(
        db,
        idem.record,
        response_status=201,
        response_body=sanitize_idempotency_body(response.model_dump(mode="json")),
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raced = repo.get_open_session_for_pair(db, pair.id)
        if raced is not None:
            return 200, _build_already_open_response(raced, user_id, server_now(db))
        raise AppError(
            status_code=409,
            code=ErrorCode.SESSION_ALREADY_OPEN,
            message="Já existe uma sessão de reencontro aberta para este vínculo.",
        ) from exc

    return 201, response


def get_session_status(
    db: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> ReunionSessionStatusResponse:
    """Retorna estado atual da sessão e rotaciona QR somente para o iniciador."""
    session = repo.get_session_by_id(db, session_id, for_update=True)
    if session is None:
        raise AppError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message="Sessão de reencontro não encontrada.",
        )

    if not repo.user_is_member_of_pair(db, session.pair_id, user_id):
        raise AppError(
            status_code=403,
            code=ErrorCode.FORBIDDEN,
            message="Você não tem permissão para acessar esta sessão.",
        )

    now = server_now(db)
    role = _role_for(session, user_id)
    dirty = _expire_if_needed(db, session, now)

    qr_payload: str | None = None
    qr_visual_expires_at_utc: datetime | None = None

    if session.status == "CHALLENGE_OPEN" and role == "initiator":
        latest_qr = repo.get_latest_qr_token(db, session.id, for_update=True)
        if latest_qr is None or now >= latest_qr.expires_at:
            next_seq = (latest_qr.sequence_no + 1) if latest_qr is not None else 1
            qr_raw = generate_opaque_token()
            new_expires = min(now + QR_ROTATION_TTL, session.expires_at)
            repo.create_qr_token(
                db,
                session_id=session.id,
                sequence_no=next_seq,
                token_hmac=compute_qr_token_hmac(get_settings().secret_key, qr_raw),
                created_at=now,
                expires_at=new_expires,
                grace_until=new_expires + QR_GRACE_DURATION,
            )
            qr_payload = qr_raw
            qr_visual_expires_at_utc = new_expires
            dirty = True
        else:
            qr_visual_expires_at_utc = latest_qr.expires_at

    if dirty:
        db.commit()

    return ReunionSessionStatusResponse(
        session_id=session.id,
        pair_id=session.pair_id,
        status=session.status,
        close_reason=session.close_reason,
        role=role,
        expires_at_utc=session.expires_at,
        closed_at_utc=session.closed_at,
        qr_payload=qr_payload,
        qr_visual_expires_at_utc=qr_visual_expires_at_utc,
        attempts_remaining=_attempts_remaining(session),
        server_now_utc=now,
    )


def confirm_session(
    db: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    body: ReunionConfirmRequest,
    idempotency_key: str,
    verifiers: Mapping[str, PresenceEvidenceVerifier] | None = None,
) -> ReunionConfirmResponse:
    """Confirma bilateralmente o reencontro em transação ACID única."""
    verifier_map = verifiers if verifiers is not None else DEFAULT_VERIFIERS
    now = server_now(db)
    req_hash = canonical_request_hash(
        {
            "session_id": str(session_id),
            "evidence_type": body.evidence_type,
            "payload": body.payload,
        }
    )
    idem = idempotency_manager.begin(
        db,
        user_id=user_id,
        operation="reunion.confirm",
        idempotency_key=idempotency_key,
        request_hash=req_hash,
        now_utc=now,
    )
    if idem.is_replay and idem.response_status is not None and idem.response_body is not None:
        return ReunionConfirmResponse.model_validate(idem.response_body)

    session = repo.get_session_by_id(db, session_id, for_update=True)
    if session is None:
        db.rollback()
        raise AppError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message="Sessão de reencontro não encontrada.",
        )

    if not repo.user_is_member_of_pair(db, session.pair_id, user_id):
        db.rollback()
        raise AppError(
            status_code=403,
            code=ErrorCode.FORBIDDEN,
            message="Você não tem permissão para confirmar esta sessão.",
        )

    pair = repo.get_pair_by_id(db, session.pair_id, for_update=True)
    if pair is None or pair.status != "ACTIVE":
        db.rollback()
        raise AppError(
            status_code=409,
            code=ErrorCode.PAIR_NOT_ACTIVE,
            message="Este vínculo não está mais ativo.",
        )

    if session.status == "EXPIRED":
        db.rollback()
        raise AppError(
            status_code=410,
            code=ErrorCode.SESSION_EXPIRED,
            message="O tempo desta sessão de reencontro expirou.",
        )

    if session.status == "CANCELLED" and session.close_reason == "MAX_ATTEMPTS":
        db.rollback()
        raise AppError(
            status_code=409,
            code=ErrorCode.SESSION_LOCKED_MAX_ATTEMPTS,
            message="Sessão encerrada após 5 tentativas incorretas. Inicie um novo reencontro.",
            details={"attempts_remaining": 0},
        )

    if session.status != "CHALLENGE_OPEN":
        db.rollback()
        raise AppError(
            status_code=409,
            code=ErrorCode.SESSION_NOT_OPEN,
            message="Esta sessão de reencontro já foi encerrada.",
        )

    if _expire_if_needed(db, session, now):
        # Remove chave incompleta antes de commitar expiração para não travar retry.
        db.delete(idem.record)
        db.commit()
        raise AppError(
            status_code=410,
            code=ErrorCode.SESSION_EXPIRED,
            message="O tempo desta sessão de reencontro expirou.",
        )

    if session.initiator_id == user_id:
        db.rollback()
        raise AppError(
            status_code=403,
            code=ErrorCode.SELF_CONFIRM_NOT_ALLOWED,
            message="Quem iniciou o reencontro não pode confirmar a própria sessão.",
        )

    verifier = verifier_map.get(body.evidence_type)
    if verifier is None:
        db.rollback()
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Método de confirmação não suportado.",
        )

    outcome = verifier.verify(
        db=db,
        session=session,
        evidence_payload=body.payload,
        server_now_utc=now,
        secret_key=get_settings().secret_key,
    )

    if outcome.status != VerificationStatus.VALID:
        if outcome.counts_as_failed_attempt:
            # Remove linha pendente de idempotência para permitir nova tentativa com a mesma chave.
            db.delete(idem.record)
            session.failed_attempts = min(
                MAX_SHORT_CODE_ATTEMPTS,
                int(session.failed_attempts) + 1,
            )
            remaining = _attempts_remaining(session)
            if session.failed_attempts >= MAX_SHORT_CODE_ATTEMPTS:
                session.status = "CANCELLED"
                session.close_reason = "MAX_ATTEMPTS"
                session.closed_at = now
                repo.delete_qr_tokens_for_session(db, session.id)
                db.commit()
                raise AppError(
                    status_code=409,
                    code=ErrorCode.SESSION_LOCKED_MAX_ATTEMPTS,
                    message=(
                        "Sessão encerrada após 5 tentativas incorretas. "
                        "Inicie um novo reencontro."
                    ),
                    details={"attempts_remaining": 0},
                )
            db.commit()
            raise AppError(
                status_code=400,
                code=ErrorCode.INVALID_EVIDENCE,
                message=outcome.message or "Código incorreto.",
                details={"attempts_remaining": remaining},
            )

        remaining = _attempts_remaining(session)
        db.rollback()
        raise AppError(
            status_code=400,
            code=ErrorCode.INVALID_EVIDENCE,
            message=outcome.message or "Evidência inválida.",
            details={"attempts_remaining": remaining},
        )

    if outcome.qr_token_id is not None:
        qr = repo.get_qr_token_by_id(db, outcome.qr_token_id, for_update=True)
        if qr is not None:
            qr.consumed_at = now

    session.confirmer_id = user_id
    session.status = "BOTH_CONFIRMED"
    session.close_reason = "CONFIRMED"
    session.closed_at = now

    meeting = repo.get_planned_meeting_for_update(db, pair.id)
    if (
        meeting is not None
        and meeting.scheduled_for is not None
        and (meeting.scheduled_for - now) <= PLANNED_WINDOW
    ):
        origin_type: Literal["PLANNED", "SURPRISE"] = "PLANNED"
        planned_for_snapshot: datetime | None = meeting.scheduled_for
        planned_tz_snapshot: str | None = meeting.timezone_iana
        meeting.scheduled_for = None
        meeting.timezone_iana = None
        meeting.version = int(meeting.version) + 1
        meeting.updated_by_user_id = None
        meeting.updated_at = now
        next_meeting_cleared = True
        preserved_next_meeting_at_utc: datetime | None = None
    else:
        origin_type = "SURPRISE"
        planned_for_snapshot = None
        planned_tz_snapshot = None
        next_meeting_cleared = False
        preserved_next_meeting_at_utc = (
            meeting.scheduled_for if meeting is not None and meeting.scheduled_for else None
        )

    reunion = repo.create_reunion(
        db,
        pair_id=pair.id,
        session_id=session.id,
        confirmed_at=now,
        origin_type=origin_type,
        planned_for_snapshot=planned_for_snapshot,
        planned_tz_snapshot=planned_tz_snapshot,
    )
    pair.last_reunion_at = now
    repo.delete_qr_tokens_for_session(db, session.id)

    response = ReunionConfirmResponse(
        session_id=session.id,
        status=session.status,
        reunion_id=reunion.id,
        confirmed_at_utc=now,
        origin_type=origin_type,
        next_meeting_cleared=next_meeting_cleared,
        preserved_next_meeting_at_utc=preserved_next_meeting_at_utc,
        server_now_utc=now,
    )

    idempotency_manager.complete(
        db,
        idem.record,
        response_status=200,
        response_body=response.model_dump(mode="json"),
    )
    db.commit()
    return response


def cancel_session(
    db: Session,
    *,
    user_id: UUID,
    session_id: UUID,
) -> ReunionCancelResponse:
    """Cancela sessão aberta em 1 toque e remove seus tokens QR efêmeros."""
    session = repo.get_session_by_id(db, session_id, for_update=True)
    if session is None:
        raise AppError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message="Sessão de reencontro não encontrada.",
        )

    if not repo.user_is_member_of_pair(db, session.pair_id, user_id):
        raise AppError(
            status_code=403,
            code=ErrorCode.FORBIDDEN,
            message="Você não tem permissão para cancelar esta sessão.",
        )

    now = server_now(db)
    if _expire_if_needed(db, session, now):
        db.commit()
        raise AppError(
            status_code=410,
            code=ErrorCode.SESSION_EXPIRED,
            message="O tempo desta sessão de reencontro já expirou.",
        )

    if session.status != "CHALLENGE_OPEN":
        raise AppError(
            status_code=409,
            code=ErrorCode.SESSION_NOT_OPEN,
            message="Esta sessão de reencontro já foi encerrada.",
        )

    session.status = "CANCELLED"
    session.close_reason = "USER_CANCELLED"
    session.closed_at = now
    repo.delete_qr_tokens_for_session(db, session.id)
    db.commit()

    return ReunionCancelResponse(
        session_id=session.id,
        status=session.status,
        close_reason=session.close_reason,
        closed_at_utc=session.closed_at,
        server_now_utc=now,
    )


def list_pair_reunions(
    db: Session,
    *,
    user_id: UUID,
    pair_id: UUID,
    page: int = 1,
    limit: int = 20,
) -> ReunionListResponse:
    """Lista o histórico append-only de reencontros do vínculo (anti-IDOR)."""
    pair = repo.get_pair_by_id(db, pair_id)
    if pair is None:
        raise AppError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message="Vínculo não encontrado.",
        )

    if not repo.user_is_member_of_pair(db, pair_id, user_id):
        raise AppError(
            status_code=403,
            code=ErrorCode.FORBIDDEN,
            message="Você não tem permissão para ver o histórico deste vínculo.",
        )

    safe_page = max(1, page)
    safe_limit = min(100, max(1, limit))
    offset = (safe_page - 1) * safe_limit

    rows, total = repo.list_reunions(db, pair_id, limit=safe_limit, offset=offset)
    items = [
        ReunionItemResponse(
            reunion_id=row.id,
            confirmed_at_utc=row.confirmed_at,
            origin_type="PLANNED" if row.origin_type == "PLANNED" else "SURPRISE",
            planned_for_snapshot_utc=row.planned_for_snapshot,
            planned_tz_snapshot=row.planned_tz_snapshot,
        )
        for row in rows
    ]
    return ReunionListResponse(
        pair_id=pair_id,
        items=items,
        page=safe_page,
        limit=safe_limit,
        total=total,
        has_more=(offset + len(items)) < total,
        server_now_utc=server_now(db),
    )
