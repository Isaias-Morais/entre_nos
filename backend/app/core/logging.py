"""Logger JSON estruturado para stdout com redação recursiva (`SECURITY.md` 5.6)."""

import json
import logging
import sys
import traceback
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

SERVICE_NAME = "entre-nos-api"
REDACTED_VALUE = "[REDACTED]"
LOGGER_NAME = "entre_nos"

SENSITIVE_KEY_MARKERS: tuple[str, ...] = (
    "password",
    "senha",
    "cookie",
    "set-cookie",
    "authorization",
    "csrf",
    "token",
    "secret",
    "hmac",
    "short_code",
    "qr",
    "email",
    "idempotency",
)

_ACCESS_FIELDS: tuple[str, ...] = (
    "request_id",
    "method",
    "route_template",
    "status_code",
    "duration_ms",
    "error_code",
    "event",
)


def _is_sensitive_key(key: Any) -> bool:
    key_lower = str(key).lower()
    return any(marker in key_lower for marker in SENSITIVE_KEY_MARKERS)


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return sanitize_dict(value)
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, tuple):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, set):
        return [_sanitize_value(item) for item in value]
    return value


def sanitize_dict(data: Mapping[str, Any]) -> dict[str, Any]:
    """Substitui recursivamente por `"[REDACTED]"` qualquer chave sensível."""
    sanitized: dict[str, Any] = {}
    for key, value in data.items():
        if _is_sensitive_key(key):
            sanitized[str(key)] = REDACTED_VALUE
        else:
            sanitized[str(key)] = _sanitize_value(value)
    return sanitized


class JsonLogFormatter(logging.Formatter):
    """Formata registros de log como linha JSON sanitizada."""

    def __init__(self, service: str = SERVICE_NAME) -> None:
        super().__init__()
        self._service = service

    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created, tz=UTC).isoformat().replace("+00:00", "Z")
        payload: dict[str, Any] = {
            "timestamp_utc": ts,
            "level": record.levelname,
            "service": self._service,
        }

        for field in _ACCESS_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value

        message = record.getMessage()
        if message and message != payload.get("event"):
            payload["message"] = message

        extra_context = getattr(record, "context", None)
        if isinstance(extra_context, Mapping):
            payload["context"] = sanitize_dict(extra_context)

        if record.exc_info:
            exc_type, exc_value, exc_tb = record.exc_info
            if exc_type is not None:
                payload["exception_type"] = exc_type.__name__
                # Não inclui locals de frames para evitar vazamento de variáveis sensíveis.
                payload["traceback"] = "".join(
                    traceback.format_exception(exc_type, exc_value, exc_tb)
                )

        return json.dumps(sanitize_dict(payload), ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configura o logger JSON da aplicação apontando exclusivamente para stdout."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    has_json_handler = any(
        isinstance(handler.formatter, JsonLogFormatter) for handler in logger.handlers
    )
    if not has_json_handler:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
    return logger


def get_logger(name: str | None = None) -> logging.Logger:
    """Retorna o logger estruturado configurado."""
    base_logger = logging.getLogger(LOGGER_NAME)
    if not base_logger.handlers:
        configure_logging()
    if name and name != LOGGER_NAME:
        return base_logger.getChild(name)
    return base_logger


def log_access(
    *,
    request_id: str,
    method: str,
    route_template: str,
    status_code: int,
    duration_ms: float,
    error_code: str | None = None,
) -> None:
    """Emite log JSON estruturado de acesso HTTP usando apenas `route_template`."""
    logger = get_logger()
    level = logging.ERROR if status_code >= 500 else logging.INFO
    logger.log(
        level,
        "http_request",
        extra={
            "event": "http_request",
            "request_id": request_id,
            "method": method,
            "route_template": route_template,
            "status_code": status_code,
            "duration_ms": round(duration_ms, 2),
            "error_code": error_code,
        },
    )
