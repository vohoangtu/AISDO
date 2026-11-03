Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[AISDO] Creating virtual environment..."
    python -m venv .venv
    & .\.venv\Scripts\pip.exe install -r requirements.txt
}
if (-not $env:AISDO_ADMIN_TOKEN) { $env:AISDO_ADMIN_TOKEN = "fox@123" }
if (-not $env:AISDO_GATE_PIN) { $env:AISDO_GATE_PIN = "fox@123" }
Write-Host "[AISDO] Starting server at http://localhost:8900 ..."
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8900
