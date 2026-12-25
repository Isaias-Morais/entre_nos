# Checklist de Deploy Custo Zero (`R$ 0,00/mês`) — Fase 16 (`MVP-21` e `MVP-22`)

> **Objetivo:** Publicar o **Container único** do **Entre Nós** em qualquer provedor PaaS + PostgreSQL **100% gratuito e agnóstico** (*zero vendor lock-in*, zero SDK proprietário), ativando backups criptografados (`14 d`), limpezas diárias e monitoramento de cotas (`70%` / `80%`) até a tag **`v1.0.0-mvp`**.  
> **Referências:** [DEPLOYMENT.md](./DEPLOYMENT.md) · [AUDIT_F14.md](../security/AUDIT_F14.md) · [PILOT_HOMOLOGATION_F15.md](../testing/PILOT_HOMOLOGATION_F15.md)

---

## 1. Repositório GitHub e Governança (antes do 1º deploy)

- [ ] Criar repositório privado ou público no GitHub (`entre_nos`) e configurar `git remote add origin <URL>`.
- [ ] Remover ou decidir sobre o arquivo legado `main.py` da raiz (template antigo do PyCharm, não rastreado).
- [ ] Fazer push da branch `main`: `git push -u origin main`.
- [ ] Confirmar primeiro run verde de **`.github/workflows/ci.yml`** (incluindo `secret-scan`, `backend`, `frontend`, `openapi-drift`, `docker-smoke` e **`pip-audit`** no Linux `ubuntu-latest`).
- [ ] Proteger branch **`main`** (*Branch protection rules*): exigir PR + CI verde antes de merge.
- [ ] Habilitar **Secret Scanning** e **Push Protection** (se disponível para o plano do repositório) e **Private vulnerability reporting**.

---

## 2. Geração de Segredos de Produção (nunca commitar!)

Gere valores distintos e criptograficamente aleatórios (≥ 256 bits) diretamente no seu terminal e salve no gerenciador de senhas:

```bash
# SECRET_KEY (>= 32 chars; abaixo gera 64 chars hex / 256 bits)
python -c "import secrets; print(secrets.token_hex(32))"

# BACKUP_ENCRYPTION_PASSPHRASE (256 bits)
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

---

## 3. Banco PostgreSQL 16 e PaaS do Container Único (`R$ 0,00/mês`)

Escolha um provedor com **tier gratuito sem cartão de crédito obrigatório** (ou cota estrita R$ 0,00):
- **Banco:** **PostgreSQL 16** com suporte a `TIMESTAMPTZ` UTC e `gen_random_uuid()` (embutido no PG 13+).
- **Aplicação:** build direto a partir de **`infrastructure/Dockerfile`** (multi-stage não-root, `python:3.12-slim`, sem Node na imagem final, porta **`8000`**).
- **Requisitos mínimos:** `256–512 MB RAM`, `1` instância, pool PostgreSQL **`≤ 8` conexões** (`pool_size=5, max_overflow=3`).

### Variáveis de Ambiente de Produção (obrigatórias)

| Variável | Valor em Produção | Observação |
| :--- | :--- | :--- |
| `ENV` | `production` | Ativa validação *fail-fast*, `HSTS`, cookie `Secure` e oculta `/docs`/`/redoc`/`/openapi.json`. |
| `DATABASE_URL` | `postgresql+psycopg://<user>:<pass>@<host>:5432/<db>?sslmode=require` | Driver **síncrono `psycopg` v3**; **zero** placeholder (`TROQUE_...`). |
| `SECRET_KEY` | `<64+ chars aleatórios>` | Derivação HMAC do CSRF, QR dinâmico e código curto. |
| `APP_ORIGIN` | `https://<seu-dominio-real>` | Sem barra final (`/`). Usado em validação `Origin`/`Referer` e links de convite. |
| `SESSION_COOKIE_SECURE` | `true` | Obrigatório em `ENV=production`. |
| `DB_POOL_SIZE` | `5` | Mantém teto `<= 8` com `DB_MAX_OVERFLOW=3`. |
| `DB_MAX_OVERFLOW` | `3` | Soma `5 + 3 = 8`. |
| `MAX_HASH_CONCURRENCY` | `2` | `2` para `256 MB RAM` (~38 MiB pico); até `3` em `512 MB RAM`. |
| `TRUSTED_PROXY_IPS` | `<IP/CIDR do proxy do PaaS>` | Garante IP real sem permitir *spoofing* de `X-Forwarded-For`. |
| `PORT` | `8000` | Porta exposta pelo `uvicorn` no Dockerfile. |

### Migração Inicial e Smoke Test
- [ ] Rodar **`alembic upgrade head`** dentro de `backend/` apontando para o `DATABASE_URL` de produção (cria as 10 tabelas + índices parciais).
- [ ] Conferir **`GET /healthz`** → `200 {"status": "ok"}` (`Cache-Control: no-store`).
- [ ] Conferir **`GET /readyz`** → `200` (confirma `SELECT 1` no PostgreSQL).

