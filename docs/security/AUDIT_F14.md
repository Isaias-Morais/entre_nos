# Relatório de Auditoria — Fase 14 (`MVP-18` e `MVP-19`)

> **Data:** `2026-12-25`  
> **Gate:** **Security Gate F14 — Aprovado** (commit base: `7034c47`, Fase 13)  
> **Referências:** [SECURITY.md](./SECURITY.md) · [DESIGN_SYSTEM.md](../design/DESIGN_SYSTEM.md) · [MVP_ROADMAP.md](../product/MVP_ROADMAP.md)

Este documento consolida as evidências objetivas da auditoria de segurança, cadeia de suprimentos, stress em memória limitada (`256 MB` RAM) e conformidade **WCAG 2.1 AA nos dois temas (`Claro` e `Escuro`)** executada na Fase 14.

---

## 1. `MVP-18` — Segurança, OWASP, Supply Chain e Stress `256 MB` RAM

### 1.1 Fail-Fast em `ENV=production`
- Container temporário `entre_nos_audit_ff` (`entre-nos:f13-smoke`) iniciado com `ENV=production` e `DATABASE_URL` contendo `TROQUE_ESTA_SENHA_LOCAL`.
- **Resultado:** recusou iniciar (**`FAIL_FAST_EXIT=3`**) com mensagem explícita:
  `Value error, Em produção, database_url não pode conter marcadores de placeholder.`

### 1.2 Cabeçalhos de Produção, Cookie e Superfície de API
Container temporário `entre_nos_audit` (`ENV=production`, `APP_ORIGIN=https://entrenos.test`, `SESSION_COOKIE_SECURE=true`, `MAX_HASH_CONCURRENCY=2`, `--memory=256m --memory-swap=256m`, role temporário `entrenos_audit`):

| Item verificado | Resultado real |
| :--- | :--- |
| **`Strict-Transport-Security`** | `max-age=31536000; includeSubDomains` |
| **`Content-Security-Policy`** | `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; worker-src 'self'; manifest-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'` |
| **`X-Content-Type-Options`** | `nosniff` |
| **`Referrer-Policy`** | `no-referrer` |
| **`Permissions-Policy`** | `camera=(self), geolocation=(), microphone=(), payment=(), usb=(), bluetooth=()` |
| **`X-Frame-Options`** | `DENY` |
| **`Cache-Control` (`/api/v1/*`)** | `no-store` |
| **`X-Request-ID`** | Presente (`UUIDv4` gerado por requisição) |
| **Cookie `session_id`** | `Secure; HttpOnly; SameSite=lax` |
| **`/docs`, `/redoc`, `/openapi.json`** | Ocultos em produção (retornam apenas fallback SPA `text/html; charset=utf-8`) |

### 1.3 Stress Argon2id em `256 MB` RAM e Redação de Logs `stdout`
- **5 logins Argon2id simultâneos (`MAX_HASH_CONCURRENCY=2`):**
  - Respostas: `[(200, 291.1 ms), (200, 83.7 ms), (200, 192.7 ms), (200, 350.2 ms), (200, 118.5 ms)]`
  - `GET /healthz` em paralelo: `[200, 200]`
  - Uso de memória (`docker stats --no-stream`): **`162.8 MiB / 256 MiB (63.58%)`**, `CPU=0.14%`
  - **`OOMKilled`: `false`**
- **Logs `stdout` JSON:** `14/14` linhas JSON válidas com `route_template`; **`0` vazamentos** de senhas, e-mails, `csrf_token` ou `session_id=` em texto puro.

### 1.4 SAST, Histórico Git e Supply Chain
- **Histórico Git (`git log --all -p`, 7 commits + working tree):**
  - Apenas `.env.example` versionado (zero `.env` real commitado).
  - **`0` ocorrências** de `PRIVATE KEY`, `ghp_`/`github_pat_`, `AKIA` ou `sk-`.
  - Único match esperado: URL sintética do serviço efêmero PostgreSQL em `.github/workflows/ci.yml` (`entrenos_test_ci`).
- **`ruff check` (`app`, `tests`, `tests/e2e`, `tests/perf`, `scripts/export_openapi.py`):** `All checks passed!` (`exit 0`).
- **`bandit -r app` (`5.914` LOC, `0` `#nosec`):**
  - **High:** `0` · **Medium:** `0` · **Low:** `1`
  - **Justificativa do Low (`B105`):** falso positivo em `backend/app/modules/pairs/service.py:106` (`"token_already_issued": True` — flag booleana de replay seguro, sem senha nem segredo).
- **`npm audit --omit=dev --audit-level=high` (`NODE_USE_SYSTEM_CA=1`):** **`found 0 vulnerabilities`**.
- **`npm audit` completo (apenas `devDependencies`, fora de `dist/` e da imagem final):** `8 vulnerabilities (4 moderate, 2 high, 2 critical)` — `--force` não executado para evitar upgrades *breaking*:
  - `tinypool <=2.1.1` (critical, transitiva de `vitest`)
  - `parse5` / `jsdom` (high, testes DOM)
  - `@vitest/mocker` / `vitest` (moderate)
  - `glob` / `minimatch` via `workbox-build` (moderate, build-time)
- **Pendência ambiental transparente (`pip-audit`):** no host Windows com Python `3.15.2`, `pip-audit` retornou `SSLCertVerificationError` (`unable to get local issuer certificate` — TLS não desabilitado). A verificação de CVEs Python roda diretamente no CI Linux (`ubuntu-latest`) em `.github/workflows/ci.yml` com CA padrão do sistema.

