# Entre Nós

Aplicação **mobile-first (PWA)** pensada para **exatamente duas pessoas** — com foco inicial em casais à distância — acompanharem juntas a contagem regressiva até o próximo encontro e o tempo desde o último reencontro confirmado.

O principal diferencial é o **reencontro compartilhado com confirmação mútua e evidência de presença validada no servidor**: a contagem de distância só é encerrada quando os dois participam ativamente, evitando cliques unilaterais, manipulações de relógio ou registros duplicados.

> **Status atual:** **Em produção (Render + Supabase)** — testado em dispositivos reais **Android e iPhone (iOS)**, com suporte a **Carinhos efêmeros via Web Push (`ADR-020`)**.  
> **Orçamento:** **R$ 0,00/mês** (100% tecnologias abertas, Container único Docker, Web Push VAPID gratuito e rotinas no GitHub Actions).

---

## Principais Funcionalidades

- **Contagem compartilhada:** contagem regressiva até o próximo encontro (com suporte a fusos horários diferentes) e tempo desde o último reencontro confirmado.
- **Confirmação mútua presencial:** QR Code dinâmico (`20 s` + `5 s` *grace* invisível) e código curto (`XXXX-XXXX`, `3 min`, máx. `5` erros), tudo validado no servidor com autoridade temporal em PostgreSQL UTC (`NOW()`).
- **Carinhos efêmeros com notificação no celular (`ADR-020`):** atalhos de 1 toque (*"Pensei em você"*, *"Tô com saudade"*, *"Boa noite"*, *"Te amo"*) ou recadinhos curtos (`≤ 140` caracteres) entregues via **Web Push (VAPID)** no Android e no iPhone (PWA na Tela de Início) — **sem gravar mensagens no banco**, com **modo discreto na tela de bloqueio** e limpeza automática no logout.
- **PWA mobile-first com Temas Claro e Escuro:** seletor `Sistema / Claro / Escuro` (`ADR-013`), contraste auditado WCAG 2.1 AA/AAA nos dois temas e QR sempre `#000000`/`#FFFFFF` com *quiet zone* ≥ 16 px.
- **Privacidade e LGPD (Alternativa D):** exportação dos dados em JSON, encerramento de vínculo preservando histórico em modo leitura e exclusão unilateral (anonimização) ou bilateral (*hard delete* total).

---

## As 10 Regras Invioláveis

Todas as decisões de produto, dados, arquitetura, segurança, UX e testes obedecem a estas regras:

1. Nenhum usuário individual poderá confirmar sozinho um reencontro.
2. O backend será a autoridade sobre o estado dos contadores.
3. O horário do dispositivo não poderá ser considerado fonte confiável.
4. A confirmação deverá envolver os dois usuários.
5. Nenhum reencontro poderá ser registrado apenas por uma aproximação não validada.
6. O histórico deverá preservar os registros anteriores.
7. Toda operação crítica deverá ser validada no servidor.
8. Falhas de sincronização não poderão gerar registros duplicados.
9. A aplicação deverá apresentar claramente o estado de conexão e confirmação.
10. A privacidade e o consentimento dos dois usuários deverão ser respeitados.

---

## Stack e Decisões Principais

