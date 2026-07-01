$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
}

& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt

New-Item -ItemType Directory -Force -Path "data\db", "data\backups", "data\research", "exports" | Out-Null

Write-Host "Setup complete."
Write-Host ""
Write-Host "Run the dashboard with:"
Write-Host "  .\scripts\run_windows.ps1"
Write-Host ""
Write-Host "Optional:"
Write-Host "  Copy-Item .env.example .env"
Write-Host "  Edit .env for local-only paths/secrets"
