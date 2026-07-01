from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trade_review.portable import restore_migration_bundle  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore an Investing Dashboard migration bundle.")
    parser.add_argument("bundle_path", help="Path to a migration bundle zip or extracted directory.")
    parser.add_argument("--target-db-path", default=None, help="Optional target DuckDB path.")
    args = parser.parse_args()

    result = restore_migration_bundle(args.bundle_path, args.target_db_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
