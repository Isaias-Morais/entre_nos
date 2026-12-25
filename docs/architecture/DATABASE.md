# Modelagem de Dados — Entre Nós

Este documento consolida a **Fase 4 (Modelagem de Dados)** e os refinamentos aprovados nas Fases 5–7. O esquema foi projetado para **PostgreSQL 16**, **SQLAlchemy 2.0 (síncrono, `psycopg` v3)** e **Alembic**, operando com custo **R$ 0,00/mês** e garantindo barreiras físicas no próprio banco para as **10 Regras Invioláveis** e a **Alternativa D (LGPD)**.

> **Convenções globais aprovadas:**
> - **Relógio oficial:** `NOW()` UTC do PostgreSQL em todas as colunas **`TIMESTAMPTZ`**. O horário do aparelho nunca é fonte confiável (Regras 2 e 3).
> - **Enums:** implementados como **`VARCHAR` + `CHECK` constraint** (em vez de `ENUM` nativo do PostgreSQL), tornando adições e reversões (`downgrade`) no Alembic simples e seguras.
> - **Chaves primárias:** **`UUIDv4`** (`gen_random_uuid()`, nativo no PostgreSQL 13+) para entidades de domínio/expostas na API (camada extra contra enumeração/IDOR). Tabelas estritamente internas usam PK composta (`pair_members`) ou `BIGINT GENERATED ALWAYS AS IDENTITY` (`idempotency_keys`).
> - **Testes obrigatórios:** sempre contra **PostgreSQL real em Docker (`postgres:16-alpine`)** — nunca SQLite em memória (veja [TEST_PLAN.md](../testing/TEST_PLAN.md)).

---

## 1. Decisões Estruturais Comparadas

### 1.1. `pair_members` (`slot IN (1, 2)`) vs. `user_a_id` / `user_b_id` em `pairs`

| Critério | `user_a_id` / `user_b_id` em `pairs` | **`pair_members` com `slot IN (1, 2)` (Escolhida)** |
| :--- | :--- | :--- |
| **Máx. 1 vínculo `ACTIVE` por conta** | **Não resolve nativamente.** Dois índices (`UNIQUE(user_a_id)` e `UNIQUE(user_b_id)`) **não impedem** o usuário X de aparecer como `user_a_id` no Par 1 e `user_b_id` no Par 2. | **Resolve nativamente:** 1 linha por membro → índice único parcial em `(user_id) WHERE membership_status = 'ACTIVE' AND user_id IS NOT NULL` bloqueia duplicidade no próprio PostgreSQL. |
| **Prevenção de "trio"** | Garantida pelas 2 colunas fixas. | Garantida por `slot SMALLINT CHECK (slot IN (1, 2))` + PK `(pair_id, slot)`: é matematicamente impossível existir 3º membro. |
| **Consulta de *"Vínculos anteriores"*** | Exige `WHERE user_a_id = X OR user_b_id = X` (uso inferior de índice e lógica duplicada). | Busca direta `WHERE user_id = X` com índice simples + *self-join* limpo pelo `pair_id`. |
| **Anonimização unilateral (Alternativa D)** | Obriga checar/zerar condicionalmente duas colunas em cada regra. | A linha de quem excluiu recebe `user_id = NULL` e `membership_status = 'ANONYMIZED'`; a linha do outro membro permanece intacta. |

> **Trade-off assumido (desnormalização controlada):** o PostgreSQL não aceita `JOIN`/subquery em `WHERE` de índice único parcial. Por isso, `pair_members.membership_status` espelha `pairs.status` **dentro da mesma transação ACID**.

### 1.2. Próximo Encontro: tabela própria `planned_meetings` (`1:0..1`)

Em vez de espalhar colunas de agendamento dentro de `pairs`, foi adotada a tabela **`planned_meetings`** (`pair_id` como PK e FK → `pairs.id`):
- Separa o ciclo de vida do *vínculo* do ciclo de vida do *agendamento*.
- Mantém o **controle otimista (`version`) vivo mesmo quando a data é limpa** (`scheduled_for = NULL` e `version += 1` em vez de deletar a linha e reiniciar `version` em `1`).
- Facilita anonimização (`updated_by_user_id` com `ON DELETE SET NULL`) e evolução futura (ex.: múltiplas viagens na v2).

