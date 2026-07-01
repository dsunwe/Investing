from __future__ import annotations

import json
import math
import uuid
from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class FeeConfig:
    commission_rate: float = 0.0003
    min_commission: float = 5.0
    stamp_tax_rate: float = 0.0005
    transfer_fee_rate: float = 0.00001
    slippage_bps: float = 5.0


@dataclass
class BacktestResult:
    run_id: str
    orders: pd.DataFrame
    trades: pd.DataFrame
    positions: pd.DataFrame
    daily_nav: pd.DataFrame


def calculate_fee(side: str, amount: float, fee: FeeConfig) -> float:
    commission = max(amount * fee.commission_rate, fee.min_commission) if amount > 0 else 0.0
    stamp_tax = amount * fee.stamp_tax_rate if side == "卖出" else 0.0
    transfer_fee = amount * fee.transfer_fee_rate
    return commission + stamp_tax + transfer_fee


def _drawdown(nav: pd.Series) -> tuple[pd.Series, pd.Series]:
    peak = nav.cummax()
    current = nav / peak - 1
    max_dd = current.cummin()
    return current, max_dd


def run_ma_backtest(
    price_df: pd.DataFrame,
    security_code: str,
    initial_cash: float,
    short_window: int,
    long_window: int,
    fee: FeeConfig,
) -> BacktestResult:
    run_id = str(uuid.uuid4())
    df = price_df[price_df["security_code"].astype(str) == str(security_code)].copy()
    if df.empty:
        return BacktestResult(run_id, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
    df["price_date"] = pd.to_datetime(df["price_date"])
    df = df.sort_values("price_date").reset_index(drop=True)
    df["short_ma"] = df["close"].rolling(short_window).mean()
    df["long_ma"] = df["close"].rolling(long_window).mean()
    df["signal"] = df["short_ma"] > df["long_ma"]

    cash = float(initial_cash)
    quantity = 0.0
    cost_basis = 0.0
    orders: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []
    positions: list[dict[str, Any]] = []
    nav_rows: list[dict[str, Any]] = []

    previous_signal = False
    for _, row in df.iterrows():
        date_value = row["price_date"].date()
        close = float(row["close"] or 0)
        up_limit = float(row.get("up_limit") or 0)
        down_limit = float(row.get("down_limit") or 0)
        suspended = bool(row.get("suspended") or False)
        signal = bool(row["signal"]) if not pd.isna(row["signal"]) else False

        if signal and not previous_signal and quantity <= 0:
            raw_price = close * (1 + fee.slippage_bps / 10000)
            blocked = suspended or (up_limit > 0 and close >= up_limit * 0.997)
            order_id = str(uuid.uuid4())
            if blocked:
                orders.append({"order_id": order_id, "run_id": run_id, "order_date": date_value, "security_code": security_code, "side": "买入", "price": raw_price, "quantity": 0, "status": "rejected", "reason": "涨停或停牌"})
            else:
                qty = math.floor((cash / raw_price) / 100) * 100
                amount = raw_price * qty
                total_fee = calculate_fee("买入", amount, fee)
                while qty > 0 and amount + total_fee > cash:
                    qty -= 100
                    amount = raw_price * qty
                    total_fee = calculate_fee("买入", amount, fee)
                if qty > 0:
                    cash -= amount + total_fee
                    quantity += qty
                    cost_basis = amount + total_fee
                    orders.append({"order_id": order_id, "run_id": run_id, "order_date": date_value, "security_code": security_code, "side": "买入", "price": raw_price, "quantity": qty, "status": "filled", "reason": "MA golden cross"})
                    net_cash_flow = -(amount + total_fee)
                    trades.append({"trade_id": str(uuid.uuid4()), "run_id": run_id, "trade_date": date_value, "security_code": security_code, "side": "买入", "price": raw_price, "quantity": qty, "amount": amount, "total_fee": total_fee, "net_cash_flow": net_cash_flow, "net_amount": net_cash_flow, "order_id": order_id})
        elif not signal and previous_signal and quantity > 0:
            raw_price = close * (1 - fee.slippage_bps / 10000)
            blocked = suspended or (down_limit > 0 and close <= down_limit * 1.003)
            order_id = str(uuid.uuid4())
            if blocked:
                orders.append({"order_id": order_id, "run_id": run_id, "order_date": date_value, "security_code": security_code, "side": "卖出", "price": raw_price, "quantity": 0, "status": "rejected", "reason": "跌停或停牌"})
            else:
                amount = raw_price * quantity
                total_fee = calculate_fee("卖出", amount, fee)
                cash += amount - total_fee
                orders.append({"order_id": order_id, "run_id": run_id, "order_date": date_value, "security_code": security_code, "side": "卖出", "price": raw_price, "quantity": quantity, "status": "filled", "reason": "MA dead cross"})
                net_cash_flow = amount - total_fee
                trades.append({"trade_id": str(uuid.uuid4()), "run_id": run_id, "trade_date": date_value, "security_code": security_code, "side": "卖出", "price": raw_price, "quantity": quantity, "amount": amount, "total_fee": total_fee, "net_cash_flow": net_cash_flow, "net_amount": net_cash_flow, "order_id": order_id})
                quantity = 0.0
                cost_basis = 0.0

        market_value = quantity * close
        total_assets = cash + market_value
        unit_nav = total_assets / initial_cash if initial_cash else 0.0
        positions.append({"position_id": str(uuid.uuid4()), "run_id": run_id, "position_date": date_value, "security_code": security_code, "quantity": quantity, "market_value": market_value, "cost_basis": cost_basis})
        nav_rows.append({"run_id": run_id, "nav_date": date_value, "total_assets": total_assets, "cash": cash, "stock_market_value": market_value, "unit_nav": unit_nav, "cumulative_return": unit_nav - 1, "daily_return": 0.0, "position_ratio": market_value / total_assets if total_assets else 0.0})
        previous_signal = signal

    nav_df = pd.DataFrame(nav_rows)
    if not nav_df.empty:
        nav_df["daily_return"] = nav_df["unit_nav"].pct_change().fillna(0)
        nav_df["current_drawdown"], nav_df["max_drawdown"] = _drawdown(nav_df["unit_nav"])
    return BacktestResult(run_id, pd.DataFrame(orders), pd.DataFrame(trades), pd.DataFrame(positions), nav_df)


def persist_backtest(
    con,
    result: BacktestResult,
    name: str,
    strategy_name: str,
    params: dict[str, Any],
    fee: FeeConfig,
    initial_cash: float,
) -> str:
    if result.daily_nav.empty:
        return result.run_id
    start_date = result.daily_nav["nav_date"].min()
    end_date = result.daily_nav["nav_date"].max()
    con.execute(
        """
        INSERT INTO backtest_runs
        (run_id, name, strategy_name, params_json, start_date, end_date, initial_cash, fee_config_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            result.run_id,
            name,
            strategy_name,
            json.dumps(params, ensure_ascii=False),
            start_date,
            end_date,
            initial_cash,
            json.dumps(fee.__dict__, ensure_ascii=False),
        ],
    )
    for table, df in [
        ("backtest_orders", result.orders),
        ("backtest_trades", result.trades),
        ("backtest_positions", result.positions),
        ("backtest_daily_nav", result.daily_nav),
    ]:
        if df.empty:
            continue
        columns = list(df.columns)
        placeholders = ", ".join(["?"] * len(columns))
        sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
        for row in df.to_dict(orient="records"):
            con.execute(sql, [None if pd.isna(row[col]) else row[col] for col in columns])
    return result.run_id
