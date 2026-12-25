# Contrato da API REST — Entre Nós

Este documento define o catálogo oficial de rotas **`/api/v1/*`**, endpoints operacionais, cabeçalhos obrigatórios, envelope único de erro JSON (**23 códigos canônicos**) e o fluxo automatizado **`OpenAPI → TypeScript`**.

> **Princípios de contrato:**
> - **Mesma origem:** servida pelo mesmo Container único que entrega a PWA (`dist/`), permitindo cookie `HttpOnly; Secure; SameSite=Lax; Path=/` sem CORS complexo.
> - **Relógio oficial:** toda resposta temporal traz **`server_now_utc`** (gerado por `NOW()` UTC do PostgreSQL). Timestamps enviados pelo cliente nunca são usados para expiração ou auditoria.
> - **Zero UI otimista crítica:** o frontend só atualiza estados críticos (vínculo, próxima data, reencontro, exclusão) após confirmação `2xx` do servidor.
> - **Sem vazamento de convite em URL/logs:** o link aberto no navegador usa fragmento SPA **`/convite#<token>`** (limpo com `history.replaceState`), e a prévia na API usa **`POST /api/v1/invites/preview`** com `{token}` **no corpo** — nunca em query string nem path de log!

---

## 1. Cabeçalhos e Convenções Globais

| Cabeçalho | Direção | Uso |
| :--- | :---: | :--- |
| `Cookie` (`session_id`) | Cliente → Servidor | Sessão opaca 256 bits (`HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=1209600`). Flag `Secure` desligada apenas em dev HTTP `localhost`. |
| `X-CSRF-Token` | Cliente → Servidor | Obrigatório em **todas** as mutações autenticadas. Derivado no servidor via `HMAC-SHA256(SECRET_KEY, "csrf:v1:" + session_id)` e devolvido em `login`, `register` e `GET /api/v1/auth/me` (funciona multi-aba e pós-`F5`!). |
| `Idempotency-Key` | Cliente → Servidor | UUID gerado pelo cliente **por intenção de ação** em mutações críticas. Retenção de **48 h** no PostgreSQL com validação de `request_hash` (`409 IDEMPOTENCY_CONFLICT` se mesma chave vier com payload diferente). |
| `X-Request-ID` | Ambos | UUIDv4 de correlação gerado ou validado na borda e devolvido em todas as respostas (`2xx`, `4xx` e `5xx`). |
| `Retry-After` | Servidor → Cliente | Segundos inteiros de espera em respostas **`429 RATE_LIMITED`** e **`503 SERVER_BUSY`**. |
| `Cache-Control` | Servidor → Cliente | Sempre **`no-store`** em `/api/v1/*`. |

---

## 2. Envelope Único de Erro JSON e 23 Códigos Canônicos

Todas as falhas (`4xx` e `5xx`, inclusive **`/api/*` inexistente**, `429` e `503`) retornam exatamente a mesma estrutura JSON com objeto raiz `error`:
- **`code`**: string estável em `UPPER_SNAKE_CASE` (para lógica programática do frontend).
- **`message`**: texto humano seguro em pt-BR (sem stack trace nem jargões HTTP/SQL).
- **`request_id`**: mesmo valor do cabeçalho `X-Request-ID`.
- **`details`** *(opcional)*: metadados sanitizados (ex.: lista de campos inválidos em `422` ou versão atual da data em `409 MEETING_VERSION_CONFLICT`).

