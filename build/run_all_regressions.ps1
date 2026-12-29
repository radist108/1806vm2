Set-Location C:\1806VM2
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = (Get-Location).Path

$stamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
$logDir = Join-Path (Get-Location) "build"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$logFile = Join-Path $logDir "regression_last.log"

$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("=== REGRESSION RUN: $stamp ===")

$caseCount = (Get-ChildItem -Path "tests\fixtures\spec_cases" -Recurse -File -Filter "*.mac" -ErrorAction SilentlyContinue | Measure-Object).Count
$lines.Add("Accumulated .mac spec cases: $caseCount")

$failed = 0

function Invoke-Step([string]$Title, [string[]]$Cmd, [switch]$NonBlocking) {
    $script:lines.Add("--- $Title ---")
    Write-Host "[RUN] $Title"
    $out = & $Cmd[0] $Cmd[1..($Cmd.Length - 1)] 2>&1
    $code = $LASTEXITCODE
    foreach ($l in $out) { $script:lines.Add([string]$l) }
    if ($NonBlocking) {
        $script:lines.Add("WARN_EXIT=$code")
        Write-Host "[WARN] $Title (exit=$code)"
    } else {
        $script:lines.Add("EXIT=$code")
        if ($code -ne 0) { $script:failed++ }
        Write-Host "[DONE] $Title (exit=$code)"
    }
}

Invoke-Step "unittest discover tests" @("python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v")

foreach ($extra in @(
    "tests\test_macro11_parity.py",
    "build\run_m11_canon_tests.py",
    "build\test_macro11_consts_edge_cases.py"
)) {
    if (Test-Path $extra) {
        Invoke-Step "extra: $extra" @("python", $extra)
    } else {
        $lines.Add("[SKIP] Missing $extra")
    }
}
$liveRunner = "tools\run_tests_live.py"
if (Test-Path $liveRunner) {
    Invoke-Step "diagnostic: $liveRunner" @("python", $liveRunner) -NonBlocking
} else {
    $lines.Add("[SKIP] Missing $liveRunner")
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($logFile, ($lines -join "`n") + "`n", $utf8NoBom)

Write-Host "Log: $logFile (cases=$caseCount, failed_steps=$failed)"
if ($failed -ne 0) { exit 1 }