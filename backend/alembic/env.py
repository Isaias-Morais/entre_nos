"""Ambiente síncrono do Alembic para o backend Entre Nós (SQLAlchemy 2.0 + psycopg v3)."""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path
from typing import Any

from sqlalchemy import engine_from_config, pool

from alembic import context

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def _get_runtime_config() -> tuple[str, Any]:
    """Carrega DATABASE_URL e metadata apenas durante execução offline/online."""
    from app.core.config import get_settings
    from app.db import all_models  # noqa: F401
    from app.db.base import Base

    return get_settings().database_url, Base.metadata


def run_migrations_offline() -> None:
    """Executa migrações em modo offline sem abrir conexão com o banco."""
    database_url, target_metadata = _get_runtime_config()
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Executa migrações em modo online usando engine síncrono com psycopg v3."""
    database_url, target_metadata = _get_runtime_config()
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = database_url

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
