"""Protocolo desacoplado `PushSender` e adaptador Web Push (VAPID)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

from app.core.config import get_settings
from app.core.logging import get_logger

PushSendResult = Literal["sent", "gone", "failed"]

DEFAULT_PUSH_TTL_SECONDS = 86_400  # 24 h
DEFAULT_PUSH_TIMEOUT_SECONDS = 10


@dataclass(frozen=True, slots=True)
class PushTarget:
    """Snapshot imutável da inscrição usado fora da sessão de banco."""

    id: UUID
    endpoint: str
    p256dh: str
    auth: str
    discreet_mode: bool


class PushSender(Protocol):
    """Interface desacoplada para envio de notificações push (similar a ADR-016)."""

    def send(
        self,
        target: PushTarget,
        payload_json: str,
        *,
        ttl_seconds: int = DEFAULT_PUSH_TTL_SECONDS,
    ) -> PushSendResult:
        """Envia payload criptografado ao serviço push do dispositivo."""


class WebPushSender:
    """Implementação oficial via `pywebpush` (VAPID, sem SDK proprietário pago)."""

    def send(
        self,
        target: PushTarget,
        payload_json: str,
        *,
        ttl_seconds: int = DEFAULT_PUSH_TTL_SECONDS,
    ) -> PushSendResult:
        settings = get_settings()
        if not settings.push_enabled:
            return "failed"

        # Import tardio mantém exportação de OpenAPI e dev local enxutos.
        from pywebpush import WebPushException, webpush

        subscription_info = {
            "endpoint": target.endpoint,
            "keys": {
                "p256dh": target.p256dh,
                "auth": target.auth,
            },
        }
        vapid_claims = {"sub": settings.vapid_subject.strip()}

        try:
            webpush(
                subscription_info=subscription_info,
                data=payload_json,
                vapid_private_key=settings.vapid_private_key.strip(),
                vapid_claims=vapid_claims,
                ttl=ttl_seconds,
                timeout=DEFAULT_PUSH_TIMEOUT_SECONDS,
            )
            return "sent"
        except WebPushException as exc:
            response = getattr(exc, "response", None)
            status_code = getattr(response, "status_code", None)
            if status_code in {404, 410}:
                return "gone"
            get_logger().warning(
                "webpush_send_failed",
                extra={
                    "event": "webpush_send_failed",
                    "status_code": int(status_code) if isinstance(status_code, int) else 0,
                },
            )
            return "failed"
        except Exception as exc:
            get_logger().warning(
                "webpush_send_error",
                extra={
                    "event": "webpush_send_error",
                    "error_type": type(exc).__name__,
                },
            )
            return "failed"


_default_sender: PushSender = WebPushSender()
_sender_override: PushSender | None = None


def get_push_sender() -> PushSender:
    """Retorna o `PushSender` ativo (permite fake limpo em testes)."""
    return _sender_override if _sender_override is not None else _default_sender


def set_push_sender(sender: PushSender | None) -> None:
    """Substitui o `PushSender` em testes; passe `None` para restaurar o padrão."""
    global _sender_override
    _sender_override = sender
