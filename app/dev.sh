#!/usr/bin/env bash
# Starts the backend (uvicorn, port 8000) and the frontend (ng serve, port 4200) together.
# Ctrl-C stops both. Run from anywhere: app/dev.sh
# Works on macOS and Linux, and on Windows in Git Bash.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN*) windows=1 ;;
  *) windows=0 ;;
esac

for tool in uv node npx; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "error: $tool not found on PATH; see app/README.md (Run it)" >&2
    exit 1
  fi
done
node_major="$(node -p 'process.versions.node.split(".")[0]')"
if (( node_major < 22 )); then
  echo "error: Node $(node -v) is too old; the frontend needs Node 24 (app/frontend/.nvmrc)" >&2
  exit 1
fi
if [[ ! -f "$APP_DIR/backend/.env" ]]; then
  echo "error: app/backend/.env is missing; run: cp app/backend/.env.example app/backend/.env" >&2
  exit 1
fi
if [[ ! -d "$APP_DIR/frontend/node_modules" ]]; then
  echo "error: frontend packages are missing; run: (cd app/frontend && npm ci)" >&2
  exit 1
fi

# Trust the operating system's certificates too, so `uv run` can download packages behind
# antivirus or proxy HTTPS inspection. Set UV_SYSTEM_CERTS=false to turn this off.
export UV_SYSTEM_CERTS="${UV_SYSTEM_CERTS:-true}"

backend=""
frontend=""

# On exit, stop both servers and whatever they spawned. On Windows, `kill` does not reach
# native grandchildren (uvicorn's Python processes, node), which would keep the ports busy,
# so kill each process tree with taskkill instead.
stop_all() {
  trap - EXIT INT TERM
  if (( windows )); then
    for pid in $backend $frontend; do
      if [[ -r "/proc/$pid/winpid" ]]; then
        taskkill //F //T //PID "$(cat "/proc/$pid/winpid")" >/dev/null 2>&1 || true
      fi
    done
  fi
  kill 0 2>/dev/null || true
  wait 2>/dev/null || true
}
trap stop_all EXIT INT TERM

# `exec` makes each server the background job itself, so its PID is the one to stop.
(cd "$APP_DIR/backend" && exec uv run --env-file .env uvicorn para_oracle.main:app --reload --reload-dir para_oracle --port 8000) &
backend=$!
(cd "$APP_DIR/frontend" && exec npx ng serve) &
frontend=$!

# Stop everything as soon as either server exits, e.g. on a backend startup error.
# (macOS bash 3.2 has no `wait -n`, hence the polling.)
while kill -0 "$backend" 2>/dev/null && kill -0 "$frontend" 2>/dev/null; do
  sleep 1
done
