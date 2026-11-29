#!/usr/bin/env bash
# Start the instrumented microblog twice: :3001 = staging (Source key), :3002 = prod (Target key).
# Keys are read from the Falcons .env at launch; nothing secret is stored here or echoed.
# Usage: video/app/run_apps.sh [path-to-microblog]   (default ~/oss-microblog)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MB="${1:-$HOME/oss-microblog}"
get() { grep -E "^$1=" "$ROOT/.env" | head -1 | cut -d= -f2- | tr -d '"'"'"; }
API="$(get FLAGSMITH_API_URL)"; API="${API%/}"; [[ "$API" == */api/v1 ]] || API="$API/api/v1"
cd "$MB"
.venv/bin/python -m flask --app microblog db upgrade >/dev/null 2>&1 || true
FLAGSMITH_API_URL="$API/" FLAGSMITH_ENVIRONMENT_KEY="$(get SOURCE_ENV_KEY)" APP_ENV_LABEL=staging \
  .venv/bin/python -m flask --app microblog run --port 3001 --no-reload >/tmp/mb-3001.log 2>&1 &
FLAGSMITH_API_URL="$API/" FLAGSMITH_ENVIRONMENT_KEY="$(get TARGET_ENV_KEY)" APP_ENV_LABEL=prod \
  .venv/bin/python -m flask --app microblog run --port 3002 --no-reload >/tmp/mb-3002.log 2>&1 &
wait
