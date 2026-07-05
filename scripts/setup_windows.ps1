$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))

$VenvPath = Join-Path $PWD ".venv"
$ActivateScript = Join-Path $PWD ".venv\Scripts\Activate.ps1"
$RequirementsPath = Join-Path $PWD "requirements.txt"

if (-not (Test-Path $VenvPath)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3 -m venv $VenvPath
    } else {
        python -m venv $VenvPath
    }
}

& $ActivateScript

python -m pip install --upgrade pip
python -m pip install -r $RequirementsPath

New-Item -ItemType Directory -Force -Path "data\db", "data\backups", "data\research", "exports" | Out-Null

Write-Host "Setup complete."
Write-Host ""
Write-Host "Run the dashboard with:"
Write-Host "  .\scripts\run_windows.ps1"
Write-Host ""
Write-Host "Optional:"
Write-Host "  Copy-Item .env.example .env"
Write-Host "  Edit .env for local-only paths/secrets"
