#!/usr/bin/env bash
# Run every check against a temporary database, never the one the app uses.
# Usage: ./scripts/test.sh [--fast]     --fast leaves out the browser tests
set -euo pipefail
cd "$(dirname "$0")/.."
NAME="patient-tracker-test-mongo-$$"
LOGS=$(mktemp -d)
cleanup() {
  for job in $(jobs -p); do pkill -P "$job" || true; kill "$job" 2>/dev/null || true; done
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  rm -rf "$LOGS"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
docker run --rm -d --name "$NAME" --ulimit nofile=64000:64000 --tmpfs /data/db \
  -p 127.0.0.1::27017 mongo:7 >/dev/null
URI="mongodb://$(docker port "$NAME" 27017/tcp | head -1)"
SECONDS=0
until docker exec "$NAME" mongosh --quiet --eval 'db.runCommand({ping:1}).ok' >/dev/null 2>&1; do
  [ "$SECONDS" -lt 60 ] || { echo "The test database did not start:"; docker logs "$NAME" 2>&1 | tail -5; exit 1; }
  sleep 0.5
done

(cd backend && .venv/bin/ruff check . && TEST_MONGODB_URI="$URI" .venv/bin/pytest -q) >"$LOGS/backend" 2>&1 & backend=$!
(cd frontend && npm run lint && npm test) >"$LOGS/frontend" 2>&1 & frontend=$!
failed=0
wait "$backend" || failed=1
wait "$frontend" || failed=1
cat "$LOGS/backend" "$LOGS/frontend"
if [ "${1:-}" != --fast ]; then
  (cd frontend && MONGODB_URI="$URI" npm run e2e) || failed=1
fi
[ "$failed" = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit "$failed"
