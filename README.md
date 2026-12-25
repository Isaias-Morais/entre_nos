# Entre Nós

Aplicação **mobile-first (PWA)** pensada para **exatamente duas pessoas** — com foco inicial em casais à distância — acompanharem juntas a contagem regressiva até o próximo encontro e o tempo desde o último reencontro confirmado.

O principal diferencial é o **reencontro compartilhado com confirmação mútua e evidência de presença validada no servidor**: a contagem de distância só é encerrada quando os dois participam ativamente, evitando cliques unilaterais, manipulações de relógio ou registros duplicados.

> **Status atual do projeto:** **RC1 (`0.9.0-rc1`) pronto** — Fases 8–14 concluídas e verificadas; **Fases 15 e 16 preparadas** (aguardando execução real: piloto `1 Android + 1 iOS` e deploy gratuito).  
> **Próxima etapa:** Executar [PILOT_HOMOLOGATION_F15.md](docs/testing/PILOT_HOMOLOGATION_F15.md) e [DEPLOY_CHECKLIST_F16.md](docs/architecture/DEPLOY_CHECKLIST_F16.md) até a tag `v1.0.0-mvp`.  
> **Orçamento do MVP:** **R$ 0,00/mês** (100% tecnologias abertas, Container único e rotinas gratuitas).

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
| **Backend** | Python 3.12, FastAPI, Pydantic, **SQLAlchemy 2.0 Síncrono (`psycopg` v3)**, Alembic, Pytest | Reaproveita o domínio do proprietário, evita complexidade `async` desnecessária (`MissingGreenlet`) e mantém pool enxuto (≤ 8 conexões). |
| **Banco de Dados** | **PostgreSQL 16** (`TIMESTAMPTZ` + `NOW()` UTC, 10 tabelas, `UUIDv4`, `VARCHAR + CHECK`) | Garantias físicas reais (índices únicos parciais, `CHECK`, `SELECT ... FOR UPDATE`), sem discrepâncias de SQLite em memória. |
| **Frontend & PWA** | React, TypeScript (`strict`), Vite, Tailwind CSS, TanStack Query, Vitest, Workbox/VitePWA | Arquitetura orientada a *features*, zero Redux/Zustand, *system font stack* (0 KB), **Temas Claro e Escuro + `Sistema`** (`ADR-013`). |
| **Proximidade (MVP)** | **PWA pura** com **QR Code dinâmico (20 s + 5 s *grace* invisível)** + **código curto (`XXXX-XXXX`, 3 min, 5 erros)** | Funciona uniformemente em Android e iOS Safari (onde Web Bluetooth e Web NFC não existem), com custo zero de lojas. |
| **Tempo Real (MVP)** | REST + **polling curto (2,5–3 s)** apenas durante sessão ativa de confirmação | Elimina complexidade operacional de WebSocket/SSE e cabe com folga nas cotas gratuitas. |
| **Segurança** | Auth própria FastAPI, **Argon2id** (`19 MiB, t=2, p=1` + semáforo), cookie `HttpOnly; Secure; SameSite=Lax`, **CSRF HMAC** determinístico, CSP estrita | Proteção real compatível com containers free tier (256–512 MB RAM) e zero dependência de Redis ou SMTP pago. |
| **Deploy & Rotinas** | **Container único** Docker multi-stage não-root (FastAPI serve `dist/` + `/api/v1/*`) + **GitHub Actions** | Mesma origem real (zero CORS complexo), `pg_dump` diário criptografado (14 d) e limpezas automáticas gratuitas. |

---

## Árvore Oficial do Repositório (`entre_nos/`)

```text
entre_nos/                              # Raiz do repositório Git
├── .github/
│   ├── ISSUE_TEMPLATE/                 # Templates de bug, melhoria, tarefa e segurança (Fase 8)
│   └── workflows/                      # CI/CD e rotinas gratuitas (ci.yml, backup-pg.yml, cleanup-db.yml)
├── docs/                               # Documentação viva (materializada)
│   ├── product/                        # Visão, RF-01..30, RN-01..14, US-01..12, backlog MVP
│   ├── architecture/                   # Banco ER, arquitetura modular, API REST, deploy
│   ├── design/                         # Design System (Claro + Escuro WCAG), wireframes, microcopy
│   ├── security/                       # Threat model, RFS/RNFS, Alternativa D, Security Gates
│   ├── testing/                        # Plano de testes (TF, DB, ARQ, CAS, UX/A11y, piloto SUS)
│   ├── DECISIONS/                      # ADR-001 a ADR-018 (incluindo ADR-013 atualizado)
│   └── CHANGELOG.md                    # Histórico datado de entregas e decisões por fase
├── backend/                            # Monólito modular FastAPI + SQLAlchemy + Alembic (Fase 9)
├── frontend/                           # PWA React + TS + Vite + Tailwind + theme-init.js (Fase 10)
├── infrastructure/                     # Dockerfile multi-stage do Container único (Fase 11)
├── scripts/                            # export_openapi.py, cleanup_expired.py, backup_verify.sh
├── tests/                              # E2E (Playwright) e carga leve (k6/Locust) (Fase 13)
├── docker-compose.yml                  # postgres:16-alpine local em 127.0.0.1:5432:5432 (Fase 8)
├── .env.example                        # Modelo de variáveis sem segredos reais (Fase 8)
├── .gitignore                          # Bloqueia .env, dist/, caches e dumps locais (Fase 8)
└── README.md                           # Este guia inicial
```

