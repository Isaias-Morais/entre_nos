"""Serviço de convites (24 h, uso único) e ciclo de vida do vínculo (`pairs`)."""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode
from app.core.idempotency import IdempotencyManager, canonical_request_hash
from app.core.security import generate_opaque_token, sha256_hex
from app.db.session import server_now
from app.modules.auth.models import User
from app.modules.pairs import repository
from app.modules.pairs.schemas import (
    AcceptInviteResponse,
    CreateInviteResponse,
    CurrentInviteResponse,
    EndPairResponse,
    InvitePreviewResponse,
    InviteSummary,
    PreviousPairItem,
    PreviousPairsResponse,
)

INVITE_TTL = timedelta(hours=24)
ANONYMIZED_PARTNER_LABEL = "Parceiro anterior"
_GENERIC_INVITE_ERROR = "Este link não é válido ou já expirou."
_INVITE_SHARES = [
    "Seu nome de exibição",
    "Seu fuso horário opcional (quando definido)",
    "Próxima data planejada e histórico de reencontros da dupla",
]

_idempotency = IdempotencyManager()


def _parse_iso_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def create_invite(
    db: Session,
    user: User,
    *,
    idempotency_key: str,
) -> CreateInviteResponse:
    """Gera convite único de 24 h sem persistir o token bruto em `idempotency_keys`."""
    settings = get_settings()
    request_hash = canonical_request_hash({"op": "invite.create", "user_id": str(user.id)})

    try:
        now = server_now(db)
        idem = _idempotency.begin(
            db,
            user_id=user.id,
            operation="invite.create",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            now_utc=now,
        )
        if idem.is_replay and idem.response_body is not None:
            return CreateInviteResponse(
                invite_id=UUID(str(idem.response_body["invite_id"])),
                invite_url=None,
                expires_at_utc=_parse_iso_datetime(str(idem.response_body["expires_at_utc"])),
                server_now_utc=now,
                token_already_issued=True,
            )

        if repository.get_active_pair_member(db, user.id) is not None:
            raise AppError(
                status_code=409,
                code=ErrorCode.ALREADY_PAIRED,
                message="Você já possui um vínculo ativo.",
            )

        existing_pending = repository.get_pending_invite_by_creator(
            db,
            user.id,
            for_update=True,
        )
        if existing_pending is not None:
            if existing_pending.expires_at <= now:
                existing_pending.status = "EXPIRED"
            else:
                existing_pending.status = "CANCELLED"
            existing_pending.resolved_at = now
            db.flush()

        raw_token = generate_opaque_token()
        token_hash = sha256_hex(raw_token)
        invite = repository.create_invite(
            db,
            creator_id=user.id,
            token_hash=token_hash,
            now_utc=now,
            expires_at=now + INVITE_TTL,
        )

        # Snapshot seguro: nunca grava `invite_url` nem `token`.
        safe_snapshot = {
            "invite_id": str(invite.id),
            "expires_at_utc": invite.expires_at.isoformat(),
            "token_already_issued": True,
        }
        _idempotency.complete(
            db,
            idem.record,
            response_status=201,
            response_body=safe_snapshot,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    invite_url = f"{settings.app_origin.rstrip('/')}/convite#{raw_token}"
    return CreateInviteResponse(
        invite_id=invite.id,
        invite_url=invite_url,
        expires_at_utc=invite.expires_at,
        server_now_utc=now,
        token_already_issued=False,
    )


def get_current_invite(db: Session, user: User) -> CurrentInviteResponse:
    """Retorna convite `PENDING` vigente do usuário (sem token)."""
    try:
        now = server_now(db)
        pending = repository.get_pending_invite_by_creator(db, user.id, for_update=True)
        if pending is not None and pending.expires_at <= now:
            pending.status = "EXPIRED"
            pending.resolved_at = now
            db.commit()
            pending = None
        else:
            db.commit()
    except Exception:
        db.rollback()
        raise

    summary = (
        InviteSummary(
            invite_id=pending.id,
            status=pending.status,
            created_at_utc=pending.created_at,
            expires_at_utc=pending.expires_at,
        )
        if pending is not None
        else None
    )
    return CurrentInviteResponse(invite=summary, server_now_utc=now)


def cancel_invite(db: Session, user: User, invite_id: UUID) -> None:
    """Cancela convite `PENDING` pertencente ao criador."""
    try:
        now = server_now(db)
        invite = repository.get_invite_by_id(db, invite_id, for_update=True)
        if invite is None:
            raise AppError(
                status_code=404,
                code=ErrorCode.NOT_FOUND,
                message="Convite não encontrado.",
            )
        if invite.creator_id != user.id:
            raise AppError(
                status_code=403,
                code=ErrorCode.FORBIDDEN,
                message="Você não tem permissão para cancelar este convite.",
            )
        if invite.status != "PENDING":
            raise AppError(
                status_code=409,
                code=ErrorCode.INVITE_INVALID_OR_EXPIRED,
                message="Este convite não está mais pendente.",
            )
        invite.status = "CANCELLED"
        invite.resolved_at = now
        db.commit()
    except Exception:
        db.rollback()
        raise


def preview_invite(db: Session, user: User, raw_token: str) -> InvitePreviewResponse:
    """Exibe prévia mínima de convite válido ou erro genérico único (CAS-04/CAS-06)."""
    cleaned = raw_token.strip()
    if not cleaned:
        raise AppError(
            status_code=404,
            code=ErrorCode.INVITE_INVALID_OR_EXPIRED,
            message=_GENERIC_INVITE_ERROR,
        )

    now = server_now(db)
    token_hash = sha256_hex(cleaned)
    invite = repository.get_invite_by_token_hash(db, token_hash)

    if (
        invite is None
        or invite.status != "PENDING"
        or invite.expires_at <= now
        or invite.creator_id is None
    ):
        raise AppError(
            status_code=404,
            code=ErrorCode.INVITE_INVALID_OR_EXPIRED,
            message=_GENERIC_INVITE_ERROR,
        )

    if invite.creator_id == user.id:
        raise AppError(
            status_code=409,
            code=ErrorCode.SELF_INVITE_NOT_ALLOWED,
            message="Este link foi criado pela sua conta.",
        )

    creator = repository.get_user_by_id(db, invite.creator_id)
    if creator is None:
        raise AppError(
            status_code=404,
            code=ErrorCode.INVITE_INVALID_OR_EXPIRED,
            message=_GENERIC_INVITE_ERROR,
        )

    return InvitePreviewResponse(
        inviter_display_name=creator.display_name,
        expires_at_utc=invite.expires_at,
        shares=list(_INVITE_SHARES),
        server_now_utc=now,
    )


def accept_invite(
    db: Session,
    user: User,
    *,
    raw_token: str,
    consent_accepted: bool,
    idempotency_key: str,
) -> AcceptInviteResponse:
    """Aceita convite atomicamente criando `Pair` + 2 `pair_members` (`slot` 1 e 2)."""
    if not consent_accepted:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="É necessário confirmar o consentimento para criar o vínculo.",
        )

    cleaned = raw_token.strip()
    token_hash = sha256_hex(cleaned) if cleaned else ""
    request_hash = canonical_request_hash(
        {"op": "invite.accept", "token_hash": token_hash, "consent_accepted": True}
    )

    try:
        now = server_now(db)
        idem = _idempotency.begin(
            db,
            user_id=user.id,
            operation="invite.accept",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            now_utc=now,
        )
        if idem.is_replay and idem.response_body is not None:
            return AcceptInviteResponse(**idem.response_body)

        if not cleaned:
            raise AppError(
                status_code=404,
                code=ErrorCode.INVITE_INVALID_OR_EXPIRED,
                message=_GENERIC_INVITE_ERROR,
            )

        invite = repository.get_invite_by_token_hash(db, token_hash, for_update=True)
        if (
            invite is None
            or invite.status != "PENDING"
            or invite.expires_at <= now
            or invite.creator_id is None
        ):
            raise AppError(
                status_code=404,
                code=ErrorCode.INVITE_INVALID_OR_EXPIRED,
                message=_GENERIC_INVITE_ERROR,
            )

        if invite.creator_id == user.id:
            raise AppError(
                status_code=409,
                code=ErrorCode.SELF_INVITE_NOT_ALLOWED,
                message="Este link foi criado pela sua conta.",
            )

        locked_users = repository.lock_users_by_ids(db, [invite.creator_id, user.id])
        users_by_id = {u.id: u for u in locked_users}
        creator = users_by_id.get(invite.creator_id)
        if creator is None or user.id not in users_by_id:
            raise AppError(
                status_code=404,
                code=ErrorCode.INVITE_INVALID_OR_EXPIRED,
                message=_GENERIC_INVITE_ERROR,
            )

        if (
            repository.get_active_pair_member(db, creator.id) is not None
            or repository.get_active_pair_member(db, user.id) is not None
        ):
            raise AppError(
                status_code=409,
                code=ErrorCode.ALREADY_PAIRED,
                message="Uma das contas já possui um vínculo ativo.",
            )

        pair = repository.create_pair_with_members(
            db,
            creator_id=creator.id,
            acceptor_id=user.id,
            now_utc=now,
        )
        invite.status = "ACCEPTED"
        invite.accepted_by_id = user.id
        invite.pair_id = pair.id
        invite.resolved_at = now
        db.flush()

        response = AcceptInviteResponse(
            pair_id=pair.id,
            status=pair.status,
            partner_display_name=creator.display_name,
            created_at_utc=pair.created_at,
            server_now_utc=now,
        )
        _idempotency.complete(
            db,
            idem.record,
            response_status=201,
            response_body=response.model_dump(mode="json"),
        )
        db.commit()
        return response
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status_code=409,
            code=ErrorCode.ALREADY_PAIRED,
            message="Uma das contas já possui um vínculo ativo.",
        ) from exc
    except Exception:
        db.rollback()
        raise


