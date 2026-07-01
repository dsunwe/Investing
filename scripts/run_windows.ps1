$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

if (-not (Test-Path ".venv")) {
    Write-Error ".venv not found. Run .\scripts\setup_windows.ps1 first."
}

if (-not $env:TRADE_REVIEW_DB_PATH) {
    $env:TRADE_REVIEW_DB_PATH = Join-Path $RootDir "data\db\trade_review.duckdb"
}

& ".\.venv\Scripts\python.exe" -m streamlit run app.py