| # | Código Canônico | HTTP Típico | Quando ocorre |
| :-: | :--- | :---: | :--- |
| 1 | `UNAUTHENTICATED` | `401` | Cookie ausente, inválido, expirado (14 d) ou revogado. |
| 2 | `CSRF_INVALID` | `403` | `X-CSRF-Token` ausente/inválido ou `Origin`/`Referer` fora da mesma origem. |
| 3 | `FORBIDDEN` | `403` | Usuário autenticado sem permissão para o recurso (anti-IDOR). |
| 4 | `NOT_FOUND` | `404` | Recurso inexistente ou rota `/api/*` desconhecida (nunca retorna `index.html`!). |
| 5 | `VALIDATION_ERROR` | `422` | Payload inválido (formato, tamanho, fuso IANA inválido, campos obrigatórios). |
| 6 | `RATE_LIMITED` | `429` | Excesso de requisições (acompanhado de `Retry-After`). |
| 7 | `IDEMPOTENCY_CONFLICT` | `409` | Mesma `Idempotency-Key` reutilizada com payload (`request_hash`) diferente. |
| 8 | `INVALID_CREDENTIALS` | `401` | Login com e-mail inexistente ou senha incorreta (mensagem sempre genérica). |
| 9 | `REGISTRATION_FAILED` | `400` / `409` | Cadastro não concluído (mensagem neutra anti-enumeração). |
| 10 | `INVITE_INVALID_OR_EXPIRED` | `404` | Convite inválido, expirado (> 24 h), cancelado ou já usado (erro genérico único). |
| 11 | `SELF_INVITE_NOT_ALLOWED` | `409` | Criador autenticado abriu/tentou aceitar o próprio convite `PENDING`. |
| 12 | `ALREADY_PAIRED` | `409` | Uma das contas já possui vínculo `ACTIVE`. |
| 13 | `PAIR_NOT_ACTIVE` | `409` | Operação exige vínculo `ACTIVE`, mas está `ENDED` ou `ANONYMIZED_PARTIAL`. |
| 14 | `MEETING_VERSION_CONFLICT` | `409` | `version` enviada na edição/limpeza da próxima data está desatualizada. |
| 15 | `SESSION_ALREADY_OPEN` | `409` | Conflito de sessão aberta concorrente. |
| 16 | `SESSION_NOT_OPEN` | `409` | Sessão já finalizada (`BOTH_CONFIRMED` ou `CANCELLED`). |
| 17 | `SESSION_EXPIRED` | `410` | TTL de **3 min** da sessão de reencontro esgotado. |
| 18 | `SESSION_LOCKED_MAX_ATTEMPTS` | `409` / `410` | Sessão encerrada (`CANCELLED` / `MAX_ATTEMPTS`) após **5 erros** de código curto. |
| 19 | `SELF_CONFIRM_NOT_ALLOWED` | `403` | Tentativa do iniciador confirmar a própria sessão (`confirmer_id == initiator_id`). |
| 20 | `INVALID_EVIDENCE` | `400` / `422` | QR inválido/expirado/já usado ou código curto incorreto (retorna `attempts_remaining`). |
| 21 | `REAUTHENTICATION_FAILED` | `401` / `403` | Senha atual incorreta ao solicitar exclusão de conta. |
| 22 | `SERVER_BUSY` | `503` | Fila do semáforo **Argon2id** cheia (> `2,5 s`); inclui `Retry-After: 2`. |
| 23 | `INTERNAL_ERROR` | `500` | Erro inesperado (stack trace apenas nos logs internos, jamais exposto ao cliente). |

---

## 3. Catálogo Completo de Endpoints

