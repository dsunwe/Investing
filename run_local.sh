#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [[ -z "${PORT:-}" ]]; then
  PORT="$(python3 - <<'PY'
import socket

for port in range(8502, 8531):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            continue
        print(port)
        break
else:
    raise SystemExit("No free Streamlit port found in 8502-8530")
PY
)"
fi

echo "Starting Streamlit on http://localhost:${PORT}"
python3 - <<'PY'
import sys
from pathlib import Path

root = Path.cwd()
sys.path.insert(0, str(root / "src"))

try:
    from trade_review.db import connect

    con = connect()
    con.close()
except Exception as exc:
    print("Database preflight failed:")
    print(exc)
    print("")
    print("If this is a DuckDB lock error, close the other Streamlit terminal or browser-launched app instance first.")
    raise SystemExit(1)
PY

python3 -m streamlit run app.py --server.port "$PORT"
