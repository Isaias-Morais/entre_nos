#!/usr/bin/env python3
"""Exporta o schema OpenAPI da aplicação FastAPI de forma determinística.

Não conecta ao banco de dados e não requer segredos reais em ambiente local/CI.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
DEFAULT_OUTPUT = REPO_ROOT / "frontend" / "openapi.json"


def export_openapi(output_path: Path) -> None:
    """Gera o arquivo JSON OpenAPI ordenado e determinístico."""
    os.environ["ENV"] = "development"
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+psycopg://placeholder:placeholder@127.0.0.1:5432/entrenos_openapi",
    )
    os.environ.setdefault(
        "SECRET_KEY",
        "openapi-export-placeholder-secret-key-not-for-runtime-0123456789",
    )

    backend_str = str(BACKEND_DIR)
    if backend_str not in sys.path:
        sys.path.insert(0, backend_str)

    from app.core.config import get_settings
    from app.main import create_app

    get_settings.cache_clear()
    application = create_app()
    schema = application.openapi()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    output_path.write_text(serialized, encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Exporta o schema OpenAPI determinístico do backend Entre Nós."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Caminho de saída do JSON OpenAPI (padrão: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()
    export_openapi(args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
