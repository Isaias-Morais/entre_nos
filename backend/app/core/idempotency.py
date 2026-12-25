"""Gerenciador de idempotência (48 h) com `request_hash` e sanitização de resposta."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCode
from app.core.security import constant_time_equals, sha256_hex
from app.db.session import server_now

if TYPE_CHECKING:
    from app.db.idempotency_model import IdempotencyKey

IDEMPOTENCY_TTL = timedelta(hours=48)
MAX_IDEMPOTENCY_KEY_LENGTH = 128

FORBIDDEN_RESPONSE_KEYS: frozenset[str] = frozenset(
    {
        "invite_url",
        "qr_payload",
        "short_code",
        "token",
        "csrf_token",
    }
)


def validate_idempotency_key(raw_key: str | None) -> str:
    """Valida presença e tamanho do cabeçalho `Idempotency-Key`."""
    if not isinstance(raw_key, str):
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Cabeçalho Idempotency-Key é obrigatório para esta operação.",
        )
    cleaned = raw_key.strip()
    if not cleaned or len(cleaned) > MAX_IDEMPOTENCY_KEY_LENGTH:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message=(
                f"Cabeçalho Idempotency-Key deve ter entre 1 e {MAX_IDEMPOTENCY_KEY_LENGTH} "
                "caracteres."
            ),
        )
    return cleaned


def canonical_request_hash(payload: Any) -> str:
    """Calcula SHA-256 determinístico do payload canônico."""
    normalized: Any = payload
    if hasattr(payload, "model_dump"):
        normalized = payload.model_dump(mode="json")
    canonical = json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return sha256_hex(canonical)


def sanitize_idempotency_body(body: Any) -> Any:
    """Remove recursivamente segredos proibidos de `idempotency_keys.response_body`."""
    if isinstance(body, Mapping):
        sanitized: dict[str, Any] = {}
        for key, value in body.items():
            if str(key).lower() in FORBIDDEN_RESPONSE_KEYS:
                continue
            sanitized[str(key)] = sanitize_idempotency_body(value)
        return sanitized
    if isinstance(body, list):
        return [sanitize_idempotency_body(item) for item in body]
    if isinstance(body, tuple):
        return [sanitize_idempotency_body(item) for item in body]
    return body


@dataclass(slots=True)
class IdempotencyResult:
    """Resultado de verificação prévia de `Idempotency-Key`."""

    is_replay: bool
    response_status: int | None
    response_body: dict[str, Any] | None
    record: Any


class IdempotencyManager:
    """Coordena gravação, replay seguro e conflito `409` sem fazer `commit()`."""

    def __init__(self, ttl: timedelta = IDEMPOTENCY_TTL) -> None:
        self._ttl = ttl

    def _get_existing(
        self,
        db: Session,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
    ) -> "IdempotencyKey | None":
        from app.db.idempotency_model import IdempotencyKey

        stmt = (
            select(IdempotencyKey)
            .where(
                IdempotencyKey.user_id == user_id,
                IdempotencyKey.operation == operation,
                IdempotencyKey.idempotency_key == idempotency_key,
            )
            .with_for_update()
        )
        return db.execute(stmt).scalar_one_or_none()

    def _handle_existing(
        self,
        existing: "IdempotencyKey",
        *,
        request_hash: str,
    ) -> IdempotencyResult:
        if not constant_time_equals(existing.request_hash, request_hash):
            raise AppError(
                status_code=409,
                code=ErrorCode.IDEMPOTENCY_CONFLICT,
                message="Esta chave de idempotência já foi usada com dados diferentes.",
            )
        if existing.response_status is not None:
            body = existing.response_body if isinstance(existing.response_body, dict) else None
            return IdempotencyResult(
                is_replay=True,
                response_status=int(existing.response_status),
                response_body=body,
                record=existing,
            )
        raise AppError(
            status_code=409,
            code=ErrorCode.IDEMPOTENCY_CONFLICT,
            message="Uma operação com esta chave de idempotência já está em andamento.",
        )

    def begin(
        self,
        db: Session,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        request_hash: str,
        now_utc: datetime | None = None,
    ) -> IdempotencyResult:
        """Verifica chave existente ou reserva nova linha (expiração 48 h via `NOW()`)."""
        from app.db.idempotency_model import IdempotencyKey

        validated_key = validate_idempotency_key(idempotency_key)
        now = now_utc if now_utc is not None else server_now(db)

        existing = self._get_existing(
            db,
            user_id=user_id,
            operation=operation,
            idempotency_key=validated_key,
        )
        if existing is not None:
            if existing.expires_at > now:
                return self._handle_existing(existing, request_hash=request_hash)
            db.delete(existing)
            db.flush()

        record = IdempotencyKey(
            user_id=user_id,
            operation=operation,
            idempotency_key=validated_key,
            request_hash=request_hash,
            response_status=None,
            response_body=None,
            created_at=now,
            expires_at=now + self._ttl,
        )
        try:
            with db.begin_nested():
                db.add(record)
                db.flush()
        except IntegrityError:
            raced = self._get_existing(
                db,
                user_id=user_id,
                operation=operation,
                idempotency_key=validated_key,
            )
            if raced is not None:
                return self._handle_existing(raced, request_hash=request_hash)
            raise

        return IdempotencyResult(
            is_replay=False,
            response_status=None,
            response_body=None,
            record=record,
        )

    def complete(
        self,
        db: Session,
        record: Any,
        *,
        response_status: int,
        response_body: Mapping[str, Any] | None = None,
    ) -> None:
        """Persiste snapshot sanitizado usando apenas `flush()` (service controla `commit`)."""
        record.response_status = int(response_status)
        record.response_body = (
            sanitize_idempotency_body(response_body) if response_body is not None else None
        )
        db.flush()
