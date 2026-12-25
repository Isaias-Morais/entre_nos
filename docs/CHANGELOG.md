# CHANGELOG — Entre Nós

Todas as mudanças notáveis do projeto são registradas neste arquivo em ordem cronológica reversa, seguindo o padrão de documentação por fase/marco (`RNF-DOC-03`).

---

## [0.9.0-rc1] — 2026-12-25

### Release Candidate 1 — Preparação das Fases 15 e 16 (`MVP-20`–`MVP-22`)

- **Commit base (sem push):** `4359d67` (Fase 14 — auditoria de segurança, stress `256 MB` RAM e WCAG 2.1 AA Claro/Escuro).
- **Workflows gratuitos GitHub Actions (Fase 16):**
  - `.github/workflows/cleanup-db.yml`: cron diário `04:00 UTC` + `workflow_dispatch` (com opção `dry_run`), executando `scripts/cleanup_expired.py` via secret `DATABASE_URL`.
  - `.github/workflows/backup-pg.yml`: cron diário `03:00 UTC` + `workflow_dispatch`, `pg_dump` + `gzip` + `gpg` AES-256 (`--passphrase-fd 3`), retenção máxima **`14 dias`** (LGPD) e job `restore-drill` manual chamando `scripts/backup_verify.sh` contra `postgres:16-alpine` efêmero.
- **Guias operacionais criados:**
  - [docs/testing/PILOT_HOMOLOGATION_F15.md](testing/PILOT_HOMOLOGATION_F15.md) — roteiro da dupla piloto (`1 Android + 1 iOS`), 9 cenários cronometrados, QR em brilho baixo (25–30%) no Tema Escuro e questionário **SUS** oficial (`SUS ≥ 75`).
  - [docs/architecture/DEPLOY_CHECKLIST_F16.md](architecture/DEPLOY_CHECKLIST_F16.md) — guia agnóstico de deploy gratuito (`R$ 0,00/mês`), variáveis de produção, verificação HTTPS/TLS `1.2+`/CSP `worker-src 'self'`, ativação dos workflows, gatilhos `70%/80%` e checklist `v1.0.0-mvp`.
- **Scripts de operação e teste (`scripts/` e `backend/tests/`):** `cleanup_expired.py`, `backup_verify.sh`, `scripts/README.md`, `test_cleanup_script.py` e *restore drill* real de 10 tabelas no `postgres:16-alpine`.
- **Roadmap:** `MVP-20`, `MVP-21` e `MVP-22` marcados honestamente como **`Preparado (aguarda execução real)`** — ainda pendentes do piloto físico humano e do deploy em provedor gratuito.

### Próxima Etapa
- Executar **Fase 15** (dupla piloto real) e **Fase 16** (deploy gratuito + *restore drill* + tag `v1.0.0-mvp`).

---

## [0.8.0-audit] — 2026-12-25

### Fase 14 — Auditoria de Segurança e Qualidade Concluída (`MVP-18`–`MVP-19` · Security Gate F14)