### 1.5 Regressão e Limpeza
- `pytest tests -v` (`postgres:16-alpine` `127.0.0.1:5433/entrenos_test`): **`77 passed, 0 failed, 0 skipped`**.
- Containers temporários (`entre_nos_audit`, `entre_nos_audit_ff`), usuários sintéticos e role temporário `entrenos_audit` (`0` linhas em `pg_roles`) removidos ao final.

---

## 2. `MVP-19` — WCAG 2.1 AA Claro + Escuro, A11y e Microcopy

### 2.1 Contraste de Tokens (`scripts/audit_wcag_tokens.mjs`)
- Parse real dos 4 blocos CSS de `frontend/src/index.css`, sem drift (`:root == .theme-light` e `@media dark == .theme-dark`).
- Sincronia confirmada entre `frontend/public/theme-init.js` (`#faf8f5` / `#141615`) e `frontend/index.html` (`meta[name="theme-color"]`).
- **Resultado:** **`40/40` pares aprovados** (20 Claro + 20 Escuro; mínimo `≥ 4.5:1` texto, `≥ 3.0:1` UI/foco, QR `21.00:1`).

| Par semântico | Tema Claro | Tema Escuro | Piso WCAG |
| :--- | :---: | :---: | :---: |
| `--text-primary` / `--bg-app` | `14.87:1` (AAA) | `15.88:1` (AAA) | `4.5:1` |
| `--text-primary` / `--bg-surface` | `15.76:1` (AAA) | `14.03:1` (AAA) | `4.5:1` |
| `--text-secondary` / `--bg-app` | `6.86:1` (AA) | `8.73:1` (AAA) | `4.5:1` |
| `--text-secondary` / `--bg-surface` | `7.28:1` (AAA) | `7.71:1` (AAA) | `4.5:1` |
| `--accent-primary` / `--bg-app` | `6.66:1` (AA) | `6.79:1` (AA) | `4.5:1` |
| `--accent-primary` / `--bg-surface` | `7.06:1` (AAA) | `5.99:1` (AA) | `4.5:1` |
| `--on-accent` / `--accent-primary` | `7.06:1` (AAA) | `6.98:1` (AA) | `4.5:1` |
| `--on-accent` / `--accent-primary-hover` | `9.46:1` (AAA) | `9.08:1` (AAA) | `4.5:1` |
| `--badge-today-text` / `--badge-today-bg` | `8.28:1` (AAA) | `10.43:1` (AAA) | `4.5:1` |
| `--success-text` / `--success-bg` | `7.52:1` (AAA) | `8.97:1` (AAA) | `4.5:1` |
| `--warning-text` / `--warning-bg` | `7.89:1` (AAA) | `9.72:1` (AAA) | `4.5:1` |
| `--danger-text` / `--danger-bg` | `8.04:1` (AAA) | `9.59:1` (AAA) | `4.5:1` |
| `--on-danger-solid` / `--danger-solid` | `7.80:1` (AAA) | `6.76:1` (AA) | `4.5:1` |
| `--info-text` / `--info-bg` | `8.25:1` (AAA) | `9.38:1` (AAA) | `4.5:1` |
| `--offline-text` / `--offline-bg` | `8.86:1` (AAA) | `9.64:1` (AAA) | `4.5:1` |
| `--border-input` / `--bg-app` | `4.68:1` (AA UI) | `5.41:1` (AA UI) | `3.0:1` |
| `--border-input` / `--bg-surface` | `4.96:1` (AA UI) | `4.78:1` (AA UI) | `3.0:1` |
| `--focus-ring` / `--bg-app` | `7.09:1` (AA UI) | `8.27:1` (AA UI) | `3.0:1` |
| `--focus-ring` / `--bg-surface` | `7.51:1` (AA UI) | `7.30:1` (AA UI) | `3.0:1` |
| `--qr-fg` / `--qr-bg` (fixo nos 2 temas) | **`21.00:1`** | **`21.00:1`** | `7.0:1` |

### 2.2 Auditoria Automatizada (`frontend/tests/a11yAudit.test.ts`) e Correção Aplicada
- Validados `lang="pt-BR"`, `viewport-fit=cover`, `<title>` neutro, zero inline/CDN externa, `ThemeSelector` (`role="radiogroup"`, `aria-checked`, 3 opções, `min-h-11`, `gap-2`), `LiveRegionProvider` (`polite` + `assertive`), modais (`role="dialog"`, `aria-modal="true"`, `Escape`), `motion-reduce:`, `tabular-nums`, ausência de checkbox pré-marcado, `autoComplete` adequado (`off` em `ShortCodeInput`) e microcopy sem jargões (`traceback`, `SQL`, `HTTP 500`, `exception`, `stack trace`).
- **Correção real aplicada:** adicionado `className="tabular-nums"` nos dois `StatusBanner` que exibem `sessionCountdown` em `frontend/src/features/reunion/ReunionPage.tsx`, eliminando tremor horizontal a cada segundo.
- **Checks finais frontend:** `lint` **0 erros/warnings**, `typecheck` **0 erros**, `vitest` **`11 arquivos / 58 passed`**, `check_bundle_budget.mjs` **`exit 0`** (Home `105.59 KiB` gzip).

---

## 3. Próxima Etapa
- **Fase 15 — Homologação em Dispositivos Reais (`MVP-20`):** piloto com `1 Android + 1 iOS` reais (QR brilho baixo nos 2 temas, *in-app browser*, instalação PWA, *offline*/4G instável e coleta `SUS ≥ 75`).
