from __future__ import annotations

import io
import json
import uuid
from dataclasses import dataclass
from typing import Any

import pandas as pd

from . import standardize as stz
from .config import (
    ACCOUNT_DOCUMENT_TYPES,
    CASH_DOCUMENT_TYPES,
    HOLDING_DOCUMENT_TYPES,
    PRICE_DOCUMENT_TYPES,
    TRADE_DOCUMENT_TYPES,
)


@dataclass
class ImportResult:
    batch_id: str
    row_count: int
    inserted_rows: int
    duplicate_rows: int
    error_rows: int
    status: str
    message: str


def read_tabular_file(file_obj: Any, filename: str) -> pd.DataFrame:
    suffix = filename.lower().split(".")[-1]
    raw = file_obj.read() if hasattr(file_obj, "read") else file_obj
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    if not raw:
        return pd.DataFrame()
    if suffix in {"xlsx", "xls"}:
        return _read_excel_like_bytes(raw)
    return _read_delimited_bytes(raw)


def _read_excel_like_bytes(raw: bytes) -> pd.DataFrame:
    head = raw[:4096].lstrip()
    lower_head = head.lower()
    if raw.startswith(b"PK\x03\x04"):
        return pd.read_excel(io.BytesIO(raw), engine="openpyxl", dtype=str)
    if raw.startswith(b"\xD0\xCF\x11\xE0"):
        try:
            return pd.read_excel(io.BytesIO(raw), engine="xlrd", dtype=str)
        except ImportError as exc:
            raise ValueError("这是旧版 .xls 二进制文件，需要先安装 xlrd：python -m pip install xlrd") from exc
    if lower_head.startswith(b"<") or b"<table" in lower_head[:2048]:
        last_error: Exception | None = None
        for encoding in ["utf-8-sig", "gbk", "gb18030"]:
            try:
                tables = pd.read_html(io.StringIO(raw.decode(encoding, errors="ignore")))
                for table in tables:
                    if not table.empty:
                        return table
            except Exception as exc:
                last_error = exc
        raise ValueError(f"无法读取 HTML 表格文件: {last_error}")
    return _read_delimited_bytes(raw)


def _read_delimited_bytes(raw: bytes) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ["utf-8-sig", "gbk", "gb18030"]:
        for sep in ["\t", ",", ";", r"\s{2,}"]:
            try:
                df = pd.read_csv(
                    io.BytesIO(raw),
                    encoding=encoding,
                    sep=sep,
                    engine="python",
                    dtype=str,
                    keep_default_na=False,
                )
                if len(df.columns) > 1:
                    return df
                last_error = ValueError("只识别到一列")
            except Exception as exc:
                last_error = exc
    raise ValueError(f"无法读取表格文件，请确认是 Excel、CSV、制表符文本或 HTML 表格: {last_error}")


def read_clipboard_text(text: str) -> pd.DataFrame:
    if not text.strip():
        return pd.DataFrame()
    for sep in ["\t", ",", r"\s{2,}"]:
        try:
            df = pd.read_csv(io.StringIO(text), sep=sep, engine="python", dtype=str, keep_default_na=False)
            if len(df.columns) > 1:
                return df
        except Exception:
            continue
    return pd.read_csv(io.StringIO(text), sep=None, engine="python", dtype=str, keep_default_na=False)


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    out = out.dropna(how="all")
    return out.reset_index(drop=True)


def load_saved_mapping(con, broker: str, document_type: str) -> dict[str, str]:
    rows = con.execute(
        """
        SELECT source_column, standard_field
        FROM column_mappings
        WHERE broker = ? AND document_type = ? AND active = TRUE
        ORDER BY updated_at DESC
        """,
        [broker, document_type],
    ).fetchall()
    return {source: target for source, target in rows}


def save_column_mapping(con, broker: str, document_type: str, mapping: dict[str, str]) -> int:
    con.execute(
        "DELETE FROM column_mappings WHERE broker = ? AND document_type = ?",
        [broker, document_type],
    )
    inserted = 0
    for source, target in mapping.items():
        if not source or not target:
            continue
        con.execute(
            """
            INSERT INTO column_mappings
            (mapping_id, broker, document_type, source_column, standard_field, active)
            VALUES (?, ?, ?, ?, ?, TRUE)
            """,
            [str(uuid.uuid4()), broker, document_type, source, target],
        )
        inserted += 1
    return inserted