- **Commit base (sem push):** `7034c47` (Fase 13 — regressão, E2E, performance e fix de headers em HTTP `500`).
- **Relatório completo:** criado [docs/security/AUDIT_F14.md](security/AUDIT_F14.md) consolidando evidências de `MVP-18` e `MVP-19`.
- **Auditoria de segurança e stress `256 MB` RAM (`MVP-18`):**
  - **SAST e histórico Git:** `ruff` limpo (`app`, `tests`, `tests/e2e`, `tests/perf`, `scripts/export_openapi.py`); `bandit -r app` com **0 High, 0 Medium** e `1` Low falso positivo (`B105` em `pairs/service.py:106` `"token_already_issued": True`); varredura de `git log --all -p` (7 commits) com apenas `.env.example` versionado e **0 segredos reais**.
  - **Container único `ENV=production` (`entre-nos:f13-smoke`):** *fail-fast* validado com placeholder (`exit 3`); headers de produção completos (`HSTS`, CSP estrita sem `blob:`/`eval`/inline, `nosniff`, `no-referrer`, `Permissions-Policy`, `DENY`, `no-store`); `/docs`, `/redoc` e `/openapi.json` ocultos em produção; cookie `Secure; HttpOnly; SameSite=lax`; stress **Argon2id `5x` concorrentes em `256 MB` RAM** (`5x 200`, `162.8 MiB / 256 MiB = 63.58%`, `OOMKilled=false`, `/healthz` `200`); `14/14` logs `stdout` JSON com `route_template` e **0 vazamentos**.
  - **Supply chain:** `npm audit --omit=dev --audit-level=high` **`0 vulnerabilities`** (`8` avisos somente em `devDependencies`: `vitest`/`tinypool`, `jsdom`/`parse5`, `workbox-build`/`glob`); pendência ambiental registrada para `pip-audit` (TLS local no Windows Python `3.15.2`; validado diretamente no CI Linux `ubuntu-latest`).
- **WCAG 2.1 AA Claro + Escuro, A11y e microcopy (`MVP-19`):** criados `scripts/audit_wcag_tokens.mjs` (**40/40 pares aprovados**, 20 Claro + 20 Escuro, QR `21.00:1`, sincronia `#faf8f5`/`#141615` com `theme-init.js`/`index.html`) e `frontend/tests/a11yAudit.test.ts` (7 testes; adicionado `tabular-nums` nos `StatusBanner` com `sessionCountdown` em `ReunionPage.tsx`).
- **Suítes verdes:** `pytest` **`77 passed, 0 failed, 0 skipped`** (`postgres:16-alpine` `127.0.0.1:5433`), `vitest` **`11 arquivos / 58 passed`**, `lint`/`typecheck` **0 erros/warnings**, Home `105.59 KiB` gzip.

### Próxima Etapa
- **Fase 15 — Homologação em Dispositivos Reais (`MVP-20`)** *(aguardando aprovação do proprietário)*.

---

## [0.7.0-qa] — 2026-12-25

### Fase 13 — Testes Automatizados e Correções Concluída (`MVP-16`–`MVP-17` · Security Gate F13)

- **Commit base (sem push):** `539a956` (Fase 12 — QR dinâmico, scanner *lazy* e código curto).
- **Regressão backend e correção real de segurança (`MVP-16`):** criado `backend/tests/test_tf_and_arq_regression.py` (`ARQ-05` AST, `ARQ-02` 401/403/404/429/500, `TF-04`, `TF-05`, `TF-07` e stress Argon2id 5x). A suíte detectou e corrigiu falha real em HTTP **`500 INTERNAL_ERROR`** (exceção não tratada escapava de `SecurityHeadersMiddleware` até `ServerErrorMiddleware` do Starlette): extraído `build_security_headers()` em `backend/app/core/errors.py` (reaproveitado em `middleware.py`) garantindo `CSP`, `nosniff`, `no-referrer`, `Permissions-Policy`, `DENY`, `Cache-Control: no-store`, `HSTS` (em prod) e `X-Request-ID` também em `500`. Adicionado `path_separator = os` em `backend/alembic.ini` (eliminando 3 warnings do Alembic).
- **Frontend QA, orçamento e E2E/carga (`MVP-17`):** adicionado `frontend/tests/offlinePurge.test.ts` (`ARQ-07`), eliminado warning `useLayoutEffect` em `reunion.test.ts` (`10 arquivos / 51 tests passed`, stderr limpo), criado `scripts/check_bundle_budget.mjs` (Home `105.59 KiB`, `JS` `100.20 KiB`, `CSS` `4.63 KiB`, `/reencontro + uqr` `13.43 KiB`, scanner *lazy* + worker `'self'` `15.69 KiB` gzip; zero inline/`blob:` worker), além de `tests/e2e/test_e2e_single_container.py` (`US-01 → US-12`), `tests/perf/load_test.py` e `tests/perf/k6_polling.js`.
- **Resultados reais no Container único (`entre-nos:f13-smoke`) e PostgreSQL 16:**
  - **Backend:** `ruff` limpo (`app`, `tests`, `tests/e2e`, `tests/perf`), `bandit -ll` **0 achados High/Medium**, `pytest` **`77 passed, 0 failed, 0 skipped`** em `postgres:16-alpine` (`127.0.0.1:5433/entrenos_test`).
  - **E2E e Carga/Latência (`load_test.py`):** jornada `US-01 → US-12` aprovada; **todos os p95 dentro da meta** — `/healthz` `14.5 ms` (`≤ 25 ms`), `/readyz` `17.3 ms` (`≤ 150 ms`), `/api/v1/home` `30.9 ms` (`≤ 300 ms`), `PUT planned-meeting` `88.1 ms` (`≤ 450 ms`), `poll` de 2 clientes no mesmo IP `28.5 ms` com **`0` falsos `429`**, `confirm` (`FOR UPDATE`) `448.4 ms` (`≤ 700 ms`) e Argon2id `5x` concorrentes (`5x 200`, `healthz=[200, 200]`). Container temporário `entre_nos_e2e` removido ao final.