---

## 2. Diagrama Entidade-Relacionamento (10 Tabelas)

```mermaid
erDiagram
    USERS ||--o{ USER_SESSIONS : "possui"
    USERS ||--o{ PAIR_MEMBERS : "participa"
    PAIRS ||--|{ PAIR_MEMBERS : "exatamente_2_slots"
    PAIRS ||--o| PLANNED_MEETINGS : "agenda_atual"
    USERS ||--o{ PLANNED_MEETINGS : "atualizou_por_ultimo"
    USERS ||--o{ INVITES : "criou"
    USERS ||--o{ INVITES : "aceitou"
    PAIRS ||--o| INVITES : "originou"
    PAIRS ||--o{ REUNION_SESSIONS : "executa"
    USERS ||--o{ REUNION_SESSIONS : "iniciou_ou_confirmou"
    REUNION_SESSIONS ||--o{ REUNION_QR_TOKENS : "rotaciona_20s"
    PAIRS ||--o{ REUNIONS : "historico_append_only"
    REUNION_SESSIONS ||--o| REUNIONS : "gera_no_max_1"
    USERS ||--o{ IDEMPOTENCY_KEYS : "controla_48h"

    USERS {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar display_name
        varchar timezone_iana
        varchar privacy_policy_version
        timestamptz terms_accepted_at
        timestamptz privacy_accepted_at
        timestamptz created_at
        timestamptz updated_at
    }
    USER_SESSIONS {
        uuid id PK
        uuid user_id FK
        char token_hash UK
        char csrf_token_hash
        timestamptz created_at
        timestamptz last_seen_at
        timestamptz expires_at
        timestamptz revoked_at
    }
    PAIRS {
        uuid id PK
        varchar status
        timestamptz last_reunion_at
        timestamptz created_at
        timestamptz ended_at
    }
    PAIR_MEMBERS {
        uuid pair_id PK,FK
        smallint slot PK
        uuid user_id FK
        varchar membership_status
        timestamptz joined_at
        timestamptz left_at
    }
    PLANNED_MEETINGS {
        uuid pair_id PK,FK
        timestamptz scheduled_for
        varchar timezone_iana
        integer version
        uuid updated_by_user_id FK
        timestamptz updated_at
    }
    INVITES {
        uuid id PK
        uuid creator_id FK
        uuid accepted_by_id FK
        uuid pair_id FK
        char token_hash UK
        varchar status
        timestamptz created_at
        timestamptz expires_at
        timestamptz resolved_at
    }
    REUNION_SESSIONS {
        uuid id PK
        uuid pair_id FK
        uuid initiator_id FK
        uuid confirmer_id FK
        char short_code_hmac
        varchar status
        varchar close_reason
        smallint failed_attempts
        timestamptz created_at
        timestamptz expires_at
        timestamptz closed_at
    }
    REUNION_QR_TOKENS {
        uuid id PK
        uuid reunion_session_id FK
        integer sequence_no
        char token_hmac UK
        timestamptz created_at
        timestamptz expires_at
        timestamptz grace_until
        timestamptz consumed_at
    }
    REUNIONS {
        uuid id PK
        uuid pair_id FK
        uuid reunion_session_id FK,UK
        timestamptz confirmed_at
        varchar origin_type
        timestamptz planned_for_snapshot
        varchar planned_tz_snapshot
    }
    IDEMPOTENCY_KEYS {
        bigint id PK
        uuid user_id FK
        varchar operation
        varchar idempotency_key
        char request_hash
        smallint response_status
        jsonb response_body
        timestamptz created_at
        timestamptz expires_at
    }
```

---

## 3. Dicionário de Dados Completo

