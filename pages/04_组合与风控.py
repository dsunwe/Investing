import streamlit_bootstrap  # noqa: F401

import pandas as pd
import plotly.express as px
import streamlit as st

from trade_review.attribution import calculate_strategy_attribution, ensure_strategy_daily_pnl_table, rebuild_strategy_daily_pnl
from trade_review.db import safe_query, table_columns, table_exists
from trade_review.limit_up import add_next_day_returns, identify_limit_up_trades
from trade_review.nav import rebuild_daily_nav
from trade_review.performance import drawdown_period, period_returns, performance_summary
from trade_review.ui import (
    fmt_currency,
    fmt_num,
    fmt_pct,
    get_connection,
    plot_drawdown,
    plot_nav,
    plot_position,
    setup_page,
)


setup_page("组合与风控")
con = get_connection()

st.title("组合与风控")
st.caption("集中查看净值回撤、持仓仓位、策略交易统计、策略 PnL 归因和打板专题。")


def _safe_df(sql: str, params=None) -> pd.DataFrame:
    return safe_query(con, sql, params or [])


def _daily_nav_df(order_by_account: bool = False) -> pd.DataFrame:
    if not table_exists(con, "daily_nav"):
        return pd.DataFrame()
    columns = table_columns(con, "daily_nav")
    order_cols = []
    if order_by_account and "account_id" in columns:
        order_cols.append("account_id")
    if "nav_date" in columns:
        order_cols.append("nav_date")
    sql = "SELECT * FROM daily_nav"
    if order_cols:
        sql += " ORDER BY " + ", ".join(order_cols)
    return _safe_df(sql)


def _latest_holdings() -> pd.DataFrame:
    if not table_exists(con, "holding_snapshots"):
        return pd.DataFrame()
    sample = _safe_df("SELECT * FROM holding_snapshots LIMIT 0")
    if sample.empty and len(sample.columns) == 0:
        return pd.DataFrame()
    value_col = "market_value" if "market_value" in sample.columns else "current_market_value" if "current_market_value" in sample.columns else None
    order_clause = f" ORDER BY {value_col} DESC NULLS LAST" if value_col else ""
    if "snapshot_date" not in sample.columns:
        return _safe_df(f"SELECT * FROM holding_snapshots{order_clause}")
    return _safe_df(
        f"""
        SELECT *
        FROM holding_snapshots
        WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM holding_snapshots)
        {order_clause}
        """
    )


def _trades_with_annotations() -> pd.DataFrame:
    return _safe_df(
        """
        SELECT t.*, COALESCE(a.strategy_tag, '未标注') AS strategy_tag,
               COALESCE(a.sub_strategy_tag, '未标注') AS sub_strategy_tag,
               COALESCE(a.market_state, '未标注') AS market_state,
               COALESCE(a.error_type, '未标注') AS error_type,
               COALESCE(a.planned, FALSE) AS planned
        FROM trades t
        LEFT JOIN trade_annotations a ON t.trade_id = a.trade_id
        """
    )


def _format_limit_stats(df: pd.DataFrame, group_by: str | None) -> pd.DataFrame:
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
                "次日高开率": float(group["next_gap_up"].mean() or 0) if "next_gap_up" in group else 0.0,
                "次日开盘收益": float(group["next_open_return"].mean() or 0) if "next_open_return" in group else 0.0,
                "次日最高收益": float(group["next_high_return"].mean() or 0) if "next_high_return" in group else 0.0,
                "次日收盘收益": float(group["next_close_return"].mean() or 0) if "next_close_return" in group else 0.0,
            }
        )
    return pd.DataFrame(rows)


tabs = st.tabs(["净值回撤", "持仓仓位", "策略交易统计", "策略PnL归因", "打板专题"])

