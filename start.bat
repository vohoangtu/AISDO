@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [AISDO] Creating virtual environment...
    python -m venv .venv
    call .venv\Scripts\pip.exe install -r requirements.txt
)
if "%AISDO_ADMIN_TOKEN%"=="" set AISDO_ADMIN_TOKEN=fox@123
if "%AISDO_GATE_PIN%"=="" set AISDO_GATE_PIN=fox@123
echo [AISDO] Starting server at http://localhost:8900 ...
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8900
