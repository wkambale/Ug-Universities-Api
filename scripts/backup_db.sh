#!/usr/bin/env bash
set -euo pipefail

# Repeatable PostgreSQL backup script with SHA-256 integrity manifest.
# Usage:
#   DATABASE_URL="postgresql://..." ./scripts/backup_db.sh [output_directory]

if [ -z "${DATABASE_URL:-}" ]; then
  echo "Error: DATABASE_URL environment variable must be set." >&2
  exit 1
fi

OUTPUT_DIR="${1:-./backups}"
mkdir -p "${OUTPUT_DIR}"
chmod 700 "${OUTPUT_DIR}"

PG_URI="${DATABASE_URL/postgresql+asyncpg:\/\//postgresql:\/\/}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DUMP_FILE="${OUTPUT_DIR}/africa-universities-${TIMESTAMP}.dump"
SHA_FILE="${DUMP_FILE}.sha256"

if ! command -v pg_dump >/dev/null 2>&1; then
  echo "Error: pg_dump is not installed on PATH." >&2
  exit 1
fi

umask 077
pg_dump \
  --format=custom \
  --no-owner \
  --no-privileges \
  --file="${DUMP_FILE}" \
  "${PG_URI}"

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${DUMP_FILE}" > "${SHA_FILE}"
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 "${DUMP_FILE}" > "${SHA_FILE}"
else
  echo "Error: neither sha256sum nor shasum is available." >&2
  exit 1
fi

echo "Backup written to ${DUMP_FILE}"
echo "Checksum written to ${SHA_FILE}"
