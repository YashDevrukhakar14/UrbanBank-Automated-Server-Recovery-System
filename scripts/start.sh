#!/usr/bin/env sh
# One-command start on Linux/macOS:  scripts/start.sh [--dev] [--ci]
set -eu
cd "$(dirname "$0")/.."
files="-f docker-compose.yml"
profiles=""
for arg in "$@"; do
  case "$arg" in
    --dev) files="$files -f docker-compose.dev.yml" ;;
    --ci) profiles="--profile ci" ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done
python3 scripts/init_env.py
python3 scripts/check_prereqs.py
# shellcheck disable=SC2086
docker compose $files $profiles up -d --build
python3 scripts/healthcheck.py --wait 180
cat <<'EOF'

Console     http://localhost:8080   (password: DEMO_USER_PASSWORD in .env)
API docs    http://localhost:8080/api/docs
Grafana     http://localhost:3001   (admin / GRAFANA_ADMIN_PASSWORD in .env)
Prometheus  http://localhost:9090
EOF