def create_batch(con, broker: str, document_type: str, source_name: str, row_count: int) -> str:
    batch_id = str(uuid.uuid4())
    con.execute(
        """
        INSERT INTO import_batches
        (batch_id, broker, document_type, source_name, row_count, status)
        VALUES (?, ?, ?, ?, ?, 'created')
        """,
        [batch_id, broker, document_type, source_name, row_count],
    )
    return batch_id


def log_import_error(con, broker: str, document_type: str, source_name: str, message: str) -> str:
    batch_id = str(uuid.uuid4())
    con.execute(
        """
        INSERT INTO import_batches
        (batch_id, broker, document_type, source_name, row_count, error_rows, status, notes)
        VALUES (?, ?, ?, ?, 0, 1, 'read_error', ?)
        """,
        [batch_id, broker, document_type, source_name, message],
    )
    return batch_id


def _row_exists(con, source_row_hash: str) -> bool:
    row = con.execute(
        "SELECT raw_row_id FROM raw_import_rows WHERE source_row_hash = ? LIMIT 1",
        [source_row_hash],
    ).fetchone()
    return row is not None


def _target_exists(con, table_name: str, source_row_hash: str) -> bool:
    row = con.execute(
        f"SELECT source_row_hash FROM {table_name} WHERE source_row_hash = ? LIMIT 1",
        [source_row_hash],
    ).fetchone()
    return row is not None


def _clean_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    return value


def _insert_frame(con, table_name: str, id_column: str, df: pd.DataFrame) -> int:
    inserted = 0
    for row in df.to_dict(orient="records"):
        source_hash = row.get("source_row_hash")
        if source_hash and _target_exists(con, table_name, source_hash):
            continue
        row[id_column] = str(uuid.uuid4())
        columns = list(row.keys())
        placeholders = ", ".join(["?"] * len(columns))
        sql = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({placeholders})"
        con.execute(sql, [_clean_value(row[col]) for col in columns])
        inserted += 1
    return inserted


def _standardize_for_type(
    df: pd.DataFrame,
    broker: str,
    document_type: str,
    batch_id: str,
    hashes: list[str],
) -> tuple[str, str, pd.DataFrame]:
    if document_type in TRADE_DOCUMENT_TYPES:
        return "trades", "trade_id", stz.standardize_trades(df, broker, batch_id, hashes)
    if document_type in CASH_DOCUMENT_TYPES:
        return "cash_flows", "flow_id", stz.standardize_cash_flows(df, broker, batch_id, hashes)
    if document_type in ACCOUNT_DOCUMENT_TYPES:
        return "account_snapshots", "snapshot_id", stz.standardize_account_snapshots(df, broker, batch_id, hashes)
    if document_type in HOLDING_DOCUMENT_TYPES:
        return "holding_snapshots", "holding_id", stz.standardize_holdings(df, broker, batch_id, hashes)
    if document_type in PRICE_DOCUMENT_TYPES:
        return "market_price_daily", "price_id", stz.standardize_prices(df, batch_id, hashes)
    raise ValueError(f"不支持的文档类型: {document_type}")


