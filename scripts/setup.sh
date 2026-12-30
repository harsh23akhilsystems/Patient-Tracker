#!/usr/bin/env bash
# One-time setup: env file, dependencies, database, demo data. Safe to re-run.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f backend/.env ]; then
  secret=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
  sed "s|^JWT_SECRET=.*|JWT_SECRET=${secret}|" backend/.env.example > backend/.env
  chmod 600 backend/.env
  echo "Created backend/.env with a generated JWT_SECRET"
fi

[ -d backend/.venv ] || python3 -m venv backend/.venv
backend/.venv/bin/pip install --quiet -r backend/requirements-dev.txt
(cd frontend && npm install --no-fund --no-audit)
docker compose up -d --wait
(cd backend && .venv/bin/python -m scripts.seed)
echo "Setup complete. Start everything with: ./scripts/dev.sh"
