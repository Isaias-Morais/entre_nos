"""Envelope único de erro JSON e os 23 códigos canônicos (`API.md` seção 2)."""

import os
from enum import StrEnum
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import get_settings
from app.core.logging import get_logger

REQUEST_ID_HEADER = "X-Request-ID"

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data: blob:; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "worker-src 'self'; "
    "manifest-src 'self'; "
    "media-src 'self' blob:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)
PERMISSIONS_POLICY = (
    "camera=(self), geolocation=(), microphone=(), payment=(), usb=(), bluetooth=()"
)
HSTS_VALUE = "max-age=31536000; includeSubDomains"


def _is_production_mode() -> bool:
    try:
        return get_settings().env == "production"
    except ValidationError:
        return os.getenv("ENV", "development") == "production"


def build_security_headers(
    *,
    is_production: bool,
    cache_control: str | None = None,
) -> dict[str, str]:
    """Monta os headers de segurança obrigatórios (`ARQ-02`)."""
    headers: dict[str, str] = {
        "Content-Security-Policy": CONTENT_SECURITY_POLICY,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": PERMISSIONS_POLICY,
        "X-Frame-Options": "DENY",
    }
    if is_production:
        headers["Strict-Transport-Security"] = HSTS_VALUE
    if cache_control is not None:
        headers["Cache-Control"] = cache_control
    return headers


