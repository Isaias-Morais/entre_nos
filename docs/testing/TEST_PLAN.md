# Plano de Testes e Garantia da Qualidade (QA) — Entre Nós

> **Objetivo:** Definir a estratégia completa de testes e validação da qualidade do projeto **Entre Nós** para as **Fases 8 a 16**, consolidando tudo o que foi planejado nas Fases 1 a 7 (`#11`, `#24`, `#36`, `#48`, `#60`, `#72`, `#84`).
> **Custo alvo:** R$ 0,00/mês (somente ferramentas gratuitas e open-source).
> **Escopo atual:** Documento vivo de planejamento e rastreabilidade — nenhum código de teste implementado ainda.

---

## 1. Princípios de QA do Projeto

1. **Testar as 10 Regras Invioláveis como prioridade máxima:** nenhuma entrega é concluída se puder violar confirmação mútua (R1/R4), autoridade temporal do servidor (R2/R3), proximidade validada (R5), preservação de histórico (R6), validação no servidor (R7), idempotência (R8), clareza de estado (R9) ou privacidade/consentimento (R10).
2. **Testes em camadas (*Pirâmide de Testes* adaptada):**
   - **Unitários (rápidos):** regras puras de domínio Python, `useServerClock`, tradutores de erro, `allowlist` de tema (`entre-nos-theme`) e contrato `PresenceEvidenceVerifier`.
   - **Integração com banco real (`postgres:16-alpine`):** constraints, índices únicos parciais, locks `SELECT ... FOR UPDATE`, migrações Alembic e exclusão/anonimização LGPD.
   - **Contrato e arquitetura:** `OpenAPI → openapi-typescript → tsc --noEmit`, ordem de middlewares, `/api/*` → `404 JSON`, CSP e Service Worker.
   - **Ponta a ponta (E2E) + Não Funcionais + Piloto Real:** fluxos completos em Container único, carga leve de polling, Lighthouse/WCAG nos **2 temas (`Claro` e `Escuro`)** e teste com dupla real em **1 Android + 1 iOS**.

> **Nota didática — Por que NÃO usar SQLite em memória nos testes de banco?**
> É comum em tutoriais de FastAPI usar SQLite nos testes porque é rápido e não precisa de Docker. **Neste projeto isso esconderia bugs graves**, porque o SQLite:
> 1. Não possui `TIMESTAMPTZ` UTC nativo (armazena datas como texto/número).
> 2. Não reproduz fielmente **índices únicos parciais**, `JSONB`, `gen_random_uuid()` e `ON DELETE` (que pode ficar desligado se esquecer `PRAGMA foreign_keys=ON`).
> 3. **Não possui `SELECT ... FOR UPDATE` real** (bloqueio de linha por conexão) — mascarando *race conditions* de aceite duplo ou confirmação duplicada que só aconteceriam em produção!
>
> **Regra obrigatória:** todos os testes de repositório, serviço, concorrência e migração rodam contra **`postgres:16-alpine` via Docker Compose** (e no GitHub Actions).

---

## 2. Estratégia de QA Incremental por Fase (Fases 8 a 16)