*(Nota: as Fases 8–14 foram concluídas e verificadas pelos Security Gates F8–F14, e os artefatos de homologação e operação das Fases 15 e 16 estão prontos — workflows `backup-pg.yml`/`cleanup-db.yml`, scripts de limpeza/backup e guias finais — restando apenas a execução real do piloto físico e do deploy gratuito.)*

---

## Índice Completo da Documentação

### Governança e Histórico
- [CHANGELOG.md](docs/CHANGELOG.md) — Linha do tempo das Fases 1–7, adendo do Tema Escuro (`ADR-013`) e decisões aprovadas.
- [DECISIONS/README.md](docs/DECISIONS/README.md) — Índice completo dos 18 Registros de Decisão Arquitetural (`ADR-001` a `ADR-018`).

### Produto
- [PRODUCT_VISION.md](docs/product/PRODUCT_VISION.md) — Problema, público-alvo, proposta de valor, MVP vs. não-escopo e rastreabilidade inicial.
- [REQUIREMENTS.md](docs/product/REQUIREMENTS.md) — Requisitos Funcionais (`RF-01`–`RF-30`), Regras de Negócio (`RN-01`–`RN-14`) e RNFs mensuráveis.
- [USER_STORIES.md](docs/product/USER_STORIES.md) — Histórias de usuário (`US-01`–`US-12`) com critérios *Dado / Quando / Então*.
- [MVP_ROADMAP.md](docs/product/MVP_ROADMAP.md) — Backlog incremental (`MVP-01`–`MVP-22`, Fases 8–16), DoR/DoD em 9 passos e pós-MVP.

### Arquitetura e Engenharia
- [DATABASE.md](docs/architecture/DATABASE.md) — Diagrama ER, decisão `pair_members`, dicionário das 10 tabelas PostgreSQL, índices parciais e Alternativa D.
- [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) — Diagrama de arquitetura, monólito modular sync, `PresenceEvidenceVerifier`, frontend por *features*, caminho crítico e Git Flow.
- [API.md](docs/architecture/API.md) — Catálogo completo `/api/v1/*`, `/convite#<token>`, envelope de erro JSON (23 códigos) e fluxo `OpenAPI → TypeScript`.
- [DEPLOYMENT.md](docs/architecture/DEPLOYMENT.md) — Container único Docker multi-stage, dev local com proxy Vite, GitHub Actions (`ci`, `backup-pg`, `cleanup-db`) e RPO/RTO.
- [DEPLOY_CHECKLIST_F16.md](docs/architecture/DEPLOY_CHECKLIST_F16.md) — Checklist passo a passo de deploy gratuito (`R$ 0,00/mês`), secrets, HTTPS/CSP, rotinas diárias e tag `v1.0.0-mvp`.

### Design e Experiência
- [DESIGN_SYSTEM.md](docs/design/DESIGN_SYSTEM.md) — Tokens e paletas **Claro + Escuro** (WCAG 2.1 AA/AAA), QR fixo `#000000`/`#FFFFFF`, `theme-init.js`, componentes e prevenção de CLS.
- [WIREFRAMES_AND_FLOWS.md](docs/design/WIREFRAMES_AND_FLOWS.md) — Mapa SPA, 6 wireframes mobile-first (360 px), matriz de estados, microcopy oficial e acessibilidade.

### Segurança e Privacidade
- [SECURITY.md](docs/security/SECURITY.md) — Threat model STRIDE, `RFS-01`–`RFS-22`, `RFP-01`–`RFP-07`, `RNFS-01`–`RNFS-13`, pipeline de 11 camadas, prova Alternativa D e Security Gates F8–F16.
- [AUDIT_F14.md](docs/security/AUDIT_F14.md) — Relatório da Fase 14: headers de produção, stress Argon2id `256 MB` RAM, supply chain, SAST e WCAG 2.1 AA Claro + Escuro (`40/40`).

### Testes e Qualidade
- [TEST_PLAN.md](docs/testing/TEST_PLAN.md) — Estratégia incremental F8–F16, suítes `TF`, `DB`, `ARQ`, `CAS`, testes em PostgreSQL real, auditoria UX/A11y e dupla piloto (SUS ≥ 75).
- [PILOT_HOMOLOGATION_F15.md](docs/testing/PILOT_HOMOLOGATION_F15.md) — Roteiro de homologação real (`1 Android + 1 iOS`), QR brilho baixo no Tema Escuro, 9 cenários cronometrados e questionário SUS.

---

## Como Navegar se Você Está Estudando a Base

1. Comece por [PRODUCT_VISION.md](docs/product/PRODUCT_VISION.md) e [USER_STORIES.md](docs/product/USER_STORIES.md) para entender o **porquê** do produto.
2. Siga para [DATABASE.md](docs/architecture/DATABASE.md) e [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) — ambos trazem notas didáticas conectando conceitos novos (índices únicos parciais, `SELECT ... FOR UPDATE`, *Unit of Work*, *Strategy/Protocol*, *same-origin*) a Python/FastAPI/SQLAlchemy/PostgreSQL.
3. Antes de implementar telas ou rotas, consulte [API.md](docs/architecture/API.md), [DESIGN_SYSTEM.md](docs/design/DESIGN_SYSTEM.md) e [SECURITY.md](docs/security/SECURITY.md).
4. Use [MVP_ROADMAP.md](docs/product/MVP_ROADMAP.md) e [TEST_PLAN.md](docs/testing/TEST_PLAN.md) como checklist de execução fase a fase a partir da **Fase 8**.
