# Creates .venv with a supported Python and installs lookahead-subs.
# Usage: .\scripts\setup.ps1 [-Cpu]
param([switch]$Cpu)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$version = $null
foreach ($v in "3.12", "3.11", "3.13") {
    py "-$v" --version *> $null
    if ($LASTEXITCODE -eq 0) { $version = $v; break }
}
if (-not $version) {
    throw "Need Python 3.11-3.13 via the py launcher (winget install Python.Python.3.12)."
}
Write-Host "Using Python $version" -ForegroundColor Cyan

py "-$version" -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -U pip
& $python -m pip install -e ".[dev]"

if (-not $Cpu) {
    Write-Host "Installing CUDA 12 runtime libraries for CTranslate2..." -ForegroundColor Cyan
    & $python -m pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
}

Write-Host "`nDone. Activate with:  .\.venv\Scripts\Activate.ps1" -ForegroundColor Green
Write-Host "Then run:             lookahead-subs check"
