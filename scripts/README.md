# Scripts Operacionais e de Automação

Este diretório reúne os 5 scripts utilitários oficiais do projeto **Entre Nós**:

1. **`export_openapi.py`** — Exporta o schema OpenAPI gerado pelo backend FastAPI para validação de contratos e tipagem TypeScript no frontend.
   ```powershell
   cd backend
   python ../scripts/export_openapi.py
   ```

2. **`check_bundle_budget.mjs`** — Valida os orçamentos gzip do `frontend/dist/` (Home `<= 150 KiB`, JS `<= 120 KiB`, CSS `<= 25 KiB`, `/reencontro + uqr <= 15 KiB`, scanner *lazy* + worker `'self' <= 100 KiB`) e invariantes CSP (zero inline e zero `blob:` worker).
   ```powershell
   node scripts/check_bundle_budget.mjs
   ```

3. **`audit_wcag_tokens.mjs`** — Faz parse real dos 4 blocos CSS de `frontend/src/index.css` e valida os 40 pares WCAG 2.1 AA (20 Claro + 20 Escuro, QR `21.00:1`) além da sincronia de `theme-color` com `theme-init.js` e `index.html`.
   ```powershell
   node scripts/audit_wcag_tokens.mjs
   ```

4. **`cleanup_expired.py`** — Limpeza periódica em lotes (`batch_size=500`) das 5 tabelas temporais (`idempotency_keys`, `user_sessions`, `reunion_qr_tokens`, `invites`, `reunion_sessions`), **preservando sempre `reunions`** (`ON DELETE SET NULL`). Suporta `--dry-run` e emite JSON estruturado sem PII.
   ```powershell
   $env:DATABASE_URL="postgresql+psycopg://<usuario>:<senha>@127.0.0.1:5433/entrenos_test"
   python scripts/cleanup_expired.py --dry-run
   python scripts/cleanup_expired.py --batch-size 500
   ```

5. **`backup_verify.sh`** — Executa `pg_dump` (`--format=plain --no-owner --no-privileges`), comprime com `gzip`, criptografa com `gpg` (`AES256`), descriptografa e restaura via `psql` em `VERIFY_DATABASE_URL`, validando a presença das **10 tabelas oficiais**.
   ```bash
   DATABASE_URL="postgresql://<usuario>:<senha>@host:5432/entrenos" \
   VERIFY_DATABASE_URL="postgresql://<usuario>:<senha>@host:5432/entrenos_verify" \
   BACKUP_ENCRYPTION_PASSPHRASE="<passphrase-forte>" \
   bash scripts/backup_verify.sh
   ```

> Nenhum script deve conter credenciais hardcoded. Use sempre variáveis de ambiente (`.env` local ou secrets do provedor/CI).
