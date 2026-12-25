# ADR-015 — Monólito modular backend e SQLAlchemy 2.0 Síncrono (`psycopg` v3)

- **Status:** Aceito (Fase 5)
- **Contexto:** O backend precisa ser simples de entender, depurar e testar para um estudante com base em Python/FastAPI/SQLAlchemy/PostgreSQL, evitando complexidade prematura (microsserviços, DDD pesado ou `asyncio` desnecessário em um app de polling leve com ≤ 10 conexões).
- **Alternativas avaliadas:**
  1. SQLAlchemy Assíncrono (`async def` + `asyncpg`): exige `await` em toda a pilha, `selectinload` obrigatório, wrapper async no Alembic e Argon2id ainda precisaria ir para threadpool.
  2. **Monólito modular com SQLAlchemy 2.0 Síncrono (`def` routes + `psycopg` v3)**, camadas `router → service → repository`, *Unit of Work* explícito no `service`, pool `pool_size=5, max_overflow=3` (máx. 8 conexões) + `pool_pre_ping=True`.
- **Decisão:** Adotar **monólito modular síncrono** (`auth`, `pairs`, `meetings`, `reunions`, `privacy`) com `threading.BoundedSemaphore` para **Argon2id** (2 hashes em 256 MB / 3 em 512 MB, timeout `2,5 s`, `503 SERVER_BUSY`), **sem jamais segurar conexão do pool durante o cálculo do hash**.
- **Consequências:**
  - Curva de aprendizado limpa, sem erros `MissingGreenlet` e com Alembic 100% nativo.
  - Event loop permanece livre para `/healthz` e polling mesmo sob logins simultâneos.
