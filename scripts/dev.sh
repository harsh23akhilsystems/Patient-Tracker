#!/usr/bin/env bash
# Run database, API and web app together. Ctrl+C stops the API and web app.
# Usage: [API_PORT=8000] ./scripts/dev.sh [--seed]   (--seed resets demo appointments to "now")
set -euo pipefail
cd "$(dirname "$0")/.."
API_PORT="${API_PORT:-8000}"

docker compose up -d --wait
if [ "${1:-}" = "--seed" ]; then (cd backend && .venv/bin/python -m scripts.seed); fi

trap 'trap - EXIT INT TERM; kill 0' EXIT INT TERM
(cd backend && exec .venv/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port "$API_PORT" --reload --reload-dir app) &
(cd frontend && VITE_API_TARGET="http://127.0.0.1:$API_PORT" exec npm run dev) &
wait -n
