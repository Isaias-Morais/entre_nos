"""Utilitários criptográficos, Argon2id com semáforo e tokens (`SECURITY.md` seção 4)."""

import hashlib
import hmac
import secrets
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode

ARGON2_TIME_COST = 2
ARGON2_MEMORY_COST = 19456  # KiB (19 MiB)
ARGON2_PARALLELISM = 1
ARGON2_HASH_LEN = 32
ARGON2_SALT_LEN = 16

HASH_SEMAPHORE_TIMEOUT_SECONDS = 2.5

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128

SHORT_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SHORT_CODE_LENGTH = 8

_password_hasher = PasswordHasher(
    time_cost=ARGON2_TIME_COST,
    memory_cost=ARGON2_MEMORY_COST,
    parallelism=ARGON2_PARALLELISM,
    hash_len=ARGON2_HASH_LEN,
    salt_len=ARGON2_SALT_LEN,
    type=Type.ID,
)

_semaphore_lock = threading.Lock()
_hash_semaphore: threading.BoundedSemaphore | None = None

_dummy_hash_lock = threading.Lock()
_dummy_password_hash: str | None = None


def _get_hash_semaphore() -> threading.BoundedSemaphore:
    global _hash_semaphore
    if _hash_semaphore is None:
        with _semaphore_lock:
            if _hash_semaphore is None:
                _hash_semaphore = threading.BoundedSemaphore(get_settings().max_hash_concurrency)
    return _hash_semaphore


def reconfigure_hash_semaphore(max_concurrency: int) -> None:
    """Reconfigura a capacidade do semáforo Argon2id (útil em testes de backpressure)."""
    global _hash_semaphore
    if max_concurrency < 1:
        msg = "max_concurrency deve ser >= 1."
        raise ValueError(msg)
    with _semaphore_lock:
        _hash_semaphore = threading.BoundedSemaphore(max_concurrency)


@contextmanager
def _acquire_hash_slot() -> Iterator[None]:
    sem = _get_hash_semaphore()
    acquired = sem.acquire(timeout=HASH_SEMAPHORE_TIMEOUT_SECONDS)
    if not acquired:
        raise AppError(
            status_code=503,
            code=ErrorCode.SERVER_BUSY,
            message="O servidor está ocupado no momento. Tente novamente em alguns segundos.",
            headers={"Retry-After": "2"},
        )
    try:
        yield
    finally:
        sem.release()


def validate_password_policy(password: str) -> None:
    """Valida comprimento 10..128 e rejeita senha vazia/só espaços antes do hash."""
    if not isinstance(password, str):
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="Informe uma senha válida.",
        )
    if len(password) < MIN_PASSWORD_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message=(
                f"A senha deve ter entre {MIN_PASSWORD_LENGTH} e {MAX_PASSWORD_LENGTH} caracteres."
            ),
        )
    if not password.strip():
        raise AppError(
            status_code=422,
            code=ErrorCode.VALIDATION_ERROR,
            message="A senha não pode conter apenas espaços.",
        )


def is_password_policy_compliant(password: str) -> bool:
    """Retorna True se a senha satisfaz a política básica sem levantar exceção."""
    return (
        isinstance(password, str)
        and MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
        and bool(password.strip())
    )


def get_dummy_password_hash() -> str:
    """Gera (lazy, em cache) um hash Argon2id dummy para manter tempo constante no login."""
    global _dummy_password_hash
    if _dummy_password_hash is None:
        with _dummy_hash_lock:
            if _dummy_password_hash is None:
                _dummy_password_hash = _password_hasher.hash(secrets.token_urlsafe(24))
    return _dummy_password_hash


def hash_password(password: str) -> str:
    """Valida política e gera hash Argon2id sob o semáforo limitado."""
    validate_password_policy(password)
    with _acquire_hash_slot():
        return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verifica senha contra hash Argon2id sem bloquear o pool do banco."""
    if not is_password_policy_compliant(password):
        return False
    with _acquire_hash_slot():
        try:
            return _password_hasher.verify(password_hash, password)
        except (VerifyMismatchError, InvalidHashError, VerificationError):
            return False


def verify_dummy_password(password: str) -> None:
    """Executa verificação Argon2id contra hash dummy para igualar latência (CAS-01)."""
    if not is_password_policy_compliant(password):
        return
    dummy_hash = get_dummy_password_hash()
    verify_password(password, dummy_hash)


def sha256_hex(value: str | bytes) -> str:
    """Calcula SHA-256 hexadecimal."""
    raw = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def hmac_sha256_hex(secret: str | bytes, message: str | bytes) -> str:
    """Calcula HMAC-SHA256 hexadecimal."""
    key = secret.encode("utf-8") if isinstance(secret, str) else secret
    data = message.encode("utf-8") if isinstance(message, str) else message
    return hmac.new(key, data, hashlib.sha256).hexdigest()


def constant_time_equals(a: str | bytes, b: str | bytes) -> bool:
    """Comparação em tempo constante segura para strings Unicode e bytes."""
    left = a.encode("utf-8") if isinstance(a, str) else a
    right = b.encode("utf-8") if isinstance(b, str) else b
    return hmac.compare_digest(left, right)


def derive_csrf_token(secret: str, session_id: UUID | str) -> str:
    """Deriva token CSRF determinístico por sessão via HMAC-SHA256."""
    return hmac_sha256_hex(secret, f"csrf:v1:{session_id}")


def generate_opaque_token() -> str:
    """Gera token opaco CSPRNG de 256 bits (`urlsafe`)."""
    return secrets.token_urlsafe(32)


def generate_short_code() -> str:
    """Gera código curto de 8 caracteres sem ambíguos no formato `XXXX-XXXX`."""
    chars = [secrets.choice(SHORT_CODE_ALPHABET) for _ in range(SHORT_CODE_LENGTH)]
    raw = "".join(chars)
    return f"{raw[:4]}-{raw[4:]}"


def normalize_short_code(raw: str) -> str:
    """Normaliza código curto para maiúsculas removendo espaços e hífens."""
    return "".join(ch for ch in raw.upper() if ch not in {" ", "-", "\t", "\n", "\r"})


def compute_short_code_hmac(
    secret: str,
    pair_id: UUID | str,
    session_id: UUID | str,
    normalized_code: str,
) -> str:
    """Calcula HMAC-SHA256 contextualizado ao `pair_id` e `session_id`."""
    code = normalize_short_code(normalized_code)
    return hmac_sha256_hex(secret, f"short_code:v1:{pair_id}:{session_id}:{code}")


def compute_qr_token_hmac(secret: str, token: str) -> str:
    """Calcula HMAC-SHA256 de um token efêmero de QR Code."""
    return hmac_sha256_hex(secret, f"qr_token:v1:{token}")
