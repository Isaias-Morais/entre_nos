# Roadmap e Backlog do MVP — Entre Nós

> **Fase de origem:** Fase 7 — *Planejamento do MVP* (com adendo obrigatório de **Temas Claro e Escuro** em `ADR-013`).
> **Status atual (`2026-12-25`):** **RC1 pronto — Fases 8–14 concluídas e verificadas (`MVP-01`–`MVP-19`); Fases 15 e 16 (`MVP-20`–`MVP-22`) preparadas aguardando execução real (piloto físico + deploy).**
> **Nota didática sobre esforço:** estimativas relativas evitam falsas promessas de horas durante o aprendizado: **`P`** = pequeno (`1–2` sessões), **`M`** = médio (`3–5` sessões), **`G`** = grande (`6+` sessões ou maior risco técnico). **Fatias verticais** entregam valor verificável a cada marco.

---

## 1. Roadmap do MVP (Fases 8 a 16 — `MVP-01` a `MVP-22`)

### Fase 8 — Preparação do Ambiente *(concluída)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-01** | Inicializar repositório Git em `entre_nos/`, Git Flow (`main` protegida, *Conventional Commits*), templates de issue/PR e CI gratuita básica (`ci.yml`: lint + checks). | `RNF-DOC-06`, `ADR-001` | P | **Concluído** |
| **MVP-02** | Configurar `docker-compose.yml` com **`postgres:16-alpine`** exposto apenas em `127.0.0.1:5432:5432`, `.env.example` documentado e validação *fail-fast* de variáveis obrigatórias. | `RNF-OPE-03`, `ADR-012`, `ADR-014` | P | **Concluído** |
| **MVP-03** | Criar estrutura física `docs/` (`product/`, `architecture/`, `design/`, `security/`, `testing/`, `DECISIONS/`, `CHANGELOG.md`) consolidando Fases 1–7 e `ADR-001`–`ADR-018`. | `RNF-DOC-01..05`, `ADR-001` | M | **Concluído** |

### Fase 9 — Backend (Monólito Modular FastAPI + PostgreSQL) *(concluída)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-04** | Subir `core/` + `db/` (**SQLAlchemy 2.0 sync + `psycopg` v3**, pool `≤ 8`), migrações **Alembic** das 10 tabelas, `/healthz`, `/readyz`, pipeline de 11 camadas, envelope de erro, *rate limit* LRU e logs JSON sanitizados. | `RF-25`, `R2`, `R3`, `R7`, `R8`, `ADR-008`, `ADR-014`, `ADR-015`, `ADR-018` | G | **Concluído** |
| **MVP-05** | Módulo `auth`: cadastro/login/logout, semáforo **Argon2id** (`2` em 256 MB / `3` em 512 MB, `503 SERVER_BUSY`), sessão `14 d` (`SHA-256`), cookie `HttpOnly; Secure; SameSite=Lax`, **CSRF HMAC** determinístico, perfil (`display_name ≤ 30`, `timezone` opcional) e `pytest` em Postgres real. | `RF-01..04`, `RF-27`, `US-01`, `US-06`, `R7`, `R10`, `ADR-006` | G | **Concluído** |
| **MVP-06** | Módulo `pairs`: convite por link longo (`CSPRNG ≥ 128`, `SHA-256`, `24 h`), `POST /api/v1/invites/preview` (sem e-mail), aceite atômico em `pair_members` (`slot IN (1,2)` + índice único parcial), cancelamento/regeneração e erro genérico. | `RF-05..09`, `US-02`, `US-03`, `RN-01`, `RN-02`, `R7`, `R10`, `ADR-007`, `ADR-014` | M | **Concluído** |
| **MVP-07** | Módulo `meetings`: CRUD da próxima data (`planned_meetings` `1:0..1`), `version` otimista viva ao limpar, `updated_by`, `NOW()` UTC, estado atrasado sem auto-encerramento e composição do resumo da Home (`Reencontro hoje!` `< 24 h` UTC). | `RF-10..15`, `US-04..06`, `RN-03..06`, `RN-10`, `RN-11`, `R2`, `R3`, `ADR-010` | M | **Concluído** |
| **MVP-08** | Módulo `reunions` + `privacy`: sessão `3 min` (`failed_attempts` `0..5` persistido no PG), `PresenceEvidenceVerifier` (`QrTokenVerifier` `20 s` + `5 s` *grace* / `ShortCodeVerifier` `8 chars` `HMAC`), `UNIQUE(reunion_session_id)`, regra **`48 h`**, histórico *append-only*, encerrar vínculo, export JSON (`RFP-03`), exclusão unilateral/bilateral (Alternativa D) e execução antecipada de **`DB-01..08` + `CAS-01..16`**. | `RF-16..23`, `RF-28..30`, `US-07`, `US-08`, `US-10..12`, `RN-07..13`, `R1`, `R4..R8`, `R10`, `ADR-005`, `ADR-009`, `ADR-016` | G | **Concluído** |

