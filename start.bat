@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [AISDO] Creating virtual environment...
    python -m venv .venv
    call .venv\Scripts\pip.exe install -r requirements.txt
)
echo [AISDO] Starting server at http://localhost:8900 ...
.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8900
