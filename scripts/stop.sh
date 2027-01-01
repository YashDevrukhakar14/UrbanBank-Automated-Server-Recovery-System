#!/usr/bin/env sh
# Stop the stack safely. Data volumes are kept unless --delete-data is given and confirmed.
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" = "--delete-data" ]; then
  printf "Delete ALL UrbanBank data volumes (database, metrics, dashboards)? Type 'delete' to confirm: "
  read -r answer
  [ "$answer" = "delete" ] || { echo "Aborted."; exit 1; }
  docker compose --profile ci down -v
else
  docker compose --profile ci down
  echo "Stopped. Data volumes kept."
fi
