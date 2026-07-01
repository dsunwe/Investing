from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from .config import DEFAULT_DB_PATH, ensure_dirs
from .schema import SCHEMA_SQL


def _duckdb():
    try:
        import duckdb
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "缺少 duckdb 依赖。请先运行: python3 -m pip install -r requirements.txt"
        ) from exc
    return duckdb


def connect(db_path: str | Path = DEFAULT_DB_PATH):
    ensure_dirs()
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    duckdb = _duckdb()
    con = duckdb.connect(str(db_path))
    init_schema(con)
    return con


def init_db(con) -> None:
    init_schema(con)


def init_schema(con) -> None:
    for statement in SCHEMA_SQL:
        con.execute(statement)
    run_migrations(con)


def run_migrations(con) -> None:
    migrations = [
        "ALTER TABLE trades ADD COLUMN IF NOT EXISTS net_cash_flow DOUBLE",
        "ALTER TABLE trades ADD COLUMN IF NOT EXISTS realized_pnl DOUBLE",
        "ALTER TABLE trades ADD COLUMN IF NOT EXISTS account_id TEXT",
        "ALTER TABLE cash_flows ADD COLUMN IF NOT EXISTS account_id TEXT",
        "ALTER TABLE holding_snapshots ADD COLUMN IF NOT EXISTS account_id TEXT",
        "ALTER TABLE backtest_trades ADD COLUMN IF NOT EXISTS net_cash_flow DOUBLE",
        "ALTER TABLE account_snapshots ADD COLUMN IF NOT EXISTS account_id TEXT",
        "ALTER TABLE account_snapshots ADD COLUMN IF NOT EXISTS source TEXT",
        "ALTER TABLE account_snapshots ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
        "ALTER TABLE daily_nav ADD COLUMN IF NOT EXISTS account_id TEXT",
        "ALTER TABLE daily_nav ADD COLUMN IF NOT EXISTS external_cash_flow DOUBLE",
        "ALTER TABLE daily_nav ADD COLUMN IF NOT EXISTS fund_units DOUBLE",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS account_id TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS market_environment TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS market_summary TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS index_view TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS themes_to_watch TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS risk_level TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS risk_notes TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS max_total_position DOUBLE",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS max_single_position DOUBLE",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS max_trades INTEGER",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS max_daily_loss DOUBLE",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS allowed_strategies TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS forbidden_strategies TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS personal_energy INTEGER",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS personal_focus INTEGER",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS personal_emotion TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS personal_state_notes TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS plan_notes TEXT",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS is_locked BOOLEAN",
        "ALTER TABLE premarket_plans ADD COLUMN IF NOT EXISTS locked_at TIMESTAMP",
        "ALTER TABLE premarket_candidates ADD COLUMN IF NOT EXISTS planned_action TEXT",
        "ALTER TABLE premarket_candidates ADD COLUMN IF NOT EXISTS max_position DOUBLE",
        "ALTER TABLE premarket_holding_plans ADD COLUMN IF NOT EXISTS source_snapshot_date DATE",
        "ALTER TABLE premarket_holding_plans ADD COLUMN IF NOT EXISTS current_position_ratio DOUBLE",
        "ALTER TABLE premarket_holding_plans ADD COLUMN IF NOT EXISTS stop_loss_price DOUBLE",
        "ALTER TABLE premarket_holding_plans ADD COLUMN IF NOT EXISTS take_profit_price DOUBLE",
    ]
    for statement in migrations:
        con.execute(statement)
    con.execute(
        """
        UPDATE trades
        SET net_cash_flow = net_amount
        WHERE net_cash_flow IS NULL AND net_amount IS NOT NULL
        """
    )
    con.execute("UPDATE trades SET account_id = COALESCE(account_id, broker, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE cash_flows SET account_id = COALESCE(account_id, broker, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE holding_snapshots SET account_id = COALESCE(account_id, broker, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE account_snapshots SET account_id = COALESCE(account_id, broker, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE account_snapshots SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE daily_nav SET account_id = COALESCE(account_id, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE daily_nav SET external_cash_flow = external_flow WHERE external_cash_flow IS NULL")
    con.execute("UPDATE daily_nav SET fund_units = shares WHERE fund_units IS NULL")
    con.execute("UPDATE premarket_plans SET account_id = COALESCE(account_id, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE premarket_plans SET is_locked = COALESCE(is_locked, FALSE) WHERE is_locked IS NULL")
    con.execute(
        """
        UPDATE backtest_trades
        SET net_cash_flow = net_amount
        WHERE net_cash_flow IS NULL AND net_amount IS NOT NULL
        """
    )


def query_df(con, sql: str, params: Iterable[Any] | None = None) -> pd.DataFrame:
    if params is None:
        return con.execute(sql).df()
    return con.execute(sql, list(params)).df()


def safe_query(con, sql: str, params: Iterable[Any] | None = None, fallback: pd.DataFrame | None = None) -> pd.DataFrame:
    try:
        return query_df(con, sql, params)
    except Exception:
        return pd.DataFrame() if fallback is None else fallback.copy()


def execute(con, sql: str, params: Iterable[Any] | None = None) -> None:
    if params is None:
        con.execute(sql)
    else:
        con.execute(sql, list(params))


def table_count(con, table_name: str) -> int:
    return int(con.execute(f"SELECT COUNT(*) FROM {quote_identifier(table_name)}").fetchone()[0])


def list_tables(con) -> pd.DataFrame:
    return con.execute("SHOW TABLES").df()


def table_exists(con, table_name: str) -> bool:
    try:
        tables = list_tables(con)
    except Exception:
        return False
    names = tables["name"].tolist() if "name" in tables.columns else tables.iloc[:, 0].tolist()
    return str(table_name) in {str(name) for name in names}


def table_columns(con, table_name: str) -> set[str]:
    if not table_exists(con, table_name):
        return set()
    try:
        df = con.execute(f"SELECT * FROM {quote_identifier(table_name)} LIMIT 0").df()
    except Exception:
        return set()
    return set(df.columns.tolist())


def quote_identifier(identifier: str) -> str:
    return '"' + str(identifier).replace('"', '""') + '"'
