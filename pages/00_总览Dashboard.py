import streamlit_bootstrap  # noqa: F401

import pandas as pd
import plotly.express as px
import streamlit as st

from trade_review.db import safe_query, table_exists
from trade_review.performance import performance_summary
from trade_review.sample_data import seed_sample_data
from trade_review.ui import (
    fmt_currency,
    fmt_num,
    fmt_pct,
    get_connection,
    plot_drawdown,
    plot_nav,
    plot_position,
    setup_page,
    show_empty_state,
)


setup_page("总览 Dashboard")
con = get_connection()

st.title("总览 Dashboard")
st.caption("本地个人交易复盘、净值、仓位和最近交易的总入口。")

if not table_exists(con, "daily_nav"):
    show_empty_state("当前数据库还没有净值表。可以先加载示例数据，或在数据中心导入账户快照。")
    if st.button("加载示例数据", type="primary"):
        seed_sample_data(con, force=False)
        st.rerun()
    st.stop()

nav_df = safe_query(con, "SELECT * FROM daily_nav ORDER BY nav_date")
if nav_df.empty:
    show_empty_state("当前数据库还没有净值记录。可以先加载示例数据，或在数据中心导入账户快照。")
    if st.button("加载示例数据", type="primary"):
        seed_sample_data(con, force=False)
        st.rerun()
    st.stop()

if "account_id" not in nav_df.columns:
    nav_df["account_id"] = "默认账户"
accounts = sorted(nav_df["account_id"].fillna("默认账户").astype(str).unique().tolist())
selected_account = st.selectbox("账户", accounts)
nav_df = nav_df[nav_df["account_id"].fillna("默认账户").astype(str).eq(selected_account)].copy()

if nav_df.empty:
    show_empty_state("当前账户暂无净值记录。")
    st.stop()

summary = performance_summary(nav_df)

cols = st.columns(5)
cols[0].metric("最新日期", summary["latest_date"] or "-")
cols[1].metric("单位净值", fmt_num(summary["unit_nav"], 4), fmt_pct(summary["daily_return"]))
cols[2].metric("累计收益率", fmt_pct(summary["cumulative_return"]))
cols[3].metric("最大回撤", fmt_pct(summary["max_drawdown"]))
cols[4].metric("股票仓位", fmt_pct(summary["position_ratio"]))

left, right = st.columns([2, 1])
with left:
    st.plotly_chart(plot_nav(nav_df), width="stretch")
with right:
    latest = nav_df.iloc[-1]
    st.metric("账户总资产", fmt_currency(latest.get("total_assets")))
    st.metric("现金", fmt_currency(latest.get("cash")))
    st.metric("股票市值", fmt_currency(latest.get("stock_market_value")))

st.plotly_chart(plot_drawdown(nav_df), width="stretch")
st.plotly_chart(plot_position(nav_df), width="stretch")

trades = safe_query(
    con,
    """
    SELECT t.trade_date, t.security_code, t.security_name, t.side, t.price, t.quantity, t.amount,
           a.strategy_tag, a.market_state, a.error_type
    FROM trades t
    LEFT JOIN trade_annotations a ON t.trade_id = a.trade_id
    WHERE COALESCE(t.account_id, t.broker, '默认账户') = ?
    ORDER BY t.trade_date DESC, t.trade_time DESC
    LIMIT 20
    """,
    [selected_account],
)
imports = safe_query(
    con,
    """
    SELECT imported_at, broker, document_type, source_name, row_count, inserted_rows, duplicate_rows, status
    FROM import_batches
    ORDER BY imported_at DESC
    LIMIT 10
    """,
)

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("最近交易")
    st.dataframe(trades, width="stretch", hide_index=True)
with col_b:
    st.subheader("最近导入")
    st.dataframe(imports, width="stretch", hide_index=True)

strategy = safe_query(
    con,
    """
    SELECT COALESCE(a.strategy_tag, '未标注') AS strategy_tag,
           COUNT(*) AS trades,
           SUM(t.amount) AS turnover
    FROM trades t
    LEFT JOIN trade_annotations a ON t.trade_id = a.trade_id
    WHERE COALESCE(t.account_id, t.broker, '默认账户') = ?
    GROUP BY 1
    ORDER BY turnover DESC
    """,
    [selected_account],
)

if not strategy.empty:
    st.plotly_chart(px.bar(strategy, x="strategy_tag", y="turnover", text="trades"), width="stretch")