### Fase 10 — Frontend (React + TS + Vite + Tailwind · Claro + Escuro) *(concluída)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-09** | Base `app/` + `shared/` (ESLint `no-restricted-imports`), **Design System Claro + Escuro** (`#FAF8F5`/`#9B3447` e `#141615`/`#E58093`, WCAG AA/AAA), seletor acessível `Sistema / Claro / Escuro` (`entre-nos-theme` + `public/theme-init.js` externo `'self'`), *system font stack*, `tabular-nums`, `AppShell`, `apiClient`, `useServerClock` e `vitest`. | `RNF-SUP-01`, `RNF-SUP-04`, `ADR-008`, `ADR-013`, `ADR-017` | G | **Concluído** |
| **MVP-10** | Features `auth` + `pair`: `/entrar`, `/cadastro` (aviso transparente sem *"esqueci minha senha"* + `autocomplete`), `/conectar`, `/convite#<token>` (limpeza por `replaceState` + `location.state`), aviso *in-app browser*, prévia sem e-mail e erros genéricos. | `RF-01..09`, `RF-27`, `US-01..03`, `RNF-SUP-02`, `R9`, `R10` | M | **Concluído** |
| **MVP-11** | Features `home` + `history` + `privacy`: `/` (vazio, futura + fuso parceiro, ultrapassada, `Reencontro hoje!`, *offline* leitura, conflito `409 version`), `/historico`, `/vinculos-anteriores` (*"Parceiro anterior"*, `Voltar` dinâmico), `/privacidade` (`≤ 1` tela de transparência + 3 cartões separados + alternador de tema). | `RF-10..15`, `RF-22..26`, `RF-28..30`, `US-04..06`, `US-09..12`, `RNF-SUP-03..05`, `R9`, `R10` | G | **Concluído** |

### Fase 11 — Integração (Contrato Tipado & Container Único) *(concluída)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-12** | Pipeline **`OpenAPI → openapi-typescript → tsc --noEmit`** e integração real frontend ↔ backend de todos os fluxos de auth, convite, Home, histórico e LGPD (sem UI otimista crítica). | `RF-01..15`, `RF-22..30`, `R2`, `R7`, `R8`, `R9`, `ADR-017` | M | **Concluído** |
| **MVP-13** | Empacotar **Container único** (Dockerfile multi-stage não-root: build Vite `dist/` servido pelo FastAPI), fallback SPA que **nunca** engole `/api/*` (`404 JSON`), cabeçalhos **CSP estrita** (`script-src 'self'; style-src 'self'; media-src 'self' blob:`), `theme-init.js` sem *FOUC* e Service Worker `NetworkOnly` em `/api/v1/*` + `PURGE_USER_CACHE` no logout/exclusão. | `RF-24`, `RNF-OPE-03`, `R10`, `ADR-011`, `ADR-017` | M | **Concluído** |

