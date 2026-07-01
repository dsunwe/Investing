from __future__ import annotations

import pandas as pd


def validation_summary(con) -> pd.DataFrame:
    checks = []
    tables = [
        "import_batches",
        "raw_import_rows",
        "trades",
        "cash_flows",
        "account_snapshots",
        "holding_snapshots",
        "daily_nav",
    ]
    for table in tables:
        count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        checks.append({"项目": table, "数值": int(count), "状态": "OK" if count >= 0 else "异常"})

    duplicate_hashes = con.execute(
        """
        SELECT COUNT(*)
        FROM (
            SELECT source_row_hash
            FROM raw_import_rows
            GROUP BY source_row_hash
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]
    checks.append({"项目": "重复 raw hash", "数值": int(duplicate_hashes), "状态": "OK" if duplicate_hashes == 0 else "需检查"})

    failed_rows = con.execute(
        "SELECT COUNT(*) FROM raw_import_rows WHERE standardization_status = 'error'"
    ).fetchone()[0]
    checks.append({"项目": "标准化错误行", "数值": int(failed_rows), "状态": "OK" if failed_rows == 0 else "需处理"})

    missing_trade_fields = con.execute(
        """
        SELECT COUNT(*)
        FROM trades
        WHERE trade_date IS NULL OR security_code IS NULL OR security_code = '' OR side IS NULL OR side = ''
        """
    ).fetchone()[0]
    checks.append({"项目": "成交关键字段缺失", "数值": int(missing_trade_fields), "状态": "OK" if missing_trade_fields == 0 else "需处理"})
    return pd.DataFrame(checks)


def cash_reconciliation(con) -> pd.DataFrame:
    snapshots = con.execute("SELECT * FROM account_snapshots ORDER BY snapshot_date").df()
    if snapshots.empty:
        return pd.DataFrame(columns=["项目", "数值"])
    latest = snapshots.iloc[-1]
    cash_flows = con.execute("SELECT COALESCE(SUM(amount), 0) FROM cash_flows").fetchone()[0] or 0
    trade_net = con.execute("SELECT COALESCE(SUM(COALESCE(net_cash_flow, net_amount)), 0) FROM trades").fetchone()[0] or 0
    estimated_cash_change = float(cash_flows) + float(trade_net)
    return pd.DataFrame(
        [
            {"项目": "最新快照日期", "数值": str(latest["snapshot_date"])[:10]},
            {"项目": "最新现金", "数值": float(latest.get("cash") or 0)},
            {"项目": "资金流水累计", "数值": float(cash_flows)},
            {"项目": "成交现金影响累计", "数值": float(trade_net)},
            {"项目": "流水+成交估算现金变化", "数值": estimated_cash_change},
        ]
    )


def position_reconciliation(con) -> pd.DataFrame:
    holdings = con.execute("SELECT * FROM holding_snapshots").df()
    trades = con.execute("SELECT security_code, side, quantity FROM trades").df()
    if holdings.empty or trades.empty:
        return pd.DataFrame(columns=["证券代码", "券商持仓", "交易推算持仓", "差异"])
    latest_date = holdings["snapshot_date"].max()
    latest_holdings = holdings[holdings["snapshot_date"] == latest_date]
    signed = trades.copy()
    signed["signed_quantity"] = signed.apply(
        lambda r: float(r["quantity"] or 0) * (1 if r["side"] == "买入" else -1), axis=1
    )
    trade_pos = signed.groupby("security_code", as_index=False)["signed_quantity"].sum()
    merged = latest_holdings.groupby("security_code", as_index=False)["quantity"].sum().merge(
        trade_pos, on="security_code", how="outer"
    )
    merged = merged.fillna(0)
    merged["差异"] = merged["quantity"] - merged["signed_quantity"]
    return merged.rename(
        columns={"security_code": "证券代码", "quantity": "券商持仓", "signed_quantity": "交易推算持仓"}
    )