| Fase | Testes Obrigatórios / Verificações | Ferramenta Gratuita | *Exit Criterion* (Critério de Saída) |
| :--- | :--- | :--- | :--- |
| **F8 · Ambiente** | Subida limpa do PostgreSQL (`127.0.0.1:5432`), bloqueio de segredo no commit, estrutura `docs/` + ADRs e CI inicial | Docker Compose + GitHub Actions + Secret Scanning/`gitleaks` | `postgres:16-alpine` ok apenas em `127.0.0.1`; branch `main` protegida; CI verde; `ADR-001`–`ADR-018` criados. |
| **F9 · Backend** | Migrações reversíveis (`upgrade → downgrade → upgrade`), `pytest` unit + integração real em PG, `CAS-01..16`, `DB-01..08` (concorrência `FOR UPDATE`, `version`, Alternativa D) | `pytest` + PostgreSQL 16 Docker + `ruff` | **100%** `CAS`/`DB` verdes; cobertura de domínio ≥ 80%; zero segredo em texto puro no banco. |
| **F10 · Frontend** | Unitários de `useServerClock`, tradução de erros, `allowlist` de tema (`entre-nos-theme`), ESLint `no-restricted-imports`, inspeção **Claro + Escuro** (`320/360/430 px`, zoom `200%`, daltonismo, foco `Tab`, `prefers-reduced-motion`) | `vitest` + ESLint + DevTools + `axe-core` | Zero erro *critical/serious* no `axe-core` nos **2 temas**; zero PII/token em storage; zero script inline. |
| **F11 · Integração** | `OpenAPI → openapi-typescript → tsc --noEmit`, `ARQ-01..10`, `/api/* → 404 JSON`, CSP sem violações (incluindo `public/theme-init.js` e barra 20 s), `theme-color`, ausência de *FOUC*, SW `NetworkOnly`, smoke Docker não-root | Docker + `tsc` + DevTools Console/Application + `pytest` | 0 erros CSP; 0 cache em `/api/v1/*`; bundle Home ≤ 150 KB / CSS ≤ 25 KB gzip; `PURGE_USER_CACHE` validado. |
| **F12 · Proximidade** | Rotação QR **20 s (+ 5 s *grace* invisível)**, código curto **8 chars** (`5` erros persistidos mesmo após restart!), `F5` (QR vivo, código limpo), scanner *lazy* (`playsInline`), regra **48 h**, polling pausado em `document.hidden` | `pytest` + `vitest` + teste rápido em celular real (**Claro + Escuro**) | QR legível em **Claro e Escuro** (`#000`/`#FFF`); 0 duplicidade; cancelamento em 1 toque; `F5` sem vazar código. |
| **F13 · Testes & Fixes** | Regressão completa `TF-01..08`, `DB-01..08`, `ARQ-01..10`, `CAS-01..16`, polling/carga leve + *cold start* (> 3 s / timeout 45 s), Lighthouse 4G | GitHub Actions + `k6`/Locust + Lighthouse | 100% suítes verdes; p95 dentro das metas; **0 `429` falso** com 2 clientes no mesmo IP; LCP ≤ 2,5 s / CLS ≤ 0,1. |
| **F14 · Auditoria** | `pip-audit`, `npm audit --omit=dev`, `ruff`/`bandit`, stress Argon2id (256–512 MB), sanitização de logs JSON e auditoria final **WCAG 2.1 AA (Claro + Escuro)** | GitHub Actions + `axe-core` + inspeção `stdout` | 0 CVEs High/Critical abertos com patch; 0 OOM; 0 segredos em logs; Lighthouse Perf ≥ 90 / A11y ≥ 95 / BP ≥ 95 em **ambos os temas**. |
| **F15 · Homologação** | Dupla piloto real (**1 Android + 1 iOS**): convite `/convite#<token>` via WhatsApp/IG, data/fuso, **QR em brilho baixo nos 2 temas** (quarto escuro + luz ambiente), código curto, *offline*, Export/Encerrar/Excluir, **SUS** | Roteiro moderado + questionário SUS | Metas de tempo atingidas; leitura física QR aprovada no **Escuro**; **SUS ≥ 75**; 0 bugs críticos. |
| **F16 · Deploy Free Tier** | TLS 1.2+/HSTS, `Trusted Proxy`, headers em produção, `ENV=production`, `pg_dump` diário criptografado (14 d) + *restore drill*, cron de limpezas, zero analytics no Network | `curl`/checklist headers + GitHub Actions + `pg_dump`/`psql` | **R$ 0,00/mês**; *restore drill* ok (`RPO ≤ 24 h / RTO ≤ 2 h`); cotas 70%/80% configuradas; tag `v1.0.0-mvp`. |

---

## 3. Casos de Teste Funcionais (`TF-01` a `TF-08`)

Derivados diretamente de `RF-01`–`RF-30`, `RN-01`–`RN-14` e `US-01`–`US-12`.

