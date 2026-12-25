"""Testes reais em PostgreSQL 16 para `scripts/cleanup_expired.py` (`DATABASE.md` §4)."""

from __future__ import annotations

import importlib.util
from datetime import timedelta
from typing import Any
from uuid import uuid4

import psycopg
from sqlalchemy import text

from app.core.security import sha256_hex
from app.db.session import get_engine, server_now
from tests.conftest import REPO_ROOT, _to_libpq_dsn


def _load_cleanup_module() -> Any:
    script_path = REPO_ROOT / "scripts" / "cleanup_expired.py"
    spec = importlib.util.spec_from_file_location("cleanup_expired", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cleanup_expired_dry_run_and_preserves_active_and_reunions(db_clean: str) -> None:
    """`dry_run=True` não apaga; `dry_run=False` remove só vencidos e preserva `reunions`."""
    cleanup = _load_cleanup_module()
    engine = get_engine()

    user_a = uuid4()
    user_b = uuid4()
    pair_id = uuid4()
    old_session_id = uuid4()
    active_session_id = uuid4()
    reunion_id = uuid4()
    old_user_session_id = uuid4()
    revoked_user_session_id = uuid4()
    active_user_session_id = uuid4()
    old_resolved_invite_id = uuid4()
    old_pending_invite_id = uuid4()
    fresh_pending_invite_id = uuid4()
    old_qr_id = uuid4()
    closed_session_qr_id = uuid4()
    active_qr_id = uuid4()

    with engine.begin() as conn:
        now = server_now(conn)
        old_31d = now - timedelta(days=31)
        old_8d = now - timedelta(days=8)
        old_2d = now - timedelta(days=2)
        old_25h = now - timedelta(hours=25)
        future_14d = now + timedelta(days=14)
        future_24h = now + timedelta(hours=24)

        for uid, email, name in (
            (user_a, "cleanup.a@example.test", "Ana Limpeza"),
            (user_b, "cleanup.b@example.test", "Beto Limpeza"),
        ):
            conn.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, password_hash, display_name, privacy_policy_version, "
                    " terms_accepted_at, privacy_accepted_at) "
                    "VALUES (:id, :email, 'hash-placeholder', :name, '2026-12-24', :ts, :ts)"
                ),
                {"id": uid, "email": email, "name": name, "ts": old_31d},
            )

        conn.execute(
            text(
                "INSERT INTO pairs (id, status, created_at) "
                "VALUES (:pid, 'ACTIVE', :ts)"
            ),
            {"pid": pair_id, "ts": old_31d},
        )
        conn.execute(
            text(
                "INSERT INTO pair_members (pair_id, slot, user_id, membership_status, joined_at) "
                "VALUES (:pid, 1, :ua, 'ACTIVE', :ts), (:pid, 2, :ub, 'ACTIVE', :ts)"
            ),
            {"pid": pair_id, "ua": user_a, "ub": user_b, "ts": old_31d},
        )

        # 1) idempotency_keys: 1 vencida, 1 ativa
        conn.execute(
            text(
                "INSERT INTO idempotency_keys "
                "(user_id, operation, idempotency_key, request_hash, created_at, expires_at) "
                "VALUES (:ua, 'op.old', 'k-old', :rh1, :c_old, :e_old), "
                "       (:ua, 'op.new', 'k-new', :rh2, :now, :e_new)"
            ),
            {
                "ua": user_a,
                "rh1": sha256_hex("old"),
                "rh2": sha256_hex("new"),
                "c_old": old_31d,
                "e_old": old_2d,
                "now": now,
                "e_new": future_24h,
            },
        )

        # 2) user_sessions: 1 expirada > 7d, 1 revogada > 7d, 1 ativa
        conn.execute(
            text(
                "INSERT INTO user_sessions "
                "(id, user_id, token_hash, created_at, last_seen_at, expires_at, revoked_at) "
                "VALUES (:s_exp, :ua, :th1, :c_old, :c_old, :e_old, NULL), "
                "       (:s_rev, :ua, :th2, :c_old, :c_old, :f14, :e_old), "
                "       (:s_act, :ua, :th3, :now, :now, :f14, NULL)"
            ),
            {
                "s_exp": old_user_session_id,
                "s_rev": revoked_user_session_id,
                "s_act": active_user_session_id,
                "ua": user_a,
                "th1": sha256_hex("s1"),
                "th2": sha256_hex("s2"),
                "th3": sha256_hex("s3"),
                "c_old": old_31d,
                "e_old": old_8d,
                "now": now,
                "f14": future_14d,
            },
        )

        # 3) invites: 1 resolvida > 30d, 1 pendente expirada > 30d, 1 pendente fresca
        conn.execute(
            text(
                "INSERT INTO invites "
                "(id, creator_id, accepted_by_id, pair_id, token_hash, status, "
                " created_at, expires_at, resolved_at) "
                "VALUES (:i_res, :ua, :ub, :pid, :th1, 'ACCEPTED', :c_old, :e_old, :e_old), "
                "       (:i_pen_old, :ua, NULL, NULL, :th2, 'PENDING', :c_old, :e_old, NULL), "
                "       (:i_pen_new, :ub, NULL, NULL, :th3, 'PENDING', :now, :f24, NULL)"
            ),
            {
                "i_res": old_resolved_invite_id,
                "i_pen_old": old_pending_invite_id,
                "i_pen_new": fresh_pending_invite_id,
                "ua": user_a,
                "ub": user_b,
                "pid": pair_id,
                "th1": sha256_hex("inv1"),
                "th2": sha256_hex("inv2"),
                "th3": sha256_hex("inv3"),
                "c_old": old_31d - timedelta(days=2),
                "e_old": old_31d,
                "now": now,
                "f24": future_24h,
            },
        )

        # 4) reunion_sessions: 1 fechada > 30d (com reunion ligada!), 1 aberta
        conn.execute(
            text(
                "INSERT INTO reunion_sessions "
                "(id, pair_id, initiator_id, confirmer_id, short_code_hmac, status, close_reason, "
                " created_at, expires_at, closed_at) "
                "VALUES (:rs_old, :pid, :ua, :ub, :sc1, 'BOTH_CONFIRMED', 'CONFIRMED', "
                "        :c_old, :e_old, :closed_old), "
                "       (:rs_act, :pid, :ua, NULL, :sc2, 'CHALLENGE_OPEN', NULL, "
                "        :now, :f24, NULL)"
            ),
            {
                "rs_old": old_session_id,
                "rs_act": active_session_id,
                "pid": pair_id,
                "ua": user_a,
                "ub": user_b,
                "sc1": sha256_hex("sc1"),
                "sc2": sha256_hex("sc2"),
                "c_old": old_31d - timedelta(minutes=5),
                "e_old": old_31d - timedelta(minutes=2),
                "closed_old": old_31d,
                "now": now,
                "f24": future_24h,
            },
        )

        # Registro de reencontro append-only vinculado à sessão antiga (NÃO pode ser apagado!)
        conn.execute(
            text(
                "INSERT INTO reunions (id, pair_id, reunion_session_id, confirmed_at, origin_type) "
                "VALUES (:rid, :pid, :sid, :ts, 'SURPRISE')"
            ),
            {"rid": reunion_id, "pid": pair_id, "sid": old_session_id, "ts": old_31d},
        )

        # 5) reunion_qr_tokens: 1 expirado > 24h na sessão aberta, 1 em sessão fechada, 1 válido
        conn.execute(
            text(
                "INSERT INTO reunion_qr_tokens "
                "(id, reunion_session_id, sequence_no, token_hmac, created_at, "
                " expires_at, grace_until) "
                "VALUES (:q_old, :rs_act, 1, :th1, :c_old, :e_old, :g_old), "
                "       (:q_closed, :rs_old, 1, :th2, :now, :f24, :f24), "
                "       (:q_act, :rs_act, 2, :th3, :now, :f24, :f24)"
            ),
            {
                "q_old": old_qr_id,
                "q_closed": closed_session_qr_id,
                "q_act": active_qr_id,
                "rs_act": active_session_id,
                "rs_old": old_session_id,
                "th1": sha256_hex("qr1"),
                "th2": sha256_hex("qr2"),
                "th3": sha256_hex("qr3"),
                "c_old": old_25h - timedelta(minutes=2),
                "e_old": old_25h - timedelta(minutes=1),
                "g_old": old_25h,
                "now": now,
                "f24": future_24h,
            },
        )

    dsn = _to_libpq_dsn(db_clean)
    with psycopg.connect(dsn) as conn:
        dry_counts = cleanup.run_cleanup(conn, batch_size=2, dry_run=True)
        assert dry_counts == {
            "idempotency_keys": 1,
            "user_sessions": 2,
            "reunion_qr_tokens": 2,
            "invites": 2,
            "reunion_sessions": 1,
        }

        # dry_run não apagou nada
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM idempotency_keys")
            assert cur.fetchone()[0] == 2
            cur.execute("SELECT COUNT(*) FROM reunion_sessions")
            assert cur.fetchone()[0] == 2

        real_counts = cleanup.run_cleanup(conn, batch_size=1, dry_run=False)
        assert real_counts == dry_counts

    with engine.begin() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM idempotency_keys")).scalar_one() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM user_sessions")).scalar_one() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM reunion_qr_tokens")).scalar_one() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM invites")).scalar_one() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM reunion_sessions")).scalar_one() == 1

        # Reencontro preservado com reunion_session_id = NULL (ON DELETE SET NULL)
        reunion_row = conn.execute(
            text("SELECT id, reunion_session_id FROM reunions WHERE id = :rid"),
            {"rid": reunion_id},
        ).one()
        assert reunion_row.id == reunion_id
        assert reunion_row.reunion_session_id is None
