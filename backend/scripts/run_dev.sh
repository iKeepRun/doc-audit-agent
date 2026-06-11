#!/usr/bin/env bash
# Run the dev server (loads .env first).
# Usage: ./scripts/run_dev.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
else
  echo "[run_dev.sh] No .env found; copy .env.example to .env first." >&2
  exit 1
fi

exec uv run uvicorn doc_audit_agent.main:app \
  --reload \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --log-level "${LOG_LEVEL:-info}"
