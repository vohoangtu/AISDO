#!/usr/bin/env bash
set -e
cd /home/fox/Projects/AISDO
exec .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8900
