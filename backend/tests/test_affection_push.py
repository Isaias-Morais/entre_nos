"""Testes do módulo `affection` (Web Push VAPID + carinhos efêmeros)."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.modules.affection.models import PushSubscription
from app.modules.affection.sender import (
    DEFAULT_PUSH_TTL_SECONDS,
    PushSendResult,
    PushTarget,
    set_push_sender,
)
from tests.conftest import AuthActor, make_idem_key


class FakePushSender:
    """Fake em memória para validar payloads efêmeros e respostas `gone`/`sent`."""

    def __init__(self, result_by_endpoint: dict[str, PushSendResult] | None = None) -> None:
        self.calls: list[tuple[PushTarget, dict[str, object], int]] = []
        self.result_by_endpoint = result_by_endpoint or {}

    def send(
        self,
        target: PushTarget,
        payload_json: str,
        *,
        ttl_seconds: int = DEFAULT_PUSH_TTL_SECONDS,
    ) -> PushSendResult:
        self.calls.append((target, json.loads(payload_json), ttl_seconds))
        return self.result_by_endpoint.get(target.endpoint, "sent")


def _make_endpoint(label: str) -> str:
    return f"https://fcm.googleapis.com/fcm/send/{label}"


def _make_vapid_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # Valores sintéticos de baixa entropia para não disparar scanners de segredo.
    monkeypatch.setenv("VAPID_PUBLIC_KEY", "PUB_" + "A" * 40)
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "PRIV_" + "B" * 40)
    monkeypatch.setenv("VAPID_SUBJECT", "mailto:teste@example.test")
    get_settings.cache_clear()


@pytest.fixture()
def push_env(monkeypatch: pytest.MonkeyPatch):
    _make_vapid_env(monkeypatch)
    fake = FakePushSender()
    set_push_sender(fake)
    try:
        yield fake
    finally:
        set_push_sender(None)
        get_settings.cache_clear()


def _subscribe(
    actor: AuthActor,
    endpoint: str,
    *,
    discreet_mode: bool = False,
) -> dict[str, object]:
    resp = actor.client.post(
        "/api/v1/push/subscriptions",
        json={
            "endpoint": endpoint,
            "p256dh": "p256dh_" + "C" * 20,
            "auth": "auth_" + "D" * 16,
            "discreet_mode": discreet_mode,
        },
        headers=actor.headers(),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_push_disabled_gracefully_when_vapid_unset(
    monkeypatch: pytest.MonkeyPatch,
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
    monkeypatch.delenv("VAPID_SUBJECT", raising=False)
    get_settings.cache_clear()

    actor_a, _actor_b, _pair_id, _ = active_pair_factory("PushOff")

    cfg = actor_a.client.get("/api/v1/push/config")
    assert cfg.status_code == 200
    assert cfg.json() == {"enabled": False, "vapid_public_key": None}

    send_resp = actor_a.client.post(
        "/api/v1/affection/send",
        json={"message": "Oi!"},
        headers=actor_a.headers(),
    )
    assert send_resp.status_code == 503
    assert send_resp.json()["error"]["code"] == "SERVER_BUSY"


def test_push_endpoint_anti_ssrf_allowlist(
    push_env: FakePushSender,
    register_actor: Callable[..., AuthActor],
) -> None:
    _ = push_env
    actor = register_actor("SsrfPush", client_ip="10.20.0.1")

    bad_endpoints = [
        "http://fcm.googleapis.com/fcm/send/insecure",
        "https://127.0.0.1/push/local",
        "https://169.254.169.254/latest/meta-data",
        "https://evil.example.com/hook",
        "https://fcm.googleapis.com:8443/fcm/send/port",
    ]
    for endpoint in bad_endpoints:
        resp = actor.client.post(
            "/api/v1/push/subscriptions",
            json={
                "endpoint": endpoint,
                "p256dh": "p256dh_" + "E" * 20,
                "auth": "auth_" + "F" * 16,
            },
            headers=actor.headers(),
        )
        assert resp.status_code == 422, f"{endpoint} deveria falhar: {resp.text}"


def test_subscription_upsert_ownership_transfer_and_device_cap(
    push_env: FakePushSender,
    register_actor: Callable[..., AuthActor],
) -> None:
    _ = push_env
    actor_a = register_actor("SubA", client_ip="10.20.1.1")
    actor_b = register_actor("SubB", client_ip="10.20.1.2")

    shared_endpoint = _make_endpoint("shared-device")
    _subscribe(actor_a, shared_endpoint, discreet_mode=False)

    # Mesmo aparelho logando com conta B transfere a inscrição para B.
    _subscribe(actor_b, shared_endpoint, discreet_mode=True)
    with SessionLocal() as db:
        rows = db.execute(
            select(PushSubscription).where(PushSubscription.endpoint == shared_endpoint)
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].user_id == actor_b.user_id
        assert rows[0].discreet_mode is True

    # Limite de 5 dispositivos por usuário.
    for idx in range(6):
        res = _subscribe(actor_a, _make_endpoint(f"dev-{idx}"))
        assert res["device_count"] <= 5

    status_a = actor_a.client.get("/api/v1/push/status").json()
    assert status_a["current_user_devices"] == 5

    # Preferência de modo discreto atualiza todos os dispositivos do usuário.
    pref = actor_a.client.patch(
        "/api/v1/push/preferences",
        json={"discreet_mode": True},
        headers=actor_a.headers(),
    )
    assert pref.status_code == 200
    assert pref.json()["discreet_mode"] is True
    assert pref.json()["device_count"] == 5


def test_send_affection_ephemeral_discreet_gone_and_zero_db_storage(
    push_env: FakePushSender,
    caplog: pytest.LogCaptureFixture,
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _pair_id, _ = active_pair_factory("SendAff")

    # Sem inscrição do parceiro -> aviso amigável sem erro.
    no_sub = actor_a.client.post(
        "/api/v1/affection/send",
        json={"message": "Saudade de você"},
        headers=actor_a.headers(),
    )
    assert no_sub.status_code == 200
    assert no_sub.json()["sent"] is False
    assert no_sub.json()["partner_has_push"] is False

    # Registra 2 dispositivos em B: um normal e um morto (410 Gone) com modo discreto.
    ep_live = _make_endpoint("live-ios")
    ep_gone = _make_endpoint("gone-android")
    _subscribe(actor_b, ep_live, discreet_mode=False)
    _subscribe(actor_b, ep_gone, discreet_mode=True)
    push_env.result_by_endpoint[ep_gone] = "gone"

    secret_note = f"Te amo muito {uuid4().hex[:6]}"
    with caplog.at_level(logging.INFO):
        sent = actor_a.client.post(
            "/api/v1/affection/send",
            json={"message": secret_note},
            headers=actor_a.headers(),
        )

    assert sent.status_code == 200
    data = sent.json()
    assert data["sent"] is True
    assert data["partner_has_push"] is True
    assert data["delivered_devices"] == 1
    assert data["stale_removed"] == 1

    # Nenhum log deve conter o texto do carinho.
    assert secret_note not in caplog.text

    # Verifica payload entregue aos 2 alvos (normal vs. modo discreto).
    assert len(push_env.calls) == 2
    by_endpoint = {target.endpoint: payload for target, payload, _ttl in push_env.calls}
    assert by_endpoint[ep_live]["body"] == secret_note
    assert by_endpoint[ep_live]["title"] == f"{actor_a.display_name} · Entre Nós"
    assert secret_note not in str(by_endpoint[ep_gone]["body"])
    assert by_endpoint[ep_gone]["title"] == "Entre Nós"
    assert by_endpoint[ep_gone]["note"]["text"] == secret_note  # type: ignore[index]

    # Endpoint morto foi removido do banco; nenhum texto existe em `push_subscriptions`.
    with SessionLocal() as db:
        remaining = db.execute(select(PushSubscription)).scalars().all()
        assert len(remaining) == 1
        assert remaining[0].endpoint == ep_live
        raw_dump = db.execute(
            text("SELECT endpoint, p256dh, auth FROM push_subscriptions")
        ).all()
        assert secret_note not in str(raw_dump)


def test_send_affection_rate_limit_and_delete_cascade(
    push_env: FakePushSender,
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _pair_id, _ = active_pair_factory("LimitAff")
    _subscribe(actor_b, _make_endpoint("limit-target"))

    for _ in range(6):
        resp = actor_a.client.post(
            "/api/v1/affection/send",
            json={"message": "Pensei em você"},
            headers=actor_a.headers(),
        )
        assert resp.status_code == 200

    blocked = actor_a.client.post(
        "/api/v1/affection/send",
        json={"message": "Mais uma"},
        headers=actor_a.headers(),
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert len(push_env.calls) == 6

    # Excluir conta B apaga push_subscriptions em cascata (LGPD).
    del_b = actor_b.client.post(
        "/api/v1/privacy/delete-account",
        json={"current_password": actor_b.secret, "confirm_irreversible": True},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert del_b.status_code == 204
    with SessionLocal() as db:
        assert db.execute(select(PushSubscription)).first() is None
