# ADR-018 — Rate limiter híbrido custo zero (LRU em memória + PostgreSQL)

- **Status:** Aceito (Fase 5)
- **Contexto:** Proteger login, convites, export JSON e principalmente o código curto de 8 caracteres (~40 bits) contra força bruta e abuso exige *rate limiting*. Soluções tradicionais usam Redis, mas Redis gerenciado adiciona custo ou dependência extra contra a diretriz **R$ 0,00/mês**.
- **Alternativas avaliadas:**
  1. Redis externo (adiciona custo/complexidade operacional desnecessária no MVP de 1 instância).
  2. Somente memória do processo *(inadequado para o código curto: um restart/sleep zeraria o contador de 5 erros!)*.
  3. **Rate limiter híbrido:** memória do processo com janela deslizante/expiração + **teto rígido LRU de 10.000 chaves** para proteção de vazão HTTP + **PostgreSQL (`reunion_sessions.failed_attempts`)** para o limite crítico de **5 tentativas inválidas no código curto**.
- **Decisão:** Adotar o **rate limiter híbrido**, configurando `Trusted Proxy` corretamente no Uvicorn/PaaS, retornando `429 Too Many Requests` + `Retry-After` + envelope `RATE_LIMITED`, com folga no polling (**`60 req/min` usuário / `100 req/min` IP**, acomodando um casal no mesmo Wi-Fi).
- **Consequências:**
  - Zero custo de Redis e proteção real contra *RAM leak* e força bruta (mesmo após reinício do container).
  - Limitação conhecida e documentada: se o app escalar para múltiplas réplicas no futuro, os limites de vazão em memória deverão migrar para armazenamento compartilhado.
