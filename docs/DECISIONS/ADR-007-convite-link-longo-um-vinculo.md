# ADR-007 — Convite exclusivo por link longo e máximo de 1 vínculo ativo

- **Status:** Aceito (Fases 1–2)
- **Contexto:** O conceito central do **Entre Nós** é a exclusividade bilateral (exatamente 2 pessoas). Permitir múltiplos vínculos simultâneos ou código curto de convite multiplicaria complexidade de UX e superfície de força bruta/enumeração.
- **Alternativas avaliadas:**
  1. Link longo + código curto de convite (exige rate limiting mais rígido e menor entropia).
  2. Exclusivamente **link longo** (`/convite#<token>`) com token **CSPRNG ≥ 128 bits** (`secrets.token_urlsafe(32)`), hash `SHA-256` no banco, validade **24 h**, **uso único** e **máximo de 1 vínculo `ACTIVE` por conta**.
- **Decisão:** Adotar exclusivamente **link longo** em fragmento URL (`/convite#<token>`, limpo via `history.replaceState` e validado via `POST /api/v1/invites/preview` com `{token}` no body) e **máximo de 1 vínculo `ACTIVE` por conta** (mantendo vínculos passados em *"Vínculos anteriores"*).
- **Consequências:**
  - Elimina risco de força bruta e vazamento de token em logs HTTP/cabeçalho `Referer`.
  - Prévia de consentimento (sem e-mail/IDs) só aparece para token `PENDING` válido e usuário autenticado; inválidos retornam erro genérico único.
