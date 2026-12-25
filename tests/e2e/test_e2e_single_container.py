"""E2E contra o container único Docker (`MVP-17`): estáticos, CSP e jornada US-01 -> US-12."""

from __future__ import annotations

import os
import re
import sys
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import httpx

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:18000").rstrip("/")
POLICY_VERSION = os.getenv("PRIVACY_POLICY_VERSION", "2026-12-24")
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_INLINE_SCRIPT_RE = re.compile(r"<script\b(?![^>]*\bsrc=)[^>]*>", re.IGNORECASE)
_INLINE_STYLE_RE = re.compile(r"<style\b[^>]*>", re.IGNORECASE)
_ASSET_RE = re.compile(r'(?:src|href)="(/assets/[^"]+)"')


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _secret(label: str) -> str:
    return f"Frase!{label}#2026_E2E"


def _idem() -> str:
    return str(uuid4())


def _headers(csrf: str | None = None, idem: str | None = None) -> dict[str, str]:
    headers = {"Origin": BASE_URL}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    if idem:
        headers["Idempotency-Key"] = idem
    return headers


def _check_csp_header(resp: httpx.Response, label: str) -> None:
    csp = resp.headers.get("content-security-policy", "")
    _check("worker-src 'self'" in csp, f"{label}: worker-src 'self' ausente em {csp!r}")
    worker_directive = next(
        (part.strip() for part in csp.split(";") if part.strip().startswith("worker-src")),
        "",
    )
    _check("blob:" not in worker_directive, f"{label}: blob: proibido em {worker_directive!r}")
    _check("unsafe-inline" not in csp, f"{label}: unsafe-inline proibido em CSP")
    _check("unsafe-eval" not in csp, f"{label}: unsafe-eval proibido em CSP")
    _check(resp.headers.get("x-content-type-options") == "nosniff", f"{label}: nosniff ausente")
    _check(resp.headers.get("referrer-policy") == "no-referrer", f"{label}: no-referrer ausente")
    _check(resp.headers.get("x-frame-options") == "DENY", f"{label}: DENY ausente")


def verify_static_and_headers(client: httpx.Client) -> None:
    """Valida SPA fallback, estáticos, worker local, assets imutáveis e 404 JSON."""
    for path in ("/", "/entrar"):
        resp = client.get(path)
        _check(resp.status_code == 200, f"{path} retornou {resp.status_code}")
        _check("text/html" in resp.headers.get("content-type", ""), f"{path}: content-type")
        _check(resp.headers.get("cache-control") == "no-cache", f"{path}: no-cache")
        _check_csp_header(resp, path)
        _check(not _INLINE_SCRIPT_RE.search(resp.text), f"{path}: script inline detectado")
        _check(not _INLINE_STYLE_RE.search(resp.text), f"{path}: style inline detectado")

    home_html = client.get("/").text
    asset_matches = _ASSET_RE.findall(home_html)
    _check(bool(asset_matches), "Nenhum asset /assets/* encontrado no index.html")
    for asset_path in asset_matches[:4]:
        resp = client.get(asset_path)
        _check(resp.status_code == 200, f"{asset_path} retornou {resp.status_code}")
        _check(
            resp.headers.get("cache-control") == "public, max-age=31536000, immutable",
            f"{asset_path}: cache-control={resp.headers.get('cache-control')}",
        )
        _check_csp_header(resp, asset_path)

    for path in ("/theme-init.js", "/sw.js", "/sw-purge.js", "/manifest.webmanifest"):
        resp = client.get(path)
        _check(resp.status_code == 200, f"{path} retornou {resp.status_code}")
        _check(resp.headers.get("cache-control") == "no-cache", f"{path}: no-cache")
        _check_csp_header(resp, path)

    worker_resp = client.get("/qr-scanner-worker.js")
    _check(worker_resp.status_code == 200, f"/qr-scanner-worker.js -> {worker_resp.status_code}")
    _check_csp_header(worker_resp, "/qr-scanner-worker.js")

    not_found = client.get("/api/v1/nao-existe")
    _check(not_found.status_code == 404, f"404 esperado, veio {not_found.status_code}")
    _check("application/json" in not_found.headers.get("content-type", ""), "404 deve ser JSON")
    _check(not_found.headers.get("cache-control") == "no-store", "404 API deve ser no-store")
    _check(not_found.json()["error"]["code"] == "NOT_FOUND", "code NOT_FOUND esperado")


