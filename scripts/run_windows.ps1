$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))

$VenvPath = Join-Path $PWD ".venv"
$ActivateScript = Join-Path $PWD ".venv\Scripts\Activate.ps1"

if (-not (Test-Path $VenvPath)) {
    Write-Error ".venv not found. Run .\scripts\setup_windows.ps1 first."
}

& $ActivateScript

if (-not $env:TRADE_REVIEW_DB_PATH) {
    $env:TRADE_REVIEW_DB_PATH = Join-Path $PWD "data\db\trade_review.duckdb"
}

python -m streamlit run app.py
