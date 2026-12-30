#!/usr/bin/env bash
# Give the running app a temporary public HTTPS address, so patients' phones can open it.
# Waits up to a minute for the app to start. Ctrl+C here takes the address offline again.
# Usage: [API_PORT=8000] ./scripts/share.sh
set -euo pipefail
cd "$(dirname "$0")/.."
API="http://127.0.0.1:${API_PORT:-8000}"
WEB_PORT=4180

command -v cloudflared >/dev/null || { echo "Install cloudflared first."; exit 1; }
app_running() { [ "$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$API/api/visit")" = 422 ]; }
SECONDS=0
until app_running; do
  [ "$SECONDS" -lt 60 ] || {
    echo "The app is not running on $API. Start it first (Ctrl+Shift+B in VS Code)."; exit 1; }
  sleep 1
done
if (exec 3<>"/dev/tcp/localhost/$WEB_PORT") 2>/dev/null; then
  echo "Phone sharing is already running (port $WEB_PORT is in use). Stop it first to start again."; exit 1
fi
echo "Checking for easy passwords..."
(cd backend && .venv/bin/python -m scripts.manage check-passwords)

rm -f backend/.public_url
# A built copy is shared, not the development server.
(cd frontend && npx vite build --logLevel warn)
# The API reads this file, so links made on any dashboard use the public address.
URL_FILE=backend/.public_url
trap 'trap - EXIT INT TERM; rm -f "$URL_FILE"; kill 0' EXIT INT TERM
(cd frontend && VITE_API_TARGET="$API" VITE_ALLOWED_HOSTS=.trycloudflare.com \
  exec npx vite preview --port "$WEB_PORT" --logLevel warn) &
# Runs until cloudflared stops or its address dies, which happens when the computer sleeps.
serve_address() {
  local line url found
  while IFS= read -r line; do
    if [[ ! -e $URL_FILE && $line =~ https://[a-z0-9]+(-[a-z0-9]+)+\.trycloudflare\.com ]]; then
      url="${BASH_REMATCH[0]}"
      # Looking a new address up too early makes DNS servers remember it as missing, so ask
      # Cloudflare's own DNS until it is there, and only then let anyone use it.
      found=
      for _ in {1..30}; do
        curl -s -m 5 -H 'accept: application/dns-json' \
          "https://cloudflare-dns.com/dns-query?name=${url#https://}&type=A" | grep -q '"Answer"' && found=1 && break
        sleep 2
      done
      sleep 5
      echo "$url" > "$URL_FILE"
      printf '\n  READY: %s\n  Now press "Send on WhatsApp" on your dashboard. Keep this running.\n\n' "$url"
      [ "$found" ] || echo "  WARNING: this address could not be looked up yet. Open it on a phone before sending links."
    elif [[ $line == *"Tunnel not found"* ]]; then
      return
    elif [[ $line == *" ERR "* || $line == *rror* ]]; then
      echo "$line"
    fi
  done
}

while true; do
  echo "Getting a public address..."
  exec 3< <(exec cloudflared tunnel --url "http://localhost:$WEB_PORT" 2>&1)
  tunnel=$!
  serve_address <&3
  rm -f "$URL_FILE"
  kill "$tunnel" 2>/dev/null || true
  exec 3<&-
  echo "The public address stopped working. Links already sent are dead: send them again after READY."
  sleep 15
done &
wait -n
