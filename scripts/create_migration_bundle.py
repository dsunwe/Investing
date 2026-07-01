from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trade_review.db import connect  # noqa: E402
from trade_review.portable import create_migration_bundle  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a portable Investing Dashboard migration bundle.")
    parser.add_argument("--output-dir", default=None, help="Optional output directory for the bundle zip.")
    args = parser.parse_args()

    try:
        con = connect()
    except Exception as exc:
        print(f"Failed to open database. Close Streamlit or other DuckDB users first: {exc}", file=sys.stderr)
        return 1
    try:
        try:
            bundle = create_migration_bundle(con, args.output_dir)
        except Exception as exc:
            print(f"Failed to create migration bundle: {exc}", file=sys.stderr)
            return 1
    finally:
        con.close()
    print(bundle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
