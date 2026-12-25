"""Regressão arquitetural (`ARQ-02`/`ARQ-05`), `TF-04`/`05`/`07` e stress Argon2id."""

from __future__ import annotations

import ast
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.rate_limit import GENERAL_READ_IP_LIMIT, GLOBAL_IP_LIMIT, rate_limiter
from app.core.security import reconfigure_hash_semaphore
from app.db.session import get_engine, server_now
from app.main import app
from app.modules.meetings import service as meetings_service
from tests.conftest import (
    BACKEND_DIR,
    TEST_APP_ORIGIN,
    AuthActor,
    make_idem_key,
    make_test_secret,
)

EXPECTED_CSP_FRAGMENTS = (
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "worker-src 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
)


def _assert_security_envelope(
    response: Any,
    *,
    expected_status: int,
    expected_code: str,
) -> dict[str, Any]:
    assert response.status_code == expected_status, response.text
    assert response.headers.get("x-request-id")
    csp = response.headers.get("content-security-policy", "")
    for fragment in EXPECTED_CSP_FRAGMENTS:
        assert fragment in csp, f"CSP ausente: {fragment} em {csp!r}"
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("referrer-policy") == "no-referrer"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("cache-control") == "no-store"

    payload: dict[str, Any] = response.json()
    assert "error" in payload
    err = payload["error"]
    assert err["code"] == expected_code
    assert isinstance(err["message"], str) and err["message"].strip()
    assert err["request_id"] == response.headers.get("x-request-id")
    return payload