class ErrorCode(StrEnum):
    """Catálogo exato dos 23 códigos de erro canônicos da API."""

    UNAUTHENTICATED = "UNAUTHENTICATED"
    CSRF_INVALID = "CSRF_INVALID"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    RATE_LIMITED = "RATE_LIMITED"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    REGISTRATION_FAILED = "REGISTRATION_FAILED"
    INVITE_INVALID_OR_EXPIRED = "INVITE_INVALID_OR_EXPIRED"
    SELF_INVITE_NOT_ALLOWED = "SELF_INVITE_NOT_ALLOWED"
    ALREADY_PAIRED = "ALREADY_PAIRED"
    PAIR_NOT_ACTIVE = "PAIR_NOT_ACTIVE"
    MEETING_VERSION_CONFLICT = "MEETING_VERSION_CONFLICT"
    SESSION_ALREADY_OPEN = "SESSION_ALREADY_OPEN"
    SESSION_NOT_OPEN = "SESSION_NOT_OPEN"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    SESSION_LOCKED_MAX_ATTEMPTS = "SESSION_LOCKED_MAX_ATTEMPTS"
    SELF_CONFIRM_NOT_ALLOWED = "SELF_CONFIRM_NOT_ALLOWED"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"
    REAUTHENTICATION_FAILED = "REAUTHENTICATION_FAILED"
    SERVER_BUSY = "SERVER_BUSY"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    """Exceção de domínio/HTTP convertida no envelope JSON padrão."""

    def __init__(
        self,
        status_code: int,
        code: ErrorCode | str,
        message: str,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = ErrorCode(code) if isinstance(code, str) and code in ErrorCode else str(code)
        self.message = message
        self.details = details
        self.headers = dict(headers) if headers else None


def get_request_id(request: Request) -> str:
    """Recupera o `request_id` do estado da requisição ou gera um novo UUIDv4."""
    existing = getattr(request.state, "request_id", None)
    if isinstance(existing, str) and existing:
        return existing
    generated = str(uuid4())
    request.state.request_id = generated
    return generated


def build_error_payload(
    code: ErrorCode | str,
    message: str,
    request_id: str,
    details: Any = None,
) -> dict[str, Any]:
    """Monta o payload canônico `{"error": {"code", "message", "request_id", "details"?}}`."""
    error_obj: dict[str, Any] = {
        "code": str(code),
        "message": message,
        "request_id": request_id,
    }
    if details is not None:
        error_obj["details"] = details
    return {"error": error_obj}


def build_error_response(
    request: Request,
    status_code: int,
    code: ErrorCode | str,
    message: str,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Constrói `JSONResponse` padronizada com `X-Request-ID` e `error_code` no estado."""
    request_id = get_request_id(request)
    request.state.error_code = str(code)
    response_headers = dict(headers) if headers else {}
    response_headers[REQUEST_ID_HEADER] = request_id
    return JSONResponse(
        status_code=status_code,
        content=build_error_payload(code, message, request_id, details=details),
        headers=response_headers,
    )


def _map_http_status_to_error(status_code: int) -> tuple[ErrorCode, str]:
    if status_code == 401:
        return ErrorCode.UNAUTHENTICATED, "Sua sessão expirou ou é necessária autenticação."
    if status_code == 403:
        return ErrorCode.FORBIDDEN, "Você não tem permissão para realizar esta ação."
    if status_code == 404:
        return ErrorCode.NOT_FOUND, "Recurso não encontrado."
    if status_code == 405:
        return ErrorCode.VALIDATION_ERROR, "Método não permitido para este endereço."
    if status_code == 413:
        return ErrorCode.VALIDATION_ERROR, "Os dados enviados excedem o tamanho permitido."
    if status_code == 422:
        return ErrorCode.VALIDATION_ERROR, "Os dados enviados são inválidos."
    if status_code == 429:
        return ErrorCode.RATE_LIMITED, "Muitas requisições. Aguarde um instante e tente novamente."
    if status_code == 503:
        return ErrorCode.SERVER_BUSY, "Serviço temporariamente indisponível. Tente novamente."
    if status_code >= 500:
        return ErrorCode.INTERNAL_ERROR, "Ocorreu um erro interno. Tente novamente em instantes."
    return ErrorCode.VALIDATION_ERROR, "Não foi possível processar a requisição."


def _sanitize_validation_errors(errors: list[Any]) -> list[dict[str, str]]:
    """Extrai apenas campo, tipo e mensagem sem incluir o valor digitado pelo usuário."""
    sanitized: list[dict[str, str]] = []
    for err in errors:
        if not isinstance(err, dict):
            continue
        loc = err.get("loc", ())
        field = ".".join(str(part) for part in loc if part != "body")
        sanitized.append(
            {
                "field": field or "body",
                "type": str(err.get("type", "invalid")),
                "message": str(err.get("msg", "Valor inválido.")),
            }
        )
    return sanitized


def register_exception_handlers(app: FastAPI) -> None:
    """Registra handlers globais para garantir envelope JSON único em todo erro."""

    @app.exception_handler(AppError)
    def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return build_error_response(
            request,
            exc.status_code,
            exc.code,
            exc.message,
            details=exc.details,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = _sanitize_validation_errors(list(exc.errors()))
        return build_error_response(
            request,
            422,
            ErrorCode.VALIDATION_ERROR,
            "Os dados enviados são inválidos.",
            details=details,
        )

    @app.exception_handler(StarletteHTTPException)
    def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, default_message = _map_http_status_to_error(exc.status_code)
        headers = dict(exc.headers) if exc.headers else None
        return build_error_response(
            request,
            exc.status_code,
            code,
            default_message,
            headers=headers,
        )

    @app.exception_handler(Exception)
    def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = get_request_id(request)
        logger = get_logger()
        logger.error(
            "unhandled_exception",
            extra={
                "event": "unhandled_exception",
                "request_id": request_id,
                "method": request.method,
                "route_template": _extract_route_template(request),
                "status_code": 500,
                "error_code": str(ErrorCode.INTERNAL_ERROR),
            },
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        return build_error_response(
            request,
            500,
            ErrorCode.INTERNAL_ERROR,
            "Ocorreu um erro interno. Tente novamente em instantes.",
            headers=build_security_headers(
                is_production=_is_production_mode(),
                cache_control="no-store",
            ),
        )


def _extract_route_template(request: Request) -> str:
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    if isinstance(path, str) and path:
        return path
    return "unmatched"
