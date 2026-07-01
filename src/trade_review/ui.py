from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from .config import DEFAULT_DB_PATH
from .db import connect, init_schema


@st.cache_resource(show_spinner=False)
def cached_connection(db_path: str):
    return connect(Path(db_path))


def get_connection():
    try:
        con = cached_connection(str(DEFAULT_DB_PATH))
        init_schema(con)
        return con
    except RuntimeError as exc:
        st.error(str(exc))
        st.stop()
    except Exception as exc:
        st.error(f"数据库连接或初始化失败：{exc}")
        st.info("如果看到 DuckDB lock 报错，请先关闭其他正在运行的 Streamlit 进程。")
        st.stop()


def setup_page(title: str) -> None:
    st.set_page_config(page_title=title, layout="wide")


def fmt_currency(value) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):,.2f}"


def fmt_pct(value) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):.2%}"


def fmt_num(value, digits: int = 2) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):,.{digits}f}"


def show_empty_state(message: str) -> None:
    st.info(message)


def query(con, sql: str, params=None) -> pd.DataFrame:
    if params is None:
        return con.execute(sql).df()
    return con.execute(sql, params).df()


def plot_nav(nav_df: pd.DataFrame):
    fig = go.Figure()
    if not nav_df.empty:
        fig.add_trace(go.Scatter(x=nav_df["nav_date"], y=nav_df["unit_nav"], mode="lines", name="单位净值"))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=10), yaxis_title="单位净值")
    return fig


def plot_drawdown(nav_df: pd.DataFrame):
    fig = go.Figure()
    if not nav_df.empty:
        fig.add_trace(
            go.Scatter(
                x=nav_df["nav_date"],
                y=nav_df["current_drawdown"],
                fill="tozeroy",
                mode="lines",
                name="当前回撤",
            )
        )
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=30, b=10), yaxis_tickformat=".0%")
    return fig


def plot_position(nav_df: pd.DataFrame):
    if nav_df.empty:
        return go.Figure()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=nav_df["nav_date"], y=nav_df["position_ratio"], mode="lines", name="股票仓位"))
    fig.add_trace(go.Scatter(x=nav_df["nav_date"], y=nav_df["cash_ratio"], mode="lines", name="现金比例"))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10), yaxis_tickformat=".0%")
    return fig


def bar_chart(df: pd.DataFrame, x: str, y: str, title: str = ""):
    if df.empty:
        return go.Figure()
    fig = px.bar(df, x=x, y=y, title=title)
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=40, b=10))
    return fig