### Próxima Etapa
- **Fase 14 — Auditoria de Segurança e Qualidade (`MVP-18`–`MVP-19`)** *(aguardando aprovação do proprietário)*.

---

## [0.6.0-proximity] — 2026-12-25

### Fase 12 — Sistema de Proximidade Concluído (`MVP-14`–`MVP-15` · Security Gate F12)

- **Commit base (sem push):** `94a517f` (Fase 11 — contrato OpenAPI, PWA/SW e Container único).
- **Fluxo Pessoa A & PWA iOS (`MVP-14`):** instalados `uqr` e `qr-scanner` (`0` CVEs prod), adicionadas Apple PWA tags em `frontend/index.html` (`apple-touch-icon`, `apple-mobile-web-app-*`), criados `api.ts`, `polling.ts` (`2,5 s`, backoff `[3s, 5s, 8s]`, pausa em `document.hidden`), `QrPresenterCard.tsx` (QR `#000000`/`#FFFFFF` em `.qr-surface` com *quiet zone* ≥ `16 px` nos 2 temas, `<progress max={20}>` sem inline nem `5 s` de *grace*, código curto só em memória com aviso pós-`F5`, cancelar em 1 toque) e `ReunionCelebrationCard.tsx` (3 variações da regra `48 h`).
- **Fluxo Pessoa B & *lazy loading* (`MVP-15`):** criados `ShortCodeInput.tsx` (`autoComplete`/`autoCorrect` desligados, `autoCapitalize="characters"`, `spellCheck={false}`, `Tentativas restantes: X de 5`), `QrScannerSheet.tsx` (explicação *just-in-time* da câmera, `import('qr-scanner')` *lazy*, `<video playsInline muted autoPlay>`), `ReunionPage.tsx` completa (removido `ReunionPlaceholderPage.tsx`) e `lazy()` da rota `/reencontro` em `Router.tsx` com `Suspense`.
- **CSP `worker-src 'self'` 100% estrito (sem `blob:`):** extraído decoder de `qr-scanner@1.4.2` para `frontend/public/qr-scanner-worker.js` + `qrScannerWorkerShim.ts` via alias em `vite.config.ts` (`zero new Blob(`, `zero eval`).
- **Escopo v2 registrado (`MVP_ROADMAP.md`, Pós-MVP Fases 17–18):** distância aproximada em km por cidade/região manual (*opt-in*, sem GPS em tempo real, custo R$ 0,00/mês) e troca de senha autenticada (sem SMTP).
- **Security Gate F12 (verificação independente):**
  - **Frontend:** `lint` e `typecheck` **0 erros/warnings**, `vitest` **`9 arquivos / 47 passed`**, `npm audit --omit=dev --audit-level=high` **`0 vulnerabilities`**, zero alteração em `backend/`.
  - **Orçamento gzip (`npm run build`):** Home inicial **`105.59 KiB`** (`108.12 kB` ≤ `150 KB`: JS `100.20 KiB`, CSS `4.63 KiB`, `index.html` `0.41 KiB`, `theme-init.js` `0.36 KiB`); chunk *lazy* `/reencontro` + `uqr` **`13.43 KiB`** (≤ `15 KB`); total *lazy* scanner + worker `'self'` **`15.69 KiB`** (`qr-scanner.min` `5.47 KiB` + shim `0.09 KiB` + `qr-scanner-worker.js` `10.13 KiB` ≤ `100 KB`).
  - **Docker:** `entre-nos:f12-smoke` construído (`exit 0`, não-root `uid=999(app)`, `NO_NODE`, `/app/static/qr-scanner-worker.js` presente).

