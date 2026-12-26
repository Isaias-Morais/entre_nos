"""Rate limiter em memória thread-safe com LRU (teto rígido 10.000 chaves)."""

import math
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass

from app.core.errors import AppError, ErrorCode

MAX_RATE_LIMIT_KEYS = 10_000


@dataclass(frozen=True, slots=True)
class RateLimitRule:
    """Regra de janela deslizante (máx. requisições por janela em segundos)."""

    name: str
    max_requests: int
    window_seconds: int


class InMemoryRateLimiter:
    """Limitador sliding-window thread-safe com descarte de expirados e LRU."""

    def __init__(self, max_keys: int = MAX_RATE_LIMIT_KEYS) -> None:
        if max_keys < 1:
            msg = "max_keys deve ser >= 1."
            raise ValueError(msg)
        self._max_keys = max_keys
        self._lock = threading.Lock()
        self._buckets: OrderedDict[str, tuple[deque[float], int]] = OrderedDict()

    def _prune_bucket(self, timestamps: deque[float], now: float, window_seconds: int) -> None:
        cutoff = now - window_seconds
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

    def _evict_if_needed(self, now: float) -> None:
        if len(self._buckets) < self._max_keys:
            return
        expired_keys = [
            key
            for key, (timestamps, window_seconds) in self._buckets.items()
            if not timestamps or (now - timestamps[-1]) >= window_seconds
        ]
        for key in expired_keys:
            self._buckets.pop(key, None)
        while len(self._buckets) >= self._max_keys:
            self._buckets.popitem(last=False)

    def _full_key(self, key: str, rule: RateLimitRule) -> str:
        return f"{rule.name}:{key}"

    def check(self, key: str, rule: RateLimitRule) -> tuple[bool, int]:
        """Consome 1 unidade se permitido; retorna `(allowed, retry_after_seconds)`."""
        now = time.monotonic()
        full_key = self._full_key(key, rule)
        with self._lock:
            entry = self._buckets.get(full_key)
            if entry is not None:
                timestamps, _ = entry
                self._prune_bucket(timestamps, now, rule.window_seconds)
                self._buckets[full_key] = (timestamps, rule.window_seconds)
                self._buckets.move_to_end(full_key)
            else:
                self._evict_if_needed(now)
                timestamps = deque()
                self._buckets[full_key] = (timestamps, rule.window_seconds)

            if len(timestamps) >= rule.max_requests:
                oldest = timestamps[0]
                retry_after = max(1, math.ceil(rule.window_seconds - (now - oldest)))
                return False, retry_after

            timestamps.append(now)
            return True, 0

    def is_limited(self, key: str, rule: RateLimitRule) -> tuple[bool, int]:
        """Consulta sem incrementar o contador (útil para limites de falha)."""
        now = time.monotonic()
        full_key = self._full_key(key, rule)
        with self._lock:
            entry = self._buckets.get(full_key)
            if entry is None:
                return False, 0
            timestamps, _ = entry
            self._prune_bucket(timestamps, now, rule.window_seconds)
            if not timestamps:
                self._buckets.pop(full_key, None)
                return False, 0
            self._buckets.move_to_end(full_key)
            if len(timestamps) >= rule.max_requests:
                retry_after = max(1, math.ceil(rule.window_seconds - (now - timestamps[0])))
                return True, retry_after
            return False, 0

    def record(self, key: str, rule: RateLimitRule) -> None:
        """Registra um evento no contador (ex.: falha de login ou senha)."""
        now = time.monotonic()
        full_key = self._full_key(key, rule)
        with self._lock:
            entry = self._buckets.get(full_key)
            if entry is not None:
                timestamps, _ = entry
                self._prune_bucket(timestamps, now, rule.window_seconds)
                self._buckets[full_key] = (timestamps, rule.window_seconds)
                self._buckets.move_to_end(full_key)
            else:
                self._evict_if_needed(now)
                timestamps = deque()
                self._buckets[full_key] = (timestamps, rule.window_seconds)
            timestamps.append(now)

    def reset(self, key: str, rule: RateLimitRule) -> None:
        """Remove a chave de uma regra (ex.: após login bem-sucedido)."""
        full_key = self._full_key(key, rule)
        with self._lock:
            self._buckets.pop(full_key, None)

    def hit_or_raise(self, key: str, rule: RateLimitRule) -> None:
        """Verifica e consome a regra, lançando `429 RATE_LIMITED` se excedida."""
        allowed, retry_after = self.check(key, rule)
        if not allowed:
            raise_rate_limited(retry_after)

    def assert_not_limited(self, key: str, rule: RateLimitRule) -> None:
        """Lança `429 RATE_LIMITED` se o contador já atingiu o teto."""
        limited, retry_after = self.is_limited(key, rule)
        if limited:
            raise_rate_limited(retry_after)

    def clear(self) -> None:
        """Limpa todas as chaves em memória (útil em testes)."""
        with self._lock:
            self._buckets.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._buckets)