### 3.1. `users`
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `UUID` | PK (`gen_random_uuid()`). |
| `email` | `VARCHAR(254)` | `NOT NULL`, `UNIQUE`, `CHECK (email = LOWER(BTRIM(email)))`. Nunca exibido ao parceiro. |
| `password_hash` | `TEXT` / `VARCHAR(255)` | `NOT NULL`. Hash PHC `Argon2id` (`m=19456 KiB, t=2, p=1`, salt 16 B). |
| `display_name` | `VARCHAR(30)` | `NOT NULL`, `CHECK (CHAR_LENGTH(BTRIM(display_name)) BETWEEN 2 AND 30)` — cabe bem em `320–360 px`. |
| `timezone_iana` | `VARCHAR(64)` | `NULL`. Identificador IANA opcional (ex.: `America/Sao_Paulo`), validado via `zoneinfo`. |
| `privacy_policy_version` | `VARCHAR(20)` | `NOT NULL`. Comprova **qual** versão do aviso de privacidade foi aceita (LGPD). |
| `terms_accepted_at` | `TIMESTAMPTZ` | `NOT NULL`. Instante UTC do aceite dos Termos. |
| `privacy_accepted_at` | `TIMESTAMPTZ` | `NOT NULL`. Instante UTC do aceite de Privacidade. |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()`. |

### 3.2. `user_sessions`
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `UUID` | PK. |
| `user_id` | `UUID` | `NOT NULL`, FK → `users(id)` `ON DELETE CASCADE`. |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE`. `SHA-256` hex do token opaco (256 bits CSPRNG). |
| `csrf_token_hash` | `CHAR(64)` | `NULL`. `SHA-256` do token CSRF derivado via `HMAC-SHA256(SECRET_KEY, "csrf:v1:" + session_id)`. |
| `created_at` / `last_seen_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()`. **`last_seen_at` é estritamente interno** — nunca exposto ao parceiro! |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL`, `CHECK (expires_at > created_at)`. `NOW() + 14 days`. |
| `revoked_at` | `TIMESTAMPTZ` | `NULL`. Preenchido no logout/revogação. |
| *Índices* | — | Parcial `(user_id) WHERE revoked_at IS NULL`; `(expires_at)` para limpeza (**7 d pós-expiração**). |

### 3.3. `pairs`
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `UUID` | PK. |
| `status` | `VARCHAR(24)` | `NOT NULL`, `CHECK (status IN ('ACTIVE','ENDED','ANONYMIZED_PARTIAL'))`. |
| `last_reunion_at` | `TIMESTAMPTZ` | `NULL`. Desnormalização controlada atualizada na confirmação (`NULL` = *"Aguardando o 1º reencontro"*). |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()`. |
| `ended_at` | `TIMESTAMPTZ` | `NULL`. `CHECK ((status = 'ACTIVE' AND ended_at IS NULL) OR (status IN ('ENDED','ANONYMIZED_PARTIAL') AND ended_at IS NOT NULL))`. |

### 3.4. `pair_members`
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `pair_id` | `UUID` | PK parte 1, FK → `pairs(id)` `ON DELETE CASCADE`. |
| `slot` | `SMALLINT` | PK parte 2, `CHECK (slot IN (1, 2))` (barreira física anti-trio). |
| `user_id` | `UUID` | `NULL`, FK → `users(id)` `ON DELETE SET NULL`. `NULL` apenas em `ANONYMIZED`. |
| `membership_status` | `VARCHAR(20)` | `NOT NULL`, `CHECK (membership_status IN ('ACTIVE','ENDED','ANONYMIZED'))`. |
| `joined_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()`. |
| `left_at` | `TIMESTAMPTZ` | `NULL`. |
| *CHECKs* | — | `'ANONYMIZED'` ⇔ `user_id IS NULL`; `'ACTIVE'` ⇔ `left_at IS NULL`. |
| *Índices* | — | **Único parcial:** `(user_id) WHERE membership_status = 'ACTIVE' AND user_id IS NOT NULL`; **Único:** `(pair_id, user_id)`; `(user_id, membership_status) WHERE user_id IS NOT NULL` (*"Vínculos anteriores"*). |

