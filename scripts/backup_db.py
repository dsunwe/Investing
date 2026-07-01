from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trade_review.config import BACKUP_DIR, DEFAULT_DB_PATH, ensure_dirs  # noqa: E402


def main() -> int:
    ensure_dirs()
    db_path = DEFAULT_DB_PATH
    if not db_path.exists():
        print(f"Database not found: {db_path}", file=sys.stderr)
        return 1

    import duckdb

    try:
        con = duckdb.connect(str(db_path))
        try:
            con.execute("CHECKPOINT")
        finally:
            con.close()
    except Exception as exc:
        print(f"Failed to checkpoint database. Close Streamlit or other DuckDB users first: {exc}", file=sys.stderr)
        return 1

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"trade_review_{timestamp}.duckdb"
    shutil.copy2(db_path, backup_path)
    print(backup_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
