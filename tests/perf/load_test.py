"""Benchmark leve de latência p50/p95, polling no mesmo IP e Argon2id 5x (`MVP-17`)."""

from __future__ import annotations

import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import httpx

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:18000").rstrip("/")
POLICY_VERSION = os.getenv("PRIVACY_POLICY_VERSION", "2026-12-24")

THRESHOLD_HEALTHZ_P95_MS = 25.0
THRESHOLD_READYZ_P95_MS = 150.0
THRESHOLD_READ_P95_MS = 300.0
THRESHOLD_MUTATION_P95_MS = 450.0
THRESHOLD_CONFIRM_P95_MS = 700.0
THRESHOLD_PAYLOAD_BYTES = 20 * 1024


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _secret(label: str) -> str:
    return f"Perf!{label}#2026_Segura"


def _idem() -> str:
    return str(uuid4())


def _headers(csrf: str | None = None, idem: str | None = None) -> dict[str, str]:
    headers = {"Origin": BASE_URL}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    if idem:
        headers["Idempotency-Key"] = idem
    return headers


def _percentile(samples: list[float], pct: float) -> float:
    ordered = sorted(samples)
    if not ordered:
        return 0.0
    idx = max(0, math.ceil((pct / 100.0) * len(ordered)) - 1)
    return ordered[min(idx, len(ordered) - 1)]


def _measure(fn: Any, count: int) -> tuple[list[float], int]:
    durations: list[float] = []
    max_bytes = 0
    for _ in range(count):
        start = time.perf_counter()
        resp: httpx.Response = fn()
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        _check(resp.status_code < 500, f"Erro 5xx: {resp.status_code} {resp.text}")
        durations.append(elapsed_ms)
        max_bytes = max(max_bytes, len(resp.content))
    return durations, max_bytes


def _print_metric(
    name: str,
    samples: list[float],
    p95_limit: float,
    max_bytes: int | None = None,
) -> None:
    p50 = _percentile(samples, 50)
    p95 = _percentile(samples, 95)
    mx = max(samples)
    size_part = f" | max_payload={max_bytes}B" if max_bytes is not None else ""
    print(
        f"  {name:<30} n={len(samples):<3} p50={p50:6.1f}ms p95={p95:6.1f}ms "
        f"max={mx:6.1f}ms (limite p95<={p95_limit:.0f}ms){size_part}"
    )
    _check(p95 <= p95_limit, f"{name}: p95 {p95:.1f}ms excedeu limite {p95_limit:.0f}ms")
    if max_bytes is not None:
        _check(
            max_bytes <= THRESHOLD_PAYLOAD_BYTES,
            f"{name}: payload {max_bytes}B excedeu {THRESHOLD_PAYLOAD_BYTES}B",
        )


def _register(client: httpx.Client, email: str, pw: str, name: str) -> dict[str, Any]:
    resp = client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "email": email,
            "password": pw,
            "display_name": name,
            "timezone_iana": "America/Sao_Paulo",
            "accept_terms": True,
            "accept_privacy": True,
            "privacy_policy_version": POLICY_VERSION,
        },
    )
    _check(resp.status_code == 201, f"register: {resp.status_code} {resp.text}")
    return resp.json()