### Próxima Etapa
- **Fase 13 — Testes Automatizados e Correções (`MVP-16`–`MVP-17`)** *(aguardando aprovação do proprietário)*.

---

## [0.5.0-integration] — 2026-12-24

### Fase 11 — Integração & Container Único Concluída (`MVP-12`–`MVP-13` · Security Gate F11)

- **Commit base (sem push):** `2e2a619` (Fase 10 — Design System e páginas core do MVP).
- **Contrato tipado `OpenAPI → TypeScript` (`MVP-12`):** criado `scripts/export_openapi.py` (JSON determinístico em `frontend/openapi.json` sem conectar ao banco), adicionado script `generate:api-types` (`openapi-typescript 7.13.0` → `frontend/src/shared/api/generated.ts`) e criado `frontend/src/shared/api/contractCheck.ts` validando 37 schemas em tempo de compilação com **zero divergências** e **zero drift** (`SHA-256` idênticos).
- **PWA, Service Worker e cabeçalhos (`MVP-13`):** gerados ícones locais `#9B3447`/`#FAF8F5` (`icon-192.png`, `icon-512.png`, `icon-maskable-512.png`), criado `frontend/public/sw-purge.js` (`PURGE_USER_CACHE` preservando `workbox-precache*`), configurado `VitePWA` (`injectRegister: null`, `registerSw.ts` em `PROD`, `manifest`, `navigateFallbackDenylist` e `NetworkOnly` em `/api`, `/api/*`, `/healthz`, `/readyz`), atualizados `Cache-Control` em `middleware.py`/`main.py` (`no-store` API/health, `immutable` `/assets/`, `no-cache` shell/SW/manifest/`theme-init.js`) e adicionado `HEALTHCHECK` no `infrastructure/Dockerfile` multi-stage não-root.
- **Testes e Security Gate F11 (verificação independente):**
  - **Backend:** `ruff` limpo (`app`, `tests`, `scripts/export_openapi.py`), `bandit -ll` **0 achados High/Medium**, `pytest` **`71 passed, 0 failed, 0 skipped`** em `postgres:16-alpine` (`127.0.0.1:5433/entrenos_test`, incluindo `test_single_container_contract.py`).
  - **Frontend:** `lint` e `typecheck` (`tsc -b --noEmit` + `contractCheck.ts`) **0 erros/warnings**, `vitest` **`8 arquivos / 35 passed`** (incluindo `pwaConfig.test.ts`), `dist/index.html` sem inline e carregando `/theme-init.js` + `/manifest.webmanifest`.
  - **Bundle gzip (`npm run build`):** JS **`99.92 KiB`** (`102.32 kB`), CSS **`4.28 KiB`** (`4.39 kB`), `index.html` `0.33 KiB`, `theme-init.js` `0.36 KiB` — **total Home: `104.89 KiB`** (`107.41 kB` ≤ `150 KB`); `sw.js` `0.95 KiB`, `sw-purge.js` `0.34 KiB`, `manifest.webmanifest` `0.22 KiB`.
  - **Container único Docker (`ARQ-08`):** `entre-nos:f11-smoke` (`305 MB`), usuário não-root `uid=999(app)`, sem Node na imagem final (`NO_NODE`) e **smoke test HTTP ponta a ponta aprovado** (`/healthz`, `/readyz`, SPA, `/theme-init.js`, `/sw.js`, `/manifest.webmanifest`, `404 JSON` em `/api/v1/nao-existe`, registro A/B → convite → preview → aceite → home → data → export JSON → exclusão A/B `204`).