| Camada | Escolha Aprovada | Por que foi escolhida |
| :--- | :--- | :--- |
| **Backend** | Python 3.12, FastAPI, Pydantic, **SQLAlchemy 2.0 Síncrono (`psycopg` v3)**, Alembic, Pytest | Mantém código legível, evita complexidade `async` desnecessária (`MissingGreenlet`) e preserva pool enxuto (`≤ 8` conexões). |
| **Banco de Dados** | **PostgreSQL 16** (`TIMESTAMPTZ` + `NOW()` UTC, **11 tabelas**, `UUIDv4`, `VARCHAR + CHECK`) | Garantias físicas reais (índices únicos parciais, `CHECK`, `SELECT ... FOR UPDATE`), sem discrepâncias de SQLite em memória. |
| **Frontend & PWA** | React, TypeScript (`strict`), Vite, Tailwind CSS, TanStack Query, Vitest, Workbox/VitePWA | Arquitetura orientada a *features*, zero Redux/Zustand, *system font stack* (`0 KB`), **Temas Claro e Escuro + `Sistema`** (`ADR-013`). |
| **Proximidade** | **PWA pura** com **QR Code dinâmico (`20 s` + `5 s` *grace*)** + **código curto (`XXXX-XXXX`, `3 min`, `5` erros)** | Funciona uniformemente em Android e iOS Safari (onde Web Bluetooth e Web NFC não existem), com custo zero de lojas. |
| **Notificações & Carinhos** | **Web Push API + VAPID (`pywebpush`)** + `public/sw-push.js` (`ADR-020`) | Entrega notificações no Android e no iPhone (PWA instalado) **sem salvar histórico de mensagens no Supabase** (`~0,5 KB` por aparelho em `push_subscriptions`). |
| **Tempo Real** | REST + **polling curto (`2,5–3 s`)** apenas durante sessão ativa de confirmação | Elimina complexidade operacional de WebSocket/SSE e cabe com folga nas cotas gratuitas. |
| **Segurança** | Auth própria FastAPI, **Argon2id** (`19 MiB, t=2, p=1` + semáforo), cookie `HttpOnly; Secure; SameSite=Lax`, **CSRF HMAC** determinístico, CSP estrita | Proteção real compatível com containers free tier (`256–512 MB` RAM) e zero dependência de Redis ou SMTP pago. |
| **Deploy & Rotinas** | **Container único** Docker multi-stage não-root (FastAPI serve `dist/` + `/api/v1/*`) + **GitHub Actions** | Mesma origem real (zero CORS complexo), CI completo (Ruff, Bandit, Pytest, Vitest, pip-audit, Gitleaks), backup criptografado e limpezas gratuitas. |

---

## Como Rodar Localmente

Pré-requisitos: **Docker**, **Python 3.12+** e **Node.js 20+**.

1. **Suba o PostgreSQL 16 local** (vinculado apenas a `127.0.0.1`):
   ```bash
   cp .env.example .env
   docker compose up -d postgres
   ```
   *(Edite `.env` se quiser alterar senha ou porta local com `POSTGRES_PORT`.)*

2. **Instale e suba o backend** (em um terminal):
   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   pip install -e ".[dev]"
   python -m alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

3. **Instale e suba o frontend** (em outro terminal, com proxy automático `/api`, `/healthz`, `/readyz` → `:8000`):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Acesse `http://localhost:5173`.

4. **Testes automatizados** (sempre em PostgreSQL real para o backend):
   ```bash
   # Backend
   cd backend && ruff check app tests && bandit -r app -ll && pytest

   # Frontend
   cd frontend && npm run lint && npm run typecheck && npm run test && npm run build
   ```

---

## Deploy Gratuito (Render + Supabase)

O guia detalhado está em [DEPLOY_CHECKLIST_F16.md](docs/architecture/DEPLOY_CHECKLIST_F16.md), mas o resumo direto é:

1. **Banco de dados (Supabase Free — 500 MB):** crie o projeto PostgreSQL e aplique as migrações (`0001_initial_schema` e `0002_push_subscriptions`) apontando `DATABASE_URL` (`postgresql+psycopg://...`) para o Supabase com `python -m alembic upgrade head`.
2. **Aplicação (Render Web Service via Docker):** conecte o repositório apontando para [`infrastructure/Dockerfile`](infrastructure/Dockerfile) (container único não-root servindo `dist/` + `/api/v1/*`) e configure no painel **Environment**:
   - Obrigatórias: `ENV=production`, `APP_ORIGIN=https://seu-app.onrender.com`, `DATABASE_URL`, `SECRET_KEY` (mín. 32 bytes CSPRNG), `SESSION_COOKIE_SECURE=true`, `TRUSTED_PROXY_IPS` e `PRIVACY_POLICY_VERSION`.
   - Opcionais (para habilitar **Carinhos efêmeros via Web Push**): `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` e `VAPID_SUBJECT` (`https://seu-app.onrender.com` ou `mailto:seu-email@exemplo.com`). Deixe as 3 vazias para rodar sem push.
