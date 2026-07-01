from __future__ import annotations

import pandas as pd


def identify_limit_up_trades(trades: pd.DataFrame, annotations: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    df = trades.copy()
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    if not annotations.empty:
        df = df.merge(annotations[["trade_id", "is_limit_up", "market_state", "strategy_tag", "sub_strategy_tag", "theme"]], on="trade_id", how="left")
    else:
        for col in ["is_limit_up", "market_state", "strategy_tag", "sub_strategy_tag", "theme"]:
            df[col] = None

    if not prices.empty:
        px = prices.copy()
        px["price_date"] = pd.to_datetime(px["price_date"])
        df = df.merge(
            px[["price_date", "security_code", "open", "high", "close", "up_limit"]],
            left_on=["trade_date", "security_code"],
            right_on=["price_date", "security_code"],
            how="left",
        )
    else:
        for col in ["open", "high", "close", "up_limit"]:
            df[col] = None

    auto_flag = (df["side"].eq("买入")) & (df["up_limit"].fillna(0) > 0) & (df["price"] >= df["up_limit"] * 0.997)
    manual_flag = df["is_limit_up"].fillna(False).astype(bool)
    df["limit_up_trade"] = manual_flag | auto_flag
    df["sealed"] = df["close"].fillna(0) >= df["up_limit"].fillna(0) * 0.997
    df["broke_board"] = (df["high"].fillna(0) >= df["up_limit"].fillna(0) * 0.997) & ~df["sealed"]
    return df[df["limit_up_trade"] & df["side"].eq("买入")].copy()


def add_next_day_returns(limit_trades: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    if limit_trades.empty or prices.empty:
        return limit_trades.copy()
    px = prices.copy()
    px["price_date"] = pd.to_datetime(px["price_date"])
    px = px.sort_values(["security_code", "price_date"])
    next_px = px.copy()
    for col in ["price_date", "open", "high", "close"]:
        next_px[f"next_{col}"] = next_px.groupby("security_code")[col].shift(-1)
    next_px = next_px[["price_date", "security_code", "next_price_date", "next_open", "next_high", "next_close"]]
    out = limit_trades.merge(
        next_px,
        left_on=["trade_date", "security_code"],
        right_on=["price_date", "security_code"],
        how="left",
        suffixes=("", "_next_lookup"),
    )
    base = out["price"].replace(0, pd.NA)
    out["next_open_return"] = out["next_open"] / base - 1
    out["next_high_return"] = out["next_high"] / base - 1
    out["next_close_return"] = out["next_close"] / base - 1
    out["next_gap_up"] = out["next_open_return"] > 0
    return out


def limit_up_stats(con, group_by: str | None = None) -> pd.DataFrame:
    trades = con.execute("SELECT * FROM trades").df()
    annotations = con.execute("SELECT * FROM trade_annotations").df()
    prices = con.execute("SELECT * FROM market_price_daily").df()
    df = add_next_day_returns(identify_limit_up_trades(trades, annotations, prices), prices)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "分组",
                "打板次数",
                "封板率",
                "炸板率",
                "次日高开率",
                "次日开盘收益",
                "次日最高收益",
                "次日收盘收益",
            ]
        )
    group_col = group_by if group_by and group_by in df.columns else None
    groups = [(None, df)] if group_col is None else list(df.groupby(group_col, dropna=False))
    rows = []
    for key, group in groups:
        rows.append(
            {
                "分组": "全部" if key is None or pd.isna(key) else str(key),
                "打板次数": int(len(group)),
                "封板率": float(group["sealed"].mean() or 0),
                "炸板率": float(group["broke_board"].mean() or 0),
                "次日高开率": float(group["next_gap_up"].mean() or 0),
                "次日开盘收益": float(group["next_open_return"].mean() or 0),
                "次日最高收益": float(group["next_high_return"].mean() or 0),
                "次日收盘收益": float(group["next_close_return"].mean() or 0),
            }
        )
    return pd.DataFrame(rows)

