# ADR-003 — Sincronização por REST + polling curto (sem WebSocket/SSE)

- **Status:** Aceito (Fase 1)
- **Contexto:** O momento de confirmação de reencontro exige que quem iniciou saiba rapidamente quando o parceiro confirmou e receba a rotação do QR. Porém, WebSocket e SSE adicionam complexidade de reconexão, *heartbeat*, proxies e comportamento ruim em abas suspensas no iOS, além de restrições em planos gratuitos de PaaS.
- **Alternativas avaliadas:**
  1. WebSocket bidirecional.
  2. Server-Sent Events (SSE).
  3. HTTP REST com polling curto (`2,5–3 s`) **somente** durante a janela ativa de confirmação (`CHALLENGE_OPEN`) e atualização em `visibilitychange`/`online` na Home.
- **Decisão:** Adotar **REST + polling curto (`2,5–3 s`)** restrito à sessão aberta (`CHALLENGE_OPEN`), com pausa imediata em `document.hidden`, parada em estado final e *backoff* `3 s → 5 s → 8 s` em falhas transitórias.
- **Consequências:**
  - Simplicidade máxima de implementação, debug e deploy em PaaS gratuito de instância única.
  - Orçamento baixo: ~60–72 reqs por sessão máxima de 3 min (~7–20 reqs em uso típico). Latência percebida de confirmação de até 2,5–3 s (aceitável para o domínio).