### Próxima Etapa
- **Fase 12 — Sistema de Proximidade (QR Dinâmico + Código Curto)** *(aguardando aprovação do proprietário)*.

---

## [0.4.0-frontend] — 2026-12-24

### Fase 10 — Frontend Concluído e Verificado (`MVP-09`–`MVP-11` · Security Gate F10)

- **Commits base (sem push):** `f549898` (Fase 8 — ambiente/Docker/CI) e `ea2426a` (Fase 9 — backend/migrações/testes Postgres).
- **Fundação e Design System Claro + Escuro (`MVP-09`):** 26 tokens CSS (`DESIGN_SYSTEM.md` §2) para Claro/Escuro/`Sistema`, *system font stack* (`0 KB`), `tabular-nums`, `safe-area`, `focus-visible`, `prefers-reduced-motion`, `ThemeProvider`/`ThemeSelector` (`entre-nos-theme` + `public/theme-init.js` `'self'`), `LiveRegionProvider`, `useServerClock` (ancorado em `performance.now()`), `apiClient` (CSRF só em memória, `Idempotency-Key`, timeout `45 s`, *cold start* `> 3 s`), `AuthSessionProvider`, `offlineSnapshot`/`purgeUserCaches` e componentes base em `src/shared/ui/`. Corrigida assinatura de `useRouteFocus` para compatibilidade com React 18 (`RefObject<T>`).
- **Auth, convite e roteamento (`MVP-10`):** `/entrar` e `/cadastro` (aviso transparente sem recuperação automática de senha, `autocomplete` correto, checkbox Termos desmarcado por padrão), `/conectar` (geração/compartilhamento/cancelamento de convite com token só em memória), `/convite#<token>` (limpeza imediata via `history.replaceState`, aviso *in-app browser*, token só em `location.state`, `POST /invites/preview` sem e-mail/IDs), placeholder de `/reencontro` (Fase 12), `ErrorBoundary`, `Providers` e `Router` (9 rotas com fronteiras `ADR-017`).
- **Home, histórico e privacidade (`MVP-11`):** `/` (`CountdownHero`, `EditMeetingModal` com conflito `409 version`, `ReunionBadge24h`, leitura *offline* e ressincronização `visibilitychange`/`online`), `/historico` (ordem cronológica reversa, `Planejado`/`Surpresa`, paginação), `/vinculos-anteriores` (*somente leitura*, `Voltar` dinâmico, *"Parceiro anterior"*) e `/privacidade` (perfil, `ThemeSelector`, transparência `≤ 1` tela e 3 cartões separados: Exportar JSON, Encerrar vínculo e Excluir conta com `ConfirmDialog2Step`).
- **Security Gate F10 (verificação independente):** `lint` e `typecheck` (`tsc -b --noEmit`) **0 erros/warnings**, `vitest` **`31 passed (7 arquivos)`**, `npm audit --omit=dev --audit-level=high` **`0 vulnerabilities`**, zero `dangerouslySetInnerHTML`/`eval`/`style={{`/inline/CDN externa/token em storage.
- **Orçamento de bundle (`npm run build`, gzip):** JS **`99.84 KiB`** (`102,24 kB` ≤ `120 KB`), CSS **`4.28 KiB`** (`4,38 kB` ≤ `25 KB`), `index.html` `0.31 KiB`, `theme-init.js` `0.36 KiB` — **total Home: `104.79 KiB`** (`107,30 kB` ≤ `150 KB`).

### Próxima Etapa
- **Fase 11 — Integração (`OpenAPI → openapi-typescript` & Container Único)** *(aguardando aprovação do proprietário)*.