3. **Instalar como PWA no celular:**
   - **Android (Chrome):** menu → *Adicionar à tela inicial* / *Instalar app*.
   - **iPhone (Safari · iOS 16.4+):** *Compartilhar* → *Adicionar à Tela de Início* (obrigatório para ativar notificações Web Push no iOS).

---

## Árvore Oficial do Repositório (`entre_nos/`)

```text
entre_nos/                              # Raiz do repositório Git
├── .github/
│   ├── ISSUE_TEMPLATE/                 # Templates de bug, melhoria, tarefa e segurança
│   └── workflows/                      # CI/CD e rotinas gratuitas (ci.yml, backup-pg.yml, cleanup-db.yml)
├── docs/                               # Documentação viva completa
│   ├── product/                        # Visão, RF-01..30, RN-01..14, US-01..12, backlog MVP
│   ├── architecture/                   # Banco ER, arquitetura modular, API REST, deploy
│   ├── design/                         # Design System (Claro + Escuro WCAG), wireframes, microcopy
│   ├── security/                       # Threat model, RFS/RNFS, Alternativa D, auditoria F14
│   ├── testing/                        # Plano de testes (TF, DB, ARQ, CAS, UX/A11y, piloto SUS)
│   ├── DECISIONS/                      # ADR-001 a ADR-020 (inclui ADR-013 temas e ADR-020 Web Push)
│   └── CHANGELOG.md                    # Histórico datado de entregas e decisões por fase
├── backend/                            # Monólito modular FastAPI + SQLAlchemy 2.0 + Alembic
├── frontend/                           # PWA React + TS + Vite + Tailwind + theme-init.js + sw-push.js
├── infrastructure/                     # Dockerfile multi-stage do Container único
├── scripts/                            # export_openapi.py, cleanup_expired.py, backup_verify.sh, budgets/WCAG
├── tests/                              # E2E e carga leve (k6 / Python)
├── docker-compose.yml                  # postgres:16-alpine local em 127.0.0.1:5432:5432
├── .env.example                        # Modelo de variáveis sem segredos reais (inclui VAPID opcional)
├── .gitleaks.toml                      # Configuração cirúrgica do scanner de segredos no CI
├── .gitignore                          # Bloqueia .env, dist/, caches e dumps locais
└── README.md                           # Este guia inicial
```

---

## Índice Completo da Documentação

### Governança e Histórico
- [CHANGELOG.md](docs/CHANGELOG.md) — Linha do tempo de entregas, adendo do Tema Escuro (`ADR-013`) e decisões aprovadas.
- [DECISIONS/README.md](docs/DECISIONS/README.md) — Índice completo dos 20 Registros de Decisão Arquitetural (`ADR-001` a `ADR-020`).

### Produto
- [PRODUCT_VISION.md](docs/product/PRODUCT_VISION.md) — Problema, público-alvo, proposta de valor, MVP vs. não-escopo e rastreabilidade inicial.
- [REQUIREMENTS.md](docs/product/REQUIREMENTS.md) — Requisitos Funcionais (`RF-01`–`RF-30`), Regras de Negócio (`RN-01`–`RN-14`) e RNFs mensuráveis.
- [USER_STORIES.md](docs/product/USER_STORIES.md) — Histórias de usuário (`US-01`–`US-12`) com critérios *Dado / Quando / Então*.
- [MVP_ROADMAP.md](docs/product/MVP_ROADMAP.md) — Backlog incremental (`MVP-01`–`MVP-22`), DoR/DoD em 9 passos e pós-MVP.