| ID | Origem | Tipo | Cenário de Teste | Resultado Esperado |
| :--- | :--- | :--- | :--- | :--- |
| **TF-01** | RF-01..03, RFS-01..06 | Pos/Neg | Cadastro válido; login com e-mail inexistente vs. senha errada; mutação sem CSRF; reutilização de cookie pós-logout | Conta criada com Argon2id (`19 MiB, t=2, p=1`); `401` genérico idêntico (`CAS-01`); CSRF bloqueado (`403`, `CAS-02`); sessão revogada no banco (`CAS-03`). |
| **TF-02** | RF-05..09, RFS-07..10 | Pos/Neg/Borda | Gerar convite 24 h; gerar novo (invalida anterior); abrir em *in-app browser*; deslogado; expirado (> 24 h); usado; auto-convite; aceite simultâneo (trio) | Erro genérico para inválidos (`CAS-04`); sem PII deslogado (`CAS-05`); prévia só se válido + logado; aviso amigável para auto-convite `PENDING`; no máx. 1 `Pair ACTIVE` por conta (`CAS-06`). |
| **TF-03** | RFS-11..12 | Neg | Usuário da Dupla A acessa/muta dados, sessão ou histórico da Dupla B trocando IDs | Negado (`403`/`404`) sem vazar existência ou dados (`CAS-07`). |
| **TF-04** | RF-10..15, RN-03..06, 11 | Pos/Borda | Dupla nova sem histórico; definir/editar/cancelar data em fusos diferentes; data planejada ultrapassada sem confirmação; alteração manual do relógio do celular ±1 dia | Exibe *"Aguardando o 1º reencontro"*; mostra autoria e conversão correta do UTC; data vencida **não** zera nem cria encontro; relógio local ignorado (`CAS-11`). |
| **TF-05** | RF-16..21, RFS-13..17, 22 | Pos/Neg/Borda | Reencontro **planejado** (≤ 48 h limpa data) e **surpresa** (> 48 h preserva viagem futura ou sem data); leitura QR no limite 19→20 s (*grace* 5 s); QR expirado/reusado (*replay*); código curto com câmera negada; 5 erros de código; auto-confirmação; ambos clicando "Iniciar" juntos; reload `F5` | `user_B != user_A` (`CAS-08`); replay/expirado rejeitado (`CAS-09`); 5 erros encerram sessão (`CAS-10`, `MAX_ATTEMPTS`); câmera negada libera código curto; 2 inícios simultâneos colocam B como `responder` (sem QR/código); badge *"Reencontro hoje!"* some após 24 h UTC; pós-`F5` QR continua ativo e código some da UI. |
| **TF-06** | RF-21, 24..26, RFS-20..21 | Neg/Borda | Modo *offline*; `visibilitychange`/retorno de background; duplo clique; retry com mesma `Idempotency-Key` (mesmo payload vs. payload diferente); polling parado ao finalizar/ocultar aba | Offline é somente leitura com ações bloqueadas; exatamente **1** encontro no histórico (`CAS-12`); mesma chave + payload distinto falha (`409/422`, `CAS-13`); polling encerra fora de `CHALLENGE_OPEN`. |
| **TF-07** | RF-28..30, RFP-02..04 | Pos/Neg/Borda | Encerrar vínculo com sessão aberta; exportar JSON; excluir conta sem senha/senha errada; exclusão unilateral vs. exclusão bilateral | Sessão cancelada atomicamente (`CAS-14`); vínculo `ENDED` preserva contas + *"Vínculos anteriores"* somente leitura; exclusão exige senha (`CAS-15`); unilateral = anonimização irreversível sem PII; bilateral = *hard delete* total (`CAS-16`). |
| **TF-08** | RF-27, RFP-05..07, RF-UX-10 | Pos/Neg | Inspeção de logs, `localStorage` e cache do Service Worker; leitor de tela (`aria-live`), `prefers-reduced-motion`, alvos ≥ 44 px, **Claro + Escuro** | Zero tokens/senhas/hashes em logs ou `localStorage` (somente `entre-nos-theme` permitido); nenhum analytics; estados anunciados e acessíveis nos 2 temas sem depender só de cor. |

---

## 4. Suíte de Testes de Banco de Dados (`DB-01` a `DB-08` — PostgreSQL Real)

