#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOST="${API_HOST:-127.0.0.1}"
PORT="${API_PORT:-8000}"

if [[ "${1:-}" == "--tailscale" ]]; then
  HOST="0.0.0.0"
fi

if [[ ! -d "$ROOT_DIR/apps/web/build" ]]; then
  echo "Building SvelteKit PWA frontend..."
  pnpm --dir "$ROOT_DIR/apps/web" build
fi

echo "Applying SQLite migrations..."
uv --directory "$ROOT_DIR/services/api" run alembic upgrade head

echo "Starting Kept v1 on http://${HOST}:${PORT}"
exec uv --directory "$ROOT_DIR/services/api" run uvicorn app.main:app --host "$HOST" --port "$PORT"
