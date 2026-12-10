# Helper for scripts/supabase-demo-setup.ps1 (dot-sourced; also exercised by backend/tests/test_deploy_scripts.py).
#
# Why this exists: in Windows PowerShell 5.1, `& python ... 2>&1` wraps every stderr line in an ErrorRecord, so ordinary
# progress output (alembic and pip log to stderr) shows up as "NativeCommandError" and can abort the script under
# $ErrorActionPreference = "Stop". Here the child process is started directly, stdout and stderr are captured as plain text,
# and success or failure is decided ONLY by the exit code. Stderr text is always shown, so real errors are never hidden.

function ConvertTo-ArgumentString([string[]]$Items) {
    ($Items | ForEach-Object {
        if ($_ -eq "") { '""' }
        elseif ($_ -match '[\s"]') { '"' + ($_ -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"' }
        else { $_ }
    }) -join " "
}

# Runs $Exe with $ArgumentList in $WorkDir (inherits the current environment). Prints stdout, then stderr, with every
# non-empty string in $Scrub replaced by ***. Returns the process exit code.
function Invoke-Native([string]$Exe, [string[]]$ArgumentList, [string]$WorkDir, [string[]]$Scrub = @()) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $Exe
    $psi.Arguments = ConvertTo-ArgumentString $ArgumentList
    $psi.WorkingDirectory = $WorkDir
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8"
    $psi.StandardOutputEncoding = [Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [Text.Encoding]::UTF8
    $proc = [System.Diagnostics.Process]::Start($psi)
    $outTask = $proc.StandardOutput.ReadToEndAsync()   # read both streams concurrently: avoids a pipe-full deadlock
    $errTask = $proc.StandardError.ReadToEndAsync()
    $proc.WaitForExit()
    $text = @($outTask.Result, $errTask.Result)
    foreach ($s in $Scrub) {
        if ($s) { $text = $text | ForEach-Object { $_.Replace($s, "***").Replace([Uri]::EscapeDataString($s), "***") } }
    }
    if ($text[0].Trim()) { Write-Host $text[0].TrimEnd() }
    if ($text[1].Trim()) { Write-Host $text[1].TrimEnd() }
    return $proc.ExitCode
}
