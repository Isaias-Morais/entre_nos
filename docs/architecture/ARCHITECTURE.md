# Arquitetura de Software — Entre Nós

Este documento consolida a arquitetura aprovada nas **Fases 5 e 7** (incluindo o caminho crítico F8–F16, Git Flow simplificado e o suporte aos **Temas Claro e Escuro + `Sistema`** de `ADR-013`).

---

## 1. Visão Geral em Diagrama

```mermaid
flowchart LR
    subgraph Client["Dispositivo Mobile (Android / iOS)"]
        PWA["React + TS + Tailwind + TanStack Query"]
        SW["Service Worker (app shell + leitura offline rotulada; NetworkOnly /api/v1/*)"]
    end

    subgraph PaaS["Container Unico (PaaS Free Tier - 256 a 512 MB RAM)"]
        MW["Middlewares (Proxy, Request-ID, Headers/CSP, Log JSON, Rate Limit)"]
        API["FastAPI Monolito Modular (/api/v1/* + /healthz + /readyz)"]
        Static["Estaticos Vite (dist/ + theme-init.js) + Fallback SPA (404 JSON p/ /api/*)"]
        Pool["SQLAlchemy 2.0 Sync (psycopg v3, pool max 8 conexoes)"]
    end

    subgraph Data["Banco Gerenciado (Free Tier)"]
        PG[("PostgreSQL 16 (TIMESTAMPTZ + NOW() UTC, 10 tabelas)")]
    end

    subgraph GHA["GitHub Actions (R$ 0,00)"]
        CI["CI: pytest (PG Docker), vitest, ruff/bandit, pip/npm audit, OpenAPI->TS"]
        Jobs["Cron diario: pg_dump criptografado (14 d) + limpeza (48 h / 7 d / 30 d)"]
    end

    PWA <-->|"HTTPS mesma origem (Cookie HttpOnly + X-CSRF-Token)"| MW
    SW -.->|"Cache seguro offline"| PWA
    MW --> API
    MW --> Static
    API --> Pool
    Pool <-->|"TLS"| PG
    Jobs -->|"TLS (manutencao e backup)"| PG
    CI -.->|"Valida build e contratos"| API
```

---

## 2. Backend: Monólito Modular Síncrono

### 2.1. Organização de Pastas e Camadas
```text
backend/
  app/
    core/         # pydantic-settings (fail-fast), Argon2id + BoundedSemaphore, SHA-256/HMAC,
                  # rate limiter LRU (10k), logger JSON sanitizado, exceções, middlewares
    db/           # engine SQLAlchemy sync (psycopg v3, pool_size=5, max_overflow=3, pool_pre_ping=True),
                  # sessão, Base declarativa, utilitário server_now(session) -> SELECT NOW()
    modules/
      auth/       # cadastro, login, logout, sessão 14 d, CSRF HMAC, perfil (display_name, timezone_iana)
      pairs/      # convites 24 h, aceite atômico, pairs/pair_members, encerrar vínculo, vínculos anteriores
      meetings/   # planned_meetings (version otimista, regra 48 h) e composição do resumo da Home
      reunions/   # reunion_sessions, QR 20 s + 5 s grace, PresenceEvidenceVerifier, histórico append-only
      privacy/    # export JSON (allowlist), exclusão unilateral (anonimização) e bilateral (hard delete)
    main.py       # composição do app, ordem exata dos middlewares, /healthz, /readyz, dist/ e 404 JSON
  alembic/        # migrações versionadas e reversíveis (upgrade -> downgrade -> upgrade)
  tests/          # pytest em PostgreSQL 16 real via Docker (DB-01..08, CAS-01..16)
```

Dentro de cada módulo em `modules/`, a separação segue sempre `router.py` → `schemas.py` → `service.py` → `repository.py` → `models.py`.

### 2.2. Regra de Dependência e *Unit of Work*
- **`router`:** valida entrada HTTP (Pydantic), resolve dependências (sessão, CSRF, vínculo, `Idempotency-Key`), chama o `service` e devolve resposta. **Zero SQL e zero regra de negócio.**
- **`service`:** concentra a regra de domínio, transições de estado e o **limite da transação (*Unit of Work*)** — um único `COMMIT` ou `ROLLBACK` atômico por caso de uso (ex.: confirmar reencontro = consumir QR + encerrar sessão + inserir `reunions` + atualizar `pairs.last_reunion_at` + limpar `planned_meetings` se `≤ 48 h`).
- **`repository`:** queries SQLAlchemy focadas usando `flush()` (**nunca `commit()`**!).
- **Entre módulos:** um `service` pode acionar outro `service` passando a mesma sessão/transação (ex.: `privacy` cancelando sessões abertas em `reunions` e removendo convites em `pairs` na exclusão de conta), evitando importações circulares e SQL cruzado.