| Método | Rota | Auth / Headers | Entrada → Saída (resumo) | Códigos HTTP |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/healthz` | Pública | — → `{status: "ok"}` (*liveness*, sem DB, ≤ 25 ms) | `200` |
| `GET` | `/readyz` | Pública | — → `{status: "ready"}` (`SELECT 1`, timeout 2 s) | `200`, `503` |
| `POST` | `/api/v1/auth/register` | Pública (`Origin`) | `{email, password, display_name, timezone_iana?, accept_terms, accept_privacy, privacy_policy_version}` → cookie + usuário + `csrf_token` | `201`, `400`, `422`, `429`, `503` |
| `POST` | `/api/v1/auth/login` | Pública (`Origin`) | `{email, password}` → cookie + usuário + `csrf_token` | `200`, `401`, `422`, `429`, `503` |
| `POST` | `/api/v1/auth/logout` | Cookie + `X-CSRF-Token` | — → revoga sessão no DB + limpa cookie | `204`, `401`, `403` |
| `GET` | `/api/v1/auth/me` | Cookie | — → usuário + `csrf_token` (bootstrap/reload de abas) | `200`, `401` |
| `PATCH` | `/api/v1/auth/me` | Cookie + CSRF | `{display_name?, timezone_iana?}` → perfil atualizado | `200`, `401`, `403`, `422` |
| `POST` | `/api/v1/invites` | Cookie + CSRF + `Idempotency-Key` | — → `{invite_id, invite_url, expires_at_utc, server_now_utc}` *(token exibido 1x; **não** salvo em `idempotency_keys.response_body`!)* | `201`, `401`, `403`, `409`, `429` |
| `GET` | `/api/v1/invites/current` | Cookie | — → convite `PENDING` (sem token!) ou `null` | `200`, `401` |
| `DELETE` | `/api/v1/invites/{invite_id}` | Cookie + CSRF | — → cancela convite pendente | `204`, `401`, `403`, `404`, `409` |
| `POST` | `/api/v1/invites/preview` | Cookie + CSRF | `{token}` **no body** → prévia mínima (`inviter_display_name`, `expires_at_utc`, escopos — **zero e-mail/ID**) ou `SELF_INVITE_NOT_ALLOWED` | `200`, `401`, `403`, `404`, `409`, `429` |
| `POST` | `/api/v1/invites/accept` | Cookie + CSRF + `Idempotency-Key` | `{token, consent_accepted: true}` → `pair_id`, resumo inicial, `server_now_utc` | `201`, `401`, `403`, `404`, `409`, `422`, `429` |
| `GET` | `/api/v1/home` | Cookie | — → `server_now_utc`, `state` (`unpaired`/`active`), `pair`, `partner`, `planned_meeting`, `last_reunion_at_utc`, `days_since_last`, `reunion_today`, `is_meeting_overdue`, `open_reunion_session` | `200`, `401` |
| `PUT` | `/api/v1/pairs/active/planned-meeting` | Cookie + CSRF + `Idempotency-Key` | `{scheduled_for_local, timezone_iana, version}` → agendamento UTC + nova `version` + `updated_by` | `200`, `401`, `403`, `409`, `422` |
| `DELETE` | `/api/v1/pairs/active/planned-meeting` | Cookie + CSRF + `Idempotency-Key` | `version` → limpa data (`scheduled_for = NULL`, `version += 1`) | `200`, `401`, `403`, `409`, `422` |
| `GET` | `/api/v1/pairs/previous` | Cookie | Paginação → lista *"Vínculos anteriores"* (rótulo *"Parceiro anterior"* se anonimizado) | `200`, `401` |
| `GET` | `/api/v1/pairs/{pair_id}/reunions` | Cookie + Authz `pair_id` | `cursor`/`page`, `limit` (padrão 20, máx. 100) → histórico *append-only* | `200`, `401`, `403`, `404` |
| `POST` | `/api/v1/pairs/{pair_id}/end` | Cookie + CSRF + `Idempotency-Key` | `{confirm: true}` → `Pair` `ENDED` (cancela sessão aberta) | `200`, `401`, `403`, `404`, `409` |
| `POST` | `/api/v1/reunion-sessions` | Cookie + CSRF + `Idempotency-Key` | — → sessão `CHALLENGE_OPEN`, `role`, `expires_at_utc`, `qr_payload`, `qr_visual_expires_at_utc` (**20 s**, sem expor os 5 s de *grace*), `short_code` (`XXXX-XXXX`, **só ao iniciador na criação**), `server_now_utc` | `201`, `200` *(se já aberta)*, `401`, `403`, `409`, `429` |
| `GET` | `/api/v1/reunion-sessions/{session_id}` | Cookie + Authz `pair_id` | — *(polling **2,5–3 s**; `60 req/min` usuário, `100 req/min` IP)* → estado, `attempts_remaining`, `server_now_utc`, novo QR se rotacionou (só iniciador), desfecho se final | `200`, `401`, `403`, `404`, `429` |
| `POST` | `/api/v1/reunion-sessions/{session_id}/confirm` | Cookie + CSRF + `Idempotency-Key` | `{evidence_type: "qr_token"\|"short_code", payload}` → `BOTH_CONFIRMED`, `reunion_id`, `confirmed_at_utc`, `origin_type`, `next_meeting_cleared`, `preserved_next_meeting_at_utc` | `200`, `400`, `401`, `403`, `404`, `409`, `410`, `422`, `429` |
| `POST` | `/api/v1/reunion-sessions/{session_id}/cancel` | Cookie + CSRF | — → `CANCELLED` (`USER_CANCELLED`, 1 toque) | `200`, `401`, `403`, `404`, `409` |
| `GET` | `/api/v1/privacy/export` | Cookie | — → arquivo JSON (`Content-Disposition: attachment`, `no-store`) — veja allowlist em [SECURITY.md](../security/SECURITY.md) | `200`, `401`, `429` |
| `POST` | `/api/v1/privacy/delete-account` | Cookie + CSRF + `Idempotency-Key` | `{current_password, confirm_irreversible: true}` → anonimização ou *hard delete* + limpa cookie | `204`, `401`, `403`, `409`, `422`, `429`, `503` |

### Casos de Borda Importantes no Contrato
1. **Início simultâneo em `POST /api/v1/reunion-sessions`:** se o **parceiro B** já abriu uma sessão `CHALLENGE_OPEN`, o servidor retorna **`200`** com `role: "responder"` **sem** `qr_payload` nem `short_code`, orientando o usuário a confirmar como segundo participante.
2. **Retry idempotente de `POST /api/v1/invites`:** o token secreto do link nunca é armazenado em `idempotency_keys.response_body`; um reenvio da mesma chave devolve apenas metadados seguros (`invite_id`, `expires_at_utc`, `token_already_issued: true`).
3. **Regra `404 JSON` para `/api/*` inexistente:** o fallback SPA do Container único verifica explicitamente o prefixo `/api` — rotas inexistentes sob `/api/*` retornam **`404 NOT_FOUND` em JSON**, **nunca** `index.html` com `200`.

---

## 4. Fluxo Automatizado `OpenAPI → TypeScript`

1. O **FastAPI + Pydantic** é a fonte única de verdade dos contratos de entrada e saída.
2. Um script (`scripts/export_openapi.py`) exporta `openapi.json` sem precisar subir o servidor.
3. No frontend, **`openapi-typescript`** (*devDependency*, **0 KB** no bundle final!) gera os arquivos `.d.ts` consumidos pelo `apiClient`.
4. No **CI (GitHub Actions)**, qualquer divergência entre o Pydantic do backend e os tipos usados no React quebra imediatamente o `tsc --noEmit` — eliminando erros bobos de integração antes mesmo do deploy. *(Em `ENV=production`, a rota interativa `/docs`/`openapi.json` pública pode ficar desabilitada ou restrita.)*