def import_dataframe(
    con,
    df: pd.DataFrame,
    broker: str,
    document_type: str,
    source_name: str,
    mapping: dict[str, str] | None = None,
    save_mapping_rule: bool = True,
) -> ImportResult:
    df = clean_dataframe(df)
    if df.empty:
        return ImportResult("", 0, 0, 0, 0, "empty", "没有可导入的数据行")

    mapping = mapping or load_saved_mapping(con, broker, document_type) or stz.infer_mapping(df.columns, document_type)
    if save_mapping_rule and mapping:
        save_column_mapping(con, broker, document_type, mapping)

    batch_id = create_batch(con, broker, document_type, source_name, len(df))
    hashes = [stz.row_hash(row, broker, document_type) for row in df.to_dict(orient="records")]

    new_indices: list[int] = []
    new_hashes: list[str] = []
    duplicate_rows = 0
    for row_number, (idx, row_hash_value) in enumerate(zip(df.index, hashes), start=1):
        row_payload = df.loc[idx].to_dict()
        if _row_exists(con, row_hash_value):
            duplicate_rows += 1
            continue
        con.execute(
            """
            INSERT INTO raw_import_rows
            (raw_row_id, batch_id, row_number, source_row_hash, row_json, standardization_status)
            VALUES (?, ?, ?, ?, ?, 'pending')
            """,
            [
                str(uuid.uuid4()),
                batch_id,
                row_number,
                row_hash_value,
                json.dumps(row_payload, ensure_ascii=False, default=str),
            ],
        )
        new_indices.append(idx)
        new_hashes.append(row_hash_value)

    if not new_indices:
        con.execute(
            """
            UPDATE import_batches
            SET duplicate_rows = ?, status = 'duplicated'
            WHERE batch_id = ?
            """,
            [duplicate_rows, batch_id],
        )
        return ImportResult(batch_id, len(df), 0, duplicate_rows, 0, "duplicated", "全部为重复行")

    mapped = stz.apply_mapping(df.loc[new_indices].reset_index(drop=True), mapping)
    missing = stz.require_fields(mapped, document_type)
    if missing:
        message = "缺少必要字段: " + ", ".join(missing)
        con.execute(
            """
            UPDATE raw_import_rows
            SET standardization_status = 'error', error_message = ?
            WHERE batch_id = ?
            """,
            [message, batch_id],
        )
        con.execute(
            """
            UPDATE import_batches
            SET inserted_rows = 0, duplicate_rows = ?, error_rows = ?, status = 'error', notes = ?
            WHERE batch_id = ?
            """,
            [duplicate_rows, len(new_indices), message, batch_id],
        )
        return ImportResult(batch_id, len(df), 0, duplicate_rows, len(new_indices), "error", message)

    table_name, id_column, standardized = _standardize_for_type(
        mapped, broker, document_type, batch_id, new_hashes
    )
    inserted_rows = _insert_frame(con, table_name, id_column, standardized)
    con.execute(
        """
        UPDATE raw_import_rows
        SET standardization_status = 'standardized'
        WHERE batch_id = ?
        """,
        [batch_id],
    )
    con.execute(
        """
        UPDATE import_batches
        SET inserted_rows = ?, duplicate_rows = ?, error_rows = 0, status = 'standardized'
        WHERE batch_id = ?
        """,
        [inserted_rows, duplicate_rows, batch_id],
    )
    return ImportResult(
        batch_id,
        len(df),
        inserted_rows,
        duplicate_rows,
        0,
        "standardized",
        f"已标准化 {inserted_rows} 行",
    )


def restandardize_batch(con, batch_id: str, mapping: dict[str, str] | None = None) -> ImportResult:
    batch = con.execute(
        "SELECT broker, document_type, source_name FROM import_batches WHERE batch_id = ?",
        [batch_id],
    ).fetchone()
    if not batch:
        return ImportResult(batch_id, 0, 0, 0, 0, "missing", "批次不存在")
    broker, document_type, source_name = batch
    raw = con.execute(
        """
        SELECT row_number, source_row_hash, row_json
        FROM raw_import_rows
        WHERE batch_id = ?
        ORDER BY row_number
        """,
        [batch_id],
    ).fetchall()
    rows = [json.loads(row_json) for _, _, row_json in raw]
    hashes = [source_hash for _, source_hash, _ in raw]
    df = pd.DataFrame(rows)
    mapping = mapping or load_saved_mapping(con, broker, document_type) or stz.infer_mapping(df.columns, document_type)
    mapped = stz.apply_mapping(df, mapping)
    missing = stz.require_fields(mapped, document_type)
    if missing:
        message = "缺少必要字段: " + ", ".join(missing)
        con.execute(
            "UPDATE raw_import_rows SET standardization_status = 'error', error_message = ? WHERE batch_id = ?",
            [message, batch_id],
        )
        return ImportResult(batch_id, len(df), 0, 0, len(df), "error", message)
    table_name, id_column, standardized = _standardize_for_type(
        mapped, broker, document_type, batch_id, hashes
    )
    inserted = _insert_frame(con, table_name, id_column, standardized)
    con.execute(
        "UPDATE raw_import_rows SET standardization_status = 'standardized', error_message = NULL WHERE batch_id = ?",
        [batch_id],
    )
    con.execute(
        """
        UPDATE import_batches
        SET inserted_rows = inserted_rows + ?, error_rows = 0, status = 'standardized', notes = ?
        WHERE batch_id = ?
        """,
        [inserted, f"重新标准化: {source_name}", batch_id],
    )
    return ImportResult(batch_id, len(df), inserted, 0, 0, "standardized", f"重新标准化新增 {inserted} 行")
