from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class AttributionResult:
    daily_pnl: pd.DataFrame
    trade_pnl: pd.DataFrame
    summary: pd.DataFrame


def _safe_df(con, sql: str) -> pd.DataFrame:
    try:
        return con.execute(sql).df()
    except Exception:
        return pd.DataFrame()


def ensure_strategy_daily_pnl_table(con) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS strategy_daily_pnl (
            nav_date DATE,
            strategy_tag TEXT,
            realized_pnl DOUBLE DEFAULT 0,
            unrealized_pnl_change DOUBLE DEFAULT 0,
            total_pnl DOUBLE DEFAULT 0,
            capital_base DOUBLE DEFAULT 0,
            contribution_return DOUBLE DEFAULT 0,
            created_at TIMESTAMP DEFAULT current_timestamp
        )
        """
    )


def _to_date(value: Any):
    if pd.isna(value):
        return pd.NaT
    parsed = pd.to_datetime(value, errors="coerce")
    return pd.NaT if pd.isna(parsed) else parsed.date()


def _cash_flow(row: pd.Series) -> float:
    if "net_cash_flow" in row and pd.notna(row["net_cash_flow"]):
        return float(row["net_cash_flow"] or 0)
    if "net_amount" in row and pd.notna(row["net_amount"]):
        return float(row["net_amount"] or 0)
    amount = float(row.get("amount") or 0)
    fee = float(row.get("total_fee") or 0)
    return amount - fee if row.get("side") == "卖出" else -(amount + fee)


def _prepare_trades(trades: pd.DataFrame, annotations: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    out = trades.copy()
    out["trade_date"] = out["trade_date"].map(_to_date)
    out = out.dropna(subset=["trade_date"])
    out["trade_time"] = out.get("trade_time", "").fillna("").astype(str)
    if not annotations.empty:
        ann_cols = [
            "trade_id",
            "strategy_tag",
            "sub_strategy_tag",
            "planned",
            "market_state",
            "error_type",
        ]
        existing = [col for col in ann_cols if col in annotations.columns]
        out = out.merge(annotations[existing], on="trade_id", how="left")
    for col in ["strategy_tag", "sub_strategy_tag", "market_state", "error_type"]:
        if col not in out:
            out[col] = "未标注"
        out[col] = out[col].fillna("未标注").replace("", "未标注")
    if "planned" not in out:
        out["planned"] = False
    out["planned"] = out["planned"].fillna(False).astype(bool)
    out["net_cash_flow"] = out.apply(_cash_flow, axis=1)
    return out.sort_values(["trade_date", "trade_time", "trade_id"])


def _prepare_prices(prices: pd.DataFrame) -> pd.DataFrame:
    if prices.empty:
        return pd.DataFrame(columns=["price_date", "security_code", "close"])
    out = prices.copy()
    out["price_date"] = out["price_date"].map(_to_date)
    out = out.dropna(subset=["price_date", "security_code"])
    out["security_code"] = out["security_code"].astype(str)
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    return out.dropna(subset=["close"]).sort_values(["price_date", "security_code"])


def _capital_base_by_date(nav: pd.DataFrame) -> dict[Any, float]:
    if nav.empty:
        return {}
    out = nav.copy()
    out["nav_date"] = out["nav_date"].map(_to_date)
    return {
        row["nav_date"]: float(row.get("total_assets") or 0)
        for row in out.to_dict(orient="records")
        if pd.notna(row["nav_date"])
    }


def calculate_strategy_attribution(
    trades: pd.DataFrame,
    annotations: pd.DataFrame,
    prices: pd.DataFrame,
    nav: pd.DataFrame | None = None,
) -> AttributionResult:
    prepared_trades = _prepare_trades(trades, annotations)
    prepared_prices = _prepare_prices(prices)
    nav = pd.DataFrame() if nav is None else nav
    if prepared_trades.empty:
        empty_daily = pd.DataFrame(
            columns=[
                "nav_date",
                "strategy_tag",
                "realized_pnl",
                "unrealized_pnl_change",
                "total_pnl",
                "capital_base",
                "contribution_return",
            ]
        )
        return AttributionResult(empty_daily, pd.DataFrame(), pd.DataFrame())

    trade_dates = set(prepared_trades["trade_date"].tolist())
    price_dates = set(prepared_prices["price_date"].tolist()) if not prepared_prices.empty else set()
    all_dates = sorted(d for d in trade_dates.union(price_dates) if pd.notna(d))
    min_trade_date = min(trade_dates)
    all_dates = [d for d in all_dates if d >= min_trade_date]

    trades_by_date = {date_value: group for date_value, group in prepared_trades.groupby("trade_date")}
    prices_by_date = {date_value: group for date_value, group in prepared_prices.groupby("price_date")}
    capital_lookup = _capital_base_by_date(nav)

    positions: dict[tuple[str, str], dict[str, float]] = {}
    last_prices: dict[str, float] = {}
    previous_unrealized: dict[str, float] = {}
    strategies_seen: set[str] = set(prepared_trades["strategy_tag"].tolist())
    daily_rows: list[dict[str, Any]] = []
    trade_rows: list[dict[str, Any]] = []

    for current_date in all_dates:
        if current_date in prices_by_date:
            for price_row in prices_by_date[current_date].to_dict(orient="records"):
                last_prices[str(price_row["security_code"])] = float(price_row["close"])

        realized_by_strategy: dict[str, float] = {}
        for trade in trades_by_date.get(current_date, pd.DataFrame()).to_dict(orient="records"):
            strategy = str(trade["strategy_tag"] or "未标注")
            code = str(trade.get("security_code") or "")
            strategies_seen.add(strategy)
            amount = float(trade.get("amount") or 0)
            quantity = float(trade.get("quantity") or 0)
            total_fee = float(trade.get("total_fee") or 0)
            key = (strategy, code)
            state = positions.setdefault(key, {"quantity": 0.0, "cost_basis": 0.0})

            realized_pnl = 0.0
            if trade.get("side") == "买入":
                state["quantity"] += quantity
                state["cost_basis"] += amount + total_fee
            elif trade.get("side") == "卖出":
                matched_quantity = min(quantity, state["quantity"])
                average_cost = state["cost_basis"] / state["quantity"] if state["quantity"] > 0 else 0.0
                removed_cost = average_cost * matched_quantity
                sell_cash_flow = float(trade.get("net_cash_flow") or 0)
                if matched_quantity > 0:
                    matched_cash_flow = sell_cash_flow * (matched_quantity / quantity) if quantity else 0.0
                    realized_pnl = matched_cash_flow - removed_cost
                    state["quantity"] -= matched_quantity
                    state["cost_basis"] -= removed_cost
                else:
                    realized_pnl = sell_cash_flow - amount
                if state["quantity"] <= 1e-9:
                    state["quantity"] = 0.0
                    state["cost_basis"] = 0.0
                realized_by_strategy[strategy] = realized_by_strategy.get(strategy, 0.0) + realized_pnl

            trade_rows.append(
                {
                    "trade_id": trade.get("trade_id"),
                    "trade_date": current_date,
                    "strategy_tag": strategy,
                    "sub_strategy_tag": trade.get("sub_strategy_tag", "未标注"),
                    "market_state": trade.get("market_state", "未标注"),
                    "planned": bool(trade.get("planned")),
                    "security_code": code,
                    "security_name": trade.get("security_name", ""),
                    "side": trade.get("side"),
                    "quantity": quantity,
                    "amount": amount,
                    "total_fee": total_fee,
                    "net_cash_flow": float(trade.get("net_cash_flow") or 0),
                    "realized_pnl": realized_pnl,
                }
            )

        current_unrealized: dict[str, float] = {strategy: 0.0 for strategy in strategies_seen}
        capital_from_positions = 0.0
        for (strategy, code), state in positions.items():
            quantity = state["quantity"]
            if quantity <= 0:
                continue
            close = last_prices.get(code)
            if close is None:
                continue
            market_value = quantity * close
            capital_from_positions += abs(market_value)
            current_unrealized[strategy] = current_unrealized.get(strategy, 0.0) + market_value - state["cost_basis"]

        for strategy in sorted(strategies_seen):
            realized = realized_by_strategy.get(strategy, 0.0)
            unrealized = current_unrealized.get(strategy, 0.0)
            unrealized_change = unrealized - previous_unrealized.get(strategy, 0.0)
            total_pnl = realized + unrealized_change
            has_position = any(
                key_strategy == strategy and state["quantity"] > 0
                for (key_strategy, _), state in positions.items()
            )
            if not has_position and abs(realized) < 1e-9 and abs(unrealized_change) < 1e-9:
                continue
            capital_base = capital_lookup.get(current_date) or capital_from_positions or 0.0
            daily_rows.append(
                {
                    "nav_date": current_date,
                    "strategy_tag": strategy,
                    "realized_pnl": realized,
                    "unrealized_pnl_change": unrealized_change,
                    "total_pnl": total_pnl,
                    "capital_base": capital_base,
                    "contribution_return": total_pnl / capital_base if capital_base else 0.0,
                }
            )
        previous_unrealized = current_unrealized

    daily_pnl = pd.DataFrame(daily_rows)
    trade_pnl = pd.DataFrame(trade_rows)
    summary = summarize_strategy_pnl(daily_pnl, trade_pnl)
    return AttributionResult(daily_pnl, trade_pnl, summary)


def summarize_strategy_pnl(daily_pnl: pd.DataFrame, trade_pnl: pd.DataFrame) -> pd.DataFrame:
    if daily_pnl.empty:
        return pd.DataFrame(
            columns=[
                "strategy_tag",
                "total_pnl",
                "realized_pnl",
                "unrealized_pnl_change",
                "contribution_return",
                "win_rate",
                "avg_trade_pnl",
                "profit_loss_ratio",
                "max_single_loss",
            ]
        )
    daily_summary = (
        daily_pnl.groupby("strategy_tag", dropna=False)
        .agg(
            total_pnl=("total_pnl", "sum"),
            realized_pnl=("realized_pnl", "sum"),
            unrealized_pnl_change=("unrealized_pnl_change", "sum"),
            contribution_return=("contribution_return", "sum"),
        )
        .reset_index()
    )
    sells = trade_pnl[trade_pnl.get("side", pd.Series(dtype=str)).eq("卖出")].copy()
    if sells.empty:
        metrics = pd.DataFrame(
            {
                "strategy_tag": daily_summary["strategy_tag"],
                "win_rate": 0.0,
                "avg_trade_pnl": 0.0,
                "profit_loss_ratio": 0.0,
                "max_single_loss": 0.0,
            }
        )
    else:
        rows = []
        for strategy, group in sells.groupby("strategy_tag", dropna=False):
            gains = group[group["realized_pnl"] > 0]["realized_pnl"]
            losses = group[group["realized_pnl"] < 0]["realized_pnl"]
            avg_gain = gains.mean() if not gains.empty else 0.0
            avg_loss = abs(losses.mean()) if not losses.empty else 0.0
            rows.append(
                {
                    "strategy_tag": strategy,
                    "win_rate": float((group["realized_pnl"] > 0).mean()),
                    "avg_trade_pnl": float(group["realized_pnl"].mean()),
                    "profit_loss_ratio": float(avg_gain / avg_loss) if avg_loss else 0.0,
                    "max_single_loss": float(group["realized_pnl"].min()),
                }
            )
        metrics = pd.DataFrame(rows)
    return daily_summary.merge(metrics, on="strategy_tag", how="left").fillna(0)


def rebuild_strategy_daily_pnl(con) -> AttributionResult:
    trades = _safe_df(con, "SELECT * FROM trades ORDER BY trade_date, trade_time")
    annotations = _safe_df(con, "SELECT * FROM trade_annotations")
    prices = _safe_df(con, "SELECT * FROM market_price_daily ORDER BY price_date")
    nav = _safe_df(con, "SELECT * FROM daily_nav ORDER BY nav_date")
    result = calculate_strategy_attribution(trades, annotations, prices, nav)
    ensure_strategy_daily_pnl_table(con)
    con.execute("DELETE FROM strategy_daily_pnl")
    if not result.daily_pnl.empty:
        columns = list(result.daily_pnl.columns)
        placeholders = ", ".join(["?"] * len(columns))
        sql = f"INSERT INTO strategy_daily_pnl ({', '.join(columns)}) VALUES ({placeholders})"
        for row in result.daily_pnl.to_dict(orient="records"):
            con.execute(sql, [None if pd.isna(row[col]) else row[col] for col in columns])
    return result