### Fase 12 — Sistema de Proximidade (QR Dinâmico + Código Curto) *(concluída)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-14** | Fluxo **Pessoa A (`/reencontro`)**: gerador QR leve (`qrcode`/`uqr`) em **`#FFFFFF` / `#000000` puro + *quiet zone* ≥ 16 px (mesmo no tema escuro!)**, timer visual **`20 s`** (`5 s` *grace* invisíveis), código `XXXX-XXXX` **só em memória** (aviso pós-`F5`), cancelar em **1 toque** e polling `2,5–3 s` pausado em `document.hidden`. | `RF-16`, `RF-17`, `RF-20`, `RF-21`, `US-07`, `RN-09`, `R2`, `R5`, `R9`, `ADR-003`, `ADR-009`, `ADR-013` | G | **Concluído** |
| **MVP-15** | Fluxo **Pessoa B (`/reencontro`)**: scanner ***lazy* `qr-scanner`** (`≤ 100 KB` gzip, `<video playsInline muted autoPlay>`) com cartão *just-in-time* da câmera + digitação de código curto (`autocomplete`/`autocorrect`/`spellcheck` desligados), tentativas restantes (`5 - failed_attempts`), confirmação consciente e celebração refletindo regra **`48 h`**. | `RF-18`, `RF-19`, `RF-25`, `US-08`, `US-09`, `RN-07..10`, `R1`, `R4`, `R5`, `R8`, `R10`, `ADR-002`, `ADR-016` | G | **Concluído** |

### Fase 13 — Testes Automatizados e Correções *(concluída)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-16** | Regressão completa em **PostgreSQL real (`postgres:16-alpine`)**: `TF-01..08`, `DB-01..08` (concorrência `FOR UPDATE`, `upgrade → downgrade → upgrade`), `ARQ-01..10` e `CAS-01..16` (incluindo anonimização unilateral vs. *hard delete* bilateral). | `RF-01..30`, `R1..R10`, `ADR-014` | G | **Concluído** |
| **MVP-17** | Testes frontend (`vitest`), carga leve de polling / *cold start* (`k6`/Locust), orçamento de bundle + **Lighthouse** (4G throttling) e correção de defeitos encontrados. | `RF-21`, `RF-24`, `RNF-SUP-01`, `ADR-003`, `ADR-017` | M | **Concluído** |

### Fase 14 — Auditoria de Segurança e Qualidade *(concluída)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-18** | Varredura gratuita (`pip-audit`, `npm audit --omit=dev`, `ruff`, `bandit`, `gitleaks`), revisão OWASP/CSP/headers/CSRF, stress de semáforo Argon2id em RAM `256–512 MB`, *rate limit* e redação de logs JSON. | `RNF-OPE-01`, `R1..R10`, `ADR-006`, `ADR-015`, `ADR-018` | M | **Concluído** |
| **MVP-19** | Auditoria **WCAG 2.1 AA nos dois temas (`Claro` + `Escuro`)**: contraste, daltonismo, foco visível, zoom **`200%`** em `360 px`, `aria-live`, `prefers-reduced-motion` e revisão de microcopy. | `RNF-SUP-02..05`, `R9`, `ADR-013` | M | **Concluído** |

### Fase 15 — Homologação em Dispositivos Reais *(preparada)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-20** | Sessão piloto com **dupla real (`1 Android + 1 iOS`)**: instalação PWA, leitura física de **QR em brilho baixo nos 2 temas**, *in-app browser* (WhatsApp/Instagram), *offline*/4G instável, coleta de **`SUS ≥ 75`** e ajustes finais. | `RF-16..26`, `US-01..12`, `R5`, `R9`, `R10`, `ADR-002`, `ADR-013` | M | **Preparado** *(aguarda execução real)* |

### Fase 16 — Deploy e Publicação Custo Zero *(preparada)*
| ID | Fatia / Entrega | Rastreabilidade | Esforço | Status |
| :--- | :--- | :--- | :---: | :---: |
| **MVP-21** | Escolher provedor PaaS/PostgreSQL gratuito (sem cartão se possível), publicar **Container único (`R$ 0,00/mês`)** com HTTPS/TLS `1.2+`/HSTS, variáveis de segredo e alertas de cota **`70% / 80%`**. | `RNF-OPE-01..04`, `ADR-011`, `ADR-012` | M | **Preparado** *(aguarda execução real)* |
| **MVP-22** | Ativar workflows **GitHub Actions**: `pg_dump` diário criptografado (`14 d`, `RPO ≤ 24 h / RTO ≤ 2 h`) + limpezas (`48 h` / `7 d` / `30 d`), executar `1` *restore drill* e fechar `docs/CHANGELOG.md` (tag `v1.0.0-mvp`). | `RNF-OPE-02`, `RNF-DOC-03`, `ADR-012` | M | **Preparado** *(aguarda execução real)* |

