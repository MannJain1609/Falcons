#!/usr/bin/env bash
# Re-seed BOTH demo scenarios (run before every take). Prints one line, never values.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
uv run --quiet python scripts/demo_seed.py >/dev/null 2>&1
uv run --quiet python docs/oss-app/seed_app_flags.py >/dev/null 2>&1
echo "reseeded"
