[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"

Push-Location $Root
try {
    if (-not (Test-Path $Python)) {
        python -m venv (Join-Path $Root ".venv")
    }

    & $Python -m pip install --upgrade pip
    & $Python -m pip install -r (Join-Path $Root "requirements.txt")
    & $Python -m technews init
}
finally {
    Pop-Location
}

Write-Host "Setup complete. Test crawl with:"
Write-Host "  .\.venv\Scripts\python.exe -m technews crawl"
