#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -f ".venv/bin/python" ]; then
    echo "[AISDO] Creating virtual environment..."
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
fi

export AISDO_COOKIE_SECURE=0
export AISDO_ADMIN_TOKEN="${AISDO_ADMIN_TOKEN:-fox@123}"
export AISDO_GATE_PIN="${AISDO_GATE_PIN:-fox@123}"

echo "[AISDO] Starting server at http://localhost:8900 ..."
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8900
