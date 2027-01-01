#!/usr/bin/env sh
# Logical backup of the UrbanBank database to ./backups (custom format, compressed).
#   scripts/backup.sh            -> backups/urbanbank-YYYYmmdd-HHMMSS.dump
# Keeps the 14 most recent dumps. Never deletes anything else.
set -eu
cd "$(dirname "$0")/.."
mkdir -p backups
stamp=$(date -u +%Y%m%d-%H%M%S)
out="backups/urbanbank-${stamp}.dump"
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --compress=6' > "$out"
size=$(wc -c < "$out")
if [ "$size" -lt 1024 ]; then
  echo "Backup looks empty ($size bytes); keeping it for inspection: $out" >&2
  exit 1
fi
if ! docker compose exec -T postgres pg_restore --list < "$out" >/dev/null; then
  echo "Backup archive validation failed; keeping it for inspection: $out" >&2
  exit 1
fi
echo "Wrote $out ($size bytes)"
ls -1t backups/urbanbank-*.dump 2>/dev/null | tail -n +15 | while read -r old; do rm -f -- "$old"; echo "Pruned $old"; done
