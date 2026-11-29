#!/usr/bin/env bash
set -euo pipefail

# Repeatable PostgreSQL restore script with mandatory checksum verification and --confirm guard.
# Usage:
#   DATABASE_URL="postgresql://..." ./scripts/restore_db.sh <backup.dump> --confirm

if [ "$#" -ne 2 ] || [ "$2" != "--confirm" ]; then
  echo "Usage: DATABASE_URL=... $0 <backup.dump> --confirm" >&2
  echo "Refusing to overwrite target database without explicit --confirm flag." >&2
  exit 1
fi

DUMP_FILE="$1"
SHA_FILE="${DUMP_FILE}.sha256"

if [ -z "${DATABASE_URL:-}" ]; then
  echo "Error: DATABASE_URL environment variable must be set." >&2
  exit 1
fi

if [ ! -f "${DUMP_FILE}" ]; then
  echo "Error: backup file not found: ${DUMP_FILE}" >&2
  exit 1
fi

if [ ! -f "${SHA_FILE}" ]; then
  echo "Error: checksum manifest not found: ${SHA_FILE}" >&2
  exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum --check "${SHA_FILE}"
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 -c "${SHA_FILE}"
else
  echo "Error: neither sha256sum nor shasum is available." >&2
  exit 1
fi

if ! command -v pg_restore >/dev/null 2>&1; then
  echo "Error: pg_restore is not installed on PATH." >&2
  exit 1
fi

PG_URI="${DATABASE_URL/postgresql+asyncpg:\/\//postgresql:\/\/}"

pg_restore \
  --clean \
  --if-exists \
  --no-owner \
  --no-privileges \
  --exit-on-error \
  --dbname="${PG_URI}" \
  "${DUMP_FILE}"

echo "Restore completed successfully from ${DUMP_FILE}"