def list_previous_pairs(
    db: Session,
    user: User,
    *,
    page: int,
    limit: int,
) -> PreviousPairsResponse:
    """Lista vínculos anteriores (`ENDED` / `ANONYMIZED_PARTIAL`) em modo leitura."""
    now = server_now(db)
    offset = (page - 1) * limit
    rows, total = repository.list_previous_pairs(db, user.id, offset=offset, limit=limit)

    items: list[PreviousPairItem] = []
    for pair, partner_member, partner_user in rows:
        is_anonymized = (
            partner_member.membership_status == "ANONYMIZED"
            or partner_member.user_id is None
            or partner_user is None
        )
        partner_label = (
            ANONYMIZED_PARTNER_LABEL if is_anonymized else partner_user.display_name
        )
        items.append(
            PreviousPairItem(
                pair_id=pair.id,
                status=pair.status,
                partner_display_name=partner_label,
                is_partner_anonymized=is_anonymized,
                created_at_utc=pair.created_at,
                ended_at_utc=pair.ended_at,
                last_reunion_at_utc=pair.last_reunion_at,
            )
        )

    return PreviousPairsResponse(
        items=items,
        page=page,
        limit=limit,
        total=total,
        server_now_utc=now,
    )


def end_pair(
    db: Session,
    user: User,
    *,
    pair_id: UUID,
    confirm: bool,
    idempotency_key: str,
) -> EndPairResponse:
    """Encerra vínculo ativo, cancela sessão aberta (`PAIR_ENDED`) e limpa data futura."""
    if not confirm:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Confirme que deseja encerrar o vínculo.",
        )

    request_hash = canonical_request_hash(
        {"op": "pair.end", "pair_id": str(pair_id), "confirm": True}
    )
    try:
        now = server_now(db)
        idem = _idempotency.begin(
            db,
            user_id=user.id,
            operation="pair.end",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            now_utc=now,
        )
        if idem.is_replay and idem.response_body is not None:
            return EndPairResponse(**idem.response_body)

        pair = repository.get_pair_by_id(db, pair_id, for_update=True)
        if pair is None:
            raise AppError(
                status_code=404,
                code=ErrorCode.NOT_FOUND,
                message="Vínculo não encontrado.",
            )

        members = repository.get_pair_members(db, pair.id, for_update=True)
        if not any(m.user_id == user.id for m in members):
            raise AppError(
                status_code=403,
                code=ErrorCode.FORBIDDEN,
                message="Você não tem acesso a este vínculo.",
            )

        if pair.status != "ACTIVE":
            raise AppError(
                status_code=409,
                code=ErrorCode.PAIR_NOT_ACTIVE,
                message="Este vínculo já foi encerrado.",
            )

        repository.cancel_open_reunion_sessions(db, pair.id, now, "PAIR_ENDED")
        repository.clear_planned_meeting_on_end(db, pair.id, now)

        pair.status = "ENDED"
        pair.ended_at = now
        for member in members:
            if member.membership_status == "ACTIVE":
                member.membership_status = "ENDED"
                member.left_at = now
        db.flush()

        response = EndPairResponse(
            pair_id=pair.id,
            status=pair.status,
            ended_at_utc=now,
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
