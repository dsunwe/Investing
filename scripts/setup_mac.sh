#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -d ".venv" ]]; then
  python3 -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

mkdir -p data/db data/backups data/research exports

cat <<'EOF'
Setup complete.

Run the dashboard with:
  ./scripts/run_mac.sh

Optional:
  cp .env.example .env
  edit .env for local-only paths/secrets
EOF
