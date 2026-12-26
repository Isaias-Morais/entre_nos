# Registros de Decisão Arquitetural (ADRs) — Entre Nós

> **O que é um ADR?** Um *Architecture Decision Record* é um documento curto que registra **o porquê** de cada escolha técnica ou de produto importante — incluindo as alternativas descartadas e as consequências aceitas. Em projetos de portfólio e equipes reais, ADRs evitam retrabalho e explicam o contexto histórico de cada decisão.

Todos os ADRs abaixo seguem o padrão de **5 campos obrigatórios (`RNF-DOC-02`)**: *Status*, *Contexto*, *Alternativas avaliadas*, *Decisão* e *Consequências*.

---

## Índice Oficial (`ADR-001` a `ADR-020`)

| ID | Título | Status | Fase de Origem |
| :--- | :--- | :---: | :---: |
| [ADR-001](./ADR-001-estrutura-documentacao.md) | Estrutura de documentação por domínio | Aceito | Fase 1 |
| [ADR-002](./ADR-002-pwa-e-proximidade-qr-codigo.md) | Plataforma PWA pura e proximidade via QR dinâmico + código curto | Aceito | Fase 1 |
| [ADR-003](./ADR-003-rest-polling-sem-websocket.md) | Sincronização por REST + polling curto (sem WebSocket/SSE) | Aceito | Fase 1 |
| [ADR-004](./ADR-004-pos-reencontro-e-estado-inicial.md) | Pós-reencontro imediato (*Reencontro hoje!*) e estado vazio inicial | Aceito | Fase 1 |
| [ADR-005](./ADR-005-historico-vs-lgpd-alternativa-d.md) | Resolução R6 × R10 — Alternativa D (LGPD) | Aceito | Fase 1 |
| [ADR-006](./ADR-006-autenticacao-propria-sem-smtp.md) | Autenticação própria FastAPI sem SMTP no MVP | Aceito | Fases 1–3 |
| [ADR-007](./ADR-007-convite-link-longo-um-vinculo.md) | Convite exclusivo por link longo e máximo de 1 vínculo ativo | Aceito | Fases 1–2 |
| [ADR-008](./ADR-008-autoridade-temporal-postgresql-utc.md) | Autoridade temporal única via PostgreSQL UTC (`NOW()`) | Aceito | Fases 1–3 |
| [ADR-009](./ADR-009-protocolo-desafio-efemero-reencontro.md) | Protocolo de desafio efêmero de reencontro (QR 20 s + código 3 min) | Aceito | Fases 1–3 |
| [ADR-010](./ADR-010-proxima-data-version-e-regra-48h.md) | Próxima data (`planned_meetings`), `version` otimista e regra das 48 h | Aceito | Fases 2–4 |
| [ADR-011](./ADR-011-container-unico-mesma-origem.md) | Deploy em Container único (mesma origem) | Aceito | Fase 3 |
| [ADR-012](./ADR-012-rotinas-github-actions-e-paas-agnostico.md) | Rotinas agendadas gratuitas no GitHub Actions e PaaS agnóstico | Aceito | Fase 3 |
| [ADR-013](./ADR-013-temas-claro-escuro-csp-e-privacidade.md) | **Temas Claro e Escuro (`Sistema / Claro / Escuro`)**, CSP estrita e privacidade discreta | Aceito | Fases 3, 6 e 7 |
| [ADR-014](./ADR-014-modelagem-postgresql-pair-members.md) | Modelagem PostgreSQL (`pair_members`, `UUIDv4`, `VARCHAR + CHECK`) | Aceito | Fase 4 |
| [ADR-015](./ADR-015-monolito-modular-sqlalchemy-sync.md) | Monólito modular backend e SQLAlchemy 2.0 Síncrono (`psycopg` v3) | Aceito | Fase 5 |
| [ADR-016](./ADR-016-interface-desacoplada-presenca.md) | Interface desacoplada de evidência de presença (`PresenceEvidenceVerifier`) | Aceito | Fase 5 |
| [ADR-017](./ADR-017-frontend-features-e-service-worker.md) | Arquitetura frontend por *features*, TanStack Query e SW `NetworkOnly` | Aceito | Fase 5 |
| [ADR-018](./ADR-018-rate-limiter-hibrido-custo-zero.md) | Rate limiter híbrido custo zero (LRU em memória + PostgreSQL) | Aceito | Fase 5 |
| [ADR-019](./ADR-019-verificacao-email-e-recuperacao-senha.md) | Verificação de e-mail e recuperação/troca de senha (Brevo HTTPS API v3) | Proposto (Pós-MVP) | Pós-MVP |
| [ADR-020](./ADR-020-carinhos-efemeros-web-push.md) | Carinhos efêmeros via Web Push (VAPID, zero mensagens no Supabase) | Aceito | Pós-MVP (`v1.1`) |
