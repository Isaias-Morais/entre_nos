# Deploy, Container Único e Operação Custo Zero — Entre Nós

Este documento define a topologia de hospedagem **R$ 0,00/mês**, o ambiente local reproduzível, as rotinas automatizadas gratuitas no **GitHub Actions**, metas de **RPO/RTO** e política de portabilidade (*zero vendor lock-in*).

---

## 1. Topologia de Deploy: Opção 1 — Container Único (*Same-Origin*)

> **Por que mesma origem importa tanto?**  
> Quando frontend e backend compartilham exatamente `esquema + domínio + porta` (ex.: `https://entrenos.exemplo.com/` e `https://entrenos.exemplo.com/api/v1/*`), o cookie `HttpOnly; Secure; SameSite=Lax` funciona perfeitamente no Android e no **iOS Safari** — sem CORS complexo, sem `SameSite=None` e sem bloqueios do ITP.

| Aspecto | Configuração Oficial (MVP) |
| :--- | :--- |
| **Build Multi-Stage (`infrastructure/Dockerfile`)** | **Estágio 1 (`node:20-alpine`):** `npm ci` + build da PWA em `frontend/dist/`.<br>**Estágio 2 (`python:3.12-slim`):** instala apenas dependências de produção do backend (sem Node/npm na imagem final!), copia `backend/app/`, `alembic/` e `dist/`; executa como **usuário não-root**. |
| **Roteamento interno** | `/api/v1/*`, `/healthz`, `/readyz` e arquivos estáticos (`/assets/*`, `/manifest.webmanifest`, `/sw.js`, `/theme-init.js`) têm prioridade. **Fallback SPA** verifica o prefixo `/api`: se inexistente → **HTTP `404` JSON (`NOT_FOUND`)**, nunca `index.html`. |
| **Política de `Cache-Control`** | • `/api/v1/*` → `no-store`<br>• `/assets/*` (com hash do Vite) → `public, max-age=31536000, immutable`<br>• `/index.html`, `/sw.js`, `/manifest.webmanifest`, `/theme-init.js` → `no-cache` |
| **Perfil alvo do PaaS gratuito** | Agnóstico até a Fase 16 (projetado para o menor denominador comum: **256–512 MB RAM**, **0,1–0,5 vCPU**, **1 instância**, pool PostgreSQL **≤ 8–10 conexões**). |
| **TLS e proxy** | **HTTPS obrigatório (TLS 1.2+)** com `HSTS` e `Trusted Proxy` explicitamente configurado (sem *spoofing* de `X-Forwarded-For`). |
| ***Cold start* (hibernação free tier)** | Em ociosidade (~15 min), o container pode dormir e levar 10–45 s para acordar. Timeout inicial do cliente = **45 s**; após **> 3 s** sem resposta, a UI exibe aviso calmo (*"Conectando ao servidor… pode levar alguns segundos"*). |
| **Disponibilidade realista** | **≥ 95% mensal** (excluindo *sleep*/manutenção do PaaS gratuito) — transparente ao usuário, sem prometer SLA 99,99%. |

---

## 2. Desenvolvimento Local (Mesma Origem Idêntica à Produção)

- **`docker-compose.yml`:** sobe `postgres:16-alpine` com porta ligada **apenas em `127.0.0.1:5432:5432`** (nunca exposta à rede local aberta!), além de *profile* opcional para *smoke test* do Container único.
- **Backend:** FastAPI local na porta `8000` usando `DATABASE_URL` apontando para o Postgres do Compose e `ENV=development` (único ambiente onde a flag `Secure` do cookie pode ficar desligada para `http://localhost`).
- **Frontend:** Vite dev server na porta `5173` com **proxy encaminhando `/api`, `/healthz` e `/readyz` → `http://localhost:8000`**. Assim cookies `SameSite=Lax`, CSRF e rotas `/convite#<token>` comportam-se como em produção desde o primeiro dia.
- **Variáveis de ambiente:** apenas `.env.example` (valores fictícios) é versionado; `.env` está bloqueado no `.gitignore`. Em `ENV=production`, a aplicação aplica validação *fail-fast* (recusa iniciar se `SECRET_KEY` ≥ 256 bits ou `DATABASE_URL` estiverem ausentes/placeholder).

