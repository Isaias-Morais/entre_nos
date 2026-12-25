"""Testes unitários da validação fail-fast de Settings (MVP-02) e do endpoint /healthz."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import app


def _valid_db_url(host: str = "db.internal") -> str:
    scheme = "postgresql+psycopg"
    user = "entrenos"
    cred = "a" * 16
    return f"{scheme}://{user}:{cred}@{host}:5432/entrenos_app"


def _build_settings(**overrides: Any) -> Settings:
    payload: dict[str, Any] = {
        "env": "production",
        "app_origin": "https://entrenos.app",
        "database_url": _valid_db_url(),
        "secret_key": "k" * 48,
        "session_cookie_secure": True,
        "db_pool_size": 5,
        "db_max_overflow": 3,
    }
    payload.update(overrides)
    return Settings(_env_file=None, **payload)


def test_valid_production_settings() -> None:
    cfg = _build_settings()
    assert cfg.env == "production"
    assert cfg.app_origin == "https://entrenos.app"
    assert cfg.session_cookie_secure is True
    assert cfg.db_pool_size + cfg.db_max_overflow == 8
    assert cfg.max_hash_concurrency == 2


def test_valid_development_settings() -> None:
    cfg = _build_settings(
        env="development",
        app_origin="http://localhost:5173",
        database_url=_valid_db_url("127.0.0.1"),
        secret_key="_".join(("dev", "only", "local", "value")),
        session_cookie_secure=False,
    )
    assert cfg.env == "development"
    assert cfg.session_cookie_secure is False
    assert cfg.app_origin.startswith("http://")


def test_production_rejects_short_secret_key() -> None:
    with pytest.raises(ValidationError, match="32 caracteres"):
        _build_settings(secret_key="k" * 31)


@pytest.mark.parametrize(
    "marker",
    ["TROQUE", "troque", "CHANGE_ME", "change_me", "PLACEHOLDER", "EXAMPLE", "DEV_ONLY"],
)
def test_production_rejects_placeholder_secret_key(marker: str) -> None:
    candidate = f"{'a' * 20}_{marker}_{'b' * 20}"
    with pytest.raises(ValidationError, match="secret_key não pode conter marcadores"):
        _build_settings(secret_key=candidate)


@pytest.mark.parametrize("marker", ["TROQUE", "CHANGE_ME", "placeholder"])
def test_production_rejects_placeholder_database_url(marker: str) -> None:
    url = f"postgresql+psycopg://entrenos:{marker}@db.internal:5432/entrenos_app"
    with pytest.raises(ValidationError, match="database_url não pode conter marcadores"):
        _build_settings(database_url=url)


def test_production_rejects_insecure_cookie() -> None:
    with pytest.raises(ValidationError, match="session_cookie_secure"):
        _build_settings(session_cookie_secure=False)


def test_production_rejects_http_app_origin() -> None:
    with pytest.raises(ValidationError, match="https://"):
        _build_settings(app_origin="http://entrenos.app")


@pytest.mark.parametrize(
    "invalid_url",
    [
        "sqlite:///./local.db",
        "sqlite+aiosqlite:///:memory:",
        "postgresql+asyncpg://entrenos:pass@127.0.0.1:5432/entrenos_dev",
        "postgresql://entrenos:pass@127.0.0.1:5432/entrenos_dev",
    ],
)
def test_rejects_non_psycopg_database_url(invalid_url: str) -> None:
    with pytest.raises(ValidationError, match=r"postgresql\+psycopg://"):
        _build_settings(env="development", database_url=invalid_url)


def test_rejects_db_pool_above_limit() -> None:
    with pytest.raises(ValidationError, match="não pode exceder 8"):
        _build_settings(db_pool_size=6, db_max_overflow=3)


def test_get_settings_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "test")
    monkeypatch.setenv("APP_ORIGIN", "http://localhost:5173")
    monkeypatch.setenv("DATABASE_URL", _valid_db_url("127.0.0.1"))
    monkeypatch.setenv("SECRET_KEY", "s" * 40)
    get_settings.cache_clear()
    try:
        first = get_settings()
        second = get_settings()
        assert first is second
    finally:
        get_settings.cache_clear()


def test_healthz_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
