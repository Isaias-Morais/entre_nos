"""Regras de negócio de inscrições push e envio efêmero de carinhos."""

from __future__ import annotations

import ipaddress
import json
import re
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import (
    get_active_pair_for_user,
    resolve_active_session,
    resolve_active_user,
)
from app.core.errors import AppError, ErrorCode
from app.core.rate_limit import (
    AFFECTION_SEND_IP_LIMIT,
    AFFECTION_SEND_USER_LIMIT,
    rate_limiter,
)
from app.core.security import constant_time_equals, sha256_hex
from app.db.session import SessionLocal, get_engine, server_now
from app.modules.affection import repository as repo
from app.modules.affection.schemas import (
    PushConfigResponse,
    PushPreferencesResponse,
    PushStatusResponse,
    PushSubscriptionRequest,
    PushSubscriptionResponse,
    SendAffectionResponse,
)
from app.modules.affection.sender import PushTarget, get_push_sender
from app.modules.auth.models import User

_ALLOWED_PUSH_HOST_EXACT = frozenset(
    {
        "fcm.googleapis.com",
        "android.googleapis.com",
        "updates.push.services.mozilla.com",
        "push.services.mozilla.com",
        "push.api.opera.com",
        "push.apple.com",
        "notify.windows.com",
    }
)
_ALLOWED_PUSH_HOST_SUFFIXES = (
    ".push.apple.com",
    ".notify.windows.com",
    ".push.services.mozilla.com",
)
_BASE64URL_RE = re.compile(r"^[A-Za-z0-9_-]+=*$")
_MAX_MESSAGE_LEN = 140
_DISCREET_BODY = "Você recebeu um carinho no Entre Nós. Abra para ler."


def validate_push_endpoint(raw_endpoint: str) -> str:
    """Valida endpoint HTTPS contra allowlist oficial de Web Push (anti-SSRF)."""
    endpoint = raw_endpoint.strip()
    if len(endpoint) < 12 or len(endpoint) > 1024:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Endereço de notificação inválido.",
        )

    parsed = urlsplit(endpoint)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="O endereço de notificação deve usar HTTPS válido.",
        )
    if parsed.port not in {None, 443}:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Porta de notificação não permitida.",
        )

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Host de notificação inválido.",
        )

    # Nunca aceita IP literal (bloqueia loopback, link-local e redes internas).
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Endereço IP não é permitido para notificações.",
        )

    allowed = hostname in _ALLOWED_PUSH_HOST_EXACT or any(
        hostname.endswith(suffix) for suffix in _ALLOWED_PUSH_HOST_SUFFIXES
    )
    if not allowed:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Serviço de notificação não suportado.",
        )
    return endpoint


def _validate_b64url_key(raw_value: str, *, field_label: str) -> str:
    cleaned = raw_value.strip()
    if not _BASE64URL_RE.match(cleaned):
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message=f"Chave {field_label} de notificação inválida.",
        )
    return cleaned


def normalize_affection_message(raw_message: str) -> str:
    """Normaliza texto curto e bloqueia caracteres de controle."""
    cleaned = raw_message.strip()
    if not cleaned or len(cleaned) > _MAX_MESSAGE_LEN:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message=f"Escreva uma mensagem entre 1 e {_MAX_MESSAGE_LEN} caracteres.",
        )
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Use apenas texto simples em uma linha.",
        )
    return cleaned


def get_push_config() -> PushConfigResponse:
    """Expõe apenas se o push está configurado e a chave VAPID pública."""
    settings = get_settings()
    if not settings.push_enabled:
        return PushConfigResponse(enabled=False, vapid_public_key=None)
    return PushConfigResponse(
        enabled=True,
        vapid_public_key=settings.vapid_public_key.strip(),
    )


def get_push_status(db: Session, user: User) -> PushStatusResponse:
    """Retorna contagem de aparelhos próprios e boolean de disponibilidade do par."""
    settings = get_settings()
    own_subs = repo.list_user_subscriptions(db, user.id)
    discreet_mode = own_subs[0].discreet_mode if own_subs else False

    partner_has_push = False
    try:
        pair = get_active_pair_for_user(db, user.id)
    except AppError:
        pair = None
    if pair is not None:
        partner_id = repo.get_active_partner_id(db, pair.id, user.id)
        if partner_id is not None:
            partner_has_push = repo.count_user_subscriptions(db, partner_id) > 0

    return PushStatusResponse(
        enabled=settings.push_enabled,
        current_user_devices=len(own_subs),
        partner_has_push=partner_has_push,
        discreet_mode=discreet_mode,
    )


