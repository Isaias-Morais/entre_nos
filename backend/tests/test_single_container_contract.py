"""Testes de contrato do container único (SPA fallback, cache headers, CSP e path traversal)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def _build_fake_dist(tmp_path: Path) -> Path:
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)

    (dist_dir / "index.html").write_text(
        "<!doctype html><html lang='pt-BR'><body>Entre Nós SPA</body></html>",
        encoding="utf-8",
    )
    (dist_dir / "theme-init.js").write_text("/* theme-init */\n", encoding="utf-8")
    (dist_dir / "sw.js").write_text("/* sw */\n", encoding="utf-8")
    (dist_dir / "sw-purge.js").write_text("/* sw-purge */\n", encoding="utf-8")
    (dist_dir / "sw-push.js").write_text("/* sw-push */\n", encoding="utf-8")
    (dist_dir / "manifest.webmanifest").write_text(
        '{"name":"Entre Nós"}',
        encoding="utf-8",
    )
    (assets_dir / "app.js").write_text("console.info('app');\n", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("TOP_SECRET_OUTSIDE_DIST", encoding="utf-8")
    return dist_dir


def _build_spa_client(tmp_path: Path) -> TestClient:
    dist_dir = _build_fake_dist(tmp_path)
    application = create_app(static_dir_override=dist_dir)
    return TestClient(application, base_url="http://localhost:8000")


def test_unknown_api_routes_return_json_404_no_store(tmp_path: Path) -> None:
    """Rotas `/api/*` desconhecidas nunca devem cair no `index.html`."""
    with _build_spa_client(tmp_path) as client:
        for path in ("/api/v1/nao-existe", "/api/qualquer"):
            response = client.get(path)
            assert response.status_code == 404, path
            assert "application/json" in response.headers.get("content-type", "")
            assert response.headers.get("cache-control") == "no-store"
            assert response.headers.get("x-request-id")
            payload = response.json()
            assert payload["error"]["code"] == "NOT_FOUND"
            assert "Entre Nós SPA" not in response.text


def test_spa_routes_return_html_no_cache_and_strict_csp(tmp_path: Path) -> None:
    """Rotas da SPA devem devolver `index.html` com `no-cache` e CSP estrita."""
    with _build_spa_client(tmp_path) as client:
        for path in ("/", "/entrar", "/privacidade"):
            response = client.get(path)
            assert response.status_code == 200, path
            assert "text/html" in response.headers.get("content-type", "")
            assert response.headers.get("cache-control") == "no-cache"
            assert "Entre Nós SPA" in response.text

            csp = response.headers.get("content-security-policy", "")
            assert "script-src 'self'" in csp
            assert "style-src 'self'" in csp
            assert "media-src 'self' blob:" in csp
            assert "unsafe-inline" not in csp
            assert "unsafe-eval" not in csp


def test_root_static_files_have_no_cache(tmp_path: Path) -> None:
    """Shell, SW, purge script e manifest precisam de `Cache-Control: no-cache`."""
    with _build_spa_client(tmp_path) as client:
        for path in (
            "/theme-init.js",
            "/sw.js",
            "/sw-purge.js",
            "/sw-push.js",
            "/manifest.webmanifest",
        ):
            response = client.get(path)
            assert response.status_code == 200, path
            assert response.headers.get("cache-control") == "no-cache", path


def test_hashed_assets_are_immutable(tmp_path: Path) -> None:
    """Arquivos em `/assets/` devem ter cache imutável de longo prazo."""
    with _build_spa_client(tmp_path) as client:
        response = client.get("/assets/app.js")
        assert response.status_code == 200
        assert response.headers.get("cache-control") == "public, max-age=31536000, immutable"
        assert "console.info('app');" in response.text


def test_path_traversal_never_leaks_files_outside_static_dir(tmp_path: Path) -> None:
    """Tentativas de path traversal não podem vazar arquivos fora de `dist/`."""
    with _build_spa_client(tmp_path) as client:
        for path in (
            "/../secret.txt",
            "/%2e%2e/secret.txt",
            "/assets/../../secret.txt",
            "/assets/%2e%2e/%2e%2e/secret.txt",
            "/..%2fsecret.txt",
        ):
            response = client.get(path)
            assert "TOP_SECRET_OUTSIDE_DIST" not in response.text, path
            assert response.status_code in {200, 400, 404}, path
