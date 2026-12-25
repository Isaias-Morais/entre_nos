# ADR-008 — Autoridade temporal única via PostgreSQL UTC (`NOW()`)

- **Status:** Aceito (Fases 1–3)
- **Contexto:** As **Regras 2 e 3** determinam que o backend é a autoridade sobre os contadores e que o horário do dispositivo não é confiável (pode estar atrasado, adiantado ou alterado manualmente). Além disso, em nuvem gratuita pode haver pequena deriva de relógio entre o container da API e o banco.
- **Alternativas avaliadas:**
  1. Confiar em `Date.now()` no frontend ou `datetime.now()` apenas no container da API.
  2. Adotar **`NOW()` UTC do PostgreSQL (`TIMESTAMPTZ`)** como fonte única de timestamp para decisões, expirações e persistência, e no frontend animar visualmente com **`useServerClock`** (`server_now_utc` + relógio monotônico **`performance.now()`**).
- **Decisão:** Utilizar exclusivamente **`TIMESTAMPTZ` + `NOW()` do PostgreSQL** no backend e **`useServerClock` (`performance.now()`)** no frontend (ressincronizando em `visibilitychange` e `online`).
- **Consequências:**
  - Zero deriva entre API e banco; alterar o relógio do celular **não** altera contadores, badge *"Reencontro hoje!"* nem expiração de desafios.
  - Exibição local usa `Intl.DateTimeFormat` nativo (0 KB) convertendo o instante UTC para o fuso IANA do usuário (e opcionalmente o do parceiro).
