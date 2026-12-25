"""Testes negativos de segurança (`CAS-01` a `CAS-16` — `SECURITY.md` §8)."""

from __future__ import annotations

import io
import json
import logging
from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select, text

from app.core.logging import LOGGER_NAME, REDACTED_VALUE, JsonLogFormatter, sanitize_dict
from app.core.rate_limit import InMemoryRateLimiter, RateLimitRule, rate_limiter
from app.core.security import is_password_policy_compliant, sha256_hex
from app.db.idempotency_model import IdempotencyKey
from app.db.session import SessionLocal, server_now
from app.modules.auth.models import User, UserSession
from app.modules.pairs.models import Invite
from app.modules.reunions.models import Reunion, ReunionQrToken, ReunionSession
from tests.conftest import (
    TEST_APP_ORIGIN,
    AuthActor,
    build_client,
    make_idem_key,
    make_test_secret,
)

# ---------------------------------------------------------------------------
# Testes unitários (rodam mesmo sem PostgreSQL)
# ---------------------------------------------------------------------------


def test_unit_log_sanitizer_redacts_all_sensitive_markers() -> None:
    payload = {
        "user_password": "x",
        "nova_senha": "x",
        "cookie": "x",
        "set-cookie": "x",
        "authorization": "x",
        "csrf_token": "x",
        "invite_token": "x",
        "secret_key": "x",
        "short_code_hmac": "x",
        "short_code": "ABCD-EFGH",
        "qr_payload": "opaque",
        "email": "a@b.c",
        "idempotency_key": "k",
        "nested": [{"user_email": "inner@b.c", "safe_field": "ok"}],
    }
    cleaned = sanitize_dict(payload)
    for key in (
        "user_password",
        "nova_senha",
        "cookie",
        "set-cookie",
        "authorization",
        "csrf_token",
        "invite_token",
        "secret_key",
        "short_code_hmac",
        "short_code",
        "qr_payload",
        "email",
        "idempotency_key",
    ):
        assert cleaned[key] == REDACTED_VALUE
    assert cleaned["nested"][0]["user_email"] == REDACTED_VALUE
    assert cleaned["nested"][0]["safe_field"] == "ok"


def test_unit_rate_limiter_lru_eviction_and_retry_after() -> None:
    limiter = InMemoryRateLimiter(max_keys=2)
    rule = RateLimitRule(name="t", max_requests=2, window_seconds=60)
    assert limiter.check("k1", rule)[0] is True
    assert limiter.check("k1", rule)[0] is True
    allowed, retry_after = limiter.check("k1", rule)
    assert allowed is False
    assert retry_after >= 1

    assert limiter.check("k2", rule)[0] is True
    assert limiter.check("k3", rule)[0] is True
    assert len(limiter) == 2
    limiter.clear()
    assert len(limiter) == 0


def test_unit_password_policy() -> None:
    assert is_password_policy_compliant("123456789") is False
    assert is_password_policy_compliant(" " * 12) is False
    assert is_password_policy_compliant("a" * 129) is False
    assert is_password_policy_compliant("frase longa com espaço e ç!") is True


# ---------------------------------------------------------------------------
# CAS-01..CAS-16 (integração real PostgreSQL)
# ---------------------------------------------------------------------------


def test_cas01_login_generic_error_no_enumeration(
    register_actor: Callable[..., AuthActor],
    client_factory: Callable[..., object],
) -> None:
    actor = register_actor("Cas01")
    client = client_factory(client_ip="10.10.0.1")

    wrong_secret = client.post(
        "/api/v1/auth/login",
        json={"email": actor.email, "password": make_test_secret("Errada")},
    )
    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "naoexiste@example.test", "password": make_test_secret("Errada")},
    )

    assert wrong_secret.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_secret.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert unknown_email.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert wrong_secret.json()["error"]["message"] == unknown_email.json()["error"]["message"]