with tabs[0]:
    if st.button("重算净值", type="primary"):
        try:
            rebuild_daily_nav(con)
            st.rerun()
        except Exception as exc:
            st.error(f"重算失败：{exc}")

    nav_df = _daily_nav_df(order_by_account=True)
    if nav_df.empty:
        st.info("暂无每日净值。")
    else:
        if "account_id" not in nav_df.columns:
            nav_df["account_id"] = "默认账户"
        accounts = sorted(nav_df["account_id"].fillna("默认账户").astype(str).unique().tolist())
        selected_account = st.selectbox("账户", accounts, key="portfolio_nav_account")
        nav_df = nav_df[nav_df["account_id"].fillna("默认账户").astype(str).eq(selected_account)].copy()
        if nav_df.empty:
            st.info("当前账户暂无每日净值。")
        else:
            summary = performance_summary(nav_df)
            dd = drawdown_period(nav_df)
            latest = nav_df.iloc[-1]
            if "external_cash_flow" not in nav_df.columns:
                nav_df["external_cash_flow"] = nav_df.get("external_flow", 0)
            if "fund_units" not in nav_df.columns:
                nav_df["fund_units"] = nav_df.get("shares", 0)
            nav_df["asset_change"] = nav_df["total_assets"].diff().fillna(0)
            nav_df["investment_pnl_estimate"] = nav_df["asset_change"] - nav_df["external_cash_flow"].fillna(0)

            cols = st.columns(8)
            cols[0].metric("单位净值", fmt_num(summary["unit_nav"], 4))
            cols[1].metric("累计收益", fmt_pct(summary["cumulative_return"]))
            cols[2].metric("日收益", fmt_pct(summary["daily_return"]))
            cols[3].metric("最大回撤", fmt_pct(summary["max_drawdown"]))
            cols[4].metric("当前回撤", fmt_pct(summary["current_drawdown"]))
            cols[5].metric("总资产", fmt_currency(latest.get("total_assets")))
            cols[6].metric("当日外部资金流", fmt_currency(latest.get("external_cash_flow", 0)))
            cols[7].metric("基金份额", fmt_num(latest.get("fund_units", 0), 2))

            st.plotly_chart(plot_nav(nav_df), width="stretch")
            st.plotly_chart(plot_drawdown(nav_df), width="stretch")

            left, right = st.columns(2)
            with left:
                monthly = period_returns(nav_df, "M")
                if not monthly.empty:
                    st.plotly_chart(px.bar(monthly, x="period", y="return", title="月度收益"), width="stretch")
            with right:
                yearly = period_returns(nav_df, "Y")
                if not yearly.empty:
                    st.plotly_chart(px.bar(yearly, x="period", y="return", title="年度收益"), width="stretch")

            st.subheader("最大回撤区间")
            st.dataframe(pd.DataFrame([dd]), width="stretch", hide_index=True)

            st.subheader("资金流拆解")
            flow_cols = [
                "account_id",
                "nav_date",
                "total_assets",
                "asset_change",
                "external_cash_flow",
                "investment_pnl_estimate",
                "fund_units",
                "unit_nav",
                "daily_return",
                "cumulative_return",
                "position_ratio",
            ]
            st.dataframe(nav_df[[col for col in flow_cols if col in nav_df.columns]], width="stretch", hide_index=True)

with tabs[1]:
    nav_df = _daily_nav_df()
    if not nav_df.empty:
        st.plotly_chart(plot_position(nav_df), width="stretch")

    holdings = _latest_holdings()
    if holdings.empty:
        st.info("暂无持仓快照。")
    else:
        left, right = st.columns([1, 1])
        with left:
            st.subheader("最新持仓")
            st.dataframe(holdings, width="stretch", hide_index=True)
        with right:
            st.subheader("持仓市值占比")
            value_col = "market_value" if "market_value" in holdings.columns else "current_market_value"
            name_col = "security_name" if "security_name" in holdings.columns else "security_code"
            if value_col in holdings.columns and name_col in holdings.columns:
                fig = px.pie(holdings, names=name_col, values=value_col, hole=0.45)
                fig.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(fig, width="stretch")