def raise_rate_limited(retry_after: int) -> None:
    """Lança exceção padronizada `429 RATE_LIMITED` com cabeçalho `Retry-After`."""
    safe_retry_after = max(1, int(retry_after))
    raise AppError(
        status_code=429,
        code=ErrorCode.RATE_LIMITED,
        message="Muitas tentativas em pouco tempo. Aguarde um instante e tente novamente.",
        headers={"Retry-After": str(safe_retry_after)},
    )


# Regras exatas da tabela 5.4 de SECURITY.md (+ teto global anti-flood)
GLOBAL_IP_LIMIT = RateLimitRule(name="global_ip", max_requests=300, window_seconds=60)

REGISTER_IP_LIMIT = RateLimitRule(name="register_ip", max_requests=5, window_seconds=15 * 60)

LOGIN_FAIL_LIMIT = RateLimitRule(name="login_fail", max_requests=5, window_seconds=5 * 60)
LOGIN_IP_LIMIT = RateLimitRule(name="login_ip", max_requests=15, window_seconds=5 * 60)

INVITE_WRITE_USER_LIMIT = RateLimitRule(
    name="invite_write_user",
    max_requests=5,
    window_seconds=60 * 60,
)
INVITE_WRITE_IP_LIMIT = RateLimitRule(
    name="invite_write_ip",
    max_requests=10,
    window_seconds=60 * 60,
)

INVITE_PREVIEW_ACCEPT_USER_LIMIT = RateLimitRule(
    name="invite_preview_accept_user",
    max_requests=10,
    window_seconds=10 * 60,
)
INVITE_PREVIEW_ACCEPT_IP_LIMIT = RateLimitRule(
    name="invite_preview_accept_ip",
    max_requests=10,
    window_seconds=10 * 60,
)

REUNION_START_USER_LIMIT = RateLimitRule(
    name="reunion_start_user",
    max_requests=5,
    window_seconds=10 * 60,
)
REUNION_START_IP_LIMIT = RateLimitRule(
    name="reunion_start_ip",
    max_requests=10,
    window_seconds=10 * 60,
)

REUNION_CONFIRM_CODE_IP_LIMIT = RateLimitRule(
    name="reunion_confirm_code_ip",
    max_requests=10,
    window_seconds=10 * 60,
)

REUNION_CONFIRM_QR_USER_LIMIT = RateLimitRule(
    name="reunion_confirm_qr_user",
    max_requests=10,
    window_seconds=60,
)
REUNION_CONFIRM_QR_IP_LIMIT = RateLimitRule(
    name="reunion_confirm_qr_ip",
    max_requests=15,
    window_seconds=60,
)

REUNION_POLL_USER_LIMIT = RateLimitRule(
    name="reunion_poll_user",
    max_requests=60,
    window_seconds=60,
)
REUNION_POLL_IP_LIMIT = RateLimitRule(
    name="reunion_poll_ip",
    max_requests=100,
    window_seconds=60,
)