---

## [0.3.0-backend] — 2026-12-24

### Fase 9 — Backend Concluído e Verificado (`MVP-04`–`MVP-08` · Security Gate F9)

- **Core, banco e migração inicial (`MVP-04`):** SQLAlchemy 2.0 síncrono (`psycopg` v3, `pool_size=5`, `max_overflow=3`, `pool_pre_ping=True`), 10 modelos ORM (`users`, `user_sessions`, `pairs`, `pair_members`, `planned_meetings`, `invites`, `reunion_sessions`, `reunion_qr_tokens`, `reunions`, `idempotency_keys`), migração Alembic `0001_initial_schema` 100% reversível, `24` endpoints em `/api/v1/*`, `23` códigos de erro canônicos, pipeline de middlewares (CSP estrita, `X-Request-ID`, limite `64 KB`, logs JSON com redação automática), rate limiter LRU (`10k`), `IdempotencyManager` (`48 h`), `/healthz`, `/readyz` e fallback `404 JSON` para `/api/*`.
- **Módulo `auth` (`MVP-05`):** `register`, `login`, `logout` e perfil (`GET/PATCH /me`); Argon2id (`m=19456 KiB, t=2, p=1`, senha `10–128`) sob `BoundedSemaphore` **fora** do pool (`503 SERVER_BUSY`), dummy hash em tempo constante (`CAS-01`), sessão opaca `14 d` (`SHA-256`) em cookie `HttpOnly; SameSite=Lax` e CSRF HMAC determinístico.
- **Módulo `pairs` (`MVP-06`):** convites por link longo (`SHA-256`, `24 h`), prévia sem e-mail (`POST /invites/preview`), aceite atômico `SELECT ... FOR UPDATE` (`pair_members` slots `1`/`2`), vínculos anteriores (*"Parceiro anterior"* se anonimizado) e encerramento cancelando sessão aberta e limpando próxima data.
- **Módulo `meetings` (`MVP-07`):** CRUD da próxima data (`planned_meetings`) com controle otimista `version` (`409 MEETING_VERSION_CONFLICT`), `NOW()` UTC do PostgreSQL e composição da Home (`Reencontro hoje!` `< 24 h` UTC, atrasada sem auto-encerramento).
- **Módulos `reunions` e `privacy` (`MVP-08`):** `PresenceEvidenceVerifier` (`QrTokenVerifier` `20 s` + `5 s` *grace* invisível / `ShortCodeVerifier` `8 chars` HMAC), `failed_attempts` (`0..5`) persistido no PostgreSQL, regra `48 h` (`PLANNED` vs. `SURPRISE`), histórico `reunions` *append-only* zero PII, export JSON com *allowlist* (`RFP-03`) e Alternativa D (anonimização unilateral irreversível vs. *hard delete* bilateral, com `DELETE` físico de `invites` e `users`).
- **Correções e ambiente:** ajustado `backend/alembic/env.py` para `fileConfig(..., disable_existing_loggers=False)` evitando silenciar o logger JSON `entre_nos`; `docker-compose.yml` ajustado para `127.0.0.1:${POSTGRES_PORT:-5432}:5432` (default `5432`, teste local executado em `5433`).
- **Security Gate F9 (verificação independente):** `ruff check app tests` limpo, `bandit -r app -ll` **0 achados High/Medium**, `pytest tests -v` **`66 passed, 0 failed, 0 skipped`** em **`postgres:16-alpine` (16.16)** (porta local `5433`, cobrindo `DB-01..08`, `CAS-01..16`, `test_api_flows` e `test_config_failfast`), zero SQL em `router.py`, zero `.commit()` em `repository.py` e zero SQLite nos testes.

### Próxima Etapa
- **Fase 10 — Frontend (React + TS + Vite + Tailwind · Claro + Escuro)** *(aguardando aprovação do proprietário)*.

---

## [0.2.0-env] — 2026-12-24