def register_subscription(
    db: Session,
    user: User,
    payload: PushSubscriptionRequest,
) -> PushSubscriptionResponse:
    """Valida e registra/atualiza a inscrição push do aparelho."""
    endpoint = validate_push_endpoint(payload.endpoint)
    p256dh = _validate_b64url_key(payload.p256dh, field_label="p256dh")
    auth = _validate_b64url_key(payload.auth, field_label="auth")

    now = server_now(db)
    try:
        sub = repo.upsert_subscription(
            db,
            user_id=user.id,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            discreet_mode=payload.discreet_mode,
            now_utc=now,
        )
        device_count = repo.count_user_subscriptions(db, user.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return PushSubscriptionResponse(
        registered=True,
        discreet_mode=sub.discreet_mode,
        device_count=device_count,
        server_now_utc=now,
    )


def update_preferences(
    db: Session,
    user: User,
    *,
    discreet_mode: bool,
) -> PushPreferencesResponse:
    """Atualiza preferência de modo discreto em todos os aparelhos do usuário."""
    now = server_now(db)
    try:
        updated = repo.update_user_discreet_mode(
            db,
            user_id=user.id,
            discreet_mode=discreet_mode,
            now_utc=now,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return PushPreferencesResponse(
        discreet_mode=discreet_mode,
        device_count=updated,
        server_now_utc=now,
    )


def delete_subscription(
    db: Session,
    user: User,
    *,
    endpoint: str | None = None,
) -> None:
    """Remove inscrição push específica ou todas do usuário."""
    cleaned_endpoint = endpoint.strip() if endpoint else None
    try:
        repo.delete_user_subscriptions(db, user_id=user.id, endpoint=cleaned_endpoint)
        db.commit()
    except Exception:
        db.rollback()
        raise


def _authenticate_and_load_partner_targets(
    *,
    session_cookie: str | None,
    csrf_header: str | None,
    client_ip: str,
) -> tuple[str, list[PushTarget], str]:
    """Sessão curta de banco: valida sessão/CSRF/rate-limit/vínculo e lê alvos push."""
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
        rate_limiter.hit_or_raise(str(user.id), AFFECTION_SEND_USER_LIMIT)
        rate_limiter.hit_or_raise(client_ip, AFFECTION_SEND_IP_LIMIT)

        pair = get_active_pair_for_user(db, user.id)
        partner_id = repo.get_active_partner_id(db, pair.id, user.id)
        now = server_now(db)
        if partner_id is None:
            return user.display_name, [], now.isoformat()

        subs = repo.list_user_subscriptions(db, partner_id)
        targets = [
            PushTarget(
                id=sub.id,
                endpoint=sub.endpoint,
                p256dh=sub.p256dh,
                auth=sub.auth,
                discreet_mode=sub.discreet_mode,
            )
            for sub in subs
        ]
        return user.display_name, targets, now.isoformat()


def _prune_stale_targets(stale_ids: list[UUID]) -> int:
    if not stale_ids:
        return 0
    get_engine()
    with SessionLocal() as db:
        try:
            removed = repo.delete_subscriptions_by_ids(db, stale_ids)
            db.commit()
            return removed
        except Exception:
            db.rollback()
            raise


def send_affection(
    *,
    session_cookie: str | None,
    csrf_header: str | None,
    client_ip: str,
    raw_message: str,
) -> SendAffectionResponse:
    """Envia carinho efêmero via Web Push sem gravar o texto no banco e sem segurar pool."""
    settings = get_settings()
    if not settings.push_enabled:
        raise AppError(
            status_code=503,
            code=ErrorCode.SERVER_BUSY,
            message="As notificações push ainda não foram configuradas no servidor.",
        )

    message = normalize_affection_message(raw_message)

    sender_name, targets, sent_at_iso = _authenticate_and_load_partner_targets(
        session_cookie=session_cookie,
        csrf_header=csrf_header,
        client_ip=client_ip,
    )

    if not targets:
        return SendAffectionResponse(
            sent=False,
            partner_has_push=False,
            delivered_devices=0,
            stale_removed=0,
            server_now_utc=sent_at_iso,
        )

    # Envio HTTPS acontece 100% fora de qualquer conexão PostgreSQL.
    push_sender = get_push_sender()
    delivered = 0
    stale_ids: list[UUID] = []

    for target in targets:
        if target.discreet_mode:
            title = "Entre Nós"
            body = _DISCREET_BODY
        else:
            title = f"{sender_name} · Entre Nós"
            body = message

        payload_json = json.dumps(
            {
                "type": "affection",
                "title": title,
                "body": body,
                "url": "/",
                "note": {
                    "from": sender_name,
                    "text": message,
                    "sent_at_utc": sent_at_iso,
                },
            },
            ensure_ascii=False,
        )
        result = push_sender.send(target, payload_json)
        if result == "sent":
            delivered += 1
        elif result == "gone":
            stale_ids.append(target.id)

    stale_removed = _prune_stale_targets(stale_ids)

    return SendAffectionResponse(
        sent=delivered > 0,
        partner_has_push=True,
        delivered_devices=delivered,
        stale_removed=stale_removed,
        server_now_utc=sent_at_iso,
    )