GENERAL_READ_USER_LIMIT = RateLimitRule(
    name="general_read_user",
    max_requests=60,
    window_seconds=60,
)
GENERAL_READ_IP_LIMIT = RateLimitRule(
    name="general_read_ip",
    max_requests=120,
    window_seconds=60,
)

MEETING_WRITE_USER_LIMIT = RateLimitRule(
    name="meeting_write_user",
    max_requests=20,
    window_seconds=60,
)
MEETING_WRITE_IP_LIMIT = RateLimitRule(
    name="meeting_write_ip",
    max_requests=40,
    window_seconds=60,
)

PRIVACY_EXPORT_USER_LIMIT = RateLimitRule(
    name="privacy_export_user",
    max_requests=3,
    window_seconds=60 * 60,
)
PRIVACY_EXPORT_IP_LIMIT = RateLimitRule(
    name="privacy_export_ip",
    max_requests=5,
    window_seconds=60 * 60,
)

PAIR_END_USER_LIMIT = RateLimitRule(
    name="pair_end_user",
    max_requests=3,
    window_seconds=10 * 60,
)
PAIR_END_IP_LIMIT = RateLimitRule(
    name="pair_end_ip",
    max_requests=5,
    window_seconds=10 * 60,
)

ACCOUNT_DELETE_FAIL_USER_LIMIT = RateLimitRule(
    name="account_delete_fail_user",
    max_requests=5,
    window_seconds=15 * 60,
)
ACCOUNT_DELETE_IP_LIMIT = RateLimitRule(
    name="account_delete_ip",
    max_requests=10,
    window_seconds=15 * 60,
)

PUSH_WRITE_USER_LIMIT = RateLimitRule(
    name="push_write_user",
    max_requests=15,
    window_seconds=10 * 60,
)
PUSH_WRITE_IP_LIMIT = RateLimitRule(
    name="push_write_ip",
    max_requests=30,
    window_seconds=10 * 60,
)

AFFECTION_SEND_USER_LIMIT = RateLimitRule(
    name="affection_send_user",
    max_requests=6,
    window_seconds=60,
)
AFFECTION_SEND_IP_LIMIT = RateLimitRule(
    name="affection_send_ip",
    max_requests=12,
    window_seconds=60,
)

RATE_LIMIT_RULES: dict[str, RateLimitRule] = {
    rule.name: rule
    for rule in (
        GLOBAL_IP_LIMIT,
        REGISTER_IP_LIMIT,
        LOGIN_FAIL_LIMIT,
        LOGIN_IP_LIMIT,
        INVITE_WRITE_USER_LIMIT,
        INVITE_WRITE_IP_LIMIT,
        INVITE_PREVIEW_ACCEPT_USER_LIMIT,
        INVITE_PREVIEW_ACCEPT_IP_LIMIT,
        REUNION_START_USER_LIMIT,
        REUNION_START_IP_LIMIT,
        REUNION_CONFIRM_CODE_IP_LIMIT,
        REUNION_CONFIRM_QR_USER_LIMIT,
        REUNION_CONFIRM_QR_IP_LIMIT,
        REUNION_POLL_USER_LIMIT,
        REUNION_POLL_IP_LIMIT,
        GENERAL_READ_USER_LIMIT,
        GENERAL_READ_IP_LIMIT,
        MEETING_WRITE_USER_LIMIT,
        MEETING_WRITE_IP_LIMIT,
        PRIVACY_EXPORT_USER_LIMIT,
        PRIVACY_EXPORT_IP_LIMIT,
        PAIR_END_USER_LIMIT,
        PAIR_END_IP_LIMIT,
        ACCOUNT_DELETE_FAIL_USER_LIMIT,
        ACCOUNT_DELETE_IP_LIMIT,
        PUSH_WRITE_USER_LIMIT,
        PUSH_WRITE_IP_LIMIT,
        AFFECTION_SEND_USER_LIMIT,
        AFFECTION_SEND_IP_LIMIT,
    )
}

rate_limiter = InMemoryRateLimiter(max_keys=MAX_RATE_LIMIT_KEYS)
