"""Testes de fluxos completos da API, middlewares, Argon2id e extensibilidade (`ARQ-02..10`)."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core import security
from app.core.errors import AppError, ErrorCode
from app.core.middleware import CONTENT_SECURITY_POLICY, MAX_PAYLOAD_BYTES
from app.db.session import SessionLocal, server_now
from app.main import app
from app.modules.meetings.models import PlannedMeeting
from app.modules.reunions import service as reunion_service
from app.modules.reunions.models import Reunion, ReunionQrToken, ReunionSession
from app.modules.reunions.schemas import ReunionConfirmRequest
from app.modules.reunions.verifiers import VerificationOutcome, VerificationStatus
from tests.conftest import AuthActor, build_client, make_idem_key, make_test_secret

# ---------------------------------------------------------------------------
# Testes rápidos sem dependência de banco (healthz, ARQ-02, ARQ-03, ARQ-04)
# ---------------------------------------------------------------------------


def _assert_security_headers(headers: object, *, expect_no_store: bool = False) -> None:
    hdr = headers  # type: ignore[assignment]
    assert hdr.get("x-request-id")
    assert hdr.get("content-security-policy") == CONTENT_SECURITY_POLICY
    assert hdr.get("x-content-type-options") == "nosniff"
    assert hdr.get("referrer-policy") == "no-referrer"
    assert hdr.get("x-frame-options") == "DENY"
    assert hdr.get("permissions-policy")
    if expect_no_store:
        assert hdr.get("cache-control") == "no-store"


def test_arq02_and_arq03_healthz_headers_and_api_404_json() -> None:
    with TestClient(app, base_url="http://localhost:5173") as client:
        hz = client.get("/healthz")
        assert hz.status_code == 200
        assert hz.json() == {"status": "ok"}
        _assert_security_headers(hz.headers, expect_no_store=True)

        for path in ("/api/v1/inexistente", "/api/qualquer-coisa", "/api"):
            resp = client.get(path)
            assert resp.status_code == 404
            assert "application/json" in resp.headers["content-type"]
            _assert_security_headers(resp.headers)
            err = resp.json()["error"]
            assert err["code"] == "NOT_FOUND"
            assert err["request_id"] == resp.headers["x-request-id"]

        oversized = client.post(
            "/api/v1/auth/login",
            content="x" * (MAX_PAYLOAD_BYTES + 10),
            headers={"Content-Type": "application/json"},
        )
        assert oversized.status_code == 413
        _assert_security_headers(oversized.headers)
        assert oversized.json()["error"]["code"] == "VALIDATION_ERROR"


def test_arq04_argon2id_semaphore_backpressure_503(monkeypatch: pytest.MonkeyPatch) -> None:
    security.reconfigure_hash_semaphore(1)
    monkeypatch.setattr(security, "HASH_SEMAPHORE_TIMEOUT_SECONDS", 0.05)

    sem = security._get_hash_semaphore()
    assert sem.acquire(blocking=False) is True
    try:
        with pytest.raises(AppError) as exc_info:
            security.hash_password(make_test_secret("Busy"))
        err = exc_info.value
        assert err.status_code == 503
        assert err.code == ErrorCode.SERVER_BUSY
        assert err.headers is not None
        assert err.headers.get("Retry-After") == "2"
    finally:
        sem.release()


# ---------------------------------------------------------------------------
# Fluxos completos MVP-04..MVP-08 contra PostgreSQL real
# ---------------------------------------------------------------------------


def test_readyz_returns_ready(client_factory: Callable[..., TestClient]) -> None:
    client = client_factory()
    resp = client.get("/readyz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ready"}
    _assert_security_headers(resp.headers, expect_no_store=True)


def test_auth_lifecycle_csrf_stable_and_duplicate_register_neutral(
    register_actor: Callable[..., AuthActor],
) -> None:
    actor = register_actor("FlowAuth", timezone_iana="America/Sao_Paulo")

    # ARQ-06: GET /me devolve o mesmo csrf_token determinístico (multi-aba / F5)
    me1 = actor.client.get("/api/v1/auth/me")
    me2 = actor.client.get("/api/v1/auth/me")
    assert me1.status_code == 200
    assert me2.status_code == 200
    assert me1.json()["csrf_token"] == actor.csrf_token
    assert me2.json()["csrf_token"] == actor.csrf_token

    # PATCH /me atualiza display_name e timezone_iana
    patch = actor.client.patch(
        "/api/v1/auth/me",
        json={"display_name": "Nome Novo", "timezone_iana": "Europe/Lisbon"},
        headers=actor.headers(),
    )
    assert patch.status_code == 200
    assert patch.json()["user"]["display_name"] == "Nome Novo"
    assert patch.json()["user"]["timezone_iana"] == "Europe/Lisbon"

    # Cadastro duplicado -> erro neutro 400 REGISTRATION_FAILED
    dup_client = build_client(client_ip="10.20.0.2")
    try:
        dup = dup_client.post(
            "/api/v1/auth/register",
            json={
                "email": actor.email.upper(),
                "password": make_test_secret("Outro"),
                "display_name": "Duplicado",
                "accept_terms": True,
                "accept_privacy": True,
                "privacy_policy_version": "2026-12-24",
            },
        )
        assert dup.status_code == 400
        assert dup.json()["error"]["code"] == "REGISTRATION_FAILED"
    finally:
        dup_client.close()

    # Login emite nova sessão (anti-session fixation)
    old_cookie = actor.session_cookie
    login_client = build_client(client_ip="10.20.0.3")
    try:
        login = login_client.post(
            "/api/v1/auth/login",
            json={"email": actor.email, "password": actor.secret},
        )
        assert login.status_code == 200
        new_cookie = login_client.cookies.get("session_id")
        assert new_cookie and new_cookie != old_cookie
    finally:
        login_client.close()


def test_home_unpaired_and_invite_rotation_preview_accept(
    register_actor: Callable[..., AuthActor],
) -> None:
    actor_a = register_actor("FlowA", client_ip="10.21.0.1")
    actor_b = register_actor("FlowB", client_ip="10.21.0.2")

    home_unpaired = actor_a.client.get("/api/v1/home")
    assert home_unpaired.status_code == 200
    assert home_unpaired.json()["state"] == "unpaired"

    inv1 = actor_a.client.post(
        "/api/v1/invites",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert inv1.status_code == 201
    tok1 = inv1.json()["invite_url"].split("#", 1)[1]

    # Gerar novo convite invalida o anterior
    inv2 = actor_a.client.post(
        "/api/v1/invites",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert inv2.status_code == 201
    tok2 = inv2.json()["invite_url"].split("#", 1)[1]

    current = actor_a.client.get("/api/v1/invites/current")
    assert current.status_code == 200
    assert current.json()["invite"]["invite_id"] == inv2.json()["invite_id"]
    assert tok2 not in current.text

    # tok1 inválido
    assert (
        actor_b.client.post(
            "/api/v1/invites/preview",
            json={"token": tok1},
            headers=actor_b.headers(),
        ).status_code
        == 404
    )

    # tok2 preview sem e-mail/ID
    prev = actor_b.client.post(
        "/api/v1/invites/preview",
        json={"token": tok2},
        headers=actor_b.headers(),
    )
    assert prev.status_code == 200
    prev_data = prev.json()
    assert prev_data["inviter_display_name"] == actor_a.display_name
    assert actor_a.email not in prev.text
    assert str(actor_a.user_id) not in prev.text

    acc = actor_b.client.post(
        "/api/v1/invites/accept",
        json={"token": tok2, "consent_accepted": True},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert acc.status_code == 201

    home_active = actor_b.client.get("/api/v1/home")
    assert home_active.status_code == 200
    h = home_active.json()
    assert h["state"] == "active"
    assert h["last_reunion_at_utc"] is None
    assert h["days_since_last"] is None
    assert h["reunion_today"] is False
    assert actor_a.email not in home_active.text


def test_planned_meeting_rule_48h_clears_vs_preserves(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, pair_id, _ = active_pair_factory("Rule48")

    # 1) Viagem > 48 h (72 h no futuro) -> SURPRISE e PRESERVA data
    with SessionLocal() as db:
        now = server_now(db)
        future_72h = (now + timedelta(hours=72)).isoformat()

    p1 = actor_a.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": future_72h,
            "timezone_iana": "America/Sao_Paulo",
            "version": 0,
        },
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert p1.status_code == 200
    assert p1.json()["version"] == 1

    s1 = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    c1 = actor_b.client.post(
        f"/api/v1/reunion-sessions/{s1.json()['session_id']}/confirm",
        json={"evidence_type": "short_code", "payload": s1.json()["short_code"]},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert c1.status_code == 200
    assert c1.json()["origin_type"] == "SURPRISE"
    assert c1.json()["next_meeting_cleared"] is False
    assert c1.json()["preserved_next_meeting_at_utc"] is not None

    # 2) Data <= 48 h (24 h no futuro) -> PLANNED e LIMPA data
    with SessionLocal() as db:
        now = server_now(db)
        future_24h = (now + timedelta(hours=24)).isoformat()

    p2 = actor_a.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": future_24h,
            "timezone_iana": "America/Sao_Paulo",
            "version": 1,
        },
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert p2.status_code == 200
    assert p2.json()["version"] == 2

    s2 = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    c2 = actor_b.client.post(
        f"/api/v1/reunion-sessions/{s2.json()['session_id']}/confirm",
        json={"evidence_type": "short_code", "payload": s2.json()["short_code"]},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert c2.status_code == 200
    assert c2.json()["origin_type"] == "PLANNED"
    assert c2.json()["next_meeting_cleared"] is True

    with SessionLocal() as db:
        meeting = db.execute(
            select(PlannedMeeting).where(PlannedMeeting.pair_id == pair_id)
        ).scalar_one()
        assert meeting.scheduled_for is None
        assert meeting.version == 3

    # 3) Data atrasada -> Home marca is_meeting_overdue=True sem zerar nem criar encontro
    with SessionLocal() as db:
        now = server_now(db)
        past_6h = (now - timedelta(hours=6)).isoformat()
    p3 = actor_a.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": past_6h,
            "timezone_iana": "America/Sao_Paulo",
            "version": 3,
        },
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert p3.status_code == 200
    home = actor_a.client.get("/api/v1/home").json()
    assert home["is_meeting_overdue"] is True
    assert home["reunion_today"] is True

    # Delete planned meeting via query param
    d_resp = actor_a.client.delete(
        "/api/v1/pairs/active/planned-meeting?version=4",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert d_resp.status_code == 200
    assert d_resp.json()["scheduled_for_utc"] is None
    assert d_resp.json()["version"] == 5


def test_qr_rotation_20s_plus_5s_invisible_grace(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _, _ = active_pair_factory("QrGrace")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert start.status_code == 201
    s_data = start.json()
    sess_id = UUID(s_data["session_id"])
    qr1_raw = s_data["qr_payload"]

    # QR visual expira em ~20 s (não expõe os 5 s de grace)
    server_dt = datetime.fromisoformat(s_data["server_now_utc"])
    visual_exp = datetime.fromisoformat(s_data["qr_visual_expires_at_utc"])
    assert 18 <= (visual_exp - server_dt).total_seconds() <= 21

    # Empurra QR #1 para 22 s atrás (expirado visualmente, mas dentro do grace de 5 s)
    with SessionLocal() as db:
        now = server_now(db)
        qr1 = db.execute(
            select(ReunionQrToken).where(ReunionQrToken.reunion_session_id == sess_id)
        ).scalar_one()
        qr1.created_at = now - timedelta(seconds=22)
        qr1.expires_at = now - timedelta(seconds=2)
        qr1.grace_until = now + timedelta(seconds=3)
        db.commit()

    # Poll do iniciador gera QR #2 (QR #1 agora é max_seq - 1)
    poll = actor_a.client.get(f"/api/v1/reunion-sessions/{sess_id}")
    assert poll.status_code == 200
    assert poll.json()["qr_payload"] is not None
    assert poll.json()["qr_payload"] != qr1_raw
    assert "short_code" not in poll.json()

    # Confirmar com QR #1 dentro da janela invisível de 5 s deve funcionar
    confirm = actor_b.client.post(
        f"/api/v1/reunion-sessions/{sess_id}/confirm",
        json={"evidence_type": "qr_token", "payload": qr1_raw},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "BOTH_CONFIRMED"


def test_simultaneous_start_returns_200_responder_and_cancel(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, pair_id, _ = active_pair_factory("SimStart")

    s_a = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert s_a.status_code == 201
    assert s_a.json()["role"] == "initiator"
    assert s_a.json()["qr_payload"] is not None
    assert s_a.json()["short_code"] is not None

    # B tenta iniciar enquanto sessão de A está aberta -> 200 responder sem segredos
    s_b = actor_b.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert s_b.status_code == 200
    b_data = s_b.json()
    assert b_data["already_open"] is True
    assert b_data["role"] == "responder"
    assert b_data["qr_payload"] is None
    assert b_data["short_code"] is None
    assert b_data["session_id"] == s_a.json()["session_id"]

    # Cancelamento em 1 toque
    cancel = actor_b.client.post(
        f"/api/v1/reunion-sessions/{b_data['session_id']}/cancel",
        headers=actor_b.headers(),
    )
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "CANCELLED"
    assert cancel.json()["close_reason"] == "USER_CANCELLED"

    # Histórico segue vazio e acessível
    hist = actor_a.client.get(f"/api/v1/pairs/{pair_id}/reunions")
    assert hist.status_code == 200
    assert hist.json()["total"] == 0


def test_arq10_custom_presence_evidence_verifier_stub(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    class StubVerifier:
        evidence_type = "qr_token"

        def verify(
            self,
            *,
            db: object,
            session: ReunionSession,
            evidence_payload: str,
            server_now_utc: datetime,
            secret_key: str,
        ) -> VerificationOutcome:
            _ = (db, session, server_now_utc, secret_key)
            if evidence_payload == "STUB-VALID-TOKEN":
                return VerificationOutcome(status=VerificationStatus.VALID)
            return VerificationOutcome(
                status=VerificationStatus.INVALID,
                counts_as_failed_attempt=False,
                message="Stub rejeitou.",
            )

    actor_a, actor_b, pair_id, _ = active_pair_factory("Arq10")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    sess_id = UUID(start.json()["session_id"])

    with SessionLocal() as db:
        result = reunion_service.confirm_session(
            db,
            user_id=actor_b.user_id,
            session_id=sess_id,
            body=ReunionConfirmRequest(evidence_type="qr_token", payload="STUB-VALID-TOKEN"),
            idempotency_key=make_idem_key(),
            verifiers={"qr_token": StubVerifier()},
        )
        assert result.status == "BOTH_CONFIRMED"
        assert db.execute(
            text("SELECT COUNT(*) FROM reunions WHERE pair_id = :pid"),
            {"pid": pair_id},
        ).scalar_one() == 1


def test_arq04_concurrent_argon2id_logins_and_healthz(
    register_actor: Callable[..., AuthActor],
) -> None:
    actor = register_actor("Stress", client_ip="10.30.0.1")

    def _login(idx: int) -> int:
        client = build_client(client_ip=f"10.30.1.{idx}")
        try:
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": actor.email, "password": actor.secret},
            )
            return resp.status_code
        finally:
            client.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_login, i) for i in range(4)]
        with build_client(client_ip="10.30.2.1") as health_client:
            hz = health_client.get("/healthz")
            assert hz.status_code == 200
        statuses = [f.result() for f in futures]

    assert all(code in {200, 503} for code in statuses)
    assert 200 in statuses


def test_polling_two_clients_same_ip_no_false_429(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _, _ = active_pair_factory("PollIp")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    sess_id = start.json()["session_id"]

    # Dois celulares no mesmo Wi-Fi (mesmo IP): 40 polls cada = 80 < 100
    shared_a = build_client(client_ip="192.168.100.10")
    shared_b = build_client(client_ip="192.168.100.10")
    shared_a.cookies.set("session_id", actor_a.session_cookie)
    shared_b.cookies.set("session_id", actor_b.session_cookie)
    try:
        for _ in range(40):
            assert shared_a.get(f"/api/v1/reunion-sessions/{sess_id}").status_code == 200
            assert shared_b.get(f"/api/v1/reunion-sessions/{sess_id}").status_code == 200
    finally:
        shared_a.close()
        shared_b.close()


def test_reunion_history_pagination_and_no_pii(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, pair_id, _ = active_pair_factory("Hist")
    with SessionLocal() as db:
        now = server_now(db)
        for i in range(3):
            db.add(
                Reunion(
                    pair_id=pair_id,
                    reunion_session_id=None,
                    confirmed_at=now - timedelta(days=i + 2),
                    origin_type="SURPRISE",
                )
            )
        db.commit()

    page1 = actor_a.client.get(f"/api/v1/pairs/{pair_id}/reunions?page=1&limit=2")
    assert page1.status_code == 200
    p1 = page1.json()
    assert p1["total"] == 3
    assert len(p1["items"]) == 2
    assert p1["has_more"] is True
    assert actor_a.email not in page1.text
    assert actor_b.email not in page1.text

    page2 = actor_b.client.get(f"/api/v1/pairs/{pair_id}/reunions?page=2&limit=2")
    assert page2.status_code == 200
    assert len(page2.json()["items"]) == 1
    assert page2.json()["has_more"] is False
