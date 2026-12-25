"""Limpeza periódica em lotes de registros expirados (`DATABASE.md` §4 / `DEPLOYMENT.md` §4).

Uso:
    python scripts/cleanup_expired.py [--dry-run] [--batch-size 500]

Lê `DATABASE_URL` do ambiente (aceita prefixo `postgresql+psycopg://` ou `postgresql://`).
Emite apenas JSON estruturado com contagens (zero PII).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from typing import Any

import psycopg

DEFAULT_BATCH_SIZE = 500
_PSYCOPG_PREFIX = "postgresql+psycopg://"

_COUNT_SQL: dict[str, str] = {
    "idempotency_keys": (
        "SELECT COUNT(*) FROM idempotency_keys WHERE expires_at < NOW()"
    ),
    "user_sessions": (
        "SELECT COUNT(*) FROM user_sessions "
        "WHERE expires_at < NOW() - INTERVAL '7 days' "
        "OR (revoked_at IS NOT NULL AND revoked_at < NOW() - INTERVAL '7 days')"
    ),
    "reunion_qr_tokens": (
        "SELECT COUNT(*) FROM reunion_qr_tokens q "
        "LEFT JOIN reunion_sessions s ON s.id = q.reunion_session_id "
        "WHERE q.grace_until < NOW() - INTERVAL '24 hours' "
        "OR s.status <> 'CHALLENGE_OPEN'"
    ),
    "invites": (
        "SELECT COUNT(*) FROM invites "
        "WHERE (status <> 'PENDING' "
        "       AND COALESCE(resolved_at, expires_at) < NOW() - INTERVAL '30 days') "
        "OR (status = 'PENDING' AND expires_at < NOW() - INTERVAL '30 days')"
    ),
    "reunion_sessions": (
        "SELECT COUNT(*) FROM reunion_sessions "
        "WHERE status <> 'CHALLENGE_OPEN' "
        "AND COALESCE(closed_at, expires_at) < NOW() - INTERVAL '30 days'"
    ),
}

_DELETE_BATCH_SQL: dict[str, str] = {
    "idempotency_keys": (
        "WITH target AS ("
        "  SELECT id FROM idempotency_keys WHERE expires_at < NOW() LIMIT %s"
        ") DELETE FROM idempotency_keys t USING target WHERE t.id = target.id"
    ),
    "user_sessions": (
        "WITH target AS ("
        "  SELECT id FROM user_sessions "
        "  WHERE expires_at < NOW() - INTERVAL '7 days' "
        "  OR (revoked_at IS NOT NULL AND revoked_at < NOW() - INTERVAL '7 days') "
        "  LIMIT %s"
        ") DELETE FROM user_sessions t USING target WHERE t.id = target.id"
    ),
    "reunion_qr_tokens": (
        "WITH target AS ("
        "  SELECT q.id FROM reunion_qr_tokens q "
        "  LEFT JOIN reunion_sessions s ON s.id = q.reunion_session_id "
        "  WHERE q.grace_until < NOW() - INTERVAL '24 hours' "
        "  OR s.status <> 'CHALLENGE_OPEN' "
        "  LIMIT %s"
        ") DELETE FROM reunion_qr_tokens t USING target WHERE t.id = target.id"
    ),
    "invites": (
        "WITH target AS ("
        "  SELECT id FROM invites "
        "  WHERE (status <> 'PENDING' "
        "         AND COALESCE(resolved_at, expires_at) < NOW() - INTERVAL '30 days') "
        "  OR (status = 'PENDING' AND expires_at < NOW() - INTERVAL '30 days') "
        "  LIMIT %s"
        ") DELETE FROM invites t USING target WHERE t.id = target.id"
    ),
    "reunion_sessions": (
        "WITH target AS ("
        "  SELECT id FROM reunion_sessions "
        "  WHERE status <> 'CHALLENGE_OPEN' "
        "  AND COALESCE(closed_at, expires_at) < NOW() - INTERVAL '30 days' "
        "  LIMIT %s"
        ") DELETE FROM reunion_sessions t USING target WHERE t.id = target.id"
    ),
}

CLEANUP_ORDER: tuple[str, ...] = (
    "idempotency_keys",
    "user_sessions",
    "reunion_qr_tokens",
    "invites",
    "reunion_sessions",
)


def normalize_libpq_dsn(raw_url: str) -> str:
    """Converte URL SQLAlchemy `postgresql+psycopg://` em DSN aceito pelo `psycopg` v3."""
    cleaned = raw_url.strip()
    if cleaned.startswith(_PSYCOPG_PREFIX):
        return "postgresql://" + cleaned[len(_PSYCOPG_PREFIX) :]
    if cleaned.startswith(("postgresql://", "postgres://")):
        return cleaned
    msg = "DATABASE_URL deve usar PostgreSQL (postgresql:// ou postgresql+psycopg://)."
    raise ValueError(msg)


def run_cleanup(
    conn: psycopg.Connection[Any],
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    dry_run: bool = False,
) -> dict[str, int]:
    """Executa contagem (`dry_run=True`) ou remoção em lotes das 5 tabelas temporais."""
    if batch_size < 1:
        msg = "batch_size deve ser >= 1."
        raise ValueError(msg)

    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        for table_name in CLEANUP_ORDER:
            if dry_run:
                cur.execute(_COUNT_SQL[table_name])
                row = cur.fetchone()
                counts[table_name] = int(row[0]) if row else 0
                continue

            deleted_total = 0
            delete_sql = _DELETE_BATCH_SQL[table_name]
            while True:
                cur.execute(delete_sql, (batch_size,))
                batch_deleted = max(0, int(cur.rowcount or 0))
                deleted_total += batch_deleted
                if batch_deleted < batch_size:
                    break
            counts[table_name] = deleted_total

    if dry_run:
        conn.rollback()
    else:
        conn.commit()

    return counts


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Limpa em lotes registros expirados do PostgreSQL (sem apagar reunions).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Apenas contabiliza os registros elegíveis sem deletar.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help="Tamanho do lote de remoção por iteração (default: 500).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada CLI com saída JSON estruturada sem PII."""
    args = _parse_args(argv)
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        error_payload = {
            "event": "cleanup_error",
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "error": "DATABASE_URL não configurada.",
        }
        print(json.dumps(error_payload), file=sys.stderr)
        return 2

    dsn = normalize_libpq_dsn(raw_url)
    with psycopg.connect(dsn, connect_timeout=10) as conn:
        counts = run_cleanup(conn, batch_size=args.batch_size, dry_run=bool(args.dry_run))

    payload = {
        "event": "cleanup_expired",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "dry_run": bool(args.dry_run),
        "batch_size": int(args.batch_size),
        "counts": counts,
        "total": sum(counts.values()),
    }
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
