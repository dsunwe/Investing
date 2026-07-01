import streamlit_bootstrap  # noqa: F401

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from trade_review.backtest import FeeConfig, persist_backtest, run_ma_backtest
from trade_review.db import safe_query, table_exists
from trade_review.ui import fmt_pct, get_connection, setup_page


setup_page("实验室")
con = get_connection()

st.title("实验室")
st.caption("回测与实验功能入口。页面加载时只读取行情代码列表，运行时再按代码和日期加载行情。")


def _safe_df(sql: str, params=None) -> pd.DataFrame:
    return safe_query(con, sql, params or [])


if not table_exists(con, "market_price_daily"):
    codes_df = pd.DataFrame()
else:
    codes_df = _safe_df(
        """
        SELECT DISTINCT security_code
        FROM market_price_daily
        WHERE security_code IS NOT NULL AND security_code <> ''
        ORDER BY security_code
        """
    )

if codes_df.empty:
    st.info("暂无本地行情日线。导入 market_price_daily 后可使用回测实验室。")
else:
    codes = codes_df["security_code"].dropna().astype(str).tolist()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        security_code = st.selectbox("证券代码", codes)
        initial_cash = st.number_input("初始资金", min_value=1000.0, value=100000.0, step=10000.0)

    date_bounds = _safe_df(
        """
        SELECT MIN(price_date) AS start_date, MAX(price_date) AS end_date
        FROM market_price_daily
        WHERE security_code = ?
        """,
        [security_code],
    )
    if date_bounds.empty or pd.isna(date_bounds.iloc[0].get("start_date")) or pd.isna(date_bounds.iloc[0].get("end_date")):
        st.info("当前证券暂无可用行情日期。")
        st.stop()
    global_start = pd.to_datetime(date_bounds.iloc[0]["start_date"]).date()
    global_end = pd.to_datetime(date_bounds.iloc[0]["end_date"]).date()

    with col2:
        date_range = st.date_input("回测日期", value=(global_start, global_end), min_value=global_start, max_value=global_end)
        benchmark_code = st.selectbox("基准", ["无"] + codes, index=0)
    with col3:
        short_window = st.number_input("短均线", min_value=2, max_value=120, value=5)
        long_window = st.number_input("长均线", min_value=3, max_value=250, value=20)
        execution_price = st.selectbox("交易价格口径", ["收盘价"], help="当前 MA 示例策略使用收盘价成交，后续可扩展次日开盘、VWAP 和指定滑点。")
    with col4:
        commission_rate = st.number_input("佣金率", min_value=0.0, value=0.0003, format="%.5f")
        stamp_tax_rate = st.number_input("印花税率", min_value=0.0, value=0.0005, format="%.5f")
        slippage_bps = st.number_input("滑点 bps", min_value=0.0, value=5.0, step=1.0)

    fee = FeeConfig(commission_rate=commission_rate, stamp_tax_rate=stamp_tax_rate, slippage_bps=slippage_bps)
    if int(long_window) <= int(short_window):
        st.error("长均线必须大于短均线。")
        st.stop()
    elif not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
        st.error("请选择完整的开始和结束日期。")
        st.stop()
    else:
        start_date, end_date = date_range
        prices = _safe_df(
            """
            SELECT *
            FROM market_price_daily
            WHERE security_code = ? AND price_date BETWEEN ? AND ?
            ORDER BY price_date
            """,
            [security_code, start_date, end_date],
        )
        benchmark = pd.DataFrame()
        if benchmark_code != "无":
            benchmark = _safe_df(
                """
                SELECT price_date, close
                FROM market_price_daily
                WHERE security_code = ? AND price_date BETWEEN ? AND ?
                ORDER BY price_date
                """,
                [benchmark_code, start_date, end_date],
            )
            if not benchmark.empty:
                benchmark["benchmark_nav"] = benchmark["close"] / benchmark["close"].iloc[0]

        if prices.empty:
            st.info("当前证券和日期范围内没有行情。")
        elif st.button("运行回测", type="primary"):
            try:
                result = run_ma_backtest(prices, security_code, initial_cash, int(short_window), int(long_window), fee)
                if result.daily_nav.empty:
                    st.error("没有可回测的数据。")
                else:
                    run_id = persist_backtest(
                        con,
                        result,
                        name=f"{security_code} MA{short_window}/{long_window}",
                        strategy_name="MA Cross",
                        params={
                            "security_code": security_code,
                            "short_window": int(short_window),
                            "long_window": int(long_window),
                            "start_date": str(start_date),
                            "end_date": str(end_date),
                            "benchmark_code": benchmark_code,
                            "execution_price": execution_price,
                        },
                        fee=fee,
                        initial_cash=initial_cash,
                    )
                    st.session_state["latest_backtest_run_id"] = run_id
                    st.success(f"回测已保存：{run_id}")
            except Exception as exc:
                st.error(f"回测失败：{exc}")

    runs = _safe_df("SELECT * FROM backtest_runs ORDER BY created_at DESC")
    if not runs.empty:
        selected_run = st.selectbox("回测记录", runs["run_id"].tolist(), format_func=lambda rid: runs[runs["run_id"] == rid].iloc[0]["name"])
        bt_nav = _safe_df("SELECT * FROM backtest_daily_nav WHERE run_id = ? ORDER BY nav_date", [selected_run])
        real_nav = _safe_df("SELECT * FROM daily_nav ORDER BY nav_date")

        if not bt_nav.empty:
            latest = bt_nav.iloc[-1]
            cols = st.columns(4)
            cols[0].metric("回测收益", fmt_pct(latest["cumulative_return"]))
            cols[1].metric("最大回撤", fmt_pct(latest["max_drawdown"]))
            cols[2].metric("当前仓位", fmt_pct(latest["position_ratio"]))
            count = _safe_df("SELECT COUNT(*) AS n FROM backtest_trades WHERE run_id = ?", [selected_run])
            cols[3].metric("成交笔数", int(count.iloc[0]["n"]) if not count.empty else 0)

            fig = go.Figure()
            fig.add_trace(go.Scatter(x=bt_nav["nav_date"], y=bt_nav["unit_nav"], name="回测净值", mode="lines"))
            if not real_nav.empty:
                fig.add_trace(go.Scatter(x=real_nav["nav_date"], y=real_nav["unit_nav"], name="真实账户净值", mode="lines"))
            if "benchmark" in locals() and not benchmark.empty:
                fig.add_trace(go.Scatter(x=benchmark["price_date"], y=benchmark["benchmark_nav"], name=f"基准 {benchmark_code}", mode="lines"))
            fig.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10))
            st.plotly_chart(fig, width="stretch")

            detail_tabs = st.tabs(["订单", "成交", "持仓", "每日净值"])
            detail_tabs[0].dataframe(_safe_df("SELECT * FROM backtest_orders WHERE run_id = ? ORDER BY order_date", [selected_run]), width="stretch", hide_index=True)
            detail_tabs[1].dataframe(_safe_df("SELECT * FROM backtest_trades WHERE run_id = ? ORDER BY trade_date", [selected_run]), width="stretch", hide_index=True)
            detail_tabs[2].dataframe(_safe_df("SELECT * FROM backtest_positions WHERE run_id = ? ORDER BY position_date", [selected_run]), width="stretch", hide_index=True)
            detail_tabs[3].dataframe(bt_nav, width="stretch", hide_index=True)