with tabs[2]:
    df = _trades_with_annotations()
    if df.empty:
        st.info("暂无交易记录。")
    else:
        for col in ["amount", "total_fee"]:
            if col not in df.columns:
                df[col] = 0.0
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        if "net_cash_flow" not in df.columns:
            df["net_cash_flow"] = df.get("net_amount", 0)
        df["planned"] = df["planned"].fillna(False).astype(bool)
        df["buy_amount"] = df["amount"].where(df["side"].eq("买入"), 0)
        df["sell_amount"] = df["amount"].where(df["side"].eq("卖出"), 0)
        df["buy_count"] = df["side"].eq("买入").astype(int)
        df["sell_count"] = df["side"].eq("卖出").astype(int)

        group_col = st.selectbox("统计维度", ["strategy_tag", "sub_strategy_tag", "market_state", "error_type", "planned"])
        trade_stats = (
            df.groupby(group_col, dropna=False)
            .agg(
                交易笔数=("trade_id", "count"),
                买入笔数=("buy_count", "sum"),
                卖出笔数=("sell_count", "sum"),
                成交额=("amount", "sum"),
                总费用=("total_fee", "sum"),
                买入金额=("buy_amount", "sum"),
                卖出金额=("sell_amount", "sum"),
                计划内交易占比=("planned", "mean"),
            )
            .reset_index()
            .sort_values("成交额", ascending=False)
        )

        cols = st.columns(4)
        cols[0].metric("交易笔数", len(df))
        cols[1].metric("总成交额", fmt_currency(df["amount"].sum()))
        cols[2].metric("总费用", fmt_currency(df["total_fee"].sum()))
        cols[3].metric("计划内占比", fmt_pct(df["planned"].mean()))

        st.plotly_chart(px.bar(trade_stats, x=group_col, y="成交额", text="交易笔数"), width="stretch")
        st.dataframe(trade_stats, width="stretch", hide_index=True)

with tabs[3]:
    st.caption("收益贡献使用加权平均成本法估算。买入增加策略持仓成本，卖出确认已实现盈亏，持仓按日线收盘价计算浮盈变化。")
    market_prices_ready = table_exists(con, "market_price_daily") and not _safe_df("SELECT 1 FROM market_price_daily LIMIT 1").empty
    if not table_exists(con, "strategy_daily_pnl"):
        try:
            ensure_strategy_daily_pnl_table(con)
        except Exception as exc:
            st.warning(f"策略 PnL 缓存表暂不可用：{exc}")
    if st.button("重算策略收益贡献", type="primary", disabled=not market_prices_ready):
        try:
            rebuild_strategy_daily_pnl(con)
            st.rerun()
        except Exception as exc:
            st.warning(f"暂无法重算策略收益贡献：{exc}")

    trades = _safe_df("SELECT * FROM trades ORDER BY trade_date, trade_time")
    annotations = _safe_df("SELECT * FROM trade_annotations")
    prices = _safe_df("SELECT * FROM market_price_daily ORDER BY price_date") if market_prices_ready else pd.DataFrame()
    nav = _daily_nav_df()

    if trades.empty:
        st.info("暂无交易记录，无法计算策略收益贡献。")
    elif not market_prices_ready or prices.empty:
        st.info("暂无本地行情日线 market_price_daily，策略 PnL 归因暂不可用。")
    else:
        result = calculate_strategy_attribution(trades, annotations, prices, nav)
        if result.daily_pnl.empty or result.summary.empty:
            st.info("暂无可计算的策略收益贡献。请先导入行情日线，并为交易补充策略标签。")
        else:
            summary = result.summary.sort_values("total_pnl", ascending=False)
            metric_cols = st.columns(5)
            metric_cols[0].metric("策略数", summary["strategy_tag"].nunique())
            metric_cols[1].metric("总收益贡献", fmt_currency(summary["total_pnl"].sum()))
            metric_cols[2].metric("已实现盈亏", fmt_currency(summary["realized_pnl"].sum()))
            metric_cols[3].metric("浮盈变化", fmt_currency(summary["unrealized_pnl_change"].sum()))
            metric_cols[4].metric("贡献收益率", fmt_pct(summary["contribution_return"].sum()))

            left, right = st.columns(2)
            with left:
                st.plotly_chart(px.bar(summary, x="strategy_tag", y="total_pnl", title="策略收益贡献"), width="stretch")
            with right:
                st.plotly_chart(px.line(result.daily_pnl, x="nav_date", y="total_pnl", color="strategy_tag", title="每日收益贡献"), width="stretch")

            st.subheader("策略收益指标")
            st.dataframe(summary, width="stretch", hide_index=True)

            st.subheader("计划内 vs 计划外")
            sells = result.trade_pnl[result.trade_pnl["side"].eq("卖出")] if not result.trade_pnl.empty else pd.DataFrame()
            if sells.empty:
                st.info("暂无卖出成交，无法计算交易级已实现盈亏。")
            else:
                plan_stats = (
                    sells.groupby("planned", dropna=False)
                    .agg(卖出笔数=("trade_id", "count"), 已实现盈亏=("realized_pnl", "sum"), 平均单笔收益=("realized_pnl", "mean"))
                    .reset_index()
                )
                plan_stats["planned"] = plan_stats["planned"].map({True: "计划内", False: "计划外"})
                st.dataframe(plan_stats, width="stretch", hide_index=True)

