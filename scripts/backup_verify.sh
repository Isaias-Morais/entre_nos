#!/usr/bin/env bash
# Entre Nós — Backup criptografado (AES-256) e verificação de restore em banco isolado.
#
# Variáveis obrigatórias:
#   DATABASE_URL                 URL PostgreSQL de origem (postgresql:// ou postgresql+psycopg://)
#   VERIFY_DATABASE_URL          URL PostgreSQL isolada/vazia para o restore drill
#   BACKUP_ENCRYPTION_PASSPHRASE Senha simétrica forte usada pelo gpg (AES256)
#
# Dependências: pg_dump, psql, gpg, gzip

set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL é obrigatória}"
: "${VERIFY_DATABASE_URL:?VERIFY_DATABASE_URL é obrigatória}"
: "${BACKUP_ENCRYPTION_PASSPHRASE:?BACKUP_ENCRYPTION_PASSPHRASE é obrigatória}"

normalize_dsn() {
  local raw="$1"
  echo "${raw/#postgresql+psycopg:\/\//postgresql://}"
}

SRC_DSN="$(normalize_dsn "$DATABASE_URL")"
VERIFY_DSN="$(normalize_dsn "$VERIFY_DATABASE_URL")"

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

DUMP_GZ="$TMP_DIR/backup.sql.gz"
DUMP_GPG="$TMP_DIR/backup.sql.gz.gpg"
RESTORE_SQL="$TMP_DIR/restore.sql"

echo "[backup_verify] Executando pg_dump (plain, no-owner, no-privileges)..."
pg_dump --format=plain --no-owner --no-privileges "$SRC_DSN" | gzip -9 > "$DUMP_GZ"

echo "[backup_verify] Criptografando com gpg AES256..."
gpg --batch --yes --pinentry-mode loopback \
  --passphrase-fd 3 \
  --symmetric --cipher-algo AES256 \
  --output "$DUMP_GPG" "$DUMP_GZ" 3<<<"$BACKUP_ENCRYPTION_PASSPHRASE"
rm -f "$DUMP_GZ"

echo "[backup_verify] Descriptografando para restore drill..."
gpg --batch --yes --pinentry-mode loopback \
  --passphrase-fd 3 \
  --decrypt \
  --output "$TMP_DIR/decrypted.sql.gz" "$DUMP_GPG" 3<<<"$BACKUP_ENCRYPTION_PASSPHRASE"
gzip -dc "$TMP_DIR/decrypted.sql.gz" > "$RESTORE_SQL"

echo "[backup_verify] Restaurando em VERIFY_DATABASE_URL..."
psql -v ON_ERROR_STOP=1 "$VERIFY_DSN" < "$RESTORE_SQL" > /dev/null

REQUIRED_TABLES=(
  users
  user_sessions
  pairs
  pair_members
  planned_meetings
  invites
  reunion_sessions
  reunion_qr_tokens
  reunions
  idempotency_keys
  push_subscriptions
)

echo "[backup_verify] Verificando presença das 11 tabelas oficiais..."
MISSING=0
for table in "${REQUIRED_TABLES[@]}"; do
  EXISTS="$(psql -tAc "SELECT to_regclass('public.${table}') IS NOT NULL;" "$VERIFY_DSN" | tr -d '[:space:]')"
  if [[ "$EXISTS" != "t" ]]; then
    echo "[backup_verify] ERRO: tabela ausente após restore: ${table}" >&2
    MISSING=1
  fi
done

if [[ "$MISSING" -ne 0 ]]; then
  exit 1
fi

echo "[backup_verify] OK: backup criptografado e restore drill validaram todas as 11 tabelas."
