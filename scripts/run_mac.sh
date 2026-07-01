#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -d ".venv" ]]; then
  echo ".venv not found. Run ./scripts/setup_mac.sh first."
  exit 1
fi

source .venv/bin/activate
export TRADE_REVIEW_DB_PATH="${TRADE_REVIEW_DB_PATH:-$ROOT_DIR/data/db/trade_review.duckdb}"
python -m streamlit run app.py
