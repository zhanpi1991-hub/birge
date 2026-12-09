# Start an isolated demo: API on :8001 using backend/demo.db, web on :3001 (production build).
# Does not touch backend/birge.db or anything running on :8000 / :3000.
$ErrorActionPreference = "Stop"
$root = Join-Path $PSScriptRoot ".."
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"

if (-not (Test-Path (Join-Path $backend "demo.db"))) { & (Join-Path $PSScriptRoot "demo-reset.ps1") }

$env:BIRGE_DATABASE_URL = "sqlite:///./demo.db"
$env:BIRGE_CORS_ORIGINS = "http://localhost:3001,http://127.0.0.1:3001"
$env:BIRGE_DEMO_MODE = "true"   # enables the synthetic role switcher (never allowed in production)
Start-Process -FilePath (Join-Path $backend ".venv\Scripts\python.exe") `
  -ArgumentList "-m","uvicorn","app.main:app","--port","8001" `
  -WorkingDirectory $backend -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $root ".demo-api.log") -RedirectStandardError (Join-Path $root ".demo-api.err.log")

$env:BIRGE_API_URL = "http://127.0.0.1:8001"   # read at build time by the /api rewrite
Push-Location $frontend
npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "frontend build failed" }
Start-Process -FilePath "npm.cmd" -ArgumentList "run","start","--","-p","3001" `
  -WorkingDirectory $frontend -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $root ".demo-web.log") -RedirectStandardError (Join-Path $root ".demo-web.err.log")
Pop-Location

for ($i = 0; $i -lt 30; $i++) {
  try { if ((Invoke-WebRequest "http://localhost:3001/login" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) { break } } catch { Start-Sleep 1 }
}
Write-Host "Demo running: http://localhost:3001/login   (API: http://localhost:8001/api/health)"
