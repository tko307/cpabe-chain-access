#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found, installing system packages..."
  sudo apt-get update
  sudo apt-get install -y python3 python3-venv python3-pip
fi

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

PORT="${APP_PORT:-1738}"
echo "Starting CP-ABE dispatch data sharing service on port ${PORT}"
CPABE_BACKEND="${CPABE_BACKEND:-compat}" \
APP_PORT="${PORT}" \
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"

