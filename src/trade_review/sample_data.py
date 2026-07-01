from __future__ import annotations

import math
import uuid
from datetime import date

import pandas as pd

from .nav import rebuild_daily_nav


TABLES_IN_DELETE_ORDER = [
    "snowball_digest_items",
    "snowball_digests",
    "snowball_author_sources",
    "investment_theses",
    "research_summaries",
    "research_document_links",
    "research_documents",
    "company_aliases",
    "companies",
    "position_action_plans",
    "premarket_holding_plans",
    "pre_trade_candidates",
    "premarket_candidates",
    "daily_risk_controls",
    "personal_state_checkins",
    "pre_market_plans",
    "premarket_plans",
    "backtest_daily_nav",
    "backtest_positions",
    "backtest_trades",
    "backtest_orders",
    "backtest_runs",
    "strategy_daily_pnl",
    "daily_nav",
    "trade_annotations",
    "strategy_tags",
    "market_price_daily",
    "holding_snapshots",
    "account_snapshots",
    "cash_flows",
    "trades",
    "raw_import_rows",
    "column_mappings",
    "import_batches",
]


def reset_database(con) -> None:
    for table in TABLES_IN_DELETE_ORDER:
        con.execute(f"DELETE FROM {table}")


def _insert(con, table: str, row: dict) -> None:
    columns = list(row.keys())
    placeholders = ", ".join(["?"] * len(columns))
    con.execute(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
        [None if pd.isna(row[col]) else row[col] for col in columns],
    )


