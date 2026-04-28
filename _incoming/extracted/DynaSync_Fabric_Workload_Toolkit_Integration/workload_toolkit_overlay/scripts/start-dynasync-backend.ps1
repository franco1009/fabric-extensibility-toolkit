$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\..\dynasync_engine\backend"
if (Test-Path ".\venv\Scripts\Activate.ps1") { . .\venv\Scripts\Activate.ps1 }
elseif (Test-Path ".\.venv\Scripts\Activate.ps1") { . .\.venv\Scripts\Activate.ps1 }
else { python -m venv venv; . .\venv\Scripts\Activate.ps1 }
python -m pip install -r requirements.txt
$env:DYNASYNC_EXECUTION_MODE="real"
$env:DYNASYNC_DEBUG_HTTP="1"
$env:DYNASYNC_ONELAKE_MODE="onelake"
$env:DYNASYNC_AUTO_SYNC_ENABLED="true"
$env:DYNASYNC_SYNC_INTERVAL_SECONDS="60"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