> **Pós-MVP — Fases 17–18 *(fora deste backlog)*:** monitoramento contínuo e evolução; avaliação de **Capacitor + Bluetooth BLE nativo** (`BleHandshakeVerifier`) caso validado pelo uso real; **distância aproximada em km por cidade/região manual** (*opt-in*, sem GPS em tempo real, preservando a Regra 10 e custo R$ 0,00/mês); **troca de senha autenticada (sem SMTP)**; **Web Push**; verificação de e-mail e recuperação/troca de senha via API gratuita ([ADR-019](../DECISIONS/ADR-019-verificacao-email-e-recuperacao-senha.md)); widgets e ampliação de copy para amigos/familiares.

---

## 2. Definition of Ready (DoR) e Definition of Done (DoD) — Ciclo de 9 Passos

> *Nota didática:* **DoR** garante que uma tarefa só começa quando está clara e pronta para ser feita; **DoD** garante que ela só é dada como *pronta* quando foi testada, revisada e documentada.

| Passo | DoR — Pronto para COMEÇAR | DoD — Pronto para ENCERRAR |
| :---: | :--- | :--- |
| **1. Escopo & RF/US** | Fatia ligada a `MVP-XX`, `RF-XX`/`US-XX` e critérios *Dado/Quando/Então*. | 100% dos critérios atendidos, sem *scope creep*. |
| **2. Regras & Rastreabilidade** | `RN-XX` e **10 Regras Invioláveis** aplicáveis explicitadas. | Nenhuma violação de regra; rastreabilidade atualizada. |
| **3. Dados & Contratos** | Tabelas/colunas/endpoints/erros já especificados (`DATABASE.md` / `API.md`). | Migração Alembic reversível e tipos TS regenerados (`tsc --noEmit`). |
| **4. Segurança & Privacidade** | *Security Gate* da fase identificado (zero segredo em código). | Auth/CSRF/anti-IDOR/CSP/logs sanitizados validados. |
| **5. UX, Temas & A11y** | Wireframe e microcopy pt-BR definidos (`DESIGN_SYSTEM.md` / `WIREFRAMES_AND_FLOWS.md`). | Revisado em **Claro e Escuro** (`360 px`), WCAG AA, foco e *reduced-motion*. |
| **6. Implementação Modular** | Branch criada (`feat/*`, `fix/*`, etc.) seguindo a árvore oficial. | Código limpo nas camadas definidas, sem dependência proibida. |
| **7. Testes Automatizados** | Casos positivos, negativos e de borda listados. | Testes passando (`pytest` em PG real / `vitest` / contratos). |
| **8. Revisão & CI** | PR com descrição clara e checklist enxuto. | CI verde (lint, typecheck, testes, auditoria gratuita) e merge em `main`. |
| **9. Documentação & ADR** | Impacto em `docs/`/`ADR`/`CHANGELOG` sinalizado. | `docs/` (e ADR se houve decisão) + `CHANGELOG.md` atualizados em pt-BR. |

---

## 3. Referências Relacionadas

- [Visão do Produto](./PRODUCT_VISION.md)
- [Requisitos Funcionais, RNs e RNFs](./REQUIREMENTS.md)
- [User Stories](./USER_STORIES.md)
- [Arquitetura de Software e Caminho Crítico](../architecture/ARCHITECTURE.md)
- [Plano de Testes e QA Incremental](../testing/TEST_PLAN.md)
- [Índice de ADRs (`ADR-001`–`ADR-018`)](../DECISIONS/README.md)