def test_arq05_routers_have_zero_sql_and_repositories_have_zero_commit() -> None:
    """ARQ-05: routers sem SQL direto e repositories sem `.commit()`."""
    modules_dir = BACKEND_DIR / "app" / "modules"
    router_files = sorted(modules_dir.glob("*/router.py"))
    repository_files = sorted(modules_dir.glob("*/repository.py"))

    assert router_files, "Nenhum router.py encontrado em backend/app/modules/*/"
    assert repository_files, "Nenhum repository.py encontrado em backend/app/modules/*/"

    forbidden_router_calls = {"select", "execute", "query"}
    router_violations: list[str] = []
    for router_path in router_files:
        tree = ast.parse(router_path.read_text(encoding="utf-8"), filename=str(router_path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if isinstance(func, ast.Name) and func.id in forbidden_router_calls:
                router_violations.append(f"{router_path.name}:{node.lineno} call {func.id}()")
            elif isinstance(func, ast.Attribute) and func.attr in forbidden_router_calls:
                router_violations.append(f"{router_path.name}:{node.lineno} call .{func.attr}()")

    assert not router_violations, f"SQL proibido em routers: {router_violations}"

    repo_violations: list[str] = []
    for repo_path in repository_files:
        tree = ast.parse(repo_path.read_text(encoding="utf-8"), filename=str(repo_path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "commit"
            ):
                repo_violations.append(f"{repo_path.name}:{node.lineno} call .commit()")

    assert not repo_violations, f".commit() proibido em repositories: {repo_violations}"


def test_arq02_security_headers_and_envelope_on_401_403_404_429_500(
    db_clean: str,
    register_actor: Callable[..., AuthActor],
    client_factory: Callable[..., TestClient],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ARQ-02: envelope JSON e headers de segurança em 401, 403, 404, 429 e 500."""
    _ = db_clean
    anon = client_factory(client_ip="10.10.0.1")

    # 401 — sem sessão
    _assert_security_envelope(
        anon.get("/api/v1/home"),
        expected_status=401,
        expected_code="UNAUTHENTICATED",
    )

    # 403 — CSRF ausente/inválido
    actor = register_actor("Arq403", client_ip="10.10.0.2")
    _assert_security_envelope(
        actor.client.post(
            "/api/v1/invites",
            headers=actor.headers(include_csrf=False, idempotency_key=make_idem_key()),
        ),
        expected_status=403,
        expected_code="CSRF_INVALID",
    )

    # 404 — rota /api desconhecida
    _assert_security_envelope(
        anon.get("/api/v1/nao-existe"),
        expected_status=404,
        expected_code="NOT_FOUND",
    )

    # 429 — exceder GENERAL_READ_IP_LIMIT (TestClient sem proxy confiável resolve IP "testclient")
    rl_ip = "testclient"
    for _ in range(GENERAL_READ_IP_LIMIT.max_requests):
        allowed, _retry = rate_limiter.check(rl_ip, GENERAL_READ_IP_LIMIT)
        assert allowed
    actor_rl = register_actor("Arq429", client_ip=rl_ip)
    resp_429 = actor_rl.client.get("/api/v1/home")
    _assert_security_envelope(resp_429, expected_status=429, expected_code="RATE_LIMITED")
    assert resp_429.headers.get("retry-after")
    rate_limiter.reset(rl_ip, GENERAL_READ_IP_LIMIT)

    # 429 também no middleware global (GLOBAL_IP_LIMIT)
    global_ip = "testclient"
    for _ in range(GLOBAL_IP_LIMIT.max_requests):
        allowed, _retry = rate_limiter.check(global_ip, GLOBAL_IP_LIMIT)
        if not allowed:
            break
    global_client = client_factory(client_ip=global_ip)
    _assert_security_envelope(
        global_client.get("/api/v1/home"),
        expected_status=429,
        expected_code="RATE_LIMITED",
    )
    rate_limiter.reset(global_ip, GLOBAL_IP_LIMIT)

    # 500 — erro inesperado simulado sem vazar stack trace nem detalhe interno
    internal_marker = "INTERNAL_STACK_MARKER_DO_NOT_LEAK"

    def _boom(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError(internal_marker)

    monkeypatch.setattr(meetings_service, "get_home", _boom)
    with TestClient(
        app,
        base_url=TEST_APP_ORIGIN,
        headers={"Origin": TEST_APP_ORIGIN, "X-Forwarded-For": "10.10.0.50"},
        raise_server_exceptions=False,
    ) as client_500:
        client_500.cookies.set("session_id", actor.session_cookie)
        resp_500 = client_500.get("/api/v1/home")
        _assert_security_envelope(resp_500, expected_status=500, expected_code="INTERNAL_ERROR")
        body_text = resp_500.text
        assert "Traceback" not in body_text
        assert "RuntimeError" not in body_text
        assert internal_marker not in body_text


def test_tf04_empty_home_overdue_date_and_optional_partner_timezone(
    register_actor: Callable[..., AuthActor],
) -> None:
    """TF-04: Home vazia, data ultrapassada sem auto-zerar e fuso opcional sem e-mail."""
    actor_a = register_actor("Tf04A", timezone_iana="America/Sao_Paulo", client_ip="10.20.1.1")
    client_b = actor_a.client.__class__(
        app,
        base_url=TEST_APP_ORIGIN,
        headers={"Origin": TEST_APP_ORIGIN, "X-Forwarded-For": "10.20.1.2"},
    )
    try:
        reg_b = client_b.post(
            "/api/v1/auth/register",
            json={
                "email": "tf04b@example.test",
                "password": make_test_secret("Tf04B"),
                "display_name": "Beto SemFuso",
                "timezone_iana": None,
                "accept_terms": True,
                "accept_privacy": True,
                "privacy_policy_version": "2026-12-24",
            },
        )
        assert reg_b.status_code == 201, reg_b.text
        csrf_b = reg_b.json()["csrf_token"]

        inv = actor_a.client.post(
            "/api/v1/invites",
            headers=actor_a.headers(idempotency_key=make_idem_key()),
        )
        assert inv.status_code == 201, inv.text
        token = inv.json()["invite_url"].split("#", 1)[1]

        acc = client_b.post(
            "/api/v1/invites/accept",
            json={"token": token, "consent_accepted": True},
            headers={
                "Origin": TEST_APP_ORIGIN,
                "X-CSRF-Token": csrf_b,
                "Idempotency-Key": make_idem_key(),
            },
        )
        assert acc.status_code == 201, acc.text

        # Home inicial sem histórico
        home_a = actor_a.client.get("/api/v1/home")
        assert home_a.status_code == 200, home_a.text
        data_a = home_a.json()
        assert data_a["state"] == "active"
        assert data_a["last_reunion_at_utc"] is None
        assert data_a["days_since_last"] is None
        assert data_a["reunion_today"] is False
        assert data_a["is_meeting_overdue"] is False
        assert data_a["partner"]["timezone_iana"] is None
        assert "email" not in data_a["partner"]
        assert "tf04b@example.test" not in home_a.text

        # Parceiro B vê fuso informado de A, sem e-mail de A
        home_b = client_b.get("/api/v1/home")
        assert home_b.status_code == 200, home_b.text
        data_b = home_b.json()
        assert data_b["partner"]["timezone_iana"] == "America/Sao_Paulo"
        assert "email" not in data_b["partner"]
        assert actor_a.email not in home_b.text

        # Data ultrapassada deve manter scheduled_for_utc e marcar is_meeting_overdue=True
        past_resp = actor_a.client.put(
            "/api/v1/pairs/active/planned-meeting",
            json={
                "scheduled_for_local": "2020-01-01T18:00:00",
                "timezone_iana": "America/Sao_Paulo",
                "version": 0,
            },
            headers=actor_a.headers(idempotency_key=make_idem_key()),
        )
        assert past_resp.status_code == 200, past_resp.text

        overdue_home = actor_a.client.get("/api/v1/home")
        assert overdue_home.status_code == 200, overdue_home.text
        overdue_data = overdue_home.json()
        assert overdue_data["is_meeting_overdue"] is True
        assert overdue_data["planned_meeting"]["scheduled_for_utc"] is not None
    finally:
        client_b.close()


def test_tf05_reunion_today_cancel_expiry_reload_and_qr_rotation(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    """TF-05: janela 24 h, cancelamento, TTL 3 min, reload sem short_code e rotação 20 s."""
    actor_a, actor_b, pair_id, _ = active_pair_factory("tf05")
    engine = get_engine()

    # 1) Inicia sessão, checa reload sem short_code e rotação após > 20 s
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert start.status_code == 201, start.text
    s_data = start.json()
    session_id = s_data["session_id"]
    qr_initial = s_data["qr_payload"]
    short_code = s_data["short_code"]
    assert qr_initial
    assert short_code

    # Reload imediato nunca devolve short_code e não rotaciona antes de 20 s
    poll_before = actor_a.client.get(f"/api/v1/reunion-sessions/{session_id}")
    assert poll_before.status_code == 200, poll_before.text
    assert "short_code" not in poll_before.json()
    assert poll_before.json()["qr_payload"] is None

    # Simula passagem de > 20 s no QR atual e valida rotação automática no polling
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE reunion_qr_tokens "
                "SET created_at = NOW() - INTERVAL '25 seconds', "
                "    expires_at = NOW() - INTERVAL '5 seconds', "
                "    grace_until = NOW() "
                "WHERE reunion_session_id = :sid"
            ),
            {"sid": session_id},
        )
    poll_rotated = actor_a.client.get(f"/api/v1/reunion-sessions/{session_id}")
    assert poll_rotated.status_code == 200, poll_rotated.text
    rotated_data = poll_rotated.json()
    assert "short_code" not in rotated_data
    assert rotated_data["qr_payload"] is not None
    assert rotated_data["qr_payload"] != qr_initial

    # Confirma via QR rotacionado e verifica reunion_today True -> False após >= 24 h UTC
    confirm = actor_b.client.post(
        f"/api/v1/reunion-sessions/{session_id}/confirm",
        json={"evidence_type": "qr_token", "payload": rotated_data["qr_payload"]},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert confirm.status_code == 200, confirm.text
    assert actor_a.client.get("/api/v1/home").json()["reunion_today"] is True

    with engine.begin() as conn:
        now = conn.execute(text("SELECT NOW()")).scalar_one()
        old_ts = now - timedelta(hours=24, minutes=1)
        conn.execute(
            text("UPDATE pairs SET last_reunion_at = :ts WHERE id = :pid"),
            {"ts": old_ts, "pid": str(pair_id)},
        )
        conn.execute(
            text("UPDATE reunions SET confirmed_at = :ts WHERE pair_id = :pid"),
            {"ts": old_ts, "pid": str(pair_id)},
        )
    home_after_24h = actor_a.client.get("/api/v1/home")
    assert home_after_24h.status_code == 200
    assert home_after_24h.json()["reunion_today"] is False
    assert home_after_24h.json()["days_since_last"] == 1

    # 2) Cancelamento em 1 toque (USER_CANCELLED) apaga QR tokens e bloqueia confirmação
    s_cancel = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert s_cancel.status_code == 201, s_cancel.text
    cancel_id = s_cancel.json()["session_id"]
    cancel_qr = s_cancel.json()["qr_payload"]

    cancelled = actor_a.client.post(
        f"/api/v1/reunion-sessions/{cancel_id}/cancel",
        headers=actor_a.headers(),
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["close_reason"] == "USER_CANCELLED"

    with engine.begin() as conn:
        qr_count = conn.execute(
            text("SELECT COUNT(*) FROM reunion_qr_tokens WHERE reunion_session_id = :sid"),
            {"sid": cancel_id},
        ).scalar_one()
        assert qr_count == 0

    confirm_after_cancel = actor_b.client.post(
        f"/api/v1/reunion-sessions/{cancel_id}/confirm",
        json={"evidence_type": "qr_token", "payload": cancel_qr},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    _assert_security_envelope(
        confirm_after_cancel,
        expected_status=409,
        expected_code="SESSION_NOT_OPEN",
    )

    # 3) Sessão expirada (> 3 min) -> EXPIRED + TTL_EXPIRED e 410 SESSION_EXPIRED
    s_exp = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert s_exp.status_code == 201, s_exp.text
    exp_id = s_exp.json()["session_id"]
    exp_qr = s_exp.json()["qr_payload"]

    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE reunion_sessions "
                "SET created_at = NOW() - INTERVAL '5 minutes', "
                "    expires_at = NOW() - INTERVAL '2 minutes' "
                "WHERE id = :sid"
            ),
            {"sid": exp_id},
        )

    confirm_expired = actor_b.client.post(
        f"/api/v1/reunion-sessions/{exp_id}/confirm",
        json={"evidence_type": "qr_token", "payload": exp_qr},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    _assert_security_envelope(
        confirm_expired,
        expected_status=410,
        expected_code="SESSION_EXPIRED",
    )

    with engine.begin() as conn:
        row = conn.execute(
            text("SELECT status, close_reason FROM reunion_sessions WHERE id = :sid"),
            {"sid": exp_id},
        ).one()
        assert row.status == "EXPIRED"
        assert row.close_reason == "TTL_EXPIRED"
        qr_left = conn.execute(
            text("SELECT COUNT(*) FROM reunion_qr_tokens WHERE reunion_session_id = :sid"),
            {"sid": exp_id},
        ).scalar_one()
        assert qr_left == 0


def test_tf07_end_pair_cancels_session_clears_meeting_and_allows_reinvite(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    """TF-07: encerrar vínculo cancela sessão (PAIR_ENDED), limpa data e libera novo convite."""
    actor_a, actor_b, pair_id, _ = active_pair_factory("tf07")
    engine = get_engine()

    # Planeja encontro futuro e abre sessão antes de encerrar o vínculo
    with engine.begin() as conn:
        future_local = (server_now(conn) + timedelta(days=5)).strftime("%Y-%m-%dT19:00:00")

    put_resp = actor_a.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": future_local,
            "timezone_iana": "America/Sao_Paulo",
            "version": 0,
        },
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert put_resp.status_code == 200, put_resp.text

    session_resp = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert session_resp.status_code == 201, session_resp.text
    open_session_id = session_resp.json()["session_id"]

    # Encerra o vínculo
    end_resp = actor_a.client.post(
        f"/api/v1/pairs/{pair_id}/end",
        json={"confirm": True},
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert end_resp.status_code == 200, end_resp.text
    assert end_resp.json()["status"] == "ENDED"

    # Sessão cancelada com PAIR_ENDED e planned_meeting limpo
    with engine.begin() as conn:
        s_row = conn.execute(
            text("SELECT status, close_reason FROM reunion_sessions WHERE id = :sid"),
            {"sid": open_session_id},
        ).one()
        assert s_row.status == "CANCELLED"
        assert s_row.close_reason == "PAIR_ENDED"

        qr_left = conn.execute(
            text("SELECT COUNT(*) FROM reunion_qr_tokens WHERE reunion_session_id = :sid"),
            {"sid": open_session_id},
        ).scalar_one()
        assert qr_left == 0

        pm_row = conn.execute(
            text(
                "SELECT scheduled_for, timezone_iana "
                "FROM planned_meetings WHERE pair_id = :pid"
            ),
            {"pid": str(pair_id)},
        ).one()
        assert pm_row.scheduled_for is None
        assert pm_row.timezone_iana is None

    # Contas preservadas e histórico movido para /pairs/previous (somente leitura)
    for actor in (actor_a, actor_b):
        me = actor.client.get("/api/v1/auth/me")
        assert me.status_code == 200
        prev = actor.client.get("/api/v1/pairs/previous")
        assert prev.status_code == 200
        prev_items = prev.json()["items"]
        assert len(prev_items) == 1
        assert prev_items[0]["pair_id"] == str(pair_id)
        assert prev_items[0]["status"] == "ENDED"

        write_blocked = actor.client.put(
            "/api/v1/pairs/active/planned-meeting",
            json={
                "scheduled_for_local": future_local,
                "timezone_iana": "America/Sao_Paulo",
                "version": 0,
            },
            headers=actor.headers(idempotency_key=make_idem_key()),
        )
        assert write_blocked.status_code == 409
        assert write_blocked.json()["error"]["code"] == "PAIR_NOT_ACTIVE"

    # Ambos livres para criar e aceitar novo convite
    new_inv = actor_b.client.post(
        "/api/v1/invites",
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert new_inv.status_code == 201, new_inv.text
    new_token = new_inv.json()["invite_url"].split("#", 1)[1]
    new_acc = actor_a.client.post(
        "/api/v1/invites/accept",
        json={"token": new_token, "consent_accepted": True},
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert new_acc.status_code == 201, new_acc.text
    assert new_acc.json()["pair_id"] != str(pair_id)


def test_argon2id_5x_concurrent_logins_keep_healthz_200_and_pool_bounded(
    register_actor: Callable[..., AuthActor],
    client_factory: Callable[..., TestClient],
) -> None:
    """Gate F13: 5 logins Argon2id simultâneos sem 500, sem esgotar pool e /healthz 200."""
    reconfigure_hash_semaphore(2)
    actors = [
        register_actor(f"Stress{i}", client_ip=f"10.30.0.{i + 1}")
        for i in range(5)
    ]

    def _do_login(idx: int) -> int:
        actor = actors[idx]
        with TestClient(
            app,
            base_url=TEST_APP_ORIGIN,
            headers={"Origin": TEST_APP_ORIGIN, "X-Forwarded-For": f"10.30.1.{idx + 1}"},
        ) as client:
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": actor.email, "password": actor.secret},
            )
            return resp.status_code

    def _check_health(_idx: int) -> int:
        client = client_factory(client_ip="10.30.2.1")
        return client.get("/healthz").status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        login_futures = [pool.submit(_do_login, i) for i in range(5)]
        health_futures = [pool.submit(_check_health, i) for i in range(3)]
        login_statuses = [f.result() for f in login_futures]
        health_statuses = [f.result() for f in health_futures]

    assert all(code == 200 for code in health_statuses), health_statuses
    assert all(code == 200 for code in login_statuses), login_statuses

    pool_status = get_engine().pool
    assert pool_status.checkedout() == 0
    assert pool_status.size() <= 8
