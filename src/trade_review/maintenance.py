from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from .config import BACKUP_DIR, DEFAULT_DB_PATH, EXPORT_DIR, ensure_dirs
from .db import quote_identifier


def backup_database(db_path: Path = DEFAULT_DB_PATH) -> Path:
    ensure_dirs()
    source = Path(db_path)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"{source.stem}_backup_{timestamp}{source.suffix}"
    if not source.exists():
        raise FileNotFoundError(f"数据库文件不存在：{source}")
    shutil.copy2(source, backup_path)
    return backup_path


def export_all_tables_csv(con) -> Path:
    ensure_dirs()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target_dir = EXPORT_DIR / f"csv_export_{timestamp}"
    target_dir.mkdir(parents=True, exist_ok=True)
    tables = con.execute("SHOW TABLES").df()
    table_names = tables["name"].tolist() if "name" in tables.columns else tables.iloc[:, 0].tolist()
    for table in table_names:
        df = con.execute(f"SELECT * FROM {quote_identifier(table)}").df()
        df.to_csv(target_dir / f"{table}.csv", index=False, encoding="utf-8-sig")
    return target_dir
