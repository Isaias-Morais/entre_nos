"""Middlewares HTTP na ordem exata de `SECURITY.md` seção 5.1."""

import ipaddress
import json
import os
import time
from collections.abc import Iterable
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from pydantic import ValidationError
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings
from app.core.errors import REQUEST_ID_HEADER, ErrorCode, build_error_payload
from app.core.logging import log_access
from app.core.rate_limit import GLOBAL_IP_LIMIT, rate_limiter

MAX_PAYLOAD_BYTES = 64 * 1024  # 64 KB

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

_NO_CACHE_PATHS = frozenset(
    {
        "/",
        "/index.html",
        "/sw.js",
        "/sw-purge.js",
        "/manifest.webmanifest",
        "/theme-init.js",
    }
)
_BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_GLOBAL_RATE_LIMIT_EXEMPT_PATHS = frozenset({"/healthz", "/readyz"})

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


def _parse_trusted_networks(raw_value: str) -> list[IPNetwork]:
    networks: list[IPNetwork] = []
    for item in raw_value.split(","):
        cleaned = item.strip()
        if not cleaned:
            continue
        try:
            networks.append(ipaddress.ip_network(cleaned, strict=False))
        except ValueError:
            continue
    return networks


def _is_trusted_ip(raw_ip: str, trusted_networks: Iterable[IPNetwork]) -> bool:
    try:
        ip_obj = ipaddress.ip_address(raw_ip)
    except ValueError:
        return False
    return any(ip_obj in net for net in trusted_networks)


def _get_header(scope: Scope, name: bytes) -> str | None:
    target = name.lower()
    for key, value in scope.get("headers", ()):
        if key.lower() == target:
            return value.decode("latin-1")
    return None


def _get_env_mode() -> str:
    try:
        return get_settings().env
    except ValidationError:
        return os.getenv("ENV", "development")


def _get_trusted_proxy_ips() -> str:
    try:
        return get_settings().trusted_proxy_ips
    except ValidationError:
        return os.getenv("TRUSTED_PROXY_IPS", "127.0.0.1")


def resolve_client_ip(scope: Scope, trusted_proxy_ips: str | None = None) -> str:
    """Resolve IP real respeitando apenas proxies listados em `TRUSTED_PROXY_IPS`."""
    client = scope.get("client")
    peer_host = client[0] if client and client[0] else "unknown"

    if trusted_proxy_ips is None:
        trusted_proxy_ips = _get_trusted_proxy_ips()
    trusted_networks = _parse_trusted_networks(trusted_proxy_ips)

    if not trusted_networks or not _is_trusted_ip(peer_host, trusted_networks):
        return peer_host

    xff = _get_header(scope, b"x-forwarded-for")
    if not xff:
        return peer_host

    candidates = [part.strip() for part in xff.split(",") if part.strip()]
    for candidate in reversed(candidates):
        try:
            ipaddress.ip_address(candidate)
        except ValueError:
            continue
        if not _is_trusted_ip(candidate, trusted_networks):
            return candidate
    return peer_host


def get_client_ip(request: Request) -> str:
    """Obtém o IP real do cliente já resolvido respeitando proxies confiáveis."""
    cached = getattr(request.state, "client_ip", None)
    if isinstance(cached, str) and cached:
        return cached
    resolved = resolve_client_ip(request.scope)
    request.state.client_ip = resolved
    return resolved


def _ensure_request_id(scope: Scope) -> str:
    state = scope.setdefault("state", {})
    existing = state.get("request_id")
    if isinstance(existing, str) and existing:
        return existing

    incoming = _get_header(scope, b"x-request-id")
    if incoming:
        try:
            parsed = UUID(incoming.strip())
            if parsed.version == 4:
                req_id = str(parsed)
                state["request_id"] = req_id
                return req_id
        except ValueError:
            pass

    req_id = str(uuid4())
    state["request_id"] = req_id
    return req_id


def _upsert_header(headers: list[tuple[bytes, bytes]], key: bytes, value: bytes) -> None:
    lower_key = key.lower()
    for idx, (existing_key, _) in enumerate(headers):
        if existing_key.lower() == lower_key:
            headers[idx] = (key, value)
            return
    headers.append((key, value))


