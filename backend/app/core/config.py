"""Configuração da aplicação com validação fail-fast (MVP-02)."""

from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PSYCOPG_PREFIX = "postgresql+psycopg://"
_MIN_PROD_KEY_LENGTH = 32
_KEY_PLACEHOLDER_MARKERS = ("TROQUE", "CHANGE_ME", "PLACEHOLDER", "EXAMPLE", "DEV_ONLY")
_DB_PLACEHOLDER_MARKERS = ("TROQUE", "CHANGE_ME", "PLACEHOLDER")
_MAX_TOTAL_DB_POOL = 8


class Settings(BaseSettings):
    """Configurações tipadas carregadas do ambiente e arquivos `.env`."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "test", "production"] = "development"
    app_origin: str = "http://localhost:5173"
    database_url: str
    secret_key: str
    max_hash_concurrency: int = Field(default=2, ge=1, le=3)
    db_pool_size: int = Field(default=5, ge=1, le=8)
    db_max_overflow: int = Field(default=3, ge=0, le=5)
    session_cookie_secure: bool = True
    trusted_proxy_ips: str = "127.0.0.1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    privacy_policy_version: str = "2026-12-24"

    @model_validator(mode="after")
    def validate_runtime_constraints(self) -> Self:
        """Garante restrições de pool, driver síncrono e endurecimento em produção."""
        if self.db_pool_size + self.db_max_overflow > _MAX_TOTAL_DB_POOL:
            msg = (
                "A soma de db_pool_size + db_max_overflow não pode exceder "
                f"{_MAX_TOTAL_DB_POOL} conexões (ADR-015)."
            )
            raise ValueError(msg)

        if not self.database_url.startswith(_PSYCOPG_PREFIX):
            msg = (
                "database_url deve usar o driver síncrono PostgreSQL psycopg v3 "
                f"({_PSYCOPG_PREFIX})."
            )
            raise ValueError(msg)

        if self.env == "production":
            key_upper = self.secret_key.upper()
            if len(self.secret_key) < _MIN_PROD_KEY_LENGTH:
                msg = (
                    "Em produção, secret_key deve possuir ao menos "
                    f"{_MIN_PROD_KEY_LENGTH} caracteres."
                )
                raise ValueError(msg)
            if any(marker in key_upper for marker in _KEY_PLACEHOLDER_MARKERS):
                msg = "Em produção, secret_key não pode conter marcadores de placeholder."
                raise ValueError(msg)

            db_url_upper = self.database_url.upper()
            if any(marker in db_url_upper for marker in _DB_PLACEHOLDER_MARKERS):
                msg = "Em produção, database_url não pode conter marcadores de placeholder."
                raise ValueError(msg)

            if not self.session_cookie_secure:
                msg = "Em produção, session_cookie_secure deve ser True."
                raise ValueError(msg)

            if not self.app_origin.startswith("https://"):
                msg = "Em produção, app_origin deve começar com https://."
                raise ValueError(msg)

        return self


@lru_cache
def get_settings() -> Settings:
    """Retorna instância singleton em cache das configurações."""
    return Settings()
