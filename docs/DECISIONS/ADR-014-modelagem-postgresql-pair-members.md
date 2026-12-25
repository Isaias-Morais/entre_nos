# ADR-014 — Modelagem PostgreSQL (`pair_members`, `UUIDv4`, `VARCHAR + CHECK`)

- **Status:** Aceito (Fase 4)
- **Contexto:** Garantir fisicamente no banco (e não apenas em código Python) que: (1) cada vínculo tem no máximo **2 pessoas**, (2) cada conta tem no máximo **1 vínculo `ACTIVE`**, (3) IDs expostos na API não são enumeráveis, (4) migrações Alembic são simples e reversíveis e (5) a Alternativa D (LGPD) não deixa brechas de reidentificação.
- **Alternativas avaliadas:**
  1. Duas colunas `user_a_id` / `user_b_id` em `pairs` *(não permite índice único parcial simples impedindo um usuário de estar na coluna A de um par e B de outro)*.
  2. PK `BIGINT IDENTITY` sequencial *(mais fácil de enumerar em URLs)* e `ENUM` nativo PostgreSQL *(difícil de reverter em `downgrade` no Alembic)*.
  3. **10 tabelas com `pair_members` (`slot IN (1, 2)` + índice único parcial), `UUIDv4` (`gen_random_uuid()`) na API e `VARCHAR + CHECK`**.
- **Decisão:** Adotar **`pair_members`** (`slot IN (1, 2)`, PK `(pair_id, slot)`, `UNIQUE(pair_id, user_id)` e índice único parcial em `(user_id) WHERE membership_status = 'ACTIVE' AND user_id IS NOT NULL`), **`UUIDv4`** nas entidades expostas (`BIGINT IDENTITY` apenas na tabela interna `idempotency_keys`), **`VARCHAR + CHECK`** no lugar de `ENUM` nativo, **`ON DELETE SET NULL`** em `reunions.reunion_session_id` (para limpeza de 30 d nunca apagar histórico) e testes obrigatórios contra **`postgres:16-alpine` real** (nunca SQLite).
- **Consequências:**
  - Garantias ACID reais contra "trio", duplicidade e *race conditions* diretamente no PostgreSQL.
  - Pequena desnormalização controlada em `pair_members.membership_status` e `pairs.last_reunion_at` mantidas na mesma transação ACID.