async def _send_json_error(
    scope: Scope,
    send: Send,
    *,
    status_code: int,
    code: ErrorCode,
    message: str,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    request_id = _ensure_request_id(scope)
    scope.setdefault("state", {})["error_code"] = str(code)
    body = json.dumps(
        build_error_payload(code, message, request_id),
        ensure_ascii=False,
    ).encode("utf-8")

    headers: list[tuple[bytes, bytes]] = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", str(len(body)).encode("latin-1")),
        (REQUEST_ID_HEADER.lower().encode("latin-1"), request_id.encode("latin-1")),
    ]
    if extra_headers:
        headers.extend(extra_headers)

    await send({"type": "http.response.start", "status": status_code, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class RequestIDMiddleware:
    """Camada 2: valida/gera UUIDv4, grava em `request.state.request_id` e ecoa no header."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _ensure_request_id(scope)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", ()))
                _upsert_header(
                    headers,
                    b"x-request-id",
                    request_id.encode("latin-1"),
                )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_request_id)


class SecurityHeadersMiddleware:
    """Camada 3: CSP estrita, headers de endurecimento e `Cache-Control` por rota."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        is_production = _get_env_mode() == "production"

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", ()))
                _upsert_header(
                    headers,
                    b"content-security-policy",
                    CONTENT_SECURITY_POLICY.encode("latin-1"),
                )
                _upsert_header(headers, b"x-content-type-options", b"nosniff")
                _upsert_header(headers, b"referrer-policy", b"no-referrer")
                _upsert_header(
                    headers,
                    b"permissions-policy",
                    PERMISSIONS_POLICY.encode("latin-1"),
                )
                _upsert_header(headers, b"x-frame-options", b"DENY")

                if is_production:
                    _upsert_header(
                        headers,
                        b"strict-transport-security",
                        HSTS_VALUE.encode("latin-1"),
                    )

                if path == "/api" or path.startswith("/api/") or path in {"/healthz", "/readyz"}:
                    _upsert_header(headers, b"cache-control", b"no-store")
                elif path.startswith("/assets/"):
                    _upsert_header(
                        headers,
                        b"cache-control",
                        b"public, max-age=31536000, immutable",
                    )
                elif path in _NO_CACHE_PATHS:
                    _upsert_header(headers, b"cache-control", b"no-cache")

                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


class StructuredLoggingMiddleware:
    """Camada 4: log JSON com `route_template` (nunca URL crua, query ou body)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.perf_counter()
        status_code = 500
        request_id = _ensure_request_id(scope)
        method = str(scope.get("method", ""))

        async def capture_status(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, capture_status)
        finally:
            duration_ms = (time.perf_counter() - start) * 1000.0
            route = scope.get("route")
            route_path = getattr(route, "path", None)
            route_template = route_path if isinstance(route_path, str) and route_path else (
                "unmatched"
            )
            error_code = scope.get("state", {}).get("error_code")
            log_access(
                request_id=request_id,
                method=method,
                route_template=route_template,
                status_code=status_code,
                duration_ms=duration_ms,
                error_code=str(error_code) if error_code else None,
            )


class PayloadLimitMiddleware:
    """Camada 5: rejeita corpos > 64 KB com `413` JSON (`VALIDATION_ERROR`)."""

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_PAYLOAD_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method", "") not in _BODY_METHODS:
            await self.app(scope, receive, send)
            return

        content_length_raw = _get_header(scope, b"content-length")
        if content_length_raw is not None:
            try:
                content_length = int(content_length_raw.strip())
            except ValueError:
                await _send_json_error(
                    scope,
                    send,
                    status_code=413,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="Os dados enviados excedem o tamanho permitido.",
                )
                return
            if content_length > self.max_bytes:
                await _send_json_error(
                    scope,
                    send,
                    status_code=413,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="Os dados enviados excedem o tamanho permitido.",
                )
                return

        total_bytes = 0
        buffered_messages: list[Message] = []
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                buffered_messages.append(message)
                break
            chunk = message.get("body", b"")
            total_bytes += len(chunk)
            if total_bytes > self.max_bytes:
                await _send_json_error(
                    scope,
                    send,
                    status_code=413,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="Os dados enviados excedem o tamanho permitido.",
                )
                return
            buffered_messages.append(message)
            if not message.get("more_body", False):
                break

        iterator = iter(buffered_messages)

        async def replay_receive() -> Message:
            try:
                return next(iterator)
            except StopIteration:
                return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, replay_receive, send)


class GlobalRateLimitMiddleware:
    """Camada 6: teto amplo anti-flood por IP real (300 req/min)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client_ip = resolve_client_ip(scope)
        scope.setdefault("state", {})["client_ip"] = client_ip

        path = scope.get("path", "")
        if path in _GLOBAL_RATE_LIMIT_EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        allowed, retry_after = rate_limiter.check(client_ip, GLOBAL_IP_LIMIT)
        if not allowed:
            await _send_json_error(
                scope,
                send,
                status_code=429,
                code=ErrorCode.RATE_LIMITED,
                message="Muitas requisições em pouco tempo. Aguarde um instante e tente novamente.",
                extra_headers=[(b"retry-after", str(retry_after).encode("latin-1"))],
            )
            return

        await self.app(scope, receive, send)


def register_middlewares(app: FastAPI) -> None:
    """Registra middlewares em ordem reversa (último registrado = mais externo)."""
    app.add_middleware(GlobalRateLimitMiddleware)
    app.add_middleware(PayloadLimitMiddleware)
    app.add_middleware(StructuredLoggingMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestIDMiddleware)