| ID | Suíte | O que Validar | Critério de Aprovação |
| :--- | :--- | :--- | :--- |
| **DB-01** | **Índices únicos parciais** | 2 vínculos `ACTIVE` p/ mesmo `user_id` (em slots opostos!), 2 convites `PENDING` p/ mesmo criador, 2 sessões `CHALLENGE_OPEN` no mesmo `pair`, 2 `reunions` c/ mesma sessão | PostgreSQL rejeita com `UniqueViolation` em 100% dos casos; permite múltiplos vínculos `ENDED`. |
| **DB-02** | **`CHECK`s e integridade** | `slot = 3`, mesmo `user_id` em slots 1 e 2, `initiator == confirmer`, `failed_attempts = 6`, `PLANNED` sem snapshot, `display_name` 1 ou 31 chars, `email` maiúsculo/com espaços, `version = 0` | PostgreSQL rejeita com `CheckViolation` / `UniqueViolation`. |
| **DB-03** | **Concorrência real (2 conexões)** | `invite.accept` simultâneo (trio), `reunion.confirm` simultâneo (duplo clique), 2 `UPDATE planned_meetings` com mesma `version` | Só 1 vence o lock (`FOR UPDATE`); 1 encontro em `reunions`; 2ª edição de data recebe conflito `409`. |
| **DB-04** | **Migrações Alembic** | `alembic upgrade head` → `alembic downgrade base` → `alembic upgrade head` em banco limpo | Zero erros e schema idêntico ao esperado. |
| **DB-05** | **Alternativa D (LGPD)** | Exclusão unilateral (com sessão aberta + convite + histórico) e exclusão bilateral | Unilateral: `DELETE` físico em `users`/`invites`/`user_sessions`/`idempotency_keys`, `pair_members.user_id IS NULL` (`ANONYMIZED`), `updated_by_user_id IS NULL`, `reunions` intacto sem PII. Bilateral: **0 linhas** em `pairs` e tabelas filhas. |
| **DB-06** | **Limpeza temporal (30 d / 48 h)** | Deletar `reunion_sessions` > 30 d vinculadas a `reunions`, `invites` > 30 d, `idempotency_keys` > 48 h, `user_sessions` > 7 d pós-expiração | `reunions` permanece 100% intacto com `reunion_session_id = NULL` (`ON DELETE SET NULL`). |
| **DB-07** | **Export JSON (`RFP-03`)** | Inspeção *allowlist* + *denylist* sobre o payload gerado | Zero hashes, tokens, IDs de sessão ou e-mail/PII privada do parceiro. |
| **DB-08** | ***Restore drill* & `EXPLAIN`** | `pg_dump` → `psql` em banco limpo + `EXPLAIN` na Home, *Vínculos anteriores*, histórico paginado e limpeza | Restauração íntegra (`RPO ≤ 24 h / RTO ≤ 2 h`); índices usados sem *seq scan* desnecessário. |

---

## 5. Suíte de Arquitetura, Contratos e Integração (`ARQ-01` a `ARQ-10`)

| ID | Verificação | O que Validar | Critério de Aprovação |
| :--- | :--- | :--- | :--- |
| **ARQ-01** | **Contrato OpenAPI → TS** | Exportar `openapi.json` → rodar `openapi-typescript` → `tsc --noEmit` no CI | Zero *drift* entre Pydantic (backend) e tipos TS (frontend). |
| **ARQ-02** | **Ordem dos middlewares** | Forçar erros `401`, `403`, `404`, `429`, `500` | 100% retornam `X-Request-ID`, CSP, `no-referrer`, `nosniff` e envelope `{error:{code,message,request_id}}`. |
| **ARQ-03** | **Fallback SPA × `/api/*`** | `GET /api/v1/inexistente` e `GET /api/qualquer` no Container único | Retornam **HTTP `404` JSON (`NOT_FOUND`)**, **nunca** `index.html` (`200`). |
| **ARQ-04** | **Concorrência Argon2id & Pool** | 4–5 logins simultâneos + `/healthz` e polling ativos | `/healthz` ≤ 25 ms; 0 *OOM* (256–512 MB); fila cheia → `503 SERVER_BUSY` + `Retry-After: 2`; **0** conexões presas durante hash (pool ≤ 8). |
| **ARQ-05** | **Fronteiras modulares** | Checagem estática (imports) no backend e ESLint `no-restricted-imports` no frontend | Zero SQL/`commit()` em `router`/`repository`; `shared` nunca importa `features` nem `app`; features não importam internos de outras. |
| **ARQ-06** | **Sessão + CSRF multi-aba/`F5`** | Abrir 2 abas, dar `F5`, mutar sem `X-CSRF-Token`, enviar `Origin` externa (inclusive em `/login`) | Ambas abas usam mesmo CSRF derivado por HMAC pós-reload; ausência/origem inválida → `403`; logout revoga ambas. |
| **ARQ-07** | **Service Worker & Cache** | Inspeção de Cache Storage/`localStorage` após navegação completa + logout/exclusão | 100% de `/api/v1/*` é `NetworkOnly`; 0 tokens/QR/códigos/e-mail em cache; `PURGE_USER_CACHE` limpa tudo ao sair. |
| **ARQ-08** | **Smoke test Docker multi-stage** | Subir imagem final (sem Node, usuário não-root) + `postgres:16-alpine` | `/healthz` e `/readyz` verdes; fluxo ponta a ponta via `/convite#<token>` → reencontro → export → exclusão funciona em mesma origem. |
| **ARQ-09** | **Sanitização de Logs** | Inspecionar `stdout` JSON após fluxo completo (com erro `500` simulado) | Apenas `route_template` (nunca token bruto); 0 senhas/cookies/CSRF/e-mails/`body`; erro `500` oculta stack trace do cliente. |
| **ARQ-10** | **Extensibilidade `PresenceEvidenceVerifier`** | Teste unitário registrando verificador *stub* fictício no mapa | Novo método é aceito sem alterar `ReunionService`, `reunions` nem idempotência. |

