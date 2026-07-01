from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import APP_ROOT, BACKUP_DIR, DATA_DIR, DEFAULT_DB_PATH, EXPORT_DIR, ensure_dirs
from .db import list_tables, quote_identifier


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _git_commit_hash() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=APP_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return None
    commit = result.stdout.strip()
    return commit or None


def _db_path_from_connection(con) -> Path:
    try:
        df = con.execute("PRAGMA database_list").df()
    except Exception:
        return DEFAULT_DB_PATH
    if not df.empty and "file" in df.columns:
        for value in df["file"].tolist():
            if value:
                return Path(value)
    return DEFAULT_DB_PATH


def _table_counts(con) -> dict[str, int | str]:
    counts: dict[str, int | str] = {}
    try:
        tables = list_tables(con)
    except Exception as exc:
        return {"__error__": str(exc)}
    names = tables["name"].tolist() if "name" in tables.columns else tables.iloc[:, 0].tolist()
    for table in sorted(str(name) for name in names):
        try:
            counts[table] = int(con.execute(f"SELECT COUNT(*) FROM {quote_identifier(table)}").fetchone()[0])
        except Exception as exc:
            counts[table] = f"error: {exc}"
    return counts


def export_runtime_manifest(con) -> dict[str, Any]:
    db_path = _db_path_from_connection(con)
    return {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "app_root": str(APP_ROOT),
        "data_dir": str(DATA_DIR),
        "export_dir": str(EXPORT_DIR),
        "db_path": str(db_path),
        "git_commit": _git_commit_hash(),
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "table_counts": _table_counts(con),
    }


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _copy_config_examples(target_dir: Path) -> None:
    examples_dir = target_dir / "config_examples"
    examples_dir.mkdir(parents=True, exist_ok=True)
    for path in [APP_ROOT / ".env.example"]:
        if path.exists() and path.is_file():
            shutil.copy2(path, examples_dir / path.name)
    config_dir = APP_ROOT / "config"
    if config_dir.exists():
        for path in config_dir.glob("*.example.*"):
            if path.is_file():
                shutil.copy2(path, examples_dir / path.name)


def create_migration_bundle(con, output_dir: str | Path | None = None) -> Path:
    ensure_dirs()
    output_root = Path(output_dir).expanduser() if output_dir else BACKUP_DIR
    output_root.mkdir(parents=True, exist_ok=True)
    bundle_name = f"trade_review_migration_{_timestamp()}"
    zip_path = output_root / f"{bundle_name}.zip"

    manifest = export_runtime_manifest(con)
    db_path = Path(manifest["db_path"])
    if not db_path.exists():
        raise FileNotFoundError(f"数据库文件不存在：{db_path}")

    con.execute("CHECKPOINT")
    with tempfile.TemporaryDirectory(prefix="trade_review_bundle_") as tmp:
        bundle_dir = Path(tmp) / bundle_name
        bundle_dir.mkdir(parents=True, exist_ok=True)
        database_dir = bundle_dir / "database"
        database_dir.mkdir(parents=True, exist_ok=True)

        db_copy_path = database_dir / db_path.name
        shutil.copy2(db_path, db_copy_path)
        _write_json(bundle_dir / "manifest.json", manifest)
        _write_json(bundle_dir / "table_counts.json", manifest.get("table_counts", {}))

        requirements = APP_ROOT / "requirements.txt"
        if requirements.exists():
            shutil.copy2(requirements, bundle_dir / "requirements.txt")
        _copy_config_examples(bundle_dir)

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in bundle_dir.rglob("*"):
                if path.is_file():
                    archive.write(path, path.relative_to(bundle_dir))
    return zip_path


def restore_migration_bundle(bundle_path: str | Path, target_db_path: str | Path | None = None) -> dict[str, Any]:
    ensure_dirs()
    bundle_path = Path(bundle_path).expanduser()
    if not bundle_path.exists():
        raise FileNotFoundError(f"迁移包不存在：{bundle_path}")
    target = Path(target_db_path).expanduser() if target_db_path else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="trade_review_restore_") as tmp:
        extract_dir = Path(tmp)
        if zipfile.is_zipfile(bundle_path):
            with zipfile.ZipFile(bundle_path) as archive:
                archive.extractall(extract_dir)
        elif bundle_path.is_dir():
            extract_dir = bundle_path
        else:
            raise ValueError("迁移包必须是 zip 文件或目录。")

        candidates = sorted((extract_dir / "database").glob("*.duckdb"))
        if not candidates:
            candidates = sorted(extract_dir.rglob("*.duckdb"))
        if not candidates:
            raise FileNotFoundError("迁移包中未找到 DuckDB 数据库文件。")
        source_db = candidates[0]

        backup_existing_path = None
        if target.exists():
            backup_existing_path = BACKUP_DIR / f"{target.stem}_before_restore_{_timestamp()}{target.suffix}"
            shutil.copy2(target, backup_existing_path)
        shutil.copy2(source_db, target)

        manifest_path = extract_dir / "manifest.json"
        manifest = {}
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        return {
            "restored_db_path": str(target),
            "source_db": str(source_db),
            "backup_existing_path": str(backup_existing_path) if backup_existing_path else None,
            "manifest": manifest,
        }
