from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from .config import EXPORT_DIR, ensure_dirs
from .limit_up import limit_up_stats
from .performance import performance_summary


def period_window(period: str, anchor: date | None = None) -> tuple[date, date]:
    anchor = anchor or date.today()
    if period == "日报":
        return anchor, anchor
    if period == "周报":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
    if period == "月报":
        start = anchor.replace(day=1)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1) - timedelta(days=1)
        else:
            end = start.replace(month=start.month + 1) - timedelta(days=1)
        return start, end
    raise ValueError(f"不支持的报告周期: {period}")


def _fmt_pct(value) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):.2%}"


def generate_report_markdown(con, period: str, anchor: date | None = None) -> str:
    start, end = period_window(period, anchor)
    nav = con.execute(
        "SELECT * FROM daily_nav WHERE nav_date BETWEEN ? AND ? ORDER BY nav_date",
        [start, end],
    ).df()
    all_nav = con.execute("SELECT * FROM daily_nav ORDER BY nav_date").df()
    trades = con.execute(
        "SELECT * FROM trades WHERE trade_date BETWEEN ? AND ? ORDER BY trade_date, trade_time",
        [start, end],
    ).df()
    annotations = con.execute(
        """
        SELECT a.*, t.trade_date, t.security_code, t.security_name, t.side, t.amount
        FROM trade_annotations a
        JOIN trades t ON a.trade_id = t.trade_id
        WHERE t.trade_date BETWEEN ? AND ?
        ORDER BY t.trade_date
        """,
        [start, end],
    ).df()
    summary = performance_summary(all_nav)
    limit_stats = limit_up_stats(con)

    lines = [
        f"# {period} - {start} 至 {end}",
        "",
        "## 账户表现",
        f"- 最新净值: {summary['unit_nav']:.4f}" if summary["unit_nav"] is not None else "- 最新净值: -",
        f"- 累计收益率: {_fmt_pct(summary['cumulative_return'])}",
        f"- 当期收益率: {_fmt_pct(nav.iloc[-1]['unit_nav'] / nav.iloc[0]['unit_nav'] - 1) if len(nav) > 1 else '-'}",
        f"- 最大回撤: {_fmt_pct(summary['max_drawdown'])}",
        f"- 最新仓位: {_fmt_pct(summary['position_ratio'])}",
        "",
        "## 净值变化",
    ]
    if nav.empty:
        lines.append("- 当期没有净值记录")
    else:
        for row in nav.tail(10).to_dict(orient="records"):
            lines.append(f"- {str(row['nav_date'])[:10]}: 单位净值 {row['unit_nav']:.4f}, 日收益 {_fmt_pct(row['daily_return'])}")

    lines.extend(["", "## 交易列表"])
    if trades.empty:
        lines.append("- 当期没有交易")
    else:
        for row in trades.to_dict(orient="records"):
            lines.append(
                f"- {str(row['trade_date'])[:10]} {row.get('side','')} {row.get('security_code','')} {row.get('security_name','')} "
                f"{row.get('quantity',0):.0f}股 @ {row.get('price',0):.3f}"
            )

    lines.extend(["", "## 策略表现"])
    if annotations.empty:
        lines.append("- 当期没有复盘标签")
    else:
        grouped = annotations.groupby("strategy_tag", dropna=False)["amount"].agg(["count", "sum"]).reset_index()
        for row in grouped.to_dict(orient="records"):
            tag = row["strategy_tag"] if pd.notna(row["strategy_tag"]) else "未标注"
            lines.append(f"- {tag}: {int(row['count'])} 笔, 成交额 {row['sum']:.2f}")

    lines.extend(["", "## 打板表现"])
    if limit_stats.empty:
        lines.append("- 暂无打板样本")
    else:
        row = limit_stats.iloc[0]
        lines.append(
            f"- 打板 {int(row['打板次数'])} 次，封板率 {_fmt_pct(row['封板率'])}，炸板率 {_fmt_pct(row['炸板率'])}，"
            f"次日高开率 {_fmt_pct(row['次日高开率'])}"
        )

    lines.extend(["", "## 错误分类"])
    if annotations.empty or "error_type" not in annotations:
        lines.append("- 暂无错误分类")
    else:
        errors = annotations["error_type"].fillna("未标注").value_counts()
        for name, count in errors.items():
            lines.append(f"- {name}: {count}")

    lines.extend(["", "## 下阶段计划", "- 聚焦高质量计划内交易", "- 复盘未标注交易并补齐策略/错误分类", "- 跟踪打板样本的次日反馈"])
    return "\n".join(lines)


def export_report(con, period: str, fmt: str, anchor: date | None = None) -> Path:
    ensure_dirs()
    start, end = period_window(period, anchor)
    stem = f"{period}_{start}_{end}_{datetime.now().strftime('%H%M%S')}"
    markdown = generate_report_markdown(con, period, anchor)
    if fmt == "Markdown":
        path = EXPORT_DIR / f"{stem}.md"
        path.write_text(markdown, encoding="utf-8")
        return path
    if fmt == "HTML":
        path = EXPORT_DIR / f"{stem}.html"
        html = "<html><meta charset='utf-8'><body><pre>" + markdown.replace("&", "&amp;").replace("<", "&lt;") + "</pre></body></html>"
        path.write_text(html, encoding="utf-8")
        return path
    if fmt == "CSV":
        path = EXPORT_DIR / f"{stem}.csv"
        nav = con.execute(
            "SELECT * FROM daily_nav WHERE nav_date BETWEEN ? AND ? ORDER BY nav_date",
            [start, end],
        ).df()
        nav.to_csv(path, index=False)
        return path
    raise ValueError(f"不支持的导出格式: {fmt}")