---

## 6. Casos Negativos de Segurança Obrigatórios (`CAS-01` a `CAS-16`)

Detalhamento completo em [SECURITY.md](../security/SECURITY.md). Todos devem rodar automatizados no `pytest`:

- `CAS-01`: Login com e-mail existente + senha errada vs. e-mail inexistente → resposta `401` idêntica.
- `CAS-02`: Mutação sem `X-CSRF-Token` ou com `Origin` externa → `403` sem alterar banco.
- `CAS-03`: Reuso de cookie de sessão pós-logout → `401`.
- `CAS-04`: Convite inválido, expirado (> 24 h), cancelado ou já usado → erro genérico único.
- `CAS-05`: Link válido de convite acessado deslogado → zero e-mail/nome/ID exibido.
- `CAS-06`: Auto-aceite de convite ou aceite simultâneo por 3ª pessoa → rejeitado (máx. 2 membros / 1 vínculo `ACTIVE`).
- `CAS-07`: Dupla A tenta acessar/editar recursos da Dupla B (IDOR/BOLA) → `403`/`404` sem vazamento.
- `CAS-08`: Iniciador A tenta confirmar a própria `ReunionSession` → rejeitado (`403`).
- `CAS-09`: Token de QR expirado ou já consumido (*replay attack*) → rejeitado sem criar encontro.
- `CAS-10`: 5 erros seguidos no código curto → sessão encerrada (`CANCELLED` / `MAX_ATTEMPTS`), persistido após restart.
- `CAS-11`: Relógio do aparelho alterado ±1 dia e timestamp adulterado no JSON → ignorados pelo servidor.
- `CAS-12`: Duplo clique ou retry com mesma `Idempotency-Key` e mesmo payload → exatamente 1 registro criado.
- `CAS-13`: Mesma `Idempotency-Key` com payload diferente → rejeitado (`409`/`422`).
- `CAS-14`: Encerrar vínculo/excluir conta com sessão de reencontro aberta → sessão cancelada atomicamente.
- `CAS-15`: Excluir conta sem senha atual ou com senha errada → rejeitado.
- `CAS-16`: Inspeção de logs e export JSON → zero senhas, tokens, hashes internos, e-mail do parceiro ou PII do excluído.

---

## 7. Plano de Testes Não Funcionais (Desempenho, Segurança e Resiliência)

| Categoria | O que Validar | Ferramenta Gratuita | Critério de Aprovação |
| :--- | :--- | :--- | :--- |
| **Desempenho & Polling** | Latência p95 (`/healthz`, `/readyz`, Home, mutações, `FOR UPDATE`, Argon2id) + orçamento de polling 3 min + pausa em `document.hidden` | `k6` ou `Locust` + DevTools Network | `/healthz` ≤ 25 ms, `/readyz` ≤ 150 ms, leituras ≤ 300 ms, mutações ≤ 450 ms, locks ≤ 700 ms, Argon2id ≤ 1.000 ms; ≤ 60–72 reqs/sessão a 2,5–3 s; 0 req em aba oculta. |
| ***Cold start* & Resiliência** | Atraso artificial de 5–45 s na 1ª chamada; perda de conexão no meio do polling; restart do container com sessão aberta | DevTools throttling + Docker restart | Aviso após > 3 s; timeout em 45 s com retry seguro; *backoff* `3 s → 5 s → 8 s`; **5 erros** e sessões persistem após restart. |
| **Segurança & Credenciais** | Headers HTTP (`HSTS`, `CSP`, `no-referrer`, `Permissions-Policy`, `no-store`), 4–5 logins Argon2id simultâneos, `429` + `Retry-After` (incluindo 2 clientes no mesmo IP) | `pytest` + `curl`/Playwright | Score ≥ A em headers; zero OOM em 256–512 MB (pico ≤ ~80 MiB); zero violação CSP no console (incluindo `theme-init.js` e barra 20 s). |
| **Cadeia de Suprimentos** | CVEs em Python/JS, SAST e segredos no Git | GitHub Actions (`pip-audit`, `npm audit --omit=dev`, `ruff`/`bandit`, `gitleaks`/Secret Scanning) | 0 CVEs High/Critical com patch aberto; 0 achados High/Medium sem justificativa; 0 segredos commitados. |
| **Portabilidade & Custo** | Dependências sem SDK proprietário, subida limpa local, cotas gratuitas (alerta 70% / ação 80%) | Inspeção manual + `docker compose up` | R$ 0,00/mês confirmado; 0 SDK proprietário de nuvem; app sobe limpo localmente. |