---

## 3. Orçamento de Polling e Cotas Gratuitas (Alertas 70% / 80%)

| Cenário | Requisições | Referência Mensal |
| :--- | :---: | :--- |
| Sessão cheia de **3 min (180 s)** a **2,5–3 s** | **60–72 reqs** *(teto a 2 s: 90)* | Uso real típico (20–40 s): **7–20 reqs/sessão**. |
| 1 casal (30 sessões cheias/mês) | — | **~1.800–2.700 reqs/mês** |
| 10 casais (300 sessões cheias/mês) | — | **~18.000–27.000 reqs/mês** |

*Obrigatório:* o polling pausa quando `document.hidden` e encerra imediatamente em `BOTH_CONFIRMED`/`EXPIRED`/`CANCELLED`.

**Gatilhos de acompanhamento mensal (teto estrito R$ 0,00/mês):**
- **70% da cota gratuita:** alerta de atenção (avaliar tendência de uso em armazenamento PG, horas de *compute*, banda HTTP e minutos de CI).
- **80% da cota gratuita:** ação obrigatória (otimizar limpeza/queries ou migrar para outro provedor gratuito/plano aprovado).

---

## 4. Rotinas Gratuitas no GitHub Actions

1. **`.github/workflows/ci.yml` (todo PR / push em `main`):**
   - `pytest` contra **serviço `postgres:16-alpine`** + validação Alembic (`upgrade head → downgrade base → upgrade head`).
   - `vitest` + ESLint (`no-restricted-imports`) + `tsc --noEmit` + verificação de *drift* `OpenAPI → openapi-typescript`.
   - `ruff` (incluindo regras `S`)/`bandit`, `pip-audit`, `npm audit --omit=dev --audit-level=high`, Secret Scanning/`gitleaks` e build do Container único.
2. **`.github/workflows/backup-pg.yml` (cron diário — RPO ≤ 24 h / RTO ≤ 2 h):**
   - Executa `pg_dump` lógico **criptografado** fora do container efêmero.
   - **Retenção máxima de 14 dias** (alinhada ao Aviso de Privacidade para *hard delete* LGPD).
   - **Restore drill obrigatório** (`scripts/backup_verify.sh`: `pg_dump → psql` em banco limpo) antes da publicação na Fase 16 e após migrações estruturais relevantes.
3. **`.github/workflows/cleanup-db.yml` (cron diário — `scripts/cleanup_expired.py`):**
   - Deleta em lotes pequenos: `idempotency_keys` (**> 48 h**), `user_sessions` (**> 7 d** pós-expiração/revogação), `reunion_qr_tokens` de sessões encerradas e `invites`/`reunion_sessions` encerrados (**> 30 d** — preservando 100% de `reunions` via `ON DELETE SET NULL`).

---

## 5. Observabilidade, Portabilidade e Evolução

- **Logs estruturados JSON (`stdout`):** campos permitidos (`timestamp_utc`, `level`, `event`, `request_id`, `method`, `route_template`, `status_code`, `duration_ms`, `error_code`). Retenção **30 dias**. Zero PII/tokens/bodies brutos (veja [SECURITY.md](../security/SECURITY.md)).
- **Health checks:** `/healthz` (*liveness*, ≤ 25 ms, sem DB) e `/readyz` (*readiness*, `SELECT 1`, timeout 2 s).
- **Zero *vendor lock-in*:** PostgreSQL padrão, imagem Docker/OCI padrão, variáveis 12-factor e **0 SDKs proprietários de nuvem** no domínio.
- **Escada de evolução além do free tier:** **Nível 0** (ajustar índices, limpeza e polling) → **Nível 1** (migrar exatamente o mesmo Docker + `pg_dump`/restore para outro provedor gratuito ou VPS simples) → **Nível 2** (upgrade pago **somente** após decisão explícita do proprietário).
