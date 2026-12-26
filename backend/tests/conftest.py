"""Fixtures compartilhadas da suíte backend (PostgreSQL real via psycopg v3)."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import reconfigure_hash_semaphore
from app.db.session import SessionLocal, configure_engine, dispose_engine, get_engine
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
ALEMBIC_INI_PATH = BACKEND_DIR / "alembic.ini"

TEST_APP_ORIGIN = "http://localhost:5173"
TEST_POLICY_VERSION = "2026-12-24"
_PSYCOPG_PREFIX = "postgresql+psycopg://"
_TEST_SECRET_KEY = "k" * 48

ALL_TABLES_TRUNCATE_ORDER = (
    "push_subscriptions",
    "reunion_qr_tokens",
    "reunions",
    "reunion_sessions",
    "planned_meetings",
    "invites",
    "pair_members",
    "pairs",
    "idempotency_keys",
    "user_sessions",
    "users",
)


def make_test_secret(label: str) -> str:
    """Gera senha sintética válida (10..128 chars) evitando literais estáticos S105/S106."""
    return f"Frase!{label}#2026_Segura"


def make_idem_key() -> str:
    """Gera UUIDv4 para cabeçalho `Idempotency-Key`."""
    return str(uuid4())


def _read_env_file_value(env_path: Path, key: str) -> str | None:
    if not env_path.is_file():
        return None
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        env_key, env_value = line.split("=", 1)
        if env_key.strip() == key:
            cleaned = env_value.strip().strip('"').strip("'")
            return cleaned or None
    return None


def resolve_test_database_url() -> str | None:
    """Resolve URL PostgreSQL de teste (`TEST_DATABASE_URL`, `DATABASE_URL` ou `.env`)."""
    url = os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not url:
        for candidate in (BACKEND_DIR / ".env", REPO_ROOT / ".env"):
            url = _read_env_file_value(candidate, "TEST_DATABASE_URL") or _read_env_file_value(
                candidate, "DATABASE_URL"
            )
            if url:
                break
    if not url:
        return None
    if not url.startswith(_PSYCOPG_PREFIX):
        pytest.fail(
            "Testes de banco proíbem SQLite/asyncpg. Use URL iniciando com postgresql+psycopg://"
        )
    return url


def _to_libpq_dsn(sqlalchemy_url: str) -> str:
    return sqlalchemy_url.replace(_PSYCOPG_PREFIX, "postgresql://", 1)


def is_postgres_reachable(sqlalchemy_url: str) -> tuple[bool, str]:
    """Valida conectividade real ao PostgreSQL com timeout curto."""
    dsn = _to_libpq_dsn(sqlalchemy_url)
    try:
        with psycopg.connect(dsn, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except Exception as exc:  # pragma: no cover - depende do ambiente do host
        return False, f"{type(exc).__name__}: {exc}"
    return True, "ok"


def run_alembic_command(action: str, revision: str, db_url: str) -> None:
    """Executa comando Alembic apontando explicitamente para o banco de teste."""
    os.environ["DATABASE_URL"] = db_url
    get_settings.cache_clear()
    cfg = Config(str(ALEMBIC_INI_PATH))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    if action == "upgrade":
        command.upgrade(cfg, revision)
    elif action == "downgrade":
        command.downgrade(cfg, revision)
    else:
        msg = f"Ação Alembic não suportada: {action}"
        raise ValueError(msg)


def _apply_test_env(db_url: str) -> None:
    os.environ["ENV"] = "test"
    os.environ["APP_ORIGIN"] = TEST_APP_ORIGIN
    os.environ["DATABASE_URL"] = db_url
    os.environ["SECRET_KEY"] = _TEST_SECRET_KEY
    os.environ["SESSION_COOKIE_SECURE"] = "false"
    os.environ["TRUSTED_PROXY_IPS"] = "127.0.0.1"
    os.environ["PRIVACY_POLICY_VERSION"] = TEST_POLICY_VERSION
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _reset_in_memory_state() -> Iterator[None]:
    """Reseta rate limiter e semáforo entre todos os testes."""
    rate_limiter.clear()
    reconfigure_hash_semaphore(2)
    yield
    rate_limiter.clear()
    reconfigure_hash_semaphore(2)


@pytest.fixture(scope="session")
def pg_url() -> str:
    """Retorna URL de PostgreSQL acessível ou pula apenas testes dependentes de banco."""
    url = resolve_test_database_url()
    if not url:
        pytest.skip(
            "TEST_DATABASE_URL/DATABASE_URL não configurada (PostgreSQL 16 necessário)."
        )
    reachable, detail = is_postgres_reachable(url)
    if not reachable:
        pytest.skip(f"PostgreSQL de teste inacessível ({detail}).")
    return url


@pytest.fixture(scope="session")
def migrated_db(pg_url: str) -> Iterator[str]:
    """Aplica migração `head` e configura engine global para a sessão de testes."""
    _apply_test_env(pg_url)
    run_alembic_command("upgrade", "head", pg_url)
    configure_engine(pg_url, pool_size=5, max_overflow=3)
    try:
        yield pg_url
    finally:
        dispose_engine()


@pytest.fixture()
def db_clean(migrated_db: str) -> Iterator[str]:
    """Trunca as 10 tabelas antes de cada teste de integração para isolamento total."""
    _apply_test_env(migrated_db)
    engine = get_engine()
    table_list = ", ".join(ALL_TABLES_TRUNCATE_ORDER)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {table_list} RESTART IDENTITY CASCADE"))
    yield migrated_db


@pytest.fixture()
def db_session(db_clean: str) -> Iterator[Session]:
    """Fornece sessão síncrona SQLAlchemy limpa contra PostgreSQL."""
    _ = db_clean
    get_engine()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@dataclass
class AuthActor:
    """Representa um usuário autenticado com cliente HTTP próprio."""

    client: TestClient
    user_id: UUID
    email: str
    secret: str
    display_name: str
    csrf_token: str
    session_cookie: str

    def headers(
        self,
        *,
        include_csrf: bool = True,
        idempotency_key: str | None = None,
        origin: str | None = TEST_APP_ORIGIN,
    ) -> dict[str, str]:
        result: dict[str, str] = {}
        if origin is not None:
            result["Origin"] = origin
        if include_csrf:
            result["X-CSRF-Token"] = self.csrf_token
        if idempotency_key is not None:
            result["Idempotency-Key"] = idempotency_key
        return result


def build_client(client_ip: str = "127.0.0.1") -> TestClient:
    """Cria `TestClient` configurado na mesma origem da aplicação."""
    default_headers: dict[str, str] = {"Origin": TEST_APP_ORIGIN}
    if client_ip != "127.0.0.1":
        default_headers["X-Forwarded-For"] = client_ip
    return TestClient(app, base_url=TEST_APP_ORIGIN, headers=default_headers)


@pytest.fixture()
def client_factory(db_clean: str) -> Iterator[Callable[..., TestClient]]:
    """Fábrica de `TestClient` isolados (cookie jar próprio) com limpeza de recursos."""
    _ = db_clean
    created: list[TestClient] = []

    def _factory(client_ip: str = "127.0.0.1") -> TestClient:
        client = build_client(client_ip=client_ip)
        created.append(client)
        return client

    try:
        yield _factory
    finally:
        for client in created:
            client.close()


@pytest.fixture()
def register_actor(
    client_factory: Callable[..., TestClient],
) -> Callable[..., AuthActor]:
    """Cadastra usuário via API real e devolve `AuthActor` autenticado."""

    def _register(
        label: str,
        *,
        email: str | None = None,
        display_name: str | None = None,
        timezone_iana: str = "America/Sao_Paulo",
        client_ip: str = "127.0.0.1",
        secret: str | None = None,
    ) -> AuthActor:
        client = client_factory(client_ip=client_ip)
        resolved_email = email or f"{label.lower()}@example.test"
        resolved_secret = secret or make_test_secret(label)
        resolved_name = display_name or f"Pessoa {label}"
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": resolved_email,
                "password": resolved_secret,
                "display_name": resolved_name,
                "timezone_iana": timezone_iana,
                "accept_terms": True,
                "accept_privacy": True,
                "privacy_policy_version": TEST_POLICY_VERSION,
            },
        )
        assert resp.status_code == 201, resp.text
        data: dict[str, Any] = resp.json()
        cookie_val = client.cookies.get("session_id")
        assert cookie_val
        return AuthActor(
            client=client,
            user_id=UUID(data["user"]["id"]),
            email=data["user"]["email"],
            secret=resolved_secret,
            display_name=data["user"]["display_name"],
            csrf_token=data["csrf_token"],
            session_cookie=cookie_val,
        )

    return _register


@pytest.fixture()
def active_pair_factory(
    register_actor: Callable[..., AuthActor],
) -> Callable[..., tuple[AuthActor, AuthActor, UUID, str]]:
    """Cria dupla completa (A e B) via fluxo real de convite e aceite."""

    def _create(
        suffix: str = "1",
    ) -> tuple[AuthActor, AuthActor, UUID, str]:
        actor_a = register_actor(
            f"A{suffix}",
            display_name=f"Alice {suffix}",
            client_ip=f"10.0.1.{hash(suffix) % 200 + 1}",
        )
        actor_b = register_actor(
            f"B{suffix}",
            display_name=f"Bruno {suffix}",
            client_ip=f"10.0.2.{hash(suffix) % 200 + 1}",
        )
        inv_resp = actor_a.client.post(
            "/api/v1/invites",
            headers=actor_a.headers(idempotency_key=make_idem_key()),
        )
        assert inv_resp.status_code == 201, inv_resp.text
        invite_url = inv_resp.json()["invite_url"]
        raw_token = invite_url.split("#", 1)[1]

        acc_resp = actor_b.client.post(
            "/api/v1/invites/accept",
            json={"token": raw_token, "consent_accepted": True},
            headers=actor_b.headers(idempotency_key=make_idem_key()),
        )
        assert acc_resp.status_code == 201, acc_resp.text
        pair_id = UUID(acc_resp.json()["pair_id"])
        return actor_a, actor_b, pair_id, raw_token

    return _create
