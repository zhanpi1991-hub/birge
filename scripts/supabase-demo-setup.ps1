# One-time setup of the hosted DEMO database on Supabase: migrate to head, then seed synthetic demo data.
#
#   .\scripts\supabase-demo-setup.ps1            -> CHECK ONLY: validates the target and that it is empty. Changes nothing.
#   .\scripts\supabase-demo-setup.ps1 -Apply     -> check, ask you to type the project ref, then migrate and seed.
#
# Safeguards: the target must be the Supabase session pooler (port 5432) of project yipzqqvcsdormifnlwzm with user
# postgres.yipzqqvcsdormifnlwzm and database "postgres" (checked here and again in supabase_preflight.py); it must contain
# no tables and no alembic_version; it never reads backend/birge.db, demo.db or any other database; --reset is never used;
# the URL is typed hidden, kept only in this process's memory, never written to disk, and scrubbed from all output.
# Every environment variable it touches is saved and restored, so your shell is left as it was.
param([switch]$Apply)
$ErrorActionPreference = "Stop"
$ProjectRef = "yipzqqvcsdormifnlwzm"
$backend = (Resolve-Path (Join-Path $PSScriptRoot "..\backend")).Path
$py = Join-Path $backend ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "backend\.venv not found. Create it and run: pip install -r requirements.txt" }

# Clear everything that could redirect Python, pip or the PostgreSQL client; saved here, restored in 'finally'.
$saved = @{}
$names = @("BIRGE_DATABASE_URL","BIRGE_ENVIRONMENT","BIRGE_DEMO_MODE","BIRGE_SECRET_KEY","BIRGE_MILO_PROVIDER","BIRGE_MILO_API_KEY","BIRGE_AI_PROVIDER","PYTHONPATH","PYTHONHOME","PYTHONSTARTUP","PYTHONUSERBASE","DATABASE_URL")
$names += (Get-ChildItem Env: | Where-Object { $_.Name -like "PG*" -or $_.Name -like "PIP_*" } | ForEach-Object { $_.Name })
foreach ($n in $names) {
    if (Test-Path "Env:$n") { $saved[$n] = (Get-Item "Env:$n").Value; Remove-Item "Env:$n" }
}

try {
    $secure = Read-Host "Paste the Supabase SESSION POOLER connection string for project $ProjectRef (input is hidden)" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $raw = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    $raw = $raw.Trim()

    # --- Validate the target BEFORE anything connects. Messages never echo the URL. ---
    $norm = $raw -replace '^postgres(ql)?(\+psycopg)?://', 'https://'
    try { $u = [Uri]$norm } catch { throw "That is not a valid connection URL." }
    $user = [Uri]::UnescapeDataString($u.UserInfo.Split(':')[0])
    $password = if ($u.UserInfo.Contains(':')) { [Uri]::UnescapeDataString($u.UserInfo.Substring($u.UserInfo.IndexOf(':') + 1)) } else { "" }
    $dbName = $u.AbsolutePath.Trim('/')
    $problems = @()
    if ($raw -notmatch '^postgres(ql)?(\+psycopg)?://') { $problems += "must start with postgresql:// or postgres://" }
    if ($raw -match '\[YOUR-PASSWORD\]' -or -not $password) { $problems += "contains no real password (replace [YOUR-PASSWORD])" }
    if (-not $u.Host.EndsWith(".pooler.supabase.com")) { $problems += "host is not a Supabase pooler (*.pooler.supabase.com)" }
    if ($u.Port -ne 5432) { $problems += "port must be 5432 (session pooler)" }
    if ($user -ne "postgres.$ProjectRef") { $problems += "user must be postgres.$ProjectRef (the birge-demo project)" }
    if ($dbName -ne "postgres") { $problems += "database name must be postgres" }
    if ($problems.Count) { $problems | ForEach-Object { Write-Host "REFUSED: $_" -ForegroundColor Red }; return }
    Write-Host "Target validated: Supabase pooler, project $ProjectRef, database postgres." -ForegroundColor Green
    if ($raw -notmatch 'sslmode=') { $raw = $raw + $(if ($raw.Contains('?')) { '&' } else { '?' }) + 'sslmode=require' }

    . (Join-Path $PSScriptRoot "native-run.ps1")
    # Runs the venv's Python; success is decided by the exit code only, stderr text is shown, the password is scrubbed.
    function Invoke-Py([string[]]$argv) { Invoke-Native -Exe $py -ArgumentList $argv -WorkDir $backend -Scrub @($raw, $password) }

    $env:BIRGE_DATABASE_URL = $raw
    $env:BIRGE_ENVIRONMENT = "demo"
    Push-Location $backend
    try {
        if ((Invoke-Py @("-c", "import psycopg")) -ne 0) {
            # Only into backend\.venv: --require-virtualenv refuses to run outside a venv, --isolated ignores pip config and PIP_* variables.
            Write-Host "Installing the PostgreSQL driver into backend\.venv only (psycopg[binary]) ..."
            if ((Invoke-Py @("-m", "pip", "install", "--isolated", "--require-virtualenv", "--quiet", "psycopg[binary]>=3.3.10")) -ne 0) { throw "could not install the PostgreSQL driver" }
        }
        # The driver must come from this venv, never from a user-level or system site-packages.
        if ((Invoke-Py @("-c", "import psycopg, sys; assert psycopg.__file__.lower().startswith(sys.prefix.lower()), 'psycopg is not from the venv'")) -ne 0) { throw "psycopg is not installed inside backend\.venv" }
        Write-Host "`n[1/4] Read-only check: the target must be the new, empty birge-demo database"
        if ((Invoke-Py @((Join-Path $PSScriptRoot "supabase_preflight.py"), "empty", $ProjectRef)) -ne 0) { throw "Target is not an empty birge-demo database. Nothing was changed." }
        if (-not $Apply) { Write-Host "`nCheck only. Nothing was changed. Re-run with -Apply to migrate and seed." -ForegroundColor Yellow; return }

        if ((Read-Host "`nType the project ref ($ProjectRef) to migrate and seed this database") -ne $ProjectRef) { throw "Aborted. Nothing was changed." }
        Write-Host "`n[2/4] alembic upgrade head"
        if ((Invoke-Py @("-m", "alembic", "upgrade", "head")) -ne 0) { throw "Migration failed. Seed was not run." }
        Write-Host "`n[3/4] Seed synthetic demo data (no --reset)"
        if ((Invoke-Py @("-m", "app.seed", "--confirm-database", "postgres")) -ne 0) { throw "Seed failed." }
        Write-Host "`n[4/4] Final check"
        if ((Invoke-Py @((Join-Path $PSScriptRoot "supabase_preflight.py"), "final", $ProjectRef)) -ne 0) { throw "Final check failed." }
        Write-Host "`nDone. The demo database is migrated and seeded with synthetic data." -ForegroundColor Green
    } finally {
        Pop-Location
    }
} finally {
    foreach ($n in "BIRGE_DATABASE_URL","BIRGE_ENVIRONMENT") { Remove-Item "Env:$n" -ErrorAction SilentlyContinue }
    foreach ($k in $saved.Keys) { Set-Item "Env:$k" $saved[$k] }
    $raw = $null; $password = $null; $secure = $null
}
