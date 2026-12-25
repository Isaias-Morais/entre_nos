# Suíte de Testes (Regressão, E2E e Performance)

Este diretório centraliza os testes de ponta a ponta (E2E) e de carga leve da **Fase 13 (`MVP-16` e `MVP-17`)**. Os testes unitários, de arquitetura, segurança e integração com PostgreSQL real permanecem em `backend/tests/`.

> Use exclusivamente bancos efêmeros (`entrenos_test`) e dados sintéticos (sem PII real).

## 1. Regressão Backend em PostgreSQL Real (`MVP-16`)

Com o PostgreSQL de teste ativo em `127.0.0.1:5433` (`entrenos_test`):

```powershell
cd backend
$env:TEST_DATABASE_URL="postgresql+psycopg://<usuario>:<senha>@127.0.0.1:5433/entrenos_test"
python -m ruff check app tests ../tests/e2e ../tests/perf
python -m bandit -r app -ll
python -m pytest tests -v
```

Inclui `backend/tests/test_tf_and_arq_regression.py` (`ARQ-05` AST, `ARQ-02` com `500` simulado, `TF-04`, `TF-05` edge cases, `TF-07` e stress concorrente de 5 logins Argon2id).

## 2. E2E no Container Único Docker (`MVP-17`)

Build e execução temporária contra `entre_nos_postgres` na rede `entre_nos_default`:

```powershell
docker build -f infrastructure/Dockerfile -t entre-nos:f13-smoke .
docker run -d --name entre_nos_e2e --network entre_nos_default -p 127.0.0.1:18000:8000 `
  -e ENV=test `
  -e APP_ORIGIN=http://127.0.0.1:18000 `
  -e DATABASE_URL=postgresql+psycopg://<usuario>:<senha>@entre_nos_postgres:5432/entrenos_test `
  -e SECRET_KEY=<chave-efemera-32+chars> `
  -e SESSION_COOKIE_SECURE=false `
  -e TRUSTED_PROXY_IPS=127.0.0.1 `
  entre-nos:f13-smoke

$env:BASE_URL="http://127.0.0.1:18000"
python tests/e2e/test_e2e_single_container.py
```

Valida estáticos (`/`, `/entrar`, `/theme-init.js`, `/sw.js`, `/sw-purge.js`, `/manifest.webmanifest`, `/qr-scanner-worker.js`, `/assets/*`), `/api/v1/nao-existe` (`404` JSON), CSP `worker-src 'self'` sem `blob:` / inline e a jornada completa `US-01 -> US-12` (incluindo exclusão unilateral `"Parceiro anterior"` e exclusão bilateral *hard delete*).

## 3. Carga / Latência Leve (`MVP-17`)

### Python (`httpx`)

Reinicie o container `entre_nos_e2e` (ou use uma instância limpa) para resetar os contadores de rate limit em memória e execute:

```powershell
$env:BASE_URL="http://127.0.0.1:18000"
python tests/perf/load_test.py
```

Metas verificadas (`p95`):
- `/healthz`: `<= 25 ms`
- `/readyz`: `<= 150 ms`
- Leituras Home / polling: `<= 300 ms` e payload `<= 20 KB`
- Mutações (`planned-meeting` / `reunion-sessions`): `<= 450 ms`
- Confirmação com lock `FOR UPDATE`: `<= 700 ms`
- Polling simultâneo de 2 clientes no mesmo IP: `0` respostas `429` falsas
- 5 logins Argon2id concorrentes: `0` crash / OOM / `500`

### k6 (equivalente)

```powershell
k6 run -e BASE_URL=http://127.0.0.1:18000 -e SESSION_COOKIE=<cookie> -e SESSION_ID=<uuid> tests/perf/k6_polling.js
```

## 4. Limpeza Obrigatória

Sempre remova o container temporário ao concluir:

```powershell
docker rm -f entre_nos_e2e
```
