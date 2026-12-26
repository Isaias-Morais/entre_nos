"""Ponto de entrada e composição da API Entre Nós (`ARCHITECTURE.md` & `API.md`)."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode, register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import register_middlewares
from app.db.session import dispose_engine, get_engine
from app.modules.affection.router import router as affection_router
from app.modules.auth.router import router as auth_router
from app.modules.meetings.router import router as meetings_router
from app.modules.pairs.router import router as pairs_router
from app.modules.privacy.router import router as privacy_router
from app.modules.reunions.router import router as reunions_router

_API_FALLBACK_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
_DEFAULT_STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
_NO_CACHE_STATIC_FILES = frozenset(
    {
        "sw.js",
        "sw-purge.js",
        "sw-push.js",
        "manifest.webmanifest",
        "theme-init.js",
        "index.html",
    }
)


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Valida configurações fail-fast em produção e fecha o pool no shutdown."""
    if os.getenv("ENV") == "production":
        get_settings()
    try:
        yield
    finally:
        dispose_engine()


def _resolve_static_dir(static_dir_override: Path | None = None) -> Path | None:
    if static_dir_override is not None:
        resolved = static_dir_override.resolve()
        if (resolved / "index.html").is_file():
            return resolved
        return None
    candidates = (Path("/app/static"), _DEFAULT_STATIC_DIR)
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    return None


def create_app(static_dir_override: Path | None = None) -> FastAPI:
    """Cria e compõe a aplicação FastAPI completa."""
    is_production = os.getenv("ENV") == "production"
    configure_logging(os.getenv("LOG_LEVEL", "INFO"))

    application = FastAPI(
        title="Entre Nós API",
        version="0.1.0",
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
        lifespan=_lifespan,
    )

    register_exception_handlers(application)
    register_middlewares(application)

    @application.get("/healthz", tags=["health"])
    def healthz() -> dict[str, str]:
        """Liveness probe sem tocar no banco de dados."""
        return {"status": "ok"}

    @application.get("/readyz", tags=["health"])
    def readyz() -> dict[str, str]:
        """Readiness probe com `SELECT 1` e timeout curto (2 s)."""
        try:
            db_engine = get_engine()
            with db_engine.begin() as conn:
                conn.execute(text("SET LOCAL statement_timeout = '2000'"))
                conn.execute(text("SELECT 1"))
        except (SQLAlchemyError, ValueError, RuntimeError) as exc:
            raise AppError(
                status_code=503,
                code=ErrorCode.SERVER_BUSY,
                message="Banco de dados temporariamente indisponível.",
                headers={"Retry-After": "2"},
            ) from exc
        return {"status": "ready"}

    application.include_router(auth_router)
    application.include_router(pairs_router)
    application.include_router(meetings_router)
    application.include_router(reunions_router)
    application.include_router(privacy_router)
    application.include_router(affection_router)

    @application.api_route(
        "/api",
        methods=_API_FALLBACK_METHODS,
        include_in_schema=False,
    )
    @application.api_route(
        "/api/{full_path:path}",
        methods=_API_FALLBACK_METHODS,
        include_in_schema=False,
    )
    def api_not_found(full_path: str = "") -> None:
        """Garante 404 JSON para qualquer `/api/*` desconhecida (nunca `index.html`)."""
        _ = full_path
        raise AppError(
            status_code=404,
            code=ErrorCode.NOT_FOUND,
            message="Recurso não encontrado.",
        )

    static_dir = _resolve_static_dir(static_dir_override)
    if static_dir is not None:
        assets_dir = static_dir / "assets"
        if assets_dir.is_dir():
            application.mount(
                "/assets",
                StaticFiles(directory=str(assets_dir)),
                name="assets",
            )

        @application.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str) -> FileResponse:
            """Serve estáticos ou `index.html` apenas fora do prefixo `/api`."""
            if full_path == "api" or full_path.startswith("api/"):
                raise AppError(
                    status_code=404,
                    code=ErrorCode.NOT_FOUND,
                    message="Recurso não encontrado.",
                )
            if full_path:
                candidate = (static_dir / full_path).resolve()
                if candidate.is_relative_to(static_dir) and candidate.is_file():
                    headers = (
                        {"Cache-Control": "no-cache"}
                        if full_path in _NO_CACHE_STATIC_FILES
                        else None
                    )
                    return FileResponse(str(candidate), headers=headers)
            return FileResponse(
                str(static_dir / "index.html"),
                headers={"Cache-Control": "no-cache"},
            )

    return application


app = create_app()
