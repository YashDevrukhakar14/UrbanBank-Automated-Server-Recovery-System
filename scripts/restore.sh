#!/usr/bin/env sh
# Restore a dump produced by scripts/backup.sh. Destructive for current data, so it
# requires the dump path AND --yes. API and worker are stopped during the restore.
#   scripts/restore.sh backups/urbanbank-20261117-120000.dump --yes
set -eu
cd "$(dirname "$0")/.."
dump="${1:-}"
if [ -z "$dump" ] || [ ! -f "$dump" ]; then
  echo "usage: scripts/restore.sh <backup.dump> --yes" >&2; exit 2
fi
if [ "${2:-}" != "--yes" ]; then
  echo "This replaces the current database contents with $dump. Re-run with --yes to confirm." >&2; exit 2
fi
if ! docker compose exec -T postgres pg_restore --list < "$dump" >/dev/null; then
  echo "Backup archive validation failed; database was not changed." >&2
  exit 1
fi
docker compose stop api worker
docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' < "$dump"
docker compose run --rm migrate sh -c "alembic upgrade head"
docker compose start api worker
echo "Restored $dump"
