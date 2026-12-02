$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path ".venv")) {
  python -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt
$env:CPABE_BACKEND = if ($env:CPABE_BACKEND) { $env:CPABE_BACKEND } else { "compat" }
$port = if ($env:APP_PORT) { $env:APP_PORT } else { "1738" }
& ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port $port --reload