### 2.3. Decisão: SQLAlchemy 2.0 Síncrono (`def` + `psycopg` v3)
- **Por quê:** rotas `def` no FastAPI já executam automaticamente no *threadpool* (AnyIO), então queries **não bloqueiam** o event loop. Além disso, **Argon2id** é CPU/RAM-bound e precisaria de threadpool mesmo em stack `async`.
- **Ganhos práticos:** aproveita a base do proprietário em Python/SQLAlchemy, elimina erros `MissingGreenlet`, simplifica *stack traces* e mantém Alembic 100% nativo sem wrapper `asyncio`.
- **Concorrência segura:** `pool_size=5, max_overflow=3` (**máx. 8 conexões** dentro do teto `≤ 10` do Postgres gratuito), `pool_pre_ping=True` (reconexão automática após hibernação do banco) e `threading.BoundedSemaphore(MAX_HASH_CONCURRENCY)` (`2` em 256 MB / `3` em 512 MB, timeout `2,5 s`, resposta `503 SERVER_BUSY`). **Regra obrigatória:** nunca manter conexão do pool aberta durante o cálculo do Argon2id!

---

## 3. Interface Desacoplada de Evidência de Presença (*Strategy / Protocol*)

O `ReunionService` não conhece detalhes de hardware ou de QR Code — ele conversa apenas com o protocolo **`PresenceEvidenceVerifier`**:
- **Entrada:** `session` (travada com `SELECT ... FOR UPDATE`), `evidence_payload`, `server_now_utc`, `db_session`.
- **Saída:** `VALID` (com referência do artefato a consumir) | `INVALID` | `EXPIRED` | `ALREADY_USED` + flag se incrementa `failed_attempts`.
- **Implementações no MVP:**
  - **`QrTokenVerifier`** (`evidence_type = "qr_token"`): valida `HMAC-SHA256`, `consumed_at IS NULL`, `server_now <= expires_at` **ou** token imediatamente anterior (`sequence_no = max - 1`) com `server_now <= grace_until` (**5 s invisíveis**).
  - **`ShortCodeVerifier`** (`evidence_type = "short_code"`): normaliza entrada (maiúsculas, sem hífen/espaço), valida `HMAC-SHA256` em tempo constante e incrementa `failed_attempts` no PostgreSQL em falha (no 5º erro: `CANCELLED` + `MAX_ATTEMPTS`).
- **Evolução v2:** plugar `BleHandshakeVerifier` (Capacitor nativo) exige apenas adicionar uma nova implementação ao registro — zero reescrita da máquina de estados ou da idempotência.

---

## 4. Frontend: Arquitetura Orientada a *Features* (React + TS + PWA)

```text
frontend/
  public/
    theme-init.js     # Script externo síncrono ('self', zero inline) anti-FOUC do tema
    icons/            # Ícones PWA (192, 512, maskable)
  src/
    app/              # Providers (Query, A11y, Theme), Router, ErrorBoundary, registro SW
    shared/
      api/            # apiClient único, tipos gerados do OpenAPI, tradutor erro JSON -> pt-BR
      clock/          # useServerClock (server_now_utc + performance.now(), ignora Date.now())
      theme/          # Sistema / Claro / Escuro (allowlist localStorage 'entre-nos-theme')
      a11y/           # LiveRegionProvider (polite/assertive), foco em troca de rota, motion-reduce
      ui/             # Primitivos acessíveis (Botão ≥44px, Card, Banner Offline, Modal, etc.)
      pwa/            # Detecção in-app browser, instalação iOS/Android, purge de cache SW
    features/         # auth, pair, home, reunion, history, privacy (espelho do backend)
  tests/              # Vitest
```

