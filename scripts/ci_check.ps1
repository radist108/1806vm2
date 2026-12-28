$ErrorActionPreference = "Stop"
$env:PYTHONPATH = "C:\1806VM2"

function Invoke-Step([string]$Label, [scriptblock]$Action) {
    & $Action
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE"
    }
}

Invoke-Step "py_compile" {
    python -m py_compile `
        C:\1806VM2\core\diagnostics.py `
        C:\1806VM2\core\pipeline_1806.py `
        C:\1806VM2\build\macro_regression_suite.py `
        C:\1806VM2\build\macro_regression_suite_v2.py `
        C:\1806VM2\build\golden_suite.py
}

Invoke-Step "MACRO_SUITE" {
    python C:\1806VM2\build\macro_regression_suite.py
}

Invoke-Step "MACRO_SUITE_V2" {
    python C:\1806VM2\build\macro_regression_suite_v2.py
}

Invoke-Step "GOLDEN_SUITE" {
    python C:\1806VM2\build\golden_suite.py
}

$backups = Get-ChildItem C:\1806VM2\core, C:\1806VM2\build\backups -Filter "*.bak*" -Recurse -ErrorAction SilentlyContinue
if ($backups) {
    $names = ($backups | ForEach-Object FullName) -join "; "
    throw "Unexpected backup artifact in release tree: $names"
}

Write-Host "CI_CHECK: PASS"
