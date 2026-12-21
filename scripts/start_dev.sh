#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "Checking MongoDB on localhost:27017..."
if ! mongosh --eval "db.runCommand({ ping: 1 })" --quiet >/dev/null 2>&1; then
  echo "MongoDB is not reachable on localhost:27017. Please start mongod first."
  exit 1
fi

echo "Seeding default admin user..."
(cd "$BACKEND_DIR" && ./venv/bin/python "$ROOT_DIR/scripts/seed_admin.py")

cleanup() {
  echo "Stopping dev servers..."
  kill "${BACKEND_PID:-0}" "${FRONTEND_PID:-0}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting FastAPI backend on http://localhost:8000 ..."
(cd "$BACKEND_DIR" && ./venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000) &
BACKEND_PID=$!

echo "Starting Next.js frontend on http://localhost:3000 ..."
(cd "$FRONTEND_DIR" && npm run dev) &
FRONTEND_PID=$!

wait "$BACKEND_PID" "$FRONTEND_PID"
