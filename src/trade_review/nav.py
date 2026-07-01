from __future__ import annotations

from typing import Any

import pandas as pd


EXTERNAL_FLOW_CATEGORIES = {"转入", "转出", "调整"}


def _clean(value: Any) -> Any:
    if pd.isna(value):
        return None
    return value


def external_flows_by_date(cash_flows: pd.DataFrame | None) -> pd.DataFrame:
    if cash_flows is None or cash_flows.empty:
        return pd.DataFrame(columns=["snapshot_date", "cash_flow_external"])
    df = cash_flows.copy()
    df["flow_date"] = pd.to_datetime(df["flow_date"], errors="coerce")
    filtered = df[df["category"].isin(EXTERNAL_FLOW_CATEGORIES)].copy()
    if filtered.empty:
        return pd.DataFrame(columns=["snapshot_date", "cash_flow_external"])
    grouped = (
        filtered.groupby(filtered["flow_date"].dt.date, dropna=True)["amount"]
        .sum()
        .reset_index()
        .rename(columns={"flow_date": "snapshot_date", "amount": "cash_flow_external"})
    )
    return grouped


def calculate_daily_nav(
    account_snapshots: pd.DataFrame,
    cash_flows: pd.DataFrame | None = None,
    initial_unit_nav: float = 1.0,
) -> pd.DataFrame:
    if account_snapshots.empty:
        return pd.DataFrame(
            columns=[
                "nav_date",
                "account_id",
                "total_assets",
                "cash",
                "stock_market_value",
                "margin_debt",
                "external_cash_flow",
                "external_flow",
                "fund_units",
                "shares",
                "unit_nav",
                "cumulative_return",
                "daily_return",
                "max_drawdown",
                "current_drawdown",
                "drawdown_start",
                "drawdown_end",
                "position_ratio",
                "cash_ratio",
            ]
        )

    snapshots = account_snapshots.copy()
    if "account_id" not in snapshots:
        snapshots["account_id"] = snapshots.get("broker", "默认账户")
    snapshots["account_id"] = snapshots["account_id"].fillna("默认账户").replace("", "默认账户")
    snapshots["snapshot_date"] = pd.to_datetime(snapshots["snapshot_date"], errors="coerce").dt.date
    snapshots = snapshots.dropna(subset=["snapshot_date"]).sort_values("snapshot_date")
    snapshots = snapshots.groupby(["account_id", "snapshot_date"], as_index=False).last()

    flows = external_flows_by_date(cash_flows)
    if not flows.empty:
        snapshots = snapshots.merge(flows, on="snapshot_date", how="left")
    else:
        snapshots["cash_flow_external"] = 0.0
    snapshots["cash_flow_external"] = snapshots["cash_flow_external"].fillna(0.0)
    snapshots["external_flow"] = snapshots.get("external_flow", 0).fillna(0) + snapshots["cash_flow_external"]

    rows = []
    for account_id, account_snapshots_for_nav in snapshots.groupby("account_id", sort=True):
        shares = 0.0
        prev_unit_nav = initial_unit_nav
        peak_nav = initial_unit_nav
        peak_date = None
        max_drawdown = 0.0
        max_dd_start = None
        max_dd_end = None

        for _, row in account_snapshots_for_nav.sort_values("snapshot_date").iterrows():
            total_assets = float(row.get("total_assets") or 0)
            cash = float(row.get("cash") or 0)
            stock_market_value = float(row.get("stock_market_value") or 0)
            margin_debt = float(row.get("margin_debt") or 0)
            external_flow = float(row.get("external_flow") or 0)
            nav_date = row["snapshot_date"]

            if shares == 0:
                shares = total_assets / initial_unit_nav if total_assets else 0.0
                unit_nav = initial_unit_nav if shares else 0.0
                daily_return = 0.0
                peak_nav = unit_nav
                peak_date = nav_date
            else:
                shares += external_flow / prev_unit_nav if prev_unit_nav else 0.0
                if shares <= 0 and total_assets > 0:
                    shares = total_assets / prev_unit_nav
                unit_nav = total_assets / shares if shares else 0.0
                daily_return = unit_nav / prev_unit_nav - 1 if prev_unit_nav else 0.0

            if unit_nav >= peak_nav:
                peak_nav = unit_nav
                peak_date = nav_date
            current_drawdown = unit_nav / peak_nav - 1 if peak_nav else 0.0
            if current_drawdown < max_drawdown:
                max_drawdown = current_drawdown
                max_dd_start = peak_date
                max_dd_end = nav_date

            rows.append(
                {
                    "nav_date": nav_date,
                    "account_id": account_id,
                    "total_assets": total_assets,
                    "cash": cash,
                    "stock_market_value": stock_market_value,
                    "margin_debt": margin_debt,
                    "external_cash_flow": external_flow,
                    "external_flow": external_flow,
                    "fund_units": shares,
                    "shares": shares,
                    "unit_nav": unit_nav,
                    "cumulative_return": unit_nav / initial_unit_nav - 1 if initial_unit_nav else 0.0,
                    "daily_return": daily_return,
                    "max_drawdown": max_drawdown,
                    "current_drawdown": current_drawdown,
                    "drawdown_start": max_dd_start,
                    "drawdown_end": max_dd_end,
                    "position_ratio": stock_market_value / total_assets if total_assets else 0.0,
                    "cash_ratio": cash / total_assets if total_assets else 0.0,
                }
            )
            prev_unit_nav = unit_nav

    return pd.DataFrame(rows)


def rebuild_daily_nav(con) -> pd.DataFrame:
    snapshots = con.execute("SELECT * FROM account_snapshots ORDER BY snapshot_date").df()
    cash_flows = con.execute("SELECT * FROM cash_flows ORDER BY flow_date").df()
    nav_df = calculate_daily_nav(snapshots, cash_flows)
    con.execute("DELETE FROM daily_nav")
    if nav_df.empty:
        return nav_df
    columns = list(nav_df.columns)
    placeholders = ", ".join(["?"] * len(columns))
    sql = f"INSERT INTO daily_nav ({', '.join(columns)}) VALUES ({placeholders})"
    for row in nav_df.to_dict(orient="records"):
        con.execute(sql, [_clean(row[col]) for col in columns])
    return nav_df