### Fase 8 — Preparação do Ambiente Concluída (`MVP-01`, `MVP-02`, revisão final de `MVP-03`)

- **Estrutura oficial do repositório:** consolidadas as pastas `.github/{ISSUE_TEMPLATE,workflows}`, `backend/`, `frontend/`, `infrastructure/`, `scripts/` e `tests/{e2e,perf}` (sem modelos ORM das 10 tabelas, regras de negócio ou telas completas).
- **Infraestrutura e segurança base (`MVP-02`):** criados `.gitignore`, `.env.example` (somente placeholders seguros), `docker-compose.yml` (`postgres:16-alpine` restrito a `127.0.0.1:5432:5432` com `healthcheck`) e `infrastructure/Dockerfile` multi-stage não-root (`node:20-alpine` → `python:3.12-slim`).
- **Skeletons backend e frontend:** base mínima de configuração *fail-fast* (FastAPI + SQLAlchemy 2.0 sync/`psycopg` v3, pool `≤ 8`, Alembic sem credenciais hardcoded) e PWA React + TS + Vite + Tailwind com proxy local, `eslint.config.js` (`no-restricted-imports`), `public/theme-init.js` externo síncrono (`'self'`) e `index.html` sem inline.
- **GitHub, templates e CI gratuita (`MVP-01`):** adicionados `.github/ISSUE_TEMPLATE/` (`config.yml`, `bug_report.yml`, `feature_request.yml`, `task.yml`, `security_report.md`), `.github/PULL_REQUEST_TEMPLATE.md` (checklist oficial de 5 itens) e `.github/workflows/ci.yml` (`secret-scan` com `gitleaks`, `backend` com `postgres:16-alpine`, `ruff`, `bandit`, `pytest` e `pip-audit`, `frontend` com `lint`, `typecheck`, `test`, `build` e `npm audit --omit=dev --audit-level=high`).
- **Revisão documental (`MVP-03`):** ajustado cabeçalho `### 4.5 Confiabilidade e Resiliência (RNF-CON)` em `docs/product/REQUIREMENTS.md`, atualizados status em `docs/product/MVP_ROADMAP.md` e bloco de status em `README.md`.

### Próxima Etapa
- **Fase 9 — Implementação do Backend** *(aguardando aprovação do proprietário)*.

---

## [0.1.0-discovery] — 2026-12-24

### Pré-Desenvolvimento Concluído (Fases 1 a 7) e Documentação Materializada