### Regras de Arquitetura Frontend
- **Fronteiras (`ESLint no-restricted-imports`):** `app → features → shared`. Uma *feature* nunca importa arquivos internos de outra; `shared` nunca importa `features` nem `app`.
- **Estado do servidor (TanStack Query — zero Redux/Zustand):** cache apenas em memória, **zero UI otimista crítica** (Regras 1, 2, 4 e 7), *retry* automático apenas em `GET` idempotente, e **polling `2,5–3 s`** exclusivamente quando `status === 'CHALLENGE_OPEN'` **e** `!document.hidden` (com *backoff* `3 → 5 → 8 s` em oscilação de rede e parada imediata ao finalizar).
- **Estado local sensível:** `csrfToken` e `shortCode` (`XXXX-XXXX`) vivem **apenas em memória** (no `F5`, o QR segue ativo e o código é recriável em 1 toque; CSRF é reentregue por `GET /api/v1/auth/me`).
- **`useServerClock`:** ancora `(server_now_utc, performance.now())` — imune a alterações manuais do relógio do celular (`Date.now()` é ignorado) e ressincroniza em `visibilitychange`/`online`.
- **`apiClient` único:** injeta `X-CSRF-Token`, gera `Idempotency-Key` por intenção, aplica timeout de **45 s** (*cold start* exibe aviso calmo após **> 3 s**) e traduz o envelope de erro JSON para mensagens humanas em pt-BR.
- **Service Worker (Workbox / `vite-plugin-pwa`):** precache do *app shell* + `/theme-init.js` e **`NetworkOnly` obrigatório em TODO `/api/v1/*`**, `/healthz` e `/readyz`. Snapshot mínimo não sensível para leitura *offline* rotulada é limpo junto com `queryClient.clear()` e `PURGE_USER_CACHE` no logout/exclusão.
- **Temas (`ADR-013` atualizado):** CSS custom properties em `:root` (claro) + `@media (prefers-color-scheme: dark)` + classes `.theme-light`/`.theme-dark`. O arquivo externo `public/theme-init.js` (`< 300 B`, `'self'`, zero inline, zero `eval`, `Cache-Control: no-cache`) lê apenas `localStorage.getItem('entre-nos-theme')` validado por *allowlist* `['system', 'light', 'dark']` dentro de `try/catch` para evitar *FOUC* sem relaxar `script-src 'self'`. A preferência cosmética pode ser mantida no logout.

*(A camada de middlewares e segurança detalhada está documentada em [SECURITY.md](../security/SECURITY.md).)*

---

## 5. Caminho Crítico Técnico (Fases 8 a 16)

```mermaid
flowchart LR
    F8["F8: Ambiente, Docs e CI"] --> F9["F9: Backend + Alembic + PG"]
    F8 --> F10["F10: Frontend (Claro/Escuro)"]
    F9 --> F11["F11: Integracao, OpenAPI->TS e Docker"]
    F10 --> F11
    F11 --> F12["F12: Proximidade (QR + Codigo Curto)"]
    F12 --> F13["F13: Testes Automatizados e Fixes"]
    F13 --> F14["F14: Auditoria Seguranca e WCAG"]
    F14 --> F15["F15: Homologacao Android/iOS (SUS)"]
    F15 --> F16["F16: Deploy Free Tier e Backups"]
```

- **Paralelismo possível:** após a F8, F9 (Backend) e F10 (Frontend) podem avançar em paralelo usando o contrato de [API.md](API.md). Em estudo solo, recomenda-se **F9 → F10** para consolidar uma stack por vez.
- **Sequencial estrito:** F11 → F12 → F13 → F14 → F15 → F16 garantem que segurança, testes e validação física ocorram antes da publicação.

---

## 6. Git Flow Simplificado (Solo + Revisão de IA)

- **Branch `main` protegida:** proibido push direto; merge somente via Pull Request com **CI verde**.
- **Branches curtas:** `feat/<escopo>`, `fix/<escopo>`, `docs/<escopo>`, `test/<escopo>`, `chore/<escopo>`.
- ***Conventional Commits*:** `<tipo>(<escopo>): <descrição curta no imperativo>` (ex.: `feat(reunions): add qr token rotation verifier`).
- **Checklist enxuto de PR:** (1) `RF`/`RNF`/`MVP-XX` e Regras Invioláveis atendidas; (2) testes passando em PostgreSQL real se tocar banco; (3) UI validada em **Claro + Escuro**, `360 px` e `focus-visible`; (4) zero segredo/token/e-mail no diff ou logs; (5) ADR e `CHANGELOG.md` atualizados quando aplicável.
