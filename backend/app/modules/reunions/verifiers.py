"""Verificadores desacoplados de evidência de presença (ADR-016)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import (
    SHORT_CODE_ALPHABET,
    SHORT_CODE_LENGTH,
    compute_qr_token_hmac,
    compute_short_code_hmac,
    constant_time_equals,
    normalize_short_code,
)
from app.modules.reunions.models import ReunionQrToken, ReunionSession


class VerificationStatus(StrEnum):
    """Resultado canônico da verificação de evidência de presença."""

    VALID = "VALID"
    INVALID = "INVALID"
    EXPIRED = "EXPIRED"
    ALREADY_USED = "ALREADY_USED"


@dataclass(frozen=True, slots=True)
class VerificationOutcome:
    """Saída estruturada produzida por qualquer `PresenceEvidenceVerifier`."""

    status: VerificationStatus
    counts_as_failed_attempt: bool = False
    qr_token_id: UUID | None = None
    message: str = ""


class PresenceEvidenceVerifier(Protocol):
    """Contrato extensível de verificação de presença (Strategy / Protocol)."""

    evidence_type: str

    def verify(
        self,
        *,
        db: Session,
        session: ReunionSession,
        evidence_payload: str,
        server_now_utc: datetime,
        secret_key: str,
    ) -> VerificationOutcome:
        """Valida uma evidência contra uma sessão já bloqueada com `FOR UPDATE`."""


class QrTokenVerifier:
    """Valida QR Code dinâmico (20 s + 5 s de grace invisível, uso único)."""

    evidence_type = "qr_token"

    def verify(
        self,
        *,
        db: Session,
        session: ReunionSession,
        evidence_payload: str,
        server_now_utc: datetime,
        secret_key: str,
    ) -> VerificationOutcome:
        token = evidence_payload.strip()
        if not token:
            return VerificationOutcome(
                status=VerificationStatus.INVALID,
                counts_as_failed_attempt=False,
                message="QR Code inválido para esta sessão.",
            )

        token_hmac = compute_qr_token_hmac(secret_key, token)
        qr_stmt = (
            select(ReunionQrToken)
            .where(
                ReunionQrToken.reunion_session_id == session.id,
                ReunionQrToken.token_hmac == token_hmac,
            )
            .with_for_update()
        )
        qr = db.execute(qr_stmt).scalar_one_or_none()
        if qr is None:
            return VerificationOutcome(
                status=VerificationStatus.INVALID,
                counts_as_failed_attempt=False,
                message="QR Code inválido para esta sessão.",
            )

        if qr.consumed_at is not None:
            return VerificationOutcome(
                status=VerificationStatus.ALREADY_USED,
                counts_as_failed_attempt=False,
                message="Este QR Code já foi utilizado.",
            )

        max_seq_stmt = select(func.max(ReunionQrToken.sequence_no)).where(
            ReunionQrToken.reunion_session_id == session.id
        )
        max_seq = db.execute(max_seq_stmt).scalar_one_or_none()

        # Token atual dentro da janela visual (20 s) é sempre aceito.
        if server_now_utc <= qr.expires_at:
            return VerificationOutcome(
                status=VerificationStatus.VALID,
                counts_as_failed_attempt=False,
                qr_token_id=qr.id,
            )

        # Grace invisível de 5 s apenas para o token atual (antes do próximo poll)
        # ou para o imediatamente anterior (sequence_no == max_seq - 1).
        if (
            max_seq is not None
            and qr.sequence_no >= max_seq - 1
            and server_now_utc <= qr.grace_until
        ):
            return VerificationOutcome(
                status=VerificationStatus.VALID,
                counts_as_failed_attempt=False,
                qr_token_id=qr.id,
            )

        return VerificationOutcome(
            status=VerificationStatus.EXPIRED,
            counts_as_failed_attempt=False,
            message="Este QR Code expirou. Aponte a câmera para o código atualizado.",
        )


class ShortCodeVerifier:
    """Valida código curto de 8 caracteres sem ambíguos via HMAC-SHA256."""

    evidence_type = "short_code"

    def verify(
        self,
        *,
        db: Session,  # noqa: ARG002
        session: ReunionSession,
        evidence_payload: str,
        server_now_utc: datetime,  # noqa: ARG002
        secret_key: str,
    ) -> VerificationOutcome:
        del db, server_now_utc
        normalized = normalize_short_code(evidence_payload)
        if len(normalized) != SHORT_CODE_LENGTH or any(
            ch not in SHORT_CODE_ALPHABET for ch in normalized
        ):
            return VerificationOutcome(
                status=VerificationStatus.INVALID,
                counts_as_failed_attempt=True,
                message="Código incorreto. Verifique os 8 caracteres e tente novamente.",
            )

        candidate_hmac = compute_short_code_hmac(
            secret_key,
            session.pair_id,
            session.id,
            normalized,
        )
        if constant_time_equals(candidate_hmac, session.short_code_hmac):
            return VerificationOutcome(
                status=VerificationStatus.VALID,
                counts_as_failed_attempt=False,
            )

        return VerificationOutcome(
            status=VerificationStatus.INVALID,
            counts_as_failed_attempt=True,
            message="Código incorreto. Verifique os 8 caracteres e tente novamente.",
        )


DEFAULT_VERIFIERS: dict[str, PresenceEvidenceVerifier] = {
    QrTokenVerifier.evidence_type: QrTokenVerifier(),
    ShortCodeVerifier.evidence_type: ShortCodeVerifier(),
}