def test_cas02_csrf_and_origin_enforcement(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, _, pair_id, _ = active_pair_factory("Cas02")

    # Mutação sem X-CSRF-Token
    no_csrf = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(include_csrf=False, idempotency_key=make_idem_key()),
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_INVALID"

    # Mutação com Origin externa
    bad_origin = actor_a.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": "2027-05-01T18:00:00",
            "timezone_iana": "America/Sao_Paulo",
            "version": 0,
        },
        headers=actor_a.headers(
            idempotency_key=make_idem_key(),
            origin="https://evil.example",
        ),
    )
    assert bad_origin.status_code == 403
    assert bad_origin.json()["error"]["code"] == "CSRF_INVALID"

    # Login CSRF (Origin externa em /login)
    evil_client = build_client(client_ip="10.10.0.9")
    try:
        login_evil = evil_client.post(
            "/api/v1/auth/login",
            json={"email": actor_a.email, "password": actor_a.secret},
            headers={"Origin": "https://evil.example"},
        )
        assert login_evil.status_code == 403
        assert login_evil.json()["error"]["code"] == "CSRF_INVALID"
    finally:
        evil_client.close()

    with SessionLocal() as db:
        assert (
            db.execute(
                select(ReunionSession).where(ReunionSession.pair_id == pair_id)
            ).first()
            is None
        )


def test_cas03_logout_revokes_session(register_actor: Callable[..., AuthActor]) -> None:
    actor = register_actor("Cas03")
    old_cookie = actor.session_cookie

    out = actor.client.post("/api/v1/auth/logout", headers=actor.headers())
    assert out.status_code == 204

    replay_client = build_client(client_ip="10.10.0.3")
    replay_client.cookies.set("session_id", old_cookie)
    try:
        me = replay_client.get("/api/v1/auth/me")
        assert me.status_code == 401
        assert me.json()["error"]["code"] == "UNAUTHENTICATED"
    finally:
        replay_client.close()

    with SessionLocal() as db:
        sess = db.execute(
            select(UserSession).where(UserSession.token_hash == sha256_hex(old_cookie))
        ).scalar_one()
        assert sess.revoked_at is not None


def test_cas04_and_cas05_invite_preview_generic_and_unauthenticated(
    register_actor: Callable[..., AuthActor],
) -> None:
    creator = register_actor("Cas04A", client_ip="10.10.1.1")
    viewer = register_actor("Cas04B", client_ip="10.10.1.2")

    inv_resp = creator.client.post(
        "/api/v1/invites",
        headers=creator.headers(idempotency_key=make_idem_key()),
    )
    assert inv_resp.status_code == 201
    invite_id = UUID(inv_resp.json()["invite_id"])
    valid_token = inv_resp.json()["invite_url"].split("#", 1)[1]

    # CAS-05: link válido deslogado -> 401 sem vazar e-mail/nome/ID
    anon = build_client(client_ip="10.10.1.3")
    try:
        unauth = anon.post(
            "/api/v1/invites/preview",
            json={"token": valid_token},
            headers={"Origin": TEST_APP_ORIGIN},
        )
        assert unauth.status_code == 401
        assert creator.display_name not in unauth.text
        assert creator.email not in unauth.text
    finally:
        anon.close()

    # Inválido
    invalid_resp = viewer.client.post(
        "/api/v1/invites/preview",
        json={"token": "token-inexistente-xyz"},
        headers=viewer.headers(),
    )
    assert invalid_resp.status_code == 404
    assert invalid_resp.json()["error"]["code"] == "INVITE_INVALID_OR_EXPIRED"

    # Expirado (> 24 h)
    with SessionLocal() as db:
        inv = db.execute(select(Invite).where(Invite.id == invite_id)).scalar_one()
        inv.created_at = server_now(db) - timedelta(hours=26)
        inv.expires_at = server_now(db) - timedelta(hours=2)
        db.commit()

    expired_resp = viewer.client.post(
        "/api/v1/invites/preview",
        json={"token": valid_token},
        headers=viewer.headers(),
    )
    assert expired_resp.status_code == 404
    assert expired_resp.json()["error"]["message"] == invalid_resp.json()["error"]["message"]

    # Novo convite cancelado -> mesma mensagem genérica
    inv2 = creator.client.post(
        "/api/v1/invites",
        headers=creator.headers(idempotency_key=make_idem_key()),
    )
    assert inv2.status_code == 201
    tok2 = inv2.json()["invite_url"].split("#", 1)[1]
    cancel_resp = creator.client.delete(
        f"/api/v1/invites/{inv2.json()['invite_id']}",
        headers=creator.headers(),
    )
    assert cancel_resp.status_code == 204
    cancelled_resp = viewer.client.post(
        "/api/v1/invites/preview",
        json={"token": tok2},
        headers=viewer.headers(),
    )
    assert cancelled_resp.status_code == 404
    assert cancelled_resp.json()["error"]["message"] == invalid_resp.json()["error"]["message"]


