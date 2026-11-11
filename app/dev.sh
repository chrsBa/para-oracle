#!/usr/bin/env bash
# Starts the backend (uvicorn, port 8000) and the frontend (ng serve, port 4200) together.
# Ctrl-C stops both. Run from anywhere: app/dev.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ ! -f "$APP_DIR/backend/.env" ]]; then
  echo "error: app/backend/.env is missing; run: cp app/backend/.env.example app/backend/.env" >&2
  exit 1
fi
if [[ ! -d "$APP_DIR/frontend/node_modules" ]]; then
  echo "error: frontend packages are missing; run: (cd app/frontend && npm ci)" >&2
  exit 1
fi

# On exit, stop both servers and whatever they spawned.
trap 'trap - EXIT INT TERM; kill 0 2>/dev/null; wait' EXIT INT TERM

(cd "$APP_DIR/backend" && uv run --env-file .env uvicorn para_oracle.main:app --reload --reload-dir para_oracle --port 8000) &
backend=$!
(cd "$APP_DIR/frontend" && npx ng serve) &
frontend=$!

# Stop everything as soon as either server exits, e.g. on a backend startup error.
# (macOS bash 3.2 has no `wait -n`, hence the polling.)
while kill -0 "$backend" 2>/dev/null && kill -0 "$frontend" 2>/dev/null; do
  sleep 1
done
