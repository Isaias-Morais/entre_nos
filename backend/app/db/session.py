"""Gerenciamento síncrono de engine e sessões SQLAlchemy 2.0 (`psycopg` v3)."""

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_PSYCOPG_PREFIX = "postgresql+psycopg://"
_MAX_TOTAL_POOL = 8

engine: Engine | None = None
SessionLocal: sessionmaker[Session] = sessionmaker(
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def configure_engine(
    database_url: str | None = None,
    *,
    pool_size: int | None = None,
    max_overflow: int | None = None,
) -> Engine:
    """(Re)configura o engine síncrono e religa `SessionLocal` (útil em testes)."""
    global engine

    settings = None
    if database_url is None or pool_size is None or max_overflow is None:
        settings = get_settings()

    resolved_url = database_url if database_url is not None else settings.database_url
    if not resolved_url.startswith(_PSYCOPG_PREFIX):
        msg = f"database_url deve usar o driver síncrono PostgreSQL ({_PSYCOPG_PREFIX})."
        raise ValueError(msg)

    resolved_pool_size = pool_size if pool_size is not None else settings.db_pool_size
    resolved_max_overflow = (
        max_overflow if max_overflow is not None else settings.db_max_overflow
    )
    if resolved_pool_size + resolved_max_overflow > _MAX_TOTAL_POOL:
        msg = (
            "A soma de pool_size + max_overflow não pode exceder "
            f"{_MAX_TOTAL_POOL} conexões (ADR-015)."
        )
        raise ValueError(msg)

    if engine is not None:
        engine.dispose()

    new_engine = create_engine(
        resolved_url,
        pool_size=resolved_pool_size,
        max_overflow=resolved_max_overflow,
        pool_pre_ping=True,
    )
    engine = new_engine
    SessionLocal.configure(bind=new_engine)
    return new_engine


def get_engine() -> Engine:
    """Retorna o engine ativo, inicializando-o sob demanda."""
    if engine is None:
        return configure_engine()
    return engine


def dispose_engine() -> None:
    """Fecha o pool de conexões atual no encerramento da aplicação."""
    global engine
    if engine is not None:
        engine.dispose()
        engine = None


def get_db() -> Iterator[Session]:
    """Dependência FastAPI que fornece sessão síncrona por requisição."""
    get_engine()
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def server_now(db: Session) -> datetime:
    """Retorna o instante oficial UTC do PostgreSQL (`SELECT NOW()`)."""
    now = db.execute(text("SELECT NOW()")).scalar_one()
    if not isinstance(now, datetime):
        msg = "SELECT NOW() não retornou um datetime válido."
        raise RuntimeError(msg)
    if now.tzinfo is None:
        return now.replace(tzinfo=UTC)
    return now.astimezone(UTC)