def test_cas06_self_invite_and_already_paired(
    register_actor: Callable[..., AuthActor],
) -> None:
    user_a = register_actor("Cas06A", client_ip="10.10.2.1")
    user_b = register_actor("Cas06B", client_ip="10.10.2.2")
    user_c = register_actor("Cas06C", client_ip="10.10.2.3")

    inv = user_a.client.post(
        "/api/v1/invites",
        headers=user_a.headers(idempotency_key=make_idem_key()),
    )
    token = inv.json()["invite_url"].split("#", 1)[1]

    self_prev = user_a.client.post(
        "/api/v1/invites/preview",
        json={"token": token},
        headers=user_a.headers(),
    )
    assert self_prev.status_code == 409
    assert self_prev.json()["error"]["code"] == "SELF_INVITE_NOT_ALLOWED"

    self_acc = user_a.client.post(
        "/api/v1/invites/accept",
        json={"token": token, "consent_accepted": True},
        headers=user_a.headers(idempotency_key=make_idem_key()),
    )
    assert self_acc.status_code == 409
    assert self_acc.json()["error"]["code"] == "SELF_INVITE_NOT_ALLOWED"

    assert (
        user_b.client.post(
            "/api/v1/invites/accept",
            json={"token": token, "consent_accepted": True},
            headers=user_b.headers(idempotency_key=make_idem_key()),
        ).status_code
        == 201
    )

    # 3ª pessoa não pode reusar convite
    third = user_c.client.post(
        "/api/v1/invites/accept",
        json={"token": token, "consent_accepted": True},
        headers=user_c.headers(idempotency_key=make_idem_key()),
    )
    assert third.status_code == 404
    assert third.json()["error"]["code"] == "INVITE_INVALID_OR_EXPIRED"