---

## 8. QA de UX/UI, Acessibilidade (Claro + Escuro) e Roteiro da Dupla Piloto (Fase 15)

| Categoria | O que Validar | Método / Ferramenta | Critério de Aprovação |
| :--- | :--- | :--- | :--- |
| **Heurística (Nielsen)** | Visibilidade de status (Regra 9), linguagem humana (sem jargões HTTP/SQL), prevenção de erros, cancelamento 1 toque, ausência de *dark patterns* | Inspeção dos wireframes e app | Zero *dark patterns*; zero jargão técnico; zero UI otimista crítica. |
| **WCAG 2.1 AA (2 Temas)** | Contraste (Claro e Escuro), daltonismo, foco visível `Tab`/`Esc`, zoom **200%** em **320–360 px**, `aria-live` (`polite`/`assertive` sem spam de polling), `prefers-reduced-motion` | `axe-core` + Lighthouse mobile + VoiceOver (iOS) + TalkBack (Android) | Lighthouse A11y ≥ 95; 0 violações *critical/serious*; 0 scroll horizontal; alvos ≥ 44×44 px (`gap ≥ 8 px`). |
| **Leitura Física de QR** | Brilho baixo (25–30%), luz solar/reflexo, ângulo inclinado, *quiet zone* ≥ 16 px, rotação 19→20 s (*grace* 5 s invisível), `<video playsInline>`, **Claro e Escuro** (quarto escuro!) | 1 Android + 1 iOS reais | Leitura confiável na 1ª tentativa; fallback imediato para código curto; aviso claro pós-`F5`. |
| **PWA, CSP & Bundle** | *In-app browsers* (WhatsApp/Instagram copiando `#<token>` intacto), teclado aberto em `dvh` (`ShortCodeInput`), `theme-init.js` sem *FOUC*, orçamento gzip e CLS | `vite preview` + Docker + `rollup-plugin-visualizer` + Lighthouse 4G | 0 erros CSP no console; Home ≤ 150 KB gzip (JS ≤ 120 KB, CSS ≤ 25 KB), QR gen ≤ 15 KB, scanner *lazy* ≤ 100 KB; CLS ≤ 0,1; LCP ≤ 2,5 s. |
| **Dupla Piloto (Fase 15)** | Cadastro + convite 24 h, editar data/fuso, reencontro QR, código curto (8 chars), cancelamento 1 toque, *offline*, diferença Export/Encerrar/Excluir, regra **48 h**, alternância **Sistema/Claro/Escuro** | 2 pessoas reais (1 Android + 1 iOS) + **SUS** | Convite ≥ 90% ≤ 2 min; data 100% ≤ 20 s; QR ≥ 90% ≤ 45 s; código curto 100% ≤ 60 s; cancelamento ≤ 5 s; 100% compreendem estados; **SUS ≥ 75**. |

---

## 9. Cenários Extremos (*Edge Cases*) Permanentes de Regressão

1. Falha de rede no meio da confirmação (timeout *antes* vs. *após* commit no servidor).
2. Relógio do dispositivo alterado manualmente (±1 dia ou troca de fuso).
3. Tentativa de confirmação unilateral (`user_B == user_A`), API direta ou IDOR entre duplas.
4. Expiração de convite/QR no exato limite do TTL, reuso (*replay*) e força bruta em código curto.
5. Clique duplo, dois inícios simultâneos e aceite duplo de convite em abas/aparelhos paralelos.
6. Permissão de câmera negada/perdida (fallback imediato para código curto) e reativação via Ajustes no iOS.
7. Suspensão/retorno de background no iOS Safari PWA (`visibilitychange`), limpeza ITP e *in-app browsers*.
8. Data planejada ultrapassada sem confirmação, viagem futura > 48 h preservada e 1º encontro sem histórico.
9. Desvinculação ou exclusão de conta durante `CHALLENGE_OPEN` (cancelamento atômico + Alternativa D).
10. Troca de tema `Sistema / Claro / Escuro` em `localStorage` com valor corrompido (fallback seguro para `'system'`).