def seed_sample_data(con, force: bool = False) -> bool:
    existing = con.execute("SELECT COUNT(*) FROM account_snapshots").fetchone()[0]
    if existing and not force:
        return False
    if force:
        reset_database(con)

    dates = pd.bdate_range(end=date.today(), periods=36).date
    broker = "示例券商"

    _insert(
        con,
        "cash_flows",
        {
            "flow_id": str(uuid.uuid4()),
            "flow_date": dates[0],
            "flow_time": "09:00:00",
            "category": "转入",
            "amount": 100000.0,
            "fee": 0.0,
            "note": "初始入金",
            "broker": broker,
            "batch_id": "sample",
            "source_row_hash": "sample-cash-in",
        },
    )

    price_rows = []
    for i, d in enumerate(dates):
        close_a = 10 + math.sin(i / 4) * 0.7 + i * 0.035
        close_b = 18 + math.cos(i / 5) * 0.9 + i * 0.02
        if i == 15:
            close_b = 20.9
        for code, name, close in [
            ("600000", "浦发银行", close_a),
            ("000001", "平安银行", close_b),
        ]:
            prev_close = close / 1.01
            up_limit = round(prev_close * 1.1, 2)
            high = max(close * 1.015, up_limit if code == "000001" and i == 15 else close)
            price_rows.append(
                {
                    "price_id": str(uuid.uuid4()),
                    "price_date": d,
                    "security_code": code,
                    "security_name": name,
                    "open": close * 0.995,
                    "high": high,
                    "low": close * 0.985,
                    "close": close,
                    "prev_close": prev_close,
                    "volume": 1000000 + i * 1000,
                    "amount": (1000000 + i * 1000) * close,
                    "up_limit": up_limit,
                    "down_limit": round(prev_close * 0.9, 2),
                    "suspended": False,
                    "batch_id": "sample",
                    "source_row_hash": f"sample-price-{code}-{d}",
                }
            )
    for row in price_rows:
        _insert(con, "market_price_daily", row)

    trades = [
        (dates[4], "600000", "浦发银行", "买入", 10.22, 3000, "低吸反转", "计划内低吸"),
        (dates[11], "600000", "浦发银行", "卖出", 10.86, 3000, "低吸反转", "止盈"),
        (dates[15], "000001", "平安银行", "买入", 20.90, 2000, "打板", "一进二打板"),
        (dates[20], "000001", "平安银行", "卖出", 21.35, 2000, "打板", "次日弱转强失败后离场"),
    ]
    trade_ids = []
    for d, code, name, side, price, qty, strategy, reason in trades:
        amount = price * qty
        fee = max(amount * 0.0003, 5) + amount * 0.00001 + (amount * 0.0005 if side == "卖出" else 0)
        net = amount - fee if side == "卖出" else -(amount + fee)
        trade_id = str(uuid.uuid4())
        trade_ids.append((trade_id, strategy, reason, side))
        _insert(
            con,
            "trades",
            {
                "trade_id": trade_id,
                "trade_date": d,
                "trade_time": "10:12:00",
                "security_code": code,
                "security_name": name,
                "side": side,
                "price": price,
                "quantity": qty,
                "amount": amount,
                "commission": max(amount * 0.0003, 5),
                "handling_fee": 0.0,
                "stamp_tax": amount * 0.0005 if side == "卖出" else 0.0,
                "transfer_fee": amount * 0.00001,
                "other_fee": 0.0,
                "total_fee": fee,
                "net_cash_flow": net,
                "net_amount": net,
                "realized_pnl": 0.0,
                "order_id": f"sample-order-{len(trade_ids)}",
                "execution_id": f"sample-exec-{len(trade_ids)}",
                "broker": broker,
                "batch_id": "sample",
                "source_row_hash": f"sample-trade-{len(trade_ids)}",
            },
        )
    for trade_id, strategy, reason, side in trade_ids:
        _insert(
            con,
            "trade_annotations",
            {
                "annotation_id": str(uuid.uuid4()),
                "trade_id": trade_id,
                "strategy_tag": strategy,
                "sub_strategy_tag": "趋势确认" if strategy != "打板" else "首封",
                "planned": True,
                "buy_reason": reason if side == "买入" else "",
                "sell_reason": reason if side == "卖出" else "",
                "market_state": "震荡",
                "error_type": "" if strategy != "打板" else "卖点滞后",
                "emotion_state": "冷静",
                "is_limit_up": strategy == "打板" and side == "买入",
                "theme": "银行",
                "review_note": "示例复盘记录",
            },
        )

    cash = 100000.0
    positions = {"600000": 0, "000001": 0}
    for d in dates:
        day_trades = [t for t in trades if t[0] == d]
        for _, code, _, side, price, qty, _, _ in day_trades:
            amount = price * qty
            fee = max(amount * 0.0003, 5) + amount * 0.00001 + (amount * 0.0005 if side == "卖出" else 0)
            if side == "买入":
                cash -= amount + fee
                positions[code] += qty
            else:
                cash += amount - fee
                positions[code] -= qty
        px_a = next(r for r in price_rows if r["price_date"] == d and r["security_code"] == "600000")["close"]
        px_b = next(r for r in price_rows if r["price_date"] == d and r["security_code"] == "000001")["close"]
        stock_value = positions["600000"] * px_a + positions["000001"] * px_b
        total_assets = cash + stock_value
        _insert(
            con,
            "account_snapshots",
            {
                "snapshot_id": str(uuid.uuid4()),
                "snapshot_date": d,
                "total_assets": total_assets,
                "cash": cash,
                "stock_market_value": stock_value,
                "margin_debt": 0.0,
                "external_flow": 0.0,
                "account_id": broker,
                "source": "sample",
                "note": "示例账户快照",
                "broker": broker,
                "batch_id": "sample",
                "source_row_hash": f"sample-account-{d}",
            },
        )

    last_date = dates[-1]
    for code, name, qty in [("600000", "浦发银行", positions["600000"]), ("000001", "平安银行", positions["000001"])]:
        if qty <= 0:
            continue
        close = next(r for r in price_rows if r["price_date"] == last_date and r["security_code"] == code)["close"]
        _insert(
            con,
            "holding_snapshots",
            {
                "holding_id": str(uuid.uuid4()),
                "snapshot_date": last_date,
                "security_code": code,
                "security_name": name,
                "quantity": qty,
                "market_value": qty * close,
                "cost_basis": qty * close,
                "unrealized_pnl": 0.0,
                "broker": broker,
                "batch_id": "sample",
                "source_row_hash": f"sample-holding-{code}-{last_date}",
            },
        )

    rebuild_daily_nav(con)
    return True