with tabs[4]:
    group_label = st.selectbox("分组", ["全部", "market_state", "theme", "strategy_tag", "sub_strategy_tag"])
    group_by = None if group_label == "全部" else group_label
    trades = _safe_df("SELECT * FROM trades")
    annotations = _safe_df("SELECT * FROM trade_annotations")
    prices = _safe_df("SELECT * FROM market_price_daily") if table_exists(con, "market_price_daily") else pd.DataFrame()

    if trades.empty:
        st.info("暂无交易记录。")
    elif prices.empty:
        st.info("暂无本地行情日线 market_price_daily。导入日线后可估算封板、炸板和次日收益。")
    else:
        detail = add_next_day_returns(identify_limit_up_trades(trades, annotations, prices), prices)
        stats = _format_limit_stats(detail, group_by)
        overall = _format_limit_stats(detail, None)

        if stats.empty or overall.empty:
            st.info("暂无打板样本。")
        else:
            total = overall.iloc[0]
            cols = st.columns(5)
            cols[0].metric("打板次数", int(total["打板次数"]))
            cols[1].metric("封板率", fmt_pct(total["封板率"]))
            cols[2].metric("炸板率", fmt_pct(total["炸板率"]))
            cols[3].metric("次日高开率", fmt_pct(total["次日高开率"]))
            cols[4].metric("次日收盘收益", fmt_pct(total["次日收盘收益"]))

            st.info(
                "涨停价来源：market_price_daily.up_limit。当前未导入分钟线时使用日线近似："
                "close 接近 up_limit 视为封板，high 触及 up_limit 但 close 未封住视为炸板。"
            )

            st.plotly_chart(px.bar(stats, x="分组", y="打板次数", title="打板次数"), width="stretch")
            st.dataframe(stats, width="stretch", hide_index=True)

            st.subheader("明细")
            return_cols = [
                "trade_date",
                "security_code",
                "security_name",
                "price",
                "next_open_return",
                "next_high_return",
                "next_close_return",
                "sealed",
                "broke_board",
                "market_state",
                "theme",
                "strategy_tag",
                "sub_strategy_tag",
            ]
            st.dataframe(detail[[col for col in return_cols if col in detail.columns]], width="stretch", hide_index=True)