---

## 4. Verificação de HTTPS, TLS, Cabeçalhos e Rotas

Substitua `<URL>` pelo domínio HTTPS final e execute:

```bash
curl -sI https://<URL>/ | grep -iE "http/|strict-transport|content-security|x-content-type|referrer-policy|permissions-policy|x-frame|cache-control"
curl -si https://<URL>/api/v1/nao-existe
```

- [ ] **HTTPS / TLS `1.2+`** ativo e HTTP redirecionando para HTTPS.
- [ ] **`Strict-Transport-Security`** presente (`max-age=31536000; includeSubDomains`).
- [ ] **`Content-Security-Policy`** inclui `script-src 'self'`, `style-src 'self'`, **`worker-src 'self'`** (sem `blob:`!) e `media-src 'self' blob:`.
- [ ] **`X-Content-Type-Options: nosniff`**, **`Referrer-Policy: no-referrer`**, **`Permissions-Policy: camera=(self), ...`**, **`X-Frame-Options: DENY`**.
- [ ] **`GET /api/v1/nao-existe`** retorna **`404` JSON (`NOT_FOUND`)** com `Cache-Control: no-store` e `X-Request-ID` (nunca `index.html`).
- [ ] **`/docs`**, **`/redoc`** e **`/openapi.json`** não expõem Swagger/OpenAPI em `ENV=production`.
- [ ] DevTools Network em navegador real: **`0` violações CSP**, **`0` requisições de analytics/terceiros** e Service Worker com `/api/v1/*` em `NetworkOnly`.

---

## 5. Ativar Rotinas Gratuitas no GitHub Actions (`MVP-22`)

Cadastre em *Settings → Secrets and variables → Actions*:
- **`DATABASE_URL`** — URI PostgreSQL de produção (para `pg_dump` e `cleanup_expired.py`; *nota:* o `pg_dump` usa URI `postgresql://...`, sem `+psycopg` — ou adapte a string no secret/workflow se necessário!).
  > [!IMPORTANT]
  > O `scripts/cleanup_expired.py` aceita `postgresql://` ou `postgresql+psycopg://`, mas o CLI nativo **`pg_dump`** aceita apenas **`postgresql://...`**. Cadastre **`DATABASE_URL`** no GitHub Secrets usando **`postgresql://...`** para que ambos os workflows funcionem sem erro!
- **`BACKUP_ENCRYPTION_PASSPHRASE`** — senha simétrica AES-256 gerada no passo 2.

- [ ] Disparar manualmente **`.github/workflows/cleanup-db.yml`** com `dry_run: true` e confirmar saída JSON limpa sem PII.
- [ ] Disparar manualmente **`.github/workflows/backup-pg.yml`** e confirmar:
  - Artifact criptografado `.sql.gz.gpg` criado com **`retention-days: 14`** (alinhado à LGPD).
  - Job **`restore-drill`** verde (`scripts/backup_verify.sh` validando as **10 tabelas oficiais** em `postgres:16-alpine` efêmero).
- [ ] Confirmar execução agendada dos crons diários (`03:00 UTC` backup · `04:00 UTC` limpeza).

---

## 6. Monitoramento de Cotas Gratuitas (`70%` / `80%`)

Revise mensalmente o painel do PaaS, do PostgreSQL e do GitHub Actions (meta estrita **`R$ 0,00/mês`**):

| Recurso | Atenção (`70%`) | Ação Obrigatória (`80%`) |
| :--- | :--- | :--- |
| Armazenamento PostgreSQL | Avaliar volume de histórico e confirmar cron `cleanup-db.yml` | Forçar limpeza de lotes + `VACUUM` ou migrar banco gratuito |
| Horas de *compute* / banda HTTP | Conferir se polling está pausando em `document.hidden` | Otimizar polling/payloads ou migrar container |
| Minutos GitHub Actions | Reduzir triggers duplicados se necessário | Ajustar agenda semanal / cache de deps |

*(Escada de evolução: Nível 0 otimizar → Nível 1 migrar mesmo Docker + `pg_dump`/restore → Nível 2 upgrade pago apenas por decisão explícita do proprietário.)*

---

## 7. Checklist Final para a Tag `v1.0.0-mvp`

- [ ] Fase 15 (`PILOT_HOMOLOGATION_F15.md`) concluída com **`SUS ≥ 75`** e zero bugs críticos abertos.
- [ ] `pip-audit` verde no CI Linux (`ubuntu-latest`) e `npm audit --omit=dev --audit-level=high` com `0 vulnerabilities`.
- [ ] `MVP-20`, `MVP-21` e `MVP-22` atualizados para **`Concluído`** em `docs/product/MVP_ROADMAP.md`.
- [ ] Entrada final **`## [1.0.0-mvp]`** registrada em `docs/CHANGELOG.md`.
- [ ] Tag criada: `git tag -a v1.0.0-mvp -m "Entre Nós MVP v1.0.0"` e enviada ao remoto (`git push origin v1.0.0-mvp`).
