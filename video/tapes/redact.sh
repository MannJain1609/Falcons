#!/usr/bin/env bash
# Redacts Flagsmith environment keys from piped output for on-screen captures.
# Keys are read from the repo .env at runtime; no secret is stored in this file.
# Usage: some-command 2>&1 | video/tapes/redact.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
get() { grep -E "^$1=" "$ROOT/.env" | head -1 | cut -d= -f2- | tr -d '"'"'"; }
SRC="$(get SOURCE_ENV_KEY)"; TGT="$(get TARGET_ENV_KEY)"
TOK="$(get FLAGSMITH_API_TOKEN)"; MST="$(get FLAGSMITH_MASTER_API_KEY)"
args=()
[ -n "$SRC" ] && args+=(-e "s/${SRC}/<staging key>/g")
[ -n "$TGT" ] && args+=(-e "s/${TGT}/<prod key>/g")
[ -n "$TOK" ] && args+=(-e "s/${TOK}/<api token>/g")
[ -n "$MST" ] && args+=(-e "s/${MST}/<master key>/g")
exec sed -u "${args[@]}"
