from __future__ import annotations

import pandas as pd


def add_drawdowns(nav_df: pd.DataFrame, nav_col: str = "unit_nav") -> pd.DataFrame:
    if nav_df.empty or nav_col not in nav_df:
        return nav_df.copy()
    out = nav_df.copy()
    out = out.sort_values(out.columns[0]).reset_index(drop=True)
    peak = out[nav_col].cummax()
    out["current_drawdown"] = out[nav_col] / peak - 1
    out["max_drawdown"] = out["current_drawdown"].cummin()
    return out


def performance_summary(nav_df: pd.DataFrame) -> dict[str, float | str | None]:
    if nav_df.empty:
        return {
            "latest_date": None,
            "unit_nav": None,
            "cumulative_return": None,
            "daily_return": None,
            "max_drawdown": None,
            "current_drawdown": None,
            "position_ratio": None,
            "cash_ratio": None,
        }
    ordered = nav_df.sort_values("nav_date")
    latest = ordered.iloc[-1]
    return {
        "latest_date": str(latest.get("nav_date", ""))[:10],
        "unit_nav": float(latest.get("unit_nav", 0) or 0),
        "cumulative_return": float(latest.get("cumulative_return", 0) or 0),
        "daily_return": float(latest.get("daily_return", 0) or 0),
        "max_drawdown": float(latest.get("max_drawdown", 0) or 0),
        "current_drawdown": float(latest.get("current_drawdown", 0) or 0),
        "position_ratio": float(latest.get("position_ratio", 0) or 0),
        "cash_ratio": float(latest.get("cash_ratio", 0) or 0),
    }


def period_returns(nav_df: pd.DataFrame, freq: str) -> pd.DataFrame:
    if nav_df.empty:
        return pd.DataFrame(columns=["period", "return"])
    df = nav_df.copy()
    df["nav_date"] = pd.to_datetime(df["nav_date"])
    df = df.sort_values("nav_date")
    grouped = df.groupby(df["nav_date"].dt.to_period(freq))
    rows = []
    for period, group in grouped:
        first = group.iloc[0]["unit_nav"]
        last = group.iloc[-1]["unit_nav"]
        rows.append({"period": str(period), "return": last / first - 1 if first else 0})
    return pd.DataFrame(rows)


def drawdown_period(nav_df: pd.DataFrame) -> dict[str, str | float | None]:
    if nav_df.empty:
        return {"start": None, "trough": None, "end": None, "drawdown": None}
    df = nav_df.copy()
    df["nav_date"] = pd.to_datetime(df["nav_date"])
    df = df.sort_values("nav_date").reset_index(drop=True)
    df["peak_nav"] = df["unit_nav"].cummax()
    df["drawdown"] = df["unit_nav"] / df["peak_nav"] - 1
    trough_idx = int(df["drawdown"].idxmin())
    trough = df.iloc[trough_idx]
    start_idx = int(df.loc[:trough_idx, "unit_nav"].idxmax())
    recovered = df[(df.index > trough_idx) & (df["unit_nav"] >= df.iloc[start_idx]["unit_nav"])]
    end = recovered.iloc[0]["nav_date"] if not recovered.empty else None
    return {
        "start": str(df.iloc[start_idx]["nav_date"].date()),
        "trough": str(trough["nav_date"].date()),
        "end": str(end.date()) if end is not None else None,
        "drawdown": float(trough["drawdown"]),
    }