### Arquitetura e Engenharia
- [DATABASE.md](docs/architecture/DATABASE.md) — Diagrama ER, decisão `pair_members`, dicionário das tabelas PostgreSQL (`10` tabelas base + `push_subscriptions` em [`ADR-020`](docs/DECISIONS/ADR-020-carinhos-efemeros-web-push.md)), índices parciais e Alternativa D.
- [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) — Diagrama de arquitetura, monólito modular sync, `PresenceEvidenceVerifier`, frontend por *features*, caminho crítico e Git Flow.
- [API.md](docs/architecture/API.md) — Catálogo `/api/v1/*`, `/convite#<token>`, envelope de erro JSON (23 códigos) e fluxo `OpenAPI → TypeScript`.
- [DEPLOYMENT.md](docs/architecture/DEPLOYMENT.md) — Container único Docker multi-stage, dev local com proxy Vite, GitHub Actions (`ci`, `backup-pg`, `cleanup-db`) e RPO/RTO.
- [DEPLOY_CHECKLIST_F16.md](docs/architecture/DEPLOY_CHECKLIST_F16.md) — Checklist passo a passo de deploy gratuito (`R$ 0,00/mês`), secrets, HTTPS/CSP, rotinas diárias e publicação.

### Design e Experiência
- [DESIGN_SYSTEM.md](docs/design/DESIGN_SYSTEM.md) — Tokens e paletas **Claro + Escuro** (WCAG 2.1 AA/AAA), QR fixo `#000000`/`#FFFFFF`, `theme-init.js`, componentes e prevenção de CLS.
- [WIREFRAMES_AND_FLOWS.md](docs/design/WIREFRAMES_AND_FLOWS.md) — Mapa SPA, 6 wireframes mobile-first (`360 px`), matriz de estados, microcopy oficial e acessibilidade.

### Segurança e Privacidade
- [SECURITY.md](docs/security/SECURITY.md) — Threat model STRIDE, `RFS-01`–`RFS-22`, `RFP-01`–`RFP-07`, `RNFS-01`–`RNFS-13`, pipeline de 11 camadas, prova Alternativa D e Security Gates.
- [AUDIT_F14.md](docs/security/AUDIT_F14.md) — Relatório da auditoria de segurança e acessibilidade: headers de produção, stress Argon2id `256 MB` RAM, supply chain, SAST e WCAG 2.1 AA Claro + Escuro (`40/40`).

### Testes e Qualidade
- [TEST_PLAN.md](docs/testing/TEST_PLAN.md) — Estratégia incremental, suítes `TF`, `DB`, `ARQ`, `CAS`, testes em PostgreSQL real, auditoria UX/A11y e dupla piloto (`SUS ≥ 75`).
- [PILOT_HOMOLOGATION_F15.md](docs/testing/PILOT_HOMOLOGATION_F15.md) — Roteiro de homologação real (`1 Android + 1 iOS`), QR brilho baixo no Tema Escuro, 9 cenários cronometrados e questionário SUS.

---

## Como Navegar se Você Está Estudando a Base

1. Comece por [PRODUCT_VISION.md](docs/product/PRODUCT_VISION.md) e [USER_STORIES.md](docs/product/USER_STORIES.md) para entender o **porquê** do produto.
2. Siga para [DATABASE.md](docs/architecture/DATABASE.md), [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) e [ADR-020](docs/DECISIONS/ADR-020-carinhos-efemeros-web-push.md) — os documentos conectam conceitos práticos (índices únicos parciais, `SELECT ... FOR UPDATE`, *Unit of Work*, *Strategy/Protocol*, *same-origin*, Web Push VAPID) a Python/FastAPI/SQLAlchemy/PostgreSQL.
3. Antes de estender telas ou rotas, consulte [API.md](docs/architecture/API.md), [DESIGN_SYSTEM.md](docs/design/DESIGN_SYSTEM.md) e [SECURITY.md](docs/security/SECURITY.md).
