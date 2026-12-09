# Restore the throwaway demo database (backend/demo.db) to the pristine synthetic dataset.
# Hard-coded to demo.db: it can never touch backend/birge.db. All data is synthetic.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\backend")
$env:BIRGE_DATABASE_URL = "sqlite:///./demo.db"
& .\.venv\Scripts\python.exe -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "migration failed" }
& .\.venv\Scripts\python.exe -m app.seed --reset --yes
if ($LASTEXITCODE -ne 0) { throw "seed failed" }
Write-Host "Demo database ready (backend/demo.db). Sign in with the accounts in docs/DEMO_GUIDE.md."