### 3.5. `planned_meetings` (`1:0..1`)
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `pair_id` | `UUID` | PK, FK → `pairs(id)` `ON DELETE CASCADE`. |
| `scheduled_for` | `TIMESTAMPTZ` | `NULL`. `NULL` quando não há data ou após limpeza (`≤ 48 h`). |
| `timezone_iana` | `VARCHAR(64)` | `NULL`. `CHECK`: ambos `NULL` ou ambos `NOT NULL`. |
| `version` | `INTEGER` | `NOT NULL DEFAULT 1`, `CHECK (version >= 1)`. Incrementa em **toda** criação, edição e limpeza. |
| `updated_by_user_id` | `UUID` | `NULL`, FK → `users(id)` `ON DELETE SET NULL`. `NULL` → UI exibe *"Parceiro anterior"*. |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()`. |

### 3.6. `invites`
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `UUID` | PK. |
| `creator_id` | `UUID` | `NULL`, FK → `users(id)` `ON DELETE SET NULL` *(salvaguarda; exclusão unilateral executa `DELETE` físico explícito dos convites do titular!)*. |
| `accepted_by_id` | `UUID` | `NULL`, FK → `users(id)` `ON DELETE SET NULL`. |
| `pair_id` | `UUID` | `NULL`, FK → `pairs(id)` `ON DELETE SET NULL`. |
| `token_hash` | `CHAR(64)` | `NOT NULL`, `UNIQUE`. `SHA-256` hex do token longo (≥ 128–256 bits CSPRNG). |
| `status` | `VARCHAR(16)` | `NOT NULL`, `CHECK (status IN ('PENDING','ACCEPTED','CANCELLED','EXPIRED'))`. |
| `created_at` / `expires_at` / `resolved_at` | `TIMESTAMPTZ` | `expires_at = NOW() + 24 hours`; `CHECK (expires_at > created_at)`. |
| *CHECKs & Índices* | — | `CHECK (accepted_by_id IS NULL OR creator_id IS NULL OR accepted_by_id <> creator_id)`; `CHECK ((status = 'ACCEPTED' AND pair_id IS NOT NULL) OR status <> 'ACCEPTED')`; **Único parcial:** `(creator_id) WHERE status = 'PENDING' AND creator_id IS NOT NULL`; `(status, resolved_at, expires_at)`. |

### 3.7. `reunion_sessions`
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `UUID` | PK. |
| `pair_id` | `UUID` | `NOT NULL`, FK → `pairs(id)` `ON DELETE CASCADE`. |
| `initiator_id` / `confirmer_id` | `UUID` | `NULL`, FK → `users(id)` `ON DELETE SET NULL`. **`CHECK (confirmer_id IS NULL OR initiator_id IS NULL OR confirmer_id <> initiator_id)`** (Regras 1 e 4!). |
| `short_code_hmac` | `CHAR(64)` | `NOT NULL`. `HMAC-SHA256` do código de **8 chars sem ambíguos** (~40 bits) com chave do ambiente. |
| `status` | `VARCHAR(20)` | `NOT NULL`, `CHECK (status IN ('CHALLENGE_OPEN','BOTH_CONFIRMED','EXPIRED','CANCELLED'))`. |
| `close_reason` | `VARCHAR(24)` | `NULL`, `CHECK (close_reason IN ('CONFIRMED','USER_CANCELLED','PAIR_ENDED','ACCOUNT_DELETED','MAX_ATTEMPTS','TTL_EXPIRED'))`. |
| `failed_attempts` | `SMALLINT` | `NOT NULL DEFAULT 0`, `CHECK (failed_attempts BETWEEN 0 AND 5)`. **Persistido no PostgreSQL** (sobrevive a *sleep*/restart!). No 5º erro → `CANCELLED` + `close_reason = 'MAX_ATTEMPTS'`. |
| `created_at` / `expires_at` / `closed_at` | `TIMESTAMPTZ` | `expires_at = NOW() + 3 minutes`; `CHECK (expires_at > created_at)`. |
| *Índices* | — | **Único parcial:** `(pair_id) WHERE status = 'CHALLENGE_OPEN'`; `(status, closed_at, expires_at)`. |

### 3.8. `reunion_qr_tokens`
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `UUID` | PK. |
| `reunion_session_id` | `UUID` | `NOT NULL`, FK → `reunion_sessions(id)` `ON DELETE CASCADE`. |
| `sequence_no` | `INTEGER` | `NOT NULL`, `CHECK (sequence_no >= 1)`. `UNIQUE (reunion_session_id, sequence_no)`. |
| `token_hmac` | `CHAR(64)` | `NOT NULL`, `UNIQUE`. `HMAC-SHA256` do payload QR efêmero. |
| `created_at` / `expires_at` / `grace_until` | `TIMESTAMPTZ` | `expires_at = created_at + 20 seconds`; `grace_until = expires_at + 5 seconds` (*grace* **invisível** apenas p/ `sequence_no` imediatamente anterior); `CHECK (grace_until >= expires_at AND expires_at > created_at)`. |
| `consumed_at` | `TIMESTAMPTZ` | `NULL`. Uso único (*anti-replay*). |
| *Índice* | — | `(reunion_session_id, sequence_no DESC)`. |

### 3.9. `reunions` (Histórico *append-only* — zero PII)
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `UUID` | PK. |
| `pair_id` | `UUID` | `NOT NULL`, FK → `pairs(id)` `ON DELETE CASCADE`. |
| `reunion_session_id` | `UUID` | `NULL`, **`UNIQUE`**, FK → `reunion_sessions(id)` **`ON DELETE SET NULL`** *(evita duplicidade enquanto a sessão existe **e** permite limpar sessões > 30 d sem jamais apagar o histórico!)*. |
| `confirmed_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()`. Base do badge *"Reencontro hoje!"* (`< 24 h` UTC). |
| `origin_type` | `VARCHAR(16)` | `NOT NULL`, `CHECK (origin_type IN ('PLANNED','SURPRISE'))`. |
| `planned_for_snapshot` / `planned_tz_snapshot` | `TIMESTAMPTZ NULL` / `VARCHAR(64) NULL` | `CHECK ((origin_type = 'PLANNED' AND planned_for_snapshot IS NOT NULL) OR (origin_type = 'SURPRISE' AND planned_for_snapshot IS NULL))`. |
| *Índice* | — | `(pair_id, confirmed_at DESC)`. |

> **Regra `≤ 48 h` na confirmação:** se havia data planejada e a confirmação ocorreu **≤ 48 h antes dela ou após ela**, grava `origin_type = 'PLANNED'` (com snapshot) e limpa `planned_meetings.scheduled_for = NULL` (`version += 1`). Se for **> 48 h** antes de uma viagem futura (ou sem data), grava `origin_type = 'SURPRISE'` e preserva a viagem futura intacta.

### 3.10. `idempotency_keys` (48 h)
| Coluna | Tipo PostgreSQL | Restrições / Regras |
| :--- | :--- | :--- |
| `id` | `BIGINT` | PK `GENERATED ALWAYS AS IDENTITY` (estritamente interna). |
| `user_id` | `UUID` | `NOT NULL`, FK → `users(id)` `ON DELETE CASCADE`. |
| `operation` | `VARCHAR(64)` | `NOT NULL` (ex.: `reunion.confirm`, `invite.accept`, `meeting.update`). |
| `idempotency_key` | `VARCHAR(128)` | `NOT NULL` (UUID por intenção de ação). |
| `request_hash` | `CHAR(64)` | `NOT NULL`. `SHA-256` do payload canônico (detecta reuso com payload diferente → `409`). |
| `response_status` / `response_body` | `SMALLINT NULL` / `JSONB NULL` | Snapshot seguro da resposta (**proibido salvar tokens de convite/QR em texto puro!**). |
| `created_at` / `expires_at` | `TIMESTAMPTZ` | `expires_at = NOW() + 48 hours`; `CHECK (expires_at > created_at)`. |
| *Restrições / Índices* | — | `UNIQUE (user_id, operation, idempotency_key)`; `(expires_at)` para limpeza. |

---

## 4. Resumo da Alternativa D (LGPD) e Retenção Temporal

| Evento | Efeito no Banco de Dados |
| :--- | :--- |
| **Encerrar vínculo (`ENDED`)** | Cancela sessão aberta (`PAIR_ENDED`), limpa `planned_meetings`, marca `pairs.status = 'ENDED'` e `pair_members.membership_status = 'ENDED'`. Contas seguem ativas; histórico fica em *"Vínculos anteriores"* (somente leitura). |
| **Exclusão unilateral** | Cancela sessão aberta (`ACCOUNT_DELETED`); **`DELETE` físico** em `users`, `user_sessions`, `idempotency_keys` e `invites` (`creator_id = :u OR accepted_by_id = :u`); `pair_members` da conta vira `ANONYMIZED` (`user_id = NULL`); `pairs.status = 'ANONYMIZED_PARTIAL'`; `reunions` permanece **sem nenhuma PII**. *(Prova completa em [SECURITY.md](../security/SECURITY.md).)* |
| **Exclusão bilateral** | Ao detectar (com `SELECT ... FOR UPDATE`) que não restará nenhum `pair_members.user_id IS NOT NULL`, dispara **`DELETE` físico em `pairs`** — removendo em cascata `pair_members`, `planned_meetings`, `reunion_sessions`, `reunion_qr_tokens` e `reunions`. |

**Rotina diária de limpeza (GitHub Actions):**
- `idempotency_keys`: `expires_at < NOW()` (**48 h**).
- `user_sessions`: expiradas ou revogadas há **> 7 dias** (login ativo dura **14 dias**).
- `reunion_qr_tokens`: removidos ao encerrar sessão (ou em até 24 h).
- `invites` e `reunion_sessions` encerrados: **> 30 dias** (`reunions` fica 100% intacto via `ON DELETE SET NULL`).
- Backups (`pg_dump` criptografados): sobrescritos em **14 dias**.

*(Nota: **não existe** coluna de tema no PostgreSQL — a preferência `Sistema / Claro / Escuro` é cosmética e vive apenas no cliente via `entre-nos-theme`.)*

---

## 5. Guia Didático Rápido (PostgreSQL + SQLAlchemy + Alembic)

1. **Índices únicos parciais:** aplicam unicidade **apenas às linhas de um `WHERE`**. Permitem vários vínculos `ENDED`, mas apenas **1** `ACTIVE` por `user_id`. No SQLAlchemy usam `Index(..., unique=True, postgresql_where=...)`.
2. **`TIMESTAMPTZ` + `NOW()`:** armazena o instante exato em UTC vindo do próprio banco, eliminando erros de horário de verão e deriva de NTP entre containers.
3. **`SELECT ... FOR UPDATE` (bloqueio pessimista):** tranca a linha durante a transação para impedir *race conditions* em aceites simultâneos de convite, confirmações duplas ou exclusão concorrente.
4. **Controle otimista com `version`:** evita travar a linha enquanto a pessoa edita a data; o `UPDATE` exige `WHERE pair_id = :id AND version = :version_lida` e incrementa `version + 1`. Se `rowcount == 0` → `409 MEETING_VERSION_CONFLICT`.
5. **`ON DELETE SET NULL` vs. `CASCADE`:** `CASCADE` remove filhos dependentes (`user_sessions`, `idempotency_keys`, limpeza bilateral de `pairs`). `SET NULL` preserva o registro cortando apenas o elo de identidade (anonimização unilateral e preservação de `reunions` após limpar sessões de 30 dias).
6. **Por que `CHECK` em `VARCHAR` em vez de `ENUM` nativo?** Migrações Alembic de `ENUM` nativo no PostgreSQL dificultam `downgrade` e alterações dentro de transações; `VARCHAR + CHECK` é simples, legível e totalmente reversível.