#### Renomeação do Diretório do Projeto
- Diretório oficial renomeado de `contagem_regressiva` para **`entre_nos`** (`c:\Users\isaia\PycharmProjects\entre_nos\`).

#### Documentação Física Materializada (adiantamento de `MVP-03`)
- Criação da estrutura completa de documentação em `docs/` (`product/`, `architecture/`, `design/`, `security/`, `testing/`, `DECISIONS/` com `ADR-001`–`ADR-018` e este `CHANGELOG.md`) + `README.md` na raiz — **sem código de aplicação** (início na Fase 8).

#### Adendo Obrigatório — Temas Claro e Escuro (`ADR-013` atualizado)
- **Alterado:** o MVP passa a suportar **dois temas — Claro (`#FAF8F5` / `#9B3447`) e Escuro (`#141615` / `#E58093`) — além da opção `Sistema`** (`prefers-color-scheme`).
- **Segurança/UX:** preferência salva apenas no cliente na chave `localStorage` **`entre-nos-theme`** (`allowlist: ['system', 'light', 'dark']`), carregada via script externo síncrono **`public/theme-init.js`** (compatível com **`script-src 'self'`**, sem script inline). Zero coluna extra no PostgreSQL.
- **QR Code:** permanece sempre **`#000000` sobre `#FFFFFF` puro com *quiet zone* ≥ 16 px** mesmo no tema escuro, garantindo leitura confiável em câmeras Android e iOS.

#### Resumo por Fase Aprovada
- **Fase 1 — Product Discovery:** problema, personas (foco em casais à distância), proposta de valor, MVP vs. não-escopo, 11 objetivos × 10 Regras Invioláveis, estratégia PWA pura (Opção C → A) e decisões de custo zero (`R$ 0,00/mês`), incluindo Alternativa D (R6 × R10) e estrutura de `docs/` por domínio.
- **Fase 2 — Requisitos Funcionais:** catálogo `RF-01`–`RF-30`, regras de negócio `RN-01`–`RN-14`, `US-01`–`US-12` (*Dado/Quando/Então*), limpeza condicional da próxima data (`≤ 48 h`), adiamento de *"esqueci minha senha"*, parâmetros oficiais (QR `20 s + 5 s grace`, sessão/código `3 min / 8 chars / 5 erros`, login `14 d`, `Idempotency-Key` `48 h`, `version` otimista) e seção *"Vínculos anteriores"*.
- **Fase 3 — Requisitos Não Funcionais:** `RNF-OPE`, `RNF-SUP`, `RNF-DOC`, `RNF-DES`, `RNF-CON`, `RNF-MAN`, `RNF-UX` e `RNFS` mensuráveis; topologia **Container único** (*same-origin*), **`NOW()` UTC** do PostgreSQL, rotinas gratuitas GitHub Actions (`pg_dump` `14 d`, limpezas `48 h / 7 d / 30 d`), polling `2,5–3 s` (`60 req/min` usuário / `100 req/min` IP), *cold start* `> 3 s` / timeout `45 s`, Argon2id `m=19456 KiB, t=2, p=1` e `SUS ≥ 75`.
- **Fase 4 — Modelagem de Dados:** 10 tabelas PostgreSQL (`users`, `user_sessions`, `pairs`, `pair_members` com `slot IN (1,2)`, `planned_meetings` com `version`, `invites`, `reunion_sessions`, `reunion_qr_tokens`, `reunions` *append-only* zero PII e `idempotency_keys`), `UUIDv4`, `VARCHAR + CHECK`, prova coluna a coluna da Alternativa D (LGPD), contrato Export JSON (`RFP-03`) e testes obrigatórios em `postgres:16-alpine`.
- **Fase 5 — Arquitetura de Software:** monólito modular FastAPI com **SQLAlchemy 2.0 Síncrono (`def` + `psycopg` v3, pool `≤ 8`)**, `PresenceEvidenceVerifier`, pipeline de 11 camadas, semáforo Argon2id, CSRF HMAC determinístico, rate limiter híbrido (LRU `10k` + PG `5 erros`), catálogo `/api/v1/*` + `/convite#<token>` + `POST /api/v1/invites/preview`, `OpenAPI → openapi-typescript`, frontend por *features* + TanStack Query + `useServerClock` + SW `NetworkOnly` + `ADR-001`–`ADR-018`.
- **Fase 6 — UX/UI e Prototipagem:** Design System enxuto, *system font stack* (`0 KB`), paleta Claro verificada WCAG 2.1 AA, 13 componentes, mapa SPA, 6 wireframes mobile-first (`360 px`), microcopy oficial pt-BR (*afetuoso e direto*), bibliotecas leves (`qrcode`/`uqr` + `qr-scanner` *lazy*) e 6 harmonizações de segurança/A11y.
- **Fase 7 — Planejamento do MVP:** roadmap/backlog `MVP-01`–`MVP-22` (Fases 8–16), DoR/DoD em 9 passos, árvore oficial `entre_nos/`, caminho crítico, Git Flow simplificado, *Security Gates* F8–F16, paleta **Tema Escuro** verificada matematicamente (nível AA/AAA), QA incremental F8–F16 e `ADR-013` atualizado.

### Próxima Etapa
- **Fase 8 — Preparação do Ambiente:** inicializar Git, `docker-compose.yml` (`postgres:16-alpine` em `127.0.0.1:5432:5432`), `.env.example`, CI básica gratuita e revisão do `MVP-03`.
