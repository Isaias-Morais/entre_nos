# Segurança e Privacidade — Entre Nós

> **Status:** Aprovado (Pré-Desenvolvimento — Fases 1 a 7 consolidadas)  
> **Escopo:** MVP (PWA pura, custo zero `R$ 0,00/mês`, Container único em mesma origem, PostgreSQL 16)  
> **Conformidade:** 10 Regras Invioláveis · LGPD (Lei nº 13.709/2018) · OWASP Top 10 / ASVS Nível 1 (adaptado ao MVP)  
> **Atualização:** inclui adendo obrigatório de **Temas Claro e Escuro + `Sistema`** (`ADR-013` atualizado) e padronização de `public/theme-init.js` (`entre-nos-theme`).

Este documento consolida toda a engenharia de segurança e privacidade do projeto **Entre Nós** em linguagem profissional e didática, pronta para guiar a implementação (Fases 8–12), os testes (Fase 13), a auditoria (Fase 14), a homologação em dispositivos reais (Fase 15) e o deploy (Fase 16).

---

## Sumário

1. [Glossário Didático de Conceitos-Chave](#1-glossário-didático-de-conceitos-chave)
2. [Modelagem de Ameaças Inicial (STRIDE) e Riscos](#2-modelagem-de-ameaças-inicial-stride-e-riscos)
3. [Requisitos Funcionais de Segurança (`RFS`) e Privacidade (`RFP`)](#3-requisitos-funcionais-de-segurança-rfs-e-privacidade-rfp)
4. [Requisitos Não Funcionais de Segurança (`RNFS`) e Esquema Criptográfico](#4-requisitos-não-funcionais-de-segurança-rnfs-e-esquema-criptográfico)
5. [Arquitetura de Segurança em Camadas (Backend FastAPI)](#5-arquitetura-de-segurança-em-camadas-backend-fastapi)
6. [Privacidade, LGPD e Prova da Alternativa D](#6-privacidade-lgpd-e-prova-da-alternativa-d)
7. [UX de Segurança, Anti-Dark Patterns e Auditoria do Tema Escuro](#7-ux-de-segurança-anti-dark-patterns-e-auditoria-do-tema-escuro)
8. [Casos Negativos Obrigatórios (`CAS-01`–`CAS-16`) e Auditoria (Fase 14)](#8-casos-negativos-obrigatórios-cas-01cas-16-e-auditoria-fase-14)
9. [Security Gates Bloqueantes por Fase (Fases 8 a 16)](#9-security-gates-bloqueantes-por-fase-fases-8-a-16)

---

## 1. Glossário Didático de Conceitos-Chave

- **Autoridade do Servidor (*Never Trust the Client*):** tudo o que roda no navegador/celular (React, DevTools, relógio local) pode ser alterado pelo usuário. O frontend apenas *exibe* e *solicita*; quem *valida*, *decide* e *grava* é sempre o backend FastAPI + PostgreSQL.
- **Replay Attack (Ataque de Repetição):** capturar um código/token válido usado uma vez e reenviá-lo depois para fingir uma nova confirmação. Combate-se com **uso único** (`consumed_at`) e **prazo curto (TTL)**.
- **Token Efêmero / Nonce + TTL:** um ticket descartável gerado de forma imprevisível, com prazo de validade curto (*Time-To-Live*). Morre assim que é consumido ou expira.
- **CSPRNG vs. `random` comum:** o módulo `random` do Python é previsível e serve para simulações. Para convites, sessões e desafios de segurança usa-se um gerador criptográfico do sistema operacional (módulo `secrets` no Python).
- **Idempotência:** uma operação é idempotente quando executá-la 1 vez ou 5 vezes seguidas (por clique duplo ou queda de rede durante *retry*) produz exatamente o **mesmo resultado** no banco, sem duplicar registros.
- **IDOR / BOLA (Falha de Autorização por Objeto):** ocorre quando um usuário autenticado acessa `/pairs/<id_de_outra_dupla>` apenas trocando o identificador na requisição. Exige validar a posse do vínculo no servidor em **100%** dos endpoints privados.
- **CSRF (*Cross-Site Request Forgery*):** como o navegador envia cookies automaticamente, um site malicioso em outra aba poderia tentar disparar um `POST` usando a sessão da vítima. Combate-se com `SameSite=Lax`, verificação de `Origin`/`Referer` e cabeçalho `X-CSRF-Token`.
- **Minimização de Dados & *Privacy by Design*:** o dado que você **não coleta** nunca pode vazar. Privacidade nasce na modelagem e na arquitetura, não como remendo no final.
- **Defesa em Profundidade (*Defense in Depth*):** em vez de depender de uma única barreira (ex.: só o QR Code), combinamos camadas independentes (auth forte + CSRF + autorização por vínculo + token efêmero de uso único + TTL do servidor + *rate limiting* + transações ACID).
- **Pseudonimização vs. Anonimização (LGPD):** *pseudonimizar* é esconder o nome atrás de um ID mantendo uma tabela ou chave que permite voltar ao titular (ainda é dado pessoal). *Anonimizar* é cortar de forma **irreversível** qualquer caminho de volta (Art. 12 da LGPD).
- ***Dark Patterns*:** truques de interface que induzem o usuário a aceitar algo que não queria (ex.: caixas pré-marcadas, botão "Recusar" escondido ou culpa emocional para impedir exclusão de conta).

---

## 2. Modelagem de Ameaças Inicial (STRIDE) e Riscos

### 2.1. Ameaças centrais mapeadas às 10 Regras Invioláveis

#### Confirmação unilateral, falsificação e *replay* de proximidade (Regras 1, 4, 5 e 7)
- **Por que um simples botão não basta:** qualquer pessoa pode abrir DevTools ou proxy HTTP e disparar `POST /confirm` diretamente, sem nunca ter estado perto do parceiro.
- **Por que GPS enviado pelo cliente não é prova confiável:** coordenadas (`lat`/`lon`) enviadas pelo navegador/app são facilmente forjadas (*mock location*, extensões ou edição do JSON). Por isso, **o MVP não utiliza geolocalização** — além de respeitar a minimização de dados (Regra 10).
- **Protocolo de desafio efêmero (*challenge-response*) adotado no MVP:**
  1. Pessoa A inicia uma `ReunionSession` autenticada no servidor (`status = 'CHALLENGE_OPEN'`, TTL **3 min**).
  2. O servidor gera desafios **CSPRNG** salvos apenas como **HMAC-SHA256**: um **QR Code dinâmico** (rotação **20 s** + **5 s de *grace* invisível** apenas para o token imediatamente anterior da mesma sessão) e um **código curto digitável** de **8 caracteres alfanuméricos sem ambíguos** (~40 bits) para fallback acessível.
  3. Pessoa B lê o QR (câmera *just-in-time*) ou digita o código curto e envia com a própria sessão autenticada.
  4. Em **transação ACID única** (`SELECT ... FOR UPDATE`), o PostgreSQL valida: usuário pertence ao `pair_id`, **`confirmer_id <> initiator_id`**, sessão aberta, `NOW() <= expires_at` (`grace_until` no QR anterior), desafio confere com o HMAC e ainda não foi consumido. Só então consome o desafio, encerra a sessão (`BOTH_CONFIRMED`) e cria o registro em `reunions`.
- **Ameaça residual honesta (*relay attack*):** se A tirar print/foto do QR e enviar por mensageiro a B em segundos, **nenhuma PWA pura impede 100% esse cenário** quando ambos cooperam em burlar o próprio app. A rotação curta de **20 s**, o uso único e a confirmação mútua consciente elevam o atrito do abuso sem prometer uma garantia impossível em navegador (evolução com BLE nativo via Capacitor fica documentada para eventual v2).

#### Proteção contra manipulação de horário do dispositivo (Regras 2, 3 e 8)
- O relógio do celular (`Date.now()`) pode estar errado ou adulterado manualmente.
- **Regra de ouro:** o backend ignora qualquer timestamp enviado pelo cliente para expiração, contagem regressiva ou `confirmed_at`. A única fonte temporal oficial é **`NOW()` UTC do PostgreSQL** (`TIMESTAMPTZ`).
- O frontend calcula apenas o deslocamento visual usando `server_now_utc` + relógio monotônico (`performance.now()`), ressincronizando ao voltar do segundo plano (`visibilitychange`) ou reconectar (`online`).

#### Segurança do vínculo exclusivo de 2 contas (Regras 1, 4, 7 e 10)
- **Convite exclusivamente por link longo** (sem código curto de convite no MVP): token `CSPRNG` ≥ 256 bits (`secrets.token_urlsafe(32)`), armazenado **apenas como SHA-256**, validade de **24 h**, **uso único** e **máx. 1 convite `PENDING` por criador**.
- **Erro genérico vs. prévia segura:** se o link for inválido, expirado, cancelado ou já utilizado, retornar erro genérico (*"Este link não é válido ou já expirou"*), sem revelar se existiu ou a quem pertencia. Apenas para link **`PENDING` válido** acessado por usuário **autenticado**, exibir `display_name` (≤ 30 chars) de quem convidou e o que será compartilhado (**zero e-mail, zero IDs internos**). Auto-convite autenticado exibe aviso amigável (*"Este link foi criado pela sua conta"*).
- **Token fora da URL/logs HTTP:** rota SPA usa fragmento **`/convite#<token>`** (fragmento `#` não é enviado ao servidor nem em `Referer`), limpo da barra de endereço via `history.replaceState` após leitura em memória, e a consulta à API é feita via **`POST /api/v1/invites/preview`** com `{token}` no corpo JSON.
- **Prevenção contra "trio":** tabela `pair_members` com `slot SMALLINT CHECK (slot IN (1, 2))`, PK `(pair_id, slot)`, `UNIQUE (pair_id, user_id)` e **índice único parcial** garantindo no máximo **1 vínculo `ACTIVE` por `user_id`**.

### 2.2. Registro consolidado de riscos de segurança e privacidade

| ID | Risco | Regras | Prob. / Impacto | Mitigação no MVP |
| :--- | :--- | :--- | :--- | :--- |
| **S1** | Confirmação forjada sem presença real (chamada direta à API) | R1, R4, R5, R7 | Média / **Alto** | Handshake no servidor com token efêmero HMAC, uso único, TTL e `confirmer_id <> initiator_id`. |
| **S2** | *Relay attack* (envio de print do QR à distância) | R5 | Média / Médio | Limitação residual transparente de PWA pura; rotação **20 s** + confirmação mútua consciente. |
| **S3** | Adulteração do relógio local do aparelho | R2, R3 | Alta / Médio | **`NOW()` UTC do PostgreSQL**; frontend usa `server_now_utc` + `performance.now()`. |
| **S4** | Registro duplicado por falha de rede, clique duplo ou *race condition* | R6, R8 | Alta / Médio | `Idempotency-Key` (48 h) + `request_hash` + `UNIQUE(reunion_session_id)` + `SELECT ... FOR UPDATE`. |
| **S5** | Sequestro/enumeração de convite ou formação de "trio" | R7, R10 | Média / **Alto** | Link longo ≥ 256 bits, `SHA-256`, 24 h, uso único, rate limit, erro genérico e `pair_members` com índice parcial. |
| **S6** | Acesso cruzado a dados de outra dupla (IDOR/BOLA) | R7, R10 | Baixa–Média / **Crítico** | `UUIDv4` + dependência obrigatória de autorização por vínculo em 100% dos endpoints privados + testes `CAS-07`. |
| **S7** | Coleta excessiva de localização/dados sensíveis | R10 | Média / **Alto** | Zero geolocalização, zero analytics, zero *"último acesso"*, câmera *just-in-time*. |
| **S8** | Conflito legal/produto ao excluir conta vs. preservar histórico | R6, R10 | Média / **Alto** | **Alternativa D** (export JSON + anonimização irreversível na saída unilateral + *hard delete* na bilateral). |
| **S9** | Exposição de segredos em logs, cache do PWA ou `Referer` | R10 | Média / Médio | Redação automática em logs JSON (`route_template`), SW `NetworkOnly` em `/api/v1/*`, `/convite#<token>`, `Referrer-Policy: no-referrer`. |
| **S10** | Comprometimento de sessão/conta (senha fraca, XSS, CSRF) | R1, R7, R10 | Média / **Alto** | Argon2id, cookie `HttpOnly; Secure; SameSite=Lax`, CSRF HMAC + `Origin`, CSP estrita. |
| **RNS-01** | *OOM Kill* em container free tier (256–512 MB) por Argon2id | — | Média / Alto | Perfil `19 MiB, t=2, p=1` + `BoundedSemaphore(2–3)` + timeout `2,5 s` (`503 SERVER_BUSY`). |
| **RNS-02** | Reset do rate limit em memória após *sleep*/restart do PaaS | R5, R7 | Alta / Médio | Contador crítico dos **5 erros do código curto** persistido no PostgreSQL (`reunion_sessions.failed_attempts`). |
| **RNS-03** | *Spoofing* de `X-Forwarded-For` burlando limites por IP | R7 | Média / Médio | Configurar *trusted proxies* explicitamente; priorizar limites por usuário/sessão quando autenticado. |
| **RNS-04** | Quebra de CSP (`style-src 'self'`) com timer dinâmico ou lib de QR | R10 | Média / Médio | `<progress>`/SVG/CSSOM no timer, QR em `<canvas>`/`<img>`, validar em build de produção (`vite preview`/Docker). |
| **RNS-05** | Vazamento do link de convite via `Referer` ou cache intermediário | R10 | Baixa / Alto | `/convite#<token>` + `POST /invites/preview` + `Referrer-Policy: no-referrer` + `Cache-Control: no-store`. |
| **RNS-06** | Backups retendo PII por prazo maior que o informado | R10 | Média / Médio | Retenção fixa de **14 dias** para `pg_dump` criptografado, refletida literalmente no Aviso de Privacidade. |

---

## 3. Requisitos Funcionais de Segurança (`RFS`) e Privacidade (`RFP`)

### 3.1. Requisitos Funcionais de Segurança (`RFS-01`–`RFS-22`)

| ID | Requisito | Regras |
| :--- | :--- | :--- |
| **RFS-01** | Cadastro com e-mail normalizado (lowercase/trim) + senha **10–128 chars** salva exclusivamente como hash **Argon2id** (`m=19456 KiB, t=2, p=1`). | R7, R10 |
| **RFS-02** | Cadastro sem enumeração explícita de e-mail já existente (resposta neutra controlada no MVP sem SMTP). | R10 |
| **RFS-03** | Login com verificação em tempo constante; e-mail inexistente ou senha errada retornam **exatamente** a mesma resposta genérica (`401`). | R7, R10 |
| **RFS-04** | Sessão opaca (256 bits CSPRNG, **14 dias**) em cookie `HttpOnly; Secure; SameSite=Lax; Path=/`; novo ID de sessão a cada login (*anti-session fixation*). | R7, R10 |
| **RFS-05** | Proteção **CSRF** em 100% das mutações autenticadas (`Origin`/`Referer` + `X-CSRF-Token` comparado em tempo constante) e validação de `Origin`/`Referer` em `login`/`register`. | R7, R10 |
| **RFS-06** | Logout revoga imediatamente a sessão no PostgreSQL e limpa caches/estado em memória. Troca de senha ou exclusão revoga **todas** as sessões do titular. | R10 |
| **RFS-07** | Convite exclusivamente por link longo (**CSPRNG ≥ 256 bits**), persistido só como **SHA-256**, validade **24 h** (`NOW()` UTC), máx. 1 `PENDING` por criador. | R1, R7, R10 |
| **RFS-08** | Erro genérico único para convite inválido/expirado/cancelado/usado; prévia com `display_name` (sem e-mail/IDs) apenas para link válido + usuário autenticado (aviso amigável em auto-convite). | R10 |
| **RFS-09** | Aceite atômico e uso único do convite em transação ACID (`acceptor_id <> creator_id`, máx. 1 vínculo `ACTIVE` por conta em `pair_members`). | R1, R4, R7, R8 |
| **RFS-10** | Cancelamento de convite restrito ao criador; invalidação imediata. | R7, R10 |
| **RFS-11** | Autorização estrita por vínculo (anti-IDOR/BOLA) em 100% dos endpoints privados (`403`/`404` sem vazar existência). | R7, R10 |
| **RFS-12** | Identidade do autor (`user_id`) derivada **sempre** da sessão validada, nunca do corpo da requisição. | R1, R4, R7 |
| **RFS-13** | Abertura de `ReunionSession` (TTL **3 min**, máx. 1 `CHALLENGE_OPEN` por `pair_id` via índice único parcial). | R1, R4, R5, R7, R8 |
| **RFS-14** | QR dinâmico com rotação **20 s** (+ **5 s de *grace* invisível** apenas para o anterior da mesma sessão), uso único, salvo como `HMAC-SHA256`, zero PII no payload. | R5, R7, R10 |
| **RFS-15** | Código curto alternativo de **8 chars alfanuméricos sem ambíguos** (~40 bits), TTL **3 min**, salvo como `HMAC-SHA256` contextualizado ao `pair_id` + `session_id`, mantido apenas em memória no cliente (após `F5`, QR segue ativo). | R5, R7 |
| **RFS-16** | Confirmação bilateral em transação única (`SELECT ... FOR UPDATE`): mesmo `pair_id`, **`confirmer_id <> initiator_id`**, sessão aberta, prazo UTC válido, desafio não consumido → grava `reunions` e invalida QR/código. | R1, R2, R4–R8 |
| **RFS-17** | Cancelamento em **1 toque** e expiração segura; sessões finais nunca reabrem. | R4, R5, R7 |
| **RFS-18** | Transparência sobre ameaça residual de *relay attack* em PWA pura (sem geolocalização nem BLE nativo no MVP). | R5, R10 |
| **RFS-19** | Servidor ignora timestamps do cliente para TTL, expiração e `confirmed_at`; fonte única: **`NOW()` UTC do PostgreSQL**. | R2, R3, R7 |
| **RFS-20** | `Idempotency-Key` obrigatória em mutações críticas (escopo `(user_id, operation, key)`, `request_hash` SHA-256, retenção **48 h**); mesma chave + payload distinto → `409 IDEMPOTENCY_CONFLICT`. | R6, R8 |
| **RFS-21** | Unicidade estrutural no PostgreSQL (`UNIQUE(reunion_session_id)`, `pair_members` parcial, `invites` parcial, `reunion_sessions` parcial). | R6, R8 |
| **RFS-22** | *Rate limiting* híbrido retornando `429` + `Retry-After` e bloqueio definitivo da sessão após **5 tentativas inválidas** de código curto persistido no PostgreSQL (`close_reason = 'MAX_ATTEMPTS'`). | R5, R7, R10 |

### 3.2. Requisitos Funcionais de Privacidade e LGPD (`RFP-01`–`RFP-07`)

| ID | Requisito | Regras |
| :--- | :--- | :--- |
| **RFP-01** | Consentimentos explícitos (sem caixas pré-marcadas) no cadastro (com `terms_accepted_at` + `privacy_policy_version`), no aceite do vínculo e câmera *just-in-time* (código curto sempre disponível sem culpa). | R10 |
| **RFP-02** | **Encerrar vínculo** separado de *Excluir conta*: cancela sessões/convites abertos atomicamente, muda `Pair` para `ENDED`, mantém contas ativas e arquiva histórico em *"Vínculos anteriores"* (somente leitura). | R6, R7, R10 |
| **RFP-03** | **Exportar meus dados (JSON)** autenticado (`Content-Disposition: attachment`, `no-store`), seguindo *allowlist* estrita (sem hashes, tokens, sessões ou e-mail/PII privada do parceiro). | R10 |
| **RFP-04** | **Excluir minha conta** exigindo **senha atual** + oferta prévia de exportação JSON: saída unilateral → **anonimização irreversível** (Alternativa D); saída bilateral → ***hard delete* em cascata**. Cancela sessões/convites abertos atomicamente. | R6, R10 |
| **RFP-05** | Privacidade discreta: zero *"último acesso"*, zero *"online agora"*, zero histórico de localização. | R10 |
| **RFP-06** | Zero rastreadores, pixels ou analytics de terceiros no MVP. | R10 |
| **RFP-07** | Zero senhas, tokens, códigos ou e-mails em logs ou `localStorage`; Service Worker **`NetworkOnly` em TODO `/api/v1/*`**; limpeza total (`PURGE_USER_CACHE`) no logout/exclusão. | R10 |

---

## 4. Requisitos Não Funcionais de Segurança (`RNFS`) e Esquema Criptográfico

### 4.1. Credenciais e armazenamento no PostgreSQL (`RNFS-01`–`RNFS-04`)

| Entidade / Coluna | Proteção / Parâmetros | Tipo PostgreSQL | Colunas Temporais | Justificativa |
| :--- | :--- | :--- | :--- | :--- |
| `users.password_hash` | **Argon2id** (`m=19456 KiB`, `t=2`, `p=1`, salt 16 B, saída 32 B) | `TEXT NOT NULL` | `updated_at` | Perfil mínimo OWASP: ~19 MiB/hash (evita *OOM* em containers 256–512 MB!). `TEXT` evita truncamento futuro. |
| `user_sessions.token_hash` | **SHA-256** de token opaco 256 bits CSPRNG | `CHAR(64)` ou `BYTEA` (`UNIQUE`) | `created_at`, `expires_at` (`+14 d`), `revoked_at` | Token real só existe no cookie `HttpOnly`. |
| `user_sessions.csrf_token_hash` | **SHA-256** de `csrf_token` derivado via HMAC | `CHAR(64)` ou `BYTEA` | — | Verificação em tempo constante (`hmac.compare_digest`). |
| `invites.token_hash` | **SHA-256** de token ≥ 256 bits CSPRNG | `CHAR(64)` ou `BYTEA` (`UNIQUE`) | `created_at`, `expires_at` (`+24 h`), `consumed_at`, `cancelled_at` | Link puro devolvido **uma única vez** na criação. |
| `reunion_sessions.short_code_hmac` | **HMAC-SHA256**(`SECRET_KEY`, `pair_id + session_id + código`) | `CHAR(64)` ou `BYTEA` | `created_at`, `expires_at` (`+3 min`), `consumed_at`, `ended_at` | Código de ~40 bits exige **HMAC** (impede força bruta offline mesmo se o DB vazar sem `SECRET_KEY`). |
| `reunion_qr_tokens.token_hmac` | **HMAC-SHA256**(`SECRET_KEY`, token CSPRNG ≥ 128 bits) | `CHAR(64)` ou `BYTEA` (`UNIQUE`) | `issued_at`, `expires_at` (`+20 s`), `grace_until` (`+25 s`), `consumed_at` | `grace_until` é 100% invisível na UI (absorve latência móvel). |
| `idempotency_keys.request_hash` | **SHA-256** do payload canônico | `CHAR(64)` + `JSONB` sanitizado | `created_at`, `expires_at` (`+48 h`) | **Nunca** gravar links de convite, QR, código curto ou cookies em `response_body`! |

- **Política de senha (`RNFS-02`):** **10 a 128 caracteres** (rejeitada *antes* do hash para evitar DoS de CPU/RAM). Aceita frases-senha, espaços e Unicode sem truncar; rejeita strings só de espaços.
- **Gestão de segredos (`RNFS-04`):** `SECRET_KEY` (≥ 256 bits CSPRNG), `DATABASE_URL` e `APP_ORIGIN` apenas via variáveis de ambiente. Startup **`fail-fast`** em `ENV=production` se ausente ou placeholder. Apenas `.env.example` versionado.

### 4.2. Segurança na cadeia de suprimentos — CI custo zero (`RNFS-13`)

Execução obrigatória no **GitHub Actions gratuito** em todo PR / push na `main` + agendamento semanal:

| Camada | Ferramenta Gratuita | Gate de Bloqueio |
| :--- | :--- | :--- |
| **Dependências Python** | `pip-audit` | Falha em CVE **High/Critical** com correção disponível. |
| **SAST / Lint Python** | `ruff` (regras `S`) ou `bandit` | Falha em achado **High/Medium** não justificado. |
| **Dependências Frontend** | `npm audit --omit=dev --audit-level=high` | Falha em CVE **High/Critical** de produção. |
| **Segredos no Git** | GitHub Secret Scanning / Push Protection (ou `gitleaks`) | Bloqueio imediato de chave/`.env` commitado. |
| **Reprodutibilidade** | Lockfiles commitados + **Dependabot** | Zero dependência sem versão travada. |

---

## 5. Arquitetura de Segurança em Camadas (Backend FastAPI)

### 5.1. Pipeline exato de middlewares e dependências (11 camadas)

> **Pegadinha do FastAPI/Starlette:** middlewares adicionados via `add_middleware` executam como *bonecas russas* — o **último** registrado é o **mais externo** (executa primeiro na entrada e por último na saída).

```text
[Cliente / PWA]
   │
   ▼  1. Trusted Proxy (Uvicorn/PaaS)        ── HTTPS real + IP confiável (X-Forwarded-For)
   ▼  2. Request-ID (Middleware)             ── gera/valida X-Request-ID (UUIDv4)
   ▼  3. Security Headers + CSP (Middleware) ── HSTS, CSP, no-referrer, Permissions-Policy, Cache-Control
   ▼  4. Logging JSON Sanitizado (Middleware)── tempo total, status, route_template (NUNCA URL/body bruto!)
   ▼  5. Limite de Payload + Rota /api/*     ── corpo JSON ≤ 64 KB; /api/* inexistente → 404 JSON
   ▼  6. Rate Limit Global Leve (Middleware) ── teto amplo por IP (anti-flood básico)
   ├─────────────────────────────────────────── (fronteira HTTP → FastAPI Depends)
   ▼  7. Session Auth (Depends)              ── cookie HttpOnly → SHA-256 → user_sessions ativa (401)
   ▼  8. CSRF Check (Depends, em mutações)   ── Origin/Referer + X-CSRF-Token em tempo constante (403)
   ▼  9. Rate Limit de Endpoint (Depends)    ── limite fino por (endpoint, user_id/IP) (429 + Retry-After)
   ▼ 10. Pair Auth / Anti-IDOR (Depends)     ── confirma posse/status do pair_id no PostgreSQL (403/404)
   ▼ 11. Idempotency + Service/DB (ACID)     ── Idempotency-Key + request_hash + SELECT ... FOR UPDATE
```

- **Por que a ordem importa:** `Trusted Proxy` garante IP real antes do *rate limiter*; `Request-ID` e `Security Headers` envolvem até erros `401`/`403`/`404`/`429`/`500`; `Logging` usa `route_template` (nunca token bruto); `Session Auth` + `CSRF` barram requisições forjadas *antes* do banco ou `Idempotency-Key`; `Pair Auth` antes do `Service` impede esquecer anti-IDOR em algum `if`.
- **Exceção controlada em `login`/`register`:** não exigem sessão prévia, mas validam **`Origin`/`Referer`** (anti-*Login CSRF*), aplicam *rate limit* e validam tamanho da senha **antes** do semáforo Argon2id.
- **`Cache-Control` na camada 3:** `/api/v1/*` privadas → `no-store`; `/assets/*` (hash Vite) → `public, max-age=31536000, immutable`; `/index.html`, `/sw.js`, `/manifest.webmanifest`, `/theme-init.js` → `no-cache`.

### 5.2. Fluxo Sessão (14 d) + CSRF HMAC determinístico (multi-aba e pós-`F5`)
- **Cookie `session_id`:** token opaco 256 bits (`HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=1209600`; `Secure` desligado apenas em dev HTTP `localhost`).
- **Derivação determinística (zero `csrf_token` em texto puro no banco!):**
  1. Ao criar a sessão (login/cadastro), o servidor deriva `csrf_token = HMAC-SHA256(SECRET_KEY, "csrf:v1:" + session_id)` e persiste **apenas** `csrf_token_hash = SHA-256(csrf_token)` em `user_sessions`.
  2. `POST /auth/login`, `POST /auth/register` e `GET /api/v1/auth/me` retornam o **mesmo `csrf_token`** em JSON.
  3. O frontend mantém `csrf_token` **somente em memória** e envia `X-CSRF-Token` em toda mutação (`POST`, `PUT`, `PATCH`, `DELETE`).
  4. **Benefícios:** funciona após reload (`F5`), múltiplas abas compartilham o mesmo token sem invalidar uma à outra, novo login gera nova sessão + novo CSRF (*anti-session fixation*), e logout revoga ambos instantaneamente.
  5. **Validação dupla:** `Origin`/`Referer` == `APP_ORIGIN` **E** `hmac.compare_digest(SHA-256(X-CSRF-Token), csrf_token_hash)`.

### 5.3. Semáforo Argon2id (sem *OOM* e sem travar `/healthz` ou pool)
- **Concorrência:** `threading.BoundedSemaphore(MAX_HASH_CONCURRENCY)` (FastAPI síncrono `def` + `psycopg` v3), com **`2`** em **256 MB RAM** (~38 MiB de pico) e até **`3`** em **512 MB RAM** (~57 MiB). Liberação **sempre** no `finally`.
- **Backpressure:** timeout de fila **`2,5 s`** → **HTTP `503 Service Unavailable`** + `Retry-After: 2` + envelope JSON (`code: "SERVER_BUSY"`).
- **Regra crítica do pool (`pool_size=5, max_overflow=3`, máx. 8 conexões):** **nunca** manter conexão do PostgreSQL aberta durante o cálculo do Argon2id! Adquirir sessão de banco apenas *após* validar/gerar o hash.
- **Ordem barata → cara:** validar formato de e-mail + comprimento da senha (**10–128 chars**) + *rate limit* **antes** de adquirir o semáforo.

### 5.4. Rate Limiter Híbrido (`RNFS-05`–`RNFS-06`) e Tabela de Limites

Todos os bloqueios retornam **HTTP `429 Too Many Requests`**, cabeçalho **`Retry-After: <segundos>`** e envelope JSON único (`code: "RATE_LIMITED"`).

| Endpoint / Operação Lógica | Limite por Usuário / Sessão | Limite por IP | Persistência |
| :--- | :--- | :--- | :--- |
| **Cadastro** | — | **5 req / 15 min** | Memória (LRU 10k) |
| **Login** | **5 falhas / 5 min** por `(IP + SHA-256(email))` | **15 req / 5 min** | Memória (LRU 10k) |
| **Gerar / cancelar convite** | **5 req / 1 h** | **10 req / 1 h** | Memória (LRU 10k) |
| **Prévia / aceitar convite** | **10 req / 10 min** | **10 req / 10 min** | Memória (LRU 10k) |
| **Iniciar sessão de reencontro** | **5 req / 10 min** (por usuário/`pair_id`) | **10 req / 10 min** | Memória (LRU 10k) |
| **Confirmar via código curto (8 chars)** | **Máx. 5 erros / sessão (3 min)** → **`CANCELLED` (`MAX_ATTEMPTS`)** | **10 req / 10 min** | **PostgreSQL (obrigatório!)** + Memória |
| **Confirmar via QR dinâmico** | **10 req / min** | **15 req / min** | Memória (LRU 10k) |
| **Polling de sessão ativa (`CHALLENGE_OPEN`, 2,5–3 s)** | **60 req / min** *(harmonizado)* | **100 req / min** *(2 celulares no mesmo Wi-Fi!)* | Memória (LRU 10k) |
| **Leituras gerais (Home / Histórico / Contadores)** | **60 req / min** | **120 req / min** | Memória (LRU 10k) |
| **Editar / cancelar próxima data** | **20 req / min** | **40 req / min** | Memória (LRU 10k) |
| **Exportar meus dados (JSON)** | **3 req / 1 h** | **5 req / 1 h** | Memória (LRU 10k) |
| **Encerrar vínculo** | **3 req / 10 min** | **5 req / 10 min** | Memória (LRU 10k) |
| **Excluir minha conta** | **5 falhas de senha / 15 min** | **10 req / 15 min** | Memória (LRU 10k) |

- **Sem Redis pago:** a camada de memória usa *sliding window* / *fixed window* com TTL automático e **teto rígido de `10.000` chaves** (descarte de expiradas e depois LRU). Já os **5 erros do código curto** são incrementados atomicamente em `reunion_sessions.failed_attempts` no PostgreSQL (sobrevive a *sleep*/restart!).

### 5.5. Transporte, Cabeçalhos HTTP e CSP Estrita (`RNFS-07`–`RNFS-09`)

- **HTTPS obrigatório** em produção com **TLS 1.2+** (preferir TLS 1.3), redirect HTTP → HTTPS (`301`/`308`), **CORS fechado** (`same-origin` real).

| Cabeçalho HTTP | Valor Exato em Produção | Finalidade |
| :--- | :--- | :--- |
| **`Strict-Transport-Security`** | `max-age=31536000; includeSubDomains` | Força HTTPS por 1 ano *(sem `preload` até domínio definitivo)*. |
| **`Content-Security-Policy`** | `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; worker-src 'self'; manifest-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'` | Mitiga XSS e injeção. **Zero `'unsafe-eval'`** e **zero `'unsafe-inline'` em scripts/estilos**. `img-src data: blob:` p/ QR; `media-src 'self' blob:` p/ câmera; `worker-src 'self'` p/ `qr-scanner`. |
| **`X-Content-Type-Options`** | `nosniff` | Impede *MIME sniffing*. |
| **`Referrer-Policy`** | `no-referrer` | Impede vazamento de URL/origem em cabeçalho `Referer`. |
| **`Permissions-Policy`** | `camera=(self), geolocation=(), microphone=(), payment=(), usb=(), bluetooth=()` | Libera câmera **apenas** para mesma origem; bloqueia GPS/microfone/Bluetooth no MVP. |
| **`X-Frame-Options`** | `DENY` | Bloqueia *clickjacking* em navegadores legados. |
| **`Cache-Control` (API privada)** | `no-store` | Impede cache intermediário de auth/convites/sessões/export. |

> **Nuance prática de `style-src 'self'` no React:** ela bloqueia não apenas tags `<style>` inline, mas também atributos `style="..."` (`style={{ width: ... }}`). **Use classes Tailwind estáticas** (arquivo `.css` externo), `<progress>` nativo, SVG `stroke-dashoffset` ou alteração via **CSSOM (`ref.current.style...`)** para o timer de 20 s — sempre testando no **build de produção** (`vite preview`/Docker) com **0 violações** no console.

### 5.6. Pipeline de Redação Automática de Logs JSON (`RNFS-10`)
1. ***Allowlist* no log de acesso:** registra apenas `timestamp_utc`, `level`, `service`, `request_id`, `method`, **`route_template`** (ex.: `/api/v1/reunion-sessions/{session_id}` — nunca URL crua!), `status_code`, `duration_ms`, `error_code` e opcionalmente prefixo opaco de usuário. **Proibido** logar `request.body`, query string ou headers `Cookie`/`Authorization`/`X-CSRF-Token`.
2. **Filtro recursivo (*denylist* em profundidade):** substitui por **`"[REDACTED]"`** qualquer chave contendo (case-insensitive): `password`, `senha`, `cookie`, `set-cookie`, `authorization`, `csrf`, `token`, `secret`, `hmac`, `short_code`, `qr`, `email`, `idempotency`.
3. **Isolamento de erros `500`:** stack trace (sem `locals`) fica apenas no log interno (**retenção 30 d**); cliente recebe somente `INTERNAL_ERROR` + `request_id`.

---

## 6. Privacidade, LGPD e Prova da Alternativa D

### 6.1. Por que a Alternativa D foi escolhida (Regra 6 × Regra 10)
A Regra 6 preserva o histórico compartilhado; a Regra 10 / LGPD (Art. 18) garante o direito individual de eliminação. A **Alternativa D** separa ***encerrar vínculo*** de ***excluir conta***:
- **Unilateral completa (*hard delete*):** viola a Regra 6 do parceiro sem consentimento.
- **Mútua obrigatória:** bloqueia direito legal individual de eliminação (risco LGPD).
- **Arquivamento (*soft delete*):** retém PII sem cumprir eliminação definitiva.
- **Alternativa D (Adotada):** exportação JSON prévia + **anonimização irreversível real** na saída unilateral (preservando só marcos de data sem PII para o parceiro restante) + ***hard delete* total** quando ambos excluírem.

### 6.2. Prova coluna a coluna nos 3 eventos de privacidade

| Tabela / Colunas Sensíveis | 1. Encerrar Vínculo (`ENDED`) | 2. Exclusão Unilateral (parceiro ativo) | 3. Exclusão Bilateral (ambos excluíram) |
| :--- | :--- | :--- | :--- |
| **`users`** (`id`, `email`, `password_hash`, `display_name`, `timezone_iana`, `terms_accepted_at`, `privacy_policy_version`) | **Preservado** (contas seguem ativas e livres). | **`DELETE` físico** da linha do titular excluído (zero flag `is_deleted`, zero PII residual). | **`DELETE` físico** da última conta. |
| **`user_sessions`** (`user_id`, `token_hash`, `csrf_token_hash`) | Preservadas. | **`ON DELETE CASCADE`** (revogação/remoção imediata). | **`ON DELETE CASCADE`** (0 linhas). |
| **`pairs`** (`id`, `status`, `ended_at`) | `status = 'ENDED'`; `ended_at = NOW()`. | `status = 'ANONYMIZED_PARTIAL'`; se havia sessão aberta, cancela atomicamente. | **`DELETE` físico** do `Pair` (em cascata para tabelas filhas!). |
| **`planned_meetings`** (`pair_id`, `scheduled_for`, `updated_by_user_id`, `version`) | Limpa data futura pendente e `updated_by_user_id = NULL` (`version += 1`). | `updated_by_user_id` → **`ON DELETE SET NULL`**; limpa data pendente se `ACTIVE`. | **`ON DELETE CASCADE`** via `pairs`. |
| **`pair_members`** (`pair_id`, `slot`, `user_id`, `membership_status`) | `membership_status = 'ENDED'` (mantém IDs p/ *"Vínculos anteriores"*). | **`user_id → ON DELETE SET NULL`**, `membership_status = 'ANONYMIZED'` (UI exibe ***"Parceiro anterior"***; zero chave reversível!). | **`ON DELETE CASCADE`** via `pairs`. |
| **`invites`** (`token_hash`, `creator_id`, `accepted_by_id`) | Se `PENDING`: `CANCELLED` (token invalidado). | **`DELETE` físico explícito** onde `creator_id = :u OR accepted_by_id = :u` (`ON DELETE SET NULL` fica apenas como salvaguarda). | **`DELETE` físico** total. |
| **`reunion_sessions`** (`initiator_id`, `confirmer_id`, `short_code_hmac`, `failed_attempts`) | Se `CHALLENGE_OPEN`: `CANCELLED`, apaga QR. | Se aberta: cancelada atomicamente. Antigas: FK → **`ON DELETE SET NULL`** (só 1 lado fica `NULL`, logo `confirmer_id IS DISTINCT FROM initiator_id` permanece `TRUE`!). | **`ON DELETE CASCADE`** via `pairs` (resolve `NULL IS DISTINCT FROM NULL`!). |
| **`reunion_qr_tokens`** (`session_id`, `token_hmac`) | Deletados ao sair de `CHALLENGE_OPEN`. | Deletados ao cancelar sessão aberta. | **`ON DELETE CASCADE`**. |
| **`reunions`** (`pair_id`, `reunion_session_id`, `confirmed_at`, `origin_type`, snapshots) | **Preservado** (*append-only*, somente leitura). | **Preservado** apenas com marcos de data **zero PII** (sem `user_id`, nome, e-mail, IP ou GPS). | **`ON DELETE CASCADE`** via `pairs` (**0 linhas**). |
| **`idempotency_keys`** (`user_id`, `request_hash`, `response_body`) | Mantidas até TTL normal (**48 h**). | **`ON DELETE CASCADE`** (remoção imediata). | **`ON DELETE CASCADE`**. |

> **Regra de detecção de "último titular ativo":** na exclusão de conta, fazer `SELECT ... FOR UPDATE` nos `pairs` da conta **antes** do `DELETE FROM users`. Se após marcar o membro como `ANONYMIZED` / `NULL` não restar nenhum `pair_members.user_id IS NOT NULL` naquele `pair_id`, executar `DELETE` físico do `Pair`.

### 6.3. Contrato de Exportação JSON (`RFP-03` — *Allowlist* + *Denylist*)
- **Incluído (*allowlist*):** `exported_at_utc`, `format_version`; `account` (`email`, `display_name`, `timezone_iana`, `created_at_utc`, consentimentos + `privacy_policy_version`); `pairs` (`pair_id`, `status`, `created_at_utc`, `ended_at_utc`, `partner_summary` com `display_name` ou *"Parceiro anterior"*, `is_anonymized`, `timezone` apenas se `ACTIVE` e salvo pelo parceiro, `planned_meeting` se `ACTIVE` e `updated_by_self`, `reunions` com `reunion_id`, `confirmed_at_utc`, `origin_type`, `planned_for_snapshot` / `planned_tz_snapshot`).
- **Explicitamente excluído (*denylist*):** `password_hash`, hashes `SHA-256`/`HMAC-SHA256`, `user_sessions`, cookies, `idempotency_keys`, `reunion_qr_tokens`, `request_id`, logs, IPs, `failed_attempts`, códigos curtos, sessões expiradas/canceladas, e-mail/consentimentos/outros vínculos do parceiro.
- *(Nota: como `reunions` não guarda `user_id` para garantir zero PII, não incluir `initiated_by_self` a longo prazo — sessões são limpas após 30 d.)*

### 6.4. Política de Retenção, Limpeza e Backups

| Tabela / Artefato | Ciclo Ativo | Regra de Limpeza (GitHub Actions diário) | Observação de Integridade / LGPD |
| :--- | :--- | :--- | :--- |
| `idempotency_keys` | **48 h** | `DELETE` onde `expires_at < NOW()` (em lotes) | Sem FKs dependentes. |
| `user_sessions` | **14 d** | `DELETE` > **7 d** pós-expiração ou revogação | Remoção imediata no logout/exclusão/troca de senha. |
| `reunion_qr_tokens` | **20 s (+ 5 s *grace*)** | `DELETE` ao finalizar sessão (ou em ≤ 24 h) | Efêmero. |
| `invites` | **24 h** | `DELETE` finalizados/expirados > **30 d** | `DELETE` imediato na exclusão unilateral. |
| `reunion_sessions` | **3 min** | `DELETE` finalizados > **30 d** | **`reunions.reunion_session_id` usa `ON DELETE SET NULL`** — limpeza **nunca** apaga o histórico! |
| Logs técnicos JSON | — | **30 d** (provedor/rotação) | Sem PII (`route_template` + redação). |
| Backups `pg_dump` criptografados | — | **Sobrescrita em 14 d** | Informado no Aviso de Privacidade (MVCC/`autovacuum` libera espaço no DB após `DELETE`). |

---

## 7. UX de Segurança, Anti-*Dark Patterns* e Auditoria do Tema Escuro

### 7.1. Anti-*dark patterns*, vazamento de PII e segurança física de tela
- **Consentimento honesto:** zero checkbox pré-marcado; botões **Recusar/Cancelar** com peso visual legível (≥ 44×44 px); **Exportar JSON** visível *acima* da exclusão; zero *confirmshaming*.
- **Câmera *just-in-time*:** explicar em 1 frase antes do prompt do SO; fallback **Digitar código curto** sempre acessível sem culpa.
- **Input `XXXX-XXXX`:** `autoComplete="off"`, `autoCorrect="off"`, `autoCapitalize="characters"`, `spellCheck={false}` (evita que o teclado memorizar códigos).
- **Zero vazamento na barra/aba:** `/convite#<token>` limpo via `history.replaceState` (preservado só em `location.state` durante redirect de login); `<title>` neutro (`Entre Nós`, `Conectar — Entre Nós`, `Reencontro — Entre Nós`, `Privacidade — Entre Nós`).
- **Gerenciadores de senha e tela em público:** `autocomplete="username"` / `"current-password"` / `"new-password"` (vital sem *"esqueci minha senha"*); botão mostrar/ocultar senha inicia oculto; dica discreta *"Mostre esta tela apenas para o seu par"*.
- **Erros `500` / export:** nunca exibir stack trace (só código curto copiável de referência `request_id`); ao baixar JSON, avisar que o arquivo salvo está em texto legível no aparelho.
- **Links externos & *iframes*:** `rel="noopener noreferrer"` em qualquer link externo; `X-Frame-Options: DENY` + `frame-ancestors 'none'`.

### 7.2. Auditoria de higiene do Tema Escuro (`ADR-013` atualizado)
- **`localStorage['entre-nos-theme']`:** **permitido** por ser dado puramente cosmético (zero PII, zero segredo, zero token). Obrigatório ler dentro de `try/catch` e validar contra ***allowlist* estrita `['system', 'light', 'dark']`** (qualquer outro valor → `'system'`). Nunca concatenar valor bruto em HTML ou nome de classe CSS.
- **Logout:** **pode manter** `entre-nos-theme` (preferência visual do aparelho, impacto de segurança = zero). Continua 100% obrigatório no logout/exclusão: `queryClient.clear()`, zerar `csrfToken`/`shortCode`, apagar snapshot *offline* e enviar `PURGE_USER_CACHE` ao Service Worker.
- **`public/theme-init.js` externo síncrono (`'self'`):** **aprovado** — 100% compatível com **`script-src 'self'`** (zero script inline, zero `eval`). Escopo estrito (~10–15 linhas): ler `entre-nos-theme` (`try/catch`), validar *allowlist*, consultar `prefers-color-scheme`, aplicar `.theme-light`/`.theme-dark` em `<html>` e ajustar `<meta name="theme-color">`. **Proibido** `fetch`/XHR, cookies, URL/`#<token>`, `innerHTML`. Servido com `Cache-Control: no-cache` + *precache* no SW.
- **QR Code no Tema Escuro:** **`--qr-fg: #000000` e `--qr-bg: #FFFFFF` fixos** com *quiet zone* ≥ 16 px (4 módulos), garantindo leitura instantânea e **menor tempo de exposição da tela em locais públicos**.

---

## 8. Casos Negativos Obrigatórios (`CAS-01`–`CAS-16`) e Auditoria (Fase 14)

| ID | Cenário Negativo | Resultado Obrigatório Esperado |
| :--- | :--- | :--- |
| **CAS-01** | Login: e-mail existente + senha errada vs. e-mail inexistente. | Mesma resposta genérica e `401` (sem enumeração). |
| **CAS-02** | Mutação `POST`/`PUT`/`PATCH`/`DELETE` sem `X-CSRF-Token` ou com `Origin` externa (inclusive `/login`). | Bloqueada (`403`) sem alterar o banco. |
| **CAS-03** | Reutilizar cookie/sessão antiga após logout. | Negado (`401`); sessão revogada no PostgreSQL. |
| **CAS-04** | `POST /invites/preview` ou aceite com token inválido, expirado (>24 h), cancelado ou já usado. | Erro genérico único, sem vazar existência ou criador. |
| **CAS-05** | Abrir link válido deslogado. | Zero e-mail/ID/nome; redireciona ao login preservando token apenas em `location.state`. |
| **CAS-06** | Auto-convite ou 3ª pessoa tentando entrar em vínculo ativo (inclusive 2 requests simultâneos). | Rejeitado; máx. 2 membros e 1 vínculo `ACTIVE`/conta. |
| **CAS-07** | Usuário da Dupla A acessa/altera/encerra dados da Dupla B trocando IDs (IDOR/BOLA). | Negado (`403`/`404`) sem vazar dados da Dupla B. |
| **CAS-08** | Iniciador tenta confirmar a própria `ReunionSession` (mesma conta em outra aba/API). | Rejeitado (`confirmer_id <> initiator_id`). |
| **CAS-09** | Envio de token QR expirado (> 20 s + 5 s *grace*) ou já usado (*replay*). | Rejeitado; zero encontro criado. |
| **CAS-10** | 5 erros consecutivos no código curto (mesmo simulando restart no 4º erro!). | Sessão travada no PostgreSQL (`CANCELLED` / `MAX_ATTEMPTS`). |
| **CAS-11** | Relógio do aparelho alterado ±1 dia + `timestamp` adulterado no JSON. | Ignorado; servidor usa apenas `NOW()` UTC. |
| **CAS-12** | Duplo clique ou *retry* com mesma `Idempotency-Key` (ou 2 requests paralelos). | Exatamente **1** registro em `reunions`. |
| **CAS-13** | Reenvio da mesma `Idempotency-Key` com payload diferente. | Rejeitado (`409 IDEMPOTENCY_CONFLICT`). |
| **CAS-14** | Encerrar vínculo ou excluir conta com `ReunionSession` aberta; parceiro tenta confirmar logo depois. | Sessão cancelada atomicamente; zero encontro fantasma. |
| **CAS-15** | Excluir conta sem senha ou com senha errada. | Rejeitado; conta permanece intacta. |
| **CAS-16** | Inspeção de logs `stdout`, `localStorage`, Export JSON e tabelas após exclusão unilateral/bilateral. | 0 senhas/tokens/hashes/e-mails em logs ou `localStorage`; 0 PII residual na unilateral; 0 linhas de `pairs` na bilateral. |

**Checklist objetivo de auditoria (Fase 14):** (1) Headers/TLS ≥ A (`curl`/Observatory); (2) 100% `CAS-01..16` verdes no `pytest`; (3) 4–5 logins Argon2id simultâneos sem *OOM* em 256–512 MB; (4) `429` + `Retry-After` validado sem falso positivo com 2 clientes no mesmo IP em polling; (5) varredura de `stdout` JSON após fluxo completo + erro `500` simulado; (6) `pip-audit`, `npm audit --omit=dev --audit-level=high`, `ruff`/`bandit` e secret scanning limpos.

---

## 9. Security Gates Bloqueantes por Fase (Fases 8 a 16)

| Fase | Critério Bloqueante de Segurança / Privacidade |
| :--- | :--- |
| **F8 · Ambiente & Repo** | `.gitignore` bloqueia `.env`/chaves/dumps; `.env.example` só placeholders; Secret Scanning/`gitleaks` ativo; `main` protegida (CI verde); lockfiles commitados; Postgres local em `127.0.0.1:5432:5432`. |
| **F9 · Backend** | Argon2id (`19 MiB/t=2/p=1`, senha 10–128) sob semáforo sem prender pool; sessão 14 d + CSRF HMAC + anti-IDOR; `invites` (`SHA-256`, `DELETE` na exclusão unilateral); `reunions` *append-only* zero PII; **100%** `CAS-01..16` e `DB-01..08` verdes em `postgres:16-alpine`. |
| **F10 · Frontend** | Zero token/senha/e-mail/código em storage; `entre-nos-theme` com *allowlist* estrita; zero `dangerouslySetInnerHTML`, zero script inline, zero CDN externa; `history.replaceState` limpa `#<token>`; `autocomplete` correto (`off` em `XXXX-XXXX`); zero *dark patterns*. |
| **F11 · Integração** | Container único não-root sem Node na imagem final; `/api/*` inexistente → `404 JSON`; ordem de middlewares e headers em `401/403/404/429/500`; **0 violações CSP** em build de produção (incluindo timer 20 s e `theme-init.js`); SW `NetworkOnly` em TODO `/api/v1/*` + `PURGE_USER_CACHE`; `openapi-typescript` + `tsc --noEmit`. |
| **F12 · Proximidade** | `failed_attempts` (0..5) no PostgreSQL sobrevivendo a restart; QR 20 s + 5 s *grace* invisível; código curto 8 chars `HMAC-SHA256` só em memória (`F5`); `confirmer_id <> initiator_id`; `qr-scanner` *lazy* sem `eval`; QR `#000000`/`#FFFFFF` + *quiet zone* ≥ 16 px nos 2 temas. |
| **F13 · Testes & Fixes** | 100% `TF-01..08`, `DB-01..08`, `ARQ-01..10`, `CAS-01..16` verdes; 4–5 logins Argon2id sem *OOM*; polling de 2 clientes no mesmo IP sem `429` falso; zero regressão. |
| **F14 · Auditoria** | `pip-audit`, `npm audit --omit=dev --audit-level=high`, `ruff`/`bandit` e `gitleaks` sem High/Critical com patch aberto; OWASP ASVS N1 ok; logs `stdout` limpos; WCAG AA Claro + Escuro ok. |
| **F15 · Homologação** | 1 Android + 1 iOS reais: leitura física QR brilho baixo nos 2 temas, `/convite#<token>` em *in-app browser*, `F5` sem vazar código, logout limpando caches, zero erro CSP/câmera (`playsInline`), **SUS ≥ 75**. |
| **F16 · Deploy Free Tier** | HTTPS **TLS 1.2+** + `HSTS` + cookie `Secure`; `Trusted Proxy` ok; CORS fechado; `ENV=production` + `SECRET_KEY` ≥ 256 bits; `pg_dump` diário criptografado (14 d) com *restore drill* testado; Aviso de Privacidade idêntico aos prazos reais (`48 h`/`7 d`/`14 d`/`30 d`/`14 d`); **0** analytics no Network. |