def _register(
    client: httpx.Client,
    *,
    tag: str,
    display_name: str,
    email: str,
    pw: str,
) -> dict[str, Any]:
    resp = client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "email": email,
            "password": pw,
            "display_name": display_name,
            "timezone_iana": "America/Sao_Paulo",
            "accept_terms": True,
            "accept_privacy": True,
            "privacy_policy_version": POLICY_VERSION,
        },
    )
    _check(resp.status_code == 201, f"register {tag}: {resp.status_code} {resp.text}")
    return resp.json()


def _format_local(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:00+00:00")


def run_journey() -> None:
    """Executa jornada completa US-01 -> US-12 com 2 usuários sintéticos."""
    run_id = uuid4().hex[:8]
    email_a = f"e2e.a.{run_id}@example.test"
    email_b = f"e2e.b.{run_id}@example.test"
    pw_a = _secret(f"A{run_id}")
    pw_b = _secret(f"B{run_id}")

    with (
        httpx.Client(base_url=BASE_URL, timeout=10.0) as anon,
        httpx.Client(base_url=BASE_URL, timeout=10.0) as client_a,
        httpx.Client(base_url=BASE_URL, timeout=10.0) as client_b,
    ):
        health = anon.get("/healthz")
        _check(health.status_code == 200 and health.json()["status"] == "ok", "healthz falhou")
        ready = anon.get("/readyz")
        _check(ready.status_code == 200 and ready.json()["status"] == "ready", "readyz falhou")

        verify_static_and_headers(anon)
        print("[OK] Estaticos, worker-src 'self', assets imutaveis e 404 JSON")

        # US-01/US-02: Cadastro de 2 contas
        reg_a = _register(client_a, tag="A", display_name="Ana E2E", email=email_a, pw=pw_a)
        reg_b = _register(client_b, tag="B", display_name="Beto E2E", email=email_b, pw=pw_b)
        csrf_a = reg_a["csrf_token"]
        csrf_b = reg_b["csrf_token"]

        # US-03/US-04: Convite -> Preview (zero e-mail) -> Aceite
        inv_resp = client_a.post(
            "/api/v1/invites",
            headers=_headers(csrf=csrf_a, idem=_idem()),
        )
        _check(
            inv_resp.status_code == 201,
            f"create invite: {inv_resp.status_code} {inv_resp.text}",
        )
        raw_token = inv_resp.json()["invite_url"].split("#", 1)[1]

        prev_resp = client_b.post(
            "/api/v1/invites/preview",
            headers=_headers(csrf=csrf_b),
            json={"token": raw_token},
        )
        _check(prev_resp.status_code == 200, f"preview: {prev_resp.status_code} {prev_resp.text}")
        _check(not _EMAIL_RE.search(prev_resp.text), "Preview vazou e-mail!")

        acc_resp = client_b.post(
            "/api/v1/invites/accept",
            headers=_headers(csrf=csrf_b, idem=_idem()),
            json={"token": raw_token, "consent_accepted": True},
        )
        _check(acc_resp.status_code == 201, f"accept: {acc_resp.status_code} {acc_resp.text}")
        pair_1_id = acc_resp.json()["pair_id"]

        # US-05: Home vazia
        home_empty = client_a.get("/api/v1/home", headers=_headers())
        _check(home_empty.status_code == 200, f"home vazia: {home_empty.status_code}")
        he = home_empty.json()
        _check(he["state"] == "active", "state deveria ser active")
        _check(he["last_reunion_at_utc"] is None, "last_reunion_at_utc deveria ser None")
        _check(he["days_since_last"] is None, "days_since_last deveria ser None")
        _check(he["reunion_today"] is False, "reunion_today deveria ser False")
        _check(email_b not in home_empty.text, "Home vazou e-mail do parceiro!")

        # US-06: Planejar encontro (> 48 h) + conflito 409 com versão antiga
        now_utc = datetime.fromisoformat(he["server_now_utc"].replace("Z", "+00:00"))
        far_dt = _format_local(now_utc + timedelta(days=5))
        pm_1 = client_a.put(
            "/api/v1/pairs/active/planned-meeting",
            headers=_headers(csrf=csrf_a, idem=_idem()),
            json={
                "scheduled_for_local": far_dt,
                "timezone_iana": "America/Sao_Paulo",
                "version": 0,
            },
        )
        _check(pm_1.status_code == 200, f"put meeting: {pm_1.status_code} {pm_1.text}")
        v1 = pm_1.json()["version"]

        conflict = client_b.put(
            "/api/v1/pairs/active/planned-meeting",
            headers=_headers(csrf=csrf_b, idem=_idem()),
            json={
                "scheduled_for_local": _format_local(now_utc + timedelta(days=6)),
                "timezone_iana": "America/Sao_Paulo",
                "version": 0,
            },
        )
        _check(conflict.status_code == 409, f"conflito esperado 409, veio {conflict.status_code}")
        _check(conflict.json()["error"]["code"] == "MEETING_VERSION_CONFLICT", "codigo 409")

        # US-07: Reencontro SURPRISE (QR) preserva viagem (> 48 h)
        s_surp = client_a.post(
            "/api/v1/reunion-sessions",
            headers=_headers(csrf=csrf_a, idem=_idem()),
        )
        _check(s_surp.status_code == 201, f"start surprise: {s_surp.status_code}")
        surp_data = s_surp.json()
        c_surp = client_b.post(
            f"/api/v1/reunion-sessions/{surp_data['session_id']}/confirm",
            headers=_headers(csrf=csrf_b, idem=_idem()),
            json={"evidence_type": "qr_token", "payload": surp_data["qr_payload"]},
        )
        _check(c_surp.status_code == 200, f"confirm surprise: {c_surp.status_code} {c_surp.text}")
        cs = c_surp.json()
        _check(cs["origin_type"] == "SURPRISE", f"esperado SURPRISE, veio {cs['origin_type']}")
        _check(cs["next_meeting_cleared"] is False, "data > 48 h não deveria ser limpa")
        _check(cs["preserved_next_meeting_at_utc"] is not None, "data preservada ausente")

        # US-08: Reencontro PLANNED (código curto) limpa data (<= 48 h)
        soon_dt = _format_local(now_utc + timedelta(hours=12))
        pm_2 = client_a.put(
            "/api/v1/pairs/active/planned-meeting",
            headers=_headers(csrf=csrf_a, idem=_idem()),
            json={
                "scheduled_for_local": soon_dt,
                "timezone_iana": "America/Sao_Paulo",
                "version": v1,
            },
        )
        _check(pm_2.status_code == 200, f"put meeting <=48h: {pm_2.status_code}")

        s_plan = client_a.post(
            "/api/v1/reunion-sessions",
            headers=_headers(csrf=csrf_a, idem=_idem()),
        )
        _check(s_plan.status_code == 201, f"start planned: {s_plan.status_code}")
        plan_data = s_plan.json()
        c_plan = client_b.post(
            f"/api/v1/reunion-sessions/{plan_data['session_id']}/confirm",
            headers=_headers(csrf=csrf_b, idem=_idem()),
            json={"evidence_type": "short_code", "payload": plan_data["short_code"]},
        )
        _check(c_plan.status_code == 200, f"confirm planned: {c_plan.status_code} {c_plan.text}")
        cp = c_plan.json()
        _check(cp["origin_type"] == "PLANNED", f"esperado PLANNED, veio {cp['origin_type']}")
        _check(cp["next_meeting_cleared"] is True, "data <= 48 h deveria ser limpa")

        # US-09: Histórico + reunion_today
        hist = client_a.get(f"/api/v1/pairs/{pair_1_id}/reunions", headers=_headers())
        _check(hist.status_code == 200, f"hist: {hist.status_code}")
        _check(hist.json()["total"] == 2, f"esperado 2 reencontros, veio {hist.json()['total']}")
        origins = {item["origin_type"] for item in hist.json()["items"]}
        _check(origins == {"PLANNED", "SURPRISE"}, f"origins inesperados: {origins}")
        home_after = client_a.get("/api/v1/home", headers=_headers()).json()
        _check(home_after["reunion_today"] is True, "reunion_today deveria ser True")

        # US-10: Encerrar vínculo -> /pairs/previous -> novo vínculo
        end_resp = client_a.post(
            f"/api/v1/pairs/{pair_1_id}/end",
            headers=_headers(csrf=csrf_a, idem=_idem()),
            json={"confirm": True},
        )
        _check(end_resp.status_code == 200, f"end pair: {end_resp.status_code}")
        prev = client_b.get("/api/v1/pairs/previous", headers=_headers())
        _check(prev.status_code == 200, f"previous: {prev.status_code}")
        _check(
            any(item["pair_id"] == pair_1_id for item in prev.json()["items"]),
            "Vínculo encerrado não apareceu em /pairs/previous",
        )

        inv_2 = client_b.post("/api/v1/invites", headers=_headers(csrf=csrf_b, idem=_idem()))
        _check(inv_2.status_code == 201, f"invite 2: {inv_2.status_code}")
        token_2 = inv_2.json()["invite_url"].split("#", 1)[1]
        acc_2 = client_a.post(
            "/api/v1/invites/accept",
            headers=_headers(csrf=csrf_a, idem=_idem()),
            json={"token": token_2, "consent_accepted": True},
        )
        _check(acc_2.status_code == 201, f"accept 2: {acc_2.status_code}")
        pair_2_id = acc_2.json()["pair_id"]
        _check(pair_2_id != pair_1_id, "Novo vínculo deve ter novo pair_id")

        # US-11: Export JSON allowlist
        export = client_a.get("/api/v1/privacy/export", headers=_headers())
        _check(export.status_code == 200, f"export: {export.status_code}")
        _check("attachment" in export.headers.get("content-disposition", ""), "Content-Disposition")
        _check(export.headers.get("cache-control") == "no-store", "export no-store")
        export_text = export.text
        for forbidden in ("password_hash", "token_hash", "short_code", "qr_payload", email_b):
            _check(forbidden not in export_text, f"Export vazou campo/dado proibido: {forbidden}")

        # US-12: Exclusão unilateral ("Parceiro anterior") -> exclusão bilateral hard delete
        del_a = client_a.post(
            "/api/v1/privacy/delete-account",
            headers=_headers(csrf=csrf_a, idem=_idem()),
            json={"current_password": pw_a, "confirm_irreversible": True},
        )
        _check(del_a.status_code == 204, f"delete A: {del_a.status_code} {del_a.text}")
        _check(client_a.get("/api/v1/auth/me", headers=_headers()).status_code == 401, "A 401")

        prev_b = client_b.get("/api/v1/pairs/previous", headers=_headers())
        _check(prev_b.status_code == 200, f"prev B pos-exclusao A: {prev_b.status_code}")
        items_b = prev_b.json()["items"]
        _check(len(items_b) >= 2, f"B deveria ver >=2 vínculos anteriores, veio {len(items_b)}")
        _check(
            all(
                item["partner_display_name"] == "Parceiro anterior"
                and item["is_partner_anonymized"] is True
                for item in items_b
            ),
            f"Esperado 'Parceiro anterior' anonimizado: {items_b}",
        )

        del_b = client_b.post(
            "/api/v1/privacy/delete-account",
            headers=_headers(csrf=csrf_b, idem=_idem()),
            json={"current_password": pw_b, "confirm_irreversible": True},
        )
        _check(del_b.status_code == 204, f"delete B: {del_b.status_code} {del_b.text}")
        _check(client_b.get("/api/v1/auth/me", headers=_headers()).status_code == 401, "B 401")

    print("[OK] Jornada E2E US-01 -> US-12 concluida com sucesso")


def main() -> int:
    run_journey()
    return 0


if __name__ == "__main__":
    sys.exit(main())