def test_cas07_idor_blocked_between_pairs(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    a1, _, pair_1, _ = active_pair_factory("Idor1")
    a2, b2, pair_2, _ = active_pair_factory("Idor2")

    s2 = a2.client.post(
        "/api/v1/reunion-sessions",
        headers=a2.headers(idempotency_key=make_idem_key()),
    )
    s2_id = s2.json()["session_id"]

    assert a1.client.get(f"/api/v1/pairs/{pair_2}/reunions").status_code == 403
    assert (
        a1.client.post(
            f"/api/v1/pairs/{pair_2}/end",
            json={"confirm": True},
            headers=a1.headers(idempotency_key=make_idem_key()),
        ).status_code
        == 403
    )
    assert a1.client.get(f"/api/v1/reunion-sessions/{s2_id}").status_code == 403
    assert (
        a1.client.post(
            f"/api/v1/reunion-sessions/{s2_id}/cancel",
            headers=a1.headers(),
        ).status_code
        == 403
    )
    assert (
        a1.client.post(
            f"/api/v1/reunion-sessions/{s2_id}/confirm",
            json={"evidence_type": "short_code", "payload": s2.json()["short_code"]},
            headers=a1.headers(idempotency_key=make_idem_key()),
        ).status_code
        == 403
    )
    # sanity: dono legítimo continua conseguindo acessar
    assert b2.client.get(f"/api/v1/pairs/{pair_2}/reunions").status_code == 200
    assert pair_1 != pair_2


def test_cas08_self_confirm_blocked(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, _, _, _ = active_pair_factory("Cas08")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    data = start.json()

    resp_qr = actor_a.client.post(
        f"/api/v1/reunion-sessions/{data['session_id']}/confirm",
        json={"evidence_type": "qr_token", "payload": data["qr_payload"]},
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert resp_qr.status_code == 403
    assert resp_qr.json()["error"]["code"] == "SELF_CONFIRM_NOT_ALLOWED"

    resp_code = actor_a.client.post(
        f"/api/v1/reunion-sessions/{data['session_id']}/confirm",
        json={"evidence_type": "short_code", "payload": data["short_code"]},
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert resp_code.status_code == 403
    assert resp_code.json()["error"]["code"] == "SELF_CONFIRM_NOT_ALLOWED"


def test_cas09_qr_expired_and_replay_rejected(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _, _ = active_pair_factory("Cas09")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    sess_id = UUID(start.json()["session_id"])
    qr_raw = start.json()["qr_payload"]

    # Expira QR além dos 20 s + 5 s grace
    with SessionLocal() as db:
        now = server_now(db)
        qr = db.execute(
            select(ReunionQrToken).where(ReunionQrToken.reunion_session_id == sess_id)
        ).scalar_one()
        qr.created_at = now - timedelta(seconds=35)
        qr.expires_at = now - timedelta(seconds=15)
        qr.grace_until = now - timedelta(seconds=10)
        db.commit()

    exp = actor_b.client.post(
        f"/api/v1/reunion-sessions/{sess_id}/confirm",
        json={"evidence_type": "qr_token", "payload": qr_raw},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert exp.status_code == 400
    assert exp.json()["error"]["code"] == "INVALID_EVIDENCE"

    # Marca manualmente como já consumido (replay)
    with SessionLocal() as db:
        now = server_now(db)
        qr = db.execute(
            select(ReunionQrToken).where(ReunionQrToken.reunion_session_id == sess_id)
        ).scalar_one()
        qr.created_at = now - timedelta(seconds=5)
        qr.expires_at = now + timedelta(seconds=15)
        qr.grace_until = now + timedelta(seconds=20)
        qr.consumed_at = now
        db.commit()

    replay = actor_b.client.post(
        f"/api/v1/reunion-sessions/{sess_id}/confirm",
        json={"evidence_type": "qr_token", "payload": qr_raw},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert replay.status_code == 400
    assert replay.json()["error"]["code"] == "INVALID_EVIDENCE"


def test_cas10_five_short_code_failures_persist_across_restart(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _, _ = active_pair_factory("Cas10")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    sess_id = UUID(start.json()["session_id"])
    valid_code = start.json()["short_code"]

    for attempt in range(1, 5):
        resp = actor_b.client.post(
            f"/api/v1/reunion-sessions/{sess_id}/confirm",
            json={"evidence_type": "short_code", "payload": "ZZZZ-2222"},
            headers=actor_b.headers(idempotency_key=make_idem_key()),
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["details"]["attempts_remaining"] == 5 - attempt

    # Simula restart do container limpando memória do rate limiter no 4º erro
    rate_limiter.clear()

    fifth = actor_b.client.post(
        f"/api/v1/reunion-sessions/{sess_id}/confirm",
        json={"evidence_type": "short_code", "payload": "ZZZZ-2222"},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert fifth.status_code == 409
    assert fifth.json()["error"]["code"] == "SESSION_LOCKED_MAX_ATTEMPTS"

    with SessionLocal() as db:
        sess = db.execute(select(ReunionSession).where(ReunionSession.id == sess_id)).scalar_one()
        assert sess.status == "CANCELLED"
        assert sess.close_reason == "MAX_ATTEMPTS"
        assert sess.failed_attempts == 5

    # Mesmo com o código CORRETO depois, deve permanecer travado
    after = actor_b.client.post(
        f"/api/v1/reunion-sessions/{sess_id}/confirm",
        json={"evidence_type": "short_code", "payload": valid_code},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert after.status_code == 409
    assert after.json()["error"]["code"] == "SESSION_LOCKED_MAX_ATTEMPTS"


def test_cas11_client_clock_ignored_uses_server_now_utc(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _, _ = active_pair_factory("Cas11")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    sess_id = UUID(start.json()["session_id"])

    # Força expiração real no PostgreSQL
    with SessionLocal() as db:
        now = server_now(db)
        sess = db.execute(select(ReunionSession).where(ReunionSession.id == sess_id)).scalar_one()
        sess.created_at = now - timedelta(minutes=5)
        sess.expires_at = now - timedelta(minutes=2)
        db.commit()

    # Tenta confirmar enviando Date header adulterado (-1 dia)
    resp = actor_b.client.post(
        f"/api/v1/reunion-sessions/{sess_id}/confirm",
        json={"evidence_type": "short_code", "payload": start.json()["short_code"]},
        headers={
            **actor_b.headers(idempotency_key=make_idem_key()),
            "Date": "Wed, 21 Oct 2015 07:28:00 GMT",
        },
    )
    assert resp.status_code == 410
    assert resp.json()["error"]["code"] == "SESSION_EXPIRED"


def test_cas12_and_cas13_idempotency_replay_and_conflict(
    register_actor: Callable[..., AuthActor],
) -> None:
    actor_a = register_actor("Cas12A", client_ip="10.12.0.1")
    actor_b = register_actor("Cas12B", client_ip="10.12.0.2")

    # Invite create replay não vaza invite_url nem salva token em idempotency_keys
    inv_key = make_idem_key()
    inv1 = actor_a.client.post(
        "/api/v1/invites",
        headers=actor_a.headers(idempotency_key=inv_key),
    )
    assert inv1.status_code == 201
    assert inv1.json()["invite_url"] is not None
    raw_invite_token = inv1.json()["invite_url"].split("#", 1)[1]

    inv2 = actor_a.client.post(
        "/api/v1/invites",
        headers=actor_a.headers(idempotency_key=inv_key),
    )
    assert inv2.status_code == 201
    assert inv2.json()["token_already_issued"] is True
    assert inv2.json()["invite_url"] is None

    with SessionLocal() as db:
        row = db.execute(
            select(IdempotencyKey).where(
                IdempotencyKey.user_id == actor_a.user_id,
                IdempotencyKey.idempotency_key == inv_key,
            )
        ).scalar_one()
        serialized = json.dumps(row.response_body)
        assert raw_invite_token not in serialized
        assert "invite_url" not in serialized

    acc = actor_b.client.post(
        "/api/v1/invites/accept",
        json={"token": raw_invite_token, "consent_accepted": True},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert acc.status_code == 201

    # CAS-12: start session replay não persiste qr_payload nem short_code
    s_key = make_idem_key()
    s1 = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=s_key),
    )
    assert s1.status_code == 201
    s1_data = s1.json()
    with SessionLocal() as db:
        row = db.execute(
            select(IdempotencyKey).where(
                IdempotencyKey.user_id == actor_a.user_id,
                IdempotencyKey.idempotency_key == s_key,
            )
        ).scalar_one()
        serialized = json.dumps(row.response_body)
        assert s1_data["qr_payload"] not in serialized
        assert s1_data["short_code"] not in serialized

    # CAS-12 & CAS-13 em confirm
    c_key = make_idem_key()
    c1 = actor_b.client.post(
        f"/api/v1/reunion-sessions/{s1_data['session_id']}/confirm",
        json={"evidence_type": "short_code", "payload": s1_data["short_code"]},
        headers=actor_b.headers(idempotency_key=c_key),
    )
    assert c1.status_code == 200
    c2 = actor_b.client.post(
        f"/api/v1/reunion-sessions/{s1_data['session_id']}/confirm",
        json={"evidence_type": "short_code", "payload": s1_data["short_code"]},
        headers=actor_b.headers(idempotency_key=c_key),
    )
    assert c2.status_code == 200
    assert c2.json()["reunion_id"] == c1.json()["reunion_id"]

    conflict = actor_b.client.post(
        f"/api/v1/reunion-sessions/{s1_data['session_id']}/confirm",
        json={"evidence_type": "qr_token", "payload": "different-payload"},
        headers=actor_b.headers(idempotency_key=c_key),
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    with SessionLocal() as db:
        assert db.execute(text("SELECT COUNT(*) FROM reunions")).scalar_one() == 1


def test_cas14_end_pair_cancels_open_session(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, pair_id, _ = active_pair_factory("Cas14")
    start = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    sess_id = start.json()["session_id"]

    end_resp = actor_a.client.post(
        f"/api/v1/pairs/{pair_id}/end",
        json={"confirm": True},
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert end_resp.status_code == 200

    confirm_after = actor_b.client.post(
        f"/api/v1/reunion-sessions/{sess_id}/confirm",
        json={"evidence_type": "short_code", "payload": start.json()["short_code"]},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert confirm_after.status_code == 409
    with SessionLocal() as db:
        sess = db.execute(
            select(ReunionSession).where(ReunionSession.id == UUID(sess_id))
        ).scalar_one()
        assert sess.status == "CANCELLED"
        assert sess.close_reason == "PAIR_ENDED"
        assert db.execute(select(Reunion)).first() is None


def test_cas15_delete_account_requires_valid_password(
    register_actor: Callable[..., AuthActor],
) -> None:
    actor = register_actor("Cas15")

    bad_resp = actor.client.post(
        "/api/v1/privacy/delete-account",
        json={"current_password": make_test_secret("Errada"), "confirm_irreversible": True},
        headers=actor.headers(idempotency_key=make_idem_key()),
    )
    assert bad_resp.status_code == 401
    assert bad_resp.json()["error"]["code"] == "REAUTHENTICATION_FAILED"

    missing_resp = actor.client.post(
        "/api/v1/privacy/delete-account",
        json={"confirm_irreversible": True},
        headers=actor.headers(idempotency_key=make_idem_key()),
    )
    assert missing_resp.status_code == 422

    with SessionLocal() as db:
        found = db.execute(select(User).where(User.id == actor.user_id)).scalar_one_or_none()
        assert found is not None


def test_cas16_logs_and_db_never_contain_plaintext_secrets(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    handler.setFormatter(JsonLogFormatter())
    app_logger = logging.getLogger(LOGGER_NAME)
    app_logger.addHandler(handler)

    try:
        actor_a, actor_b, _, invite_token = active_pair_factory("Cas16")
        start = actor_a.client.post(
            "/api/v1/reunion-sessions",
            headers=actor_a.headers(idempotency_key=make_idem_key()),
        )
        sess_data = start.json()
        session_id = sess_data["session_id"]

        confirm = actor_b.client.post(
            f"/api/v1/reunion-sessions/{session_id}/confirm",
            json={"evidence_type": "qr_token", "payload": sess_data["qr_payload"]},
            headers=actor_b.headers(idempotency_key=make_idem_key()),
        )
        assert confirm.status_code == 200
    finally:
        app_logger.removeHandler(handler)

    log_output = buf.getvalue()
    assert log_output.strip() != ""
    for line in log_output.strip().splitlines():
        parsed = json.loads(line)
        assert "route_template" in parsed
        assert session_id not in parsed["route_template"]

    for forbidden_secret in (
        actor_a.secret,
        actor_b.secret,
        actor_a.session_cookie,
        actor_b.csrf_token,
        actor_a.email,
        actor_b.email,
        invite_token,
        sess_data["qr_payload"],
        sess_data["short_code"],
    ):
        assert forbidden_secret not in log_output

    with SessionLocal() as db:
        user_a = db.execute(select(User).where(User.id == actor_a.user_id)).scalar_one()
        assert user_a.password_hash.startswith("$argon2id$")
        assert actor_a.secret not in user_a.password_hash

        sess_db = db.execute(
            select(ReunionSession).where(ReunionSession.id == UUID(session_id))
        ).scalar_one()
        assert len(sess_db.short_code_hmac) == 64
        assert sess_data["short_code"] not in sess_db.short_code_hmac