def run_load_test() -> None:
    run_id = uuid4().hex[:8]
    email_a = f"perf.a.{run_id}@example.test"
    email_b = f"perf.b.{run_id}@example.test"
    pw_a = _secret(f"A{run_id}")
    pw_b = _secret(f"B{run_id}")

    print(f"=== Load Test Container Unico ({BASE_URL}) ===")

    with (
        httpx.Client(base_url=BASE_URL, timeout=10.0) as anon,
        httpx.Client(base_url=BASE_URL, timeout=10.0) as client_a,
        httpx.Client(base_url=BASE_URL, timeout=10.0) as client_b,
    ):
        # Warm-up (pool + primeiro request)
        _check(anon.get("/healthz").status_code == 200, "warmup healthz")
        _check(anon.get("/readyz").status_code == 200, "warmup readyz")

        health_ms, _ = _measure(lambda: anon.get("/healthz"), 30)
        _print_metric("GET /healthz", health_ms, THRESHOLD_HEALTHZ_P95_MS)

        ready_ms, _ = _measure(lambda: anon.get("/readyz"), 20)
        _print_metric("GET /readyz", ready_ms, THRESHOLD_READYZ_P95_MS)

        # Setup de 2 usuários pareados (respeitando REGISTER_IP_LIMIT=5/15min)
        reg_a = _register(client_a, email_a, pw_a, "Perf Ana")
        reg_b = _register(client_b, email_b, pw_b, "Perf Beto")
        csrf_a = reg_a["csrf_token"]
        csrf_b = reg_b["csrf_token"]

        inv = client_a.post("/api/v1/invites", headers=_headers(csrf=csrf_a, idem=_idem()))
        _check(inv.status_code == 201, f"invite: {inv.status_code}")
        token = inv.json()["invite_url"].split("#", 1)[1]
        acc = client_b.post(
            "/api/v1/invites/accept",
            headers=_headers(csrf=csrf_b, idem=_idem()),
            json={"token": token, "consent_accepted": True},
        )
        _check(acc.status_code == 201, f"accept: {acc.status_code}")

        # Leituras Home
        home_ms, home_bytes = _measure(
            lambda: client_a.get("/api/v1/home", headers=_headers()),
            20,
        )
        _print_metric("GET /api/v1/home", home_ms, THRESHOLD_READ_P95_MS, home_bytes)

        # Mutações (planned meeting)
        version = 0
        mutation_ms: list[float] = []
        base_dt = datetime.now(UTC) + timedelta(days=5)
        for idx in range(8):
            dt_str = (base_dt + timedelta(hours=idx)).strftime("%Y-%m-%dT%H:%M:00+00:00")
            t0 = time.perf_counter()
            resp = client_a.put(
                "/api/v1/pairs/active/planned-meeting",
                headers=_headers(csrf=csrf_a, idem=_idem()),
                json={
                    "scheduled_for_local": dt_str,
                    "timezone_iana": "America/Sao_Paulo",
                    "version": version,
                },
            )
            mutation_ms.append((time.perf_counter() - t0) * 1000.0)
            _check(resp.status_code == 200, f"put meeting: {resp.status_code} {resp.text}")
            version = resp.json()["version"]
        _print_metric("PUT planned-meeting", mutation_ms, THRESHOLD_MUTATION_P95_MS)

        # Sessão aberta + polling de 2 clientes no mesmo IP (0 429 falso)
        t0 = time.perf_counter()
        s_resp = client_a.post(
            "/api/v1/reunion-sessions",
            headers=_headers(csrf=csrf_a, idem=_idem()),
        )
        mutation_start_ms = (time.perf_counter() - t0) * 1000.0
        _check(s_resp.status_code == 201, f"start session: {s_resp.status_code}")
        session_id = s_resp.json()["session_id"]
        qr_payload = s_resp.json()["qr_payload"]
        _print_metric("POST reunion-sessions", [mutation_start_ms], THRESHOLD_MUTATION_P95_MS)

        def _poll_client(client: httpx.Client, rounds: int) -> tuple[list[float], int, int]:
            latencies: list[float] = []
            max_b = 0
            count_429 = 0
            for _ in range(rounds):
                start = time.perf_counter()
                r = client.get(f"/api/v1/reunion-sessions/{session_id}", headers=_headers())
                latencies.append((time.perf_counter() - start) * 1000.0)
                if r.status_code == 429:
                    count_429 += 1
                else:
                    _check(r.status_code == 200, f"poll: {r.status_code} {r.text}")
                max_b = max(max_b, len(r.content))
            return latencies, max_b, count_429

        with ThreadPoolExecutor(max_workers=2) as pool:
            fa = pool.submit(_poll_client, client_a, 20)
            fb = pool.submit(_poll_client, client_b, 20)
            lat_a, bytes_a, rl_a = fa.result()
            lat_b, bytes_b, rl_b = fb.result()

        total_429 = rl_a + rl_b
        _check(total_429 == 0, f"Polling 2 clientes gerou {total_429} respostas 429 falsas!")
        _print_metric(
            "GET poll (2 clientes/mesmo IP)",
            lat_a + lat_b,
            THRESHOLD_READ_P95_MS,
            max(bytes_a, bytes_b),
        )
        print(f"  429 falsos no polling (40 reqs): {total_429}")

        # Confirmações com lock FOR UPDATE (3 sessões <= teto REUNION_START_IP_LIMIT)
        confirm_ms: list[float] = []
        current_sid = session_id
        current_qr = qr_payload
        for idx in range(3):
            if idx > 0:
                sr = client_a.post(
                    "/api/v1/reunion-sessions",
                    headers=_headers(csrf=csrf_a, idem=_idem()),
                )
                _check(sr.status_code == 201, f"start confirm {idx}: {sr.status_code}")
                current_sid = sr.json()["session_id"]
                current_qr = sr.json()["qr_payload"]
            t0 = time.perf_counter()
            cr = client_b.post(
                f"/api/v1/reunion-sessions/{current_sid}/confirm",
                headers=_headers(csrf=csrf_b, idem=_idem()),
                json={"evidence_type": "qr_token", "payload": current_qr},
            )
            confirm_ms.append((time.perf_counter() - t0) * 1000.0)
            _check(cr.status_code == 200, f"confirm {idx}: {cr.status_code} {cr.text}")
        _print_metric("POST confirm (FOR UPDATE)", confirm_ms, THRESHOLD_CONFIRM_P95_MS)

        # 5 logins Argon2id concorrentes + /healthz paralelo
        def _login_burst(idx: int) -> tuple[int, float]:
            email = email_a if idx % 2 == 0 else email_b
            pw = pw_a if idx % 2 == 0 else pw_b
            with httpx.Client(base_url=BASE_URL, timeout=15.0) as lc:
                t_start = time.perf_counter()
                r = lc.post(
                    "/api/v1/auth/login",
                    headers=_headers(),
                    json={"email": email, "password": pw},
                )
                return r.status_code, (time.perf_counter() - t_start) * 1000.0

        def _health_during_burst() -> int:
            with httpx.Client(base_url=BASE_URL, timeout=5.0) as hc:
                return hc.get("/healthz").status_code

        with ThreadPoolExecutor(max_workers=7) as pool:
            login_futs = [pool.submit(_login_burst, i) for i in range(5)]
            health_futs = [pool.submit(_health_during_burst) for _ in range(2)]
            login_res = [f.result() for f in login_futs]
            health_res = [f.result() for f in health_futs]

        login_codes = [code for code, _ in login_res]
        login_times = [ms for _, ms in login_res]
        _check(all(c == 200 for c in health_res), f"healthz burst: {health_res}")
        _check(
            all(c in {200, 503} for c in login_codes),
            f"status inesperado no burst Argon2id: {login_codes}",
        )
        print(
            f"  Argon2id 5x concorrentes       codes={login_codes} "
            f"p50={_percentile(login_times, 50):.1f}ms "
            f"p95={_percentile(login_times, 95):.1f}ms healthz={health_res}"
        )

        # Limpeza das contas sintéticas
        for cl, csrf, pw in ((client_a, csrf_a, pw_a), (client_b, csrf_b, pw_b)):
            dr = cl.post(
                "/api/v1/privacy/delete-account",
                headers=_headers(csrf=csrf, idem=_idem()),
                json={"current_password": pw, "confirm_irreversible": True},
            )
            _check(dr.status_code == 204, f"cleanup delete: {dr.status_code}")

    print("[OK] Todos os limites de latencia, polling e Argon2id aprovados!")


def main() -> int:
    run_load_test()
    return 0


if __name__ == "__main__":
    sys.exit(main())
