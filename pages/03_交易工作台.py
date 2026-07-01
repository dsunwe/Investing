import streamlit_bootstrap  # noqa: F401

import uuid

import pandas as pd
import streamlit as st

from trade_review.db import safe_query
from trade_review.ui import fmt_currency, get_connection, setup_page


setup_page("交易工作台")
con = get_connection()

st.title("交易工作台")
st.caption("集中查看交易流水、批量复盘、单笔详情和复盘覆盖率。")


def _safe_df(sql: str, params=None) -> pd.DataFrame:
    return safe_query(con, sql, params or [])


def _load_trades() -> pd.DataFrame:
    trades = _safe_df(
        """
        SELECT t.*,
               a.annotation_id, a.strategy_tag, a.sub_strategy_tag, a.planned,
               a.buy_reason, a.sell_reason, a.market_state, a.error_type,
               a.emotion_state, a.is_limit_up, a.theme, a.review_note
        FROM trades t
        LEFT JOIN trade_annotations a ON t.trade_id = a.trade_id
        ORDER BY t.trade_date DESC, t.trade_time DESC
        """
    )
    if not trades.empty and "net_cash_flow" not in trades.columns:
        trades["net_cash_flow"] = trades.get("net_amount", 0)
    return trades


def _text(value) -> str:
    return "" if pd.isna(value) else str(value)


def _save_annotation(row: dict, values: dict) -> None:
    existing = con.execute(
        "SELECT annotation_id FROM trade_annotations WHERE trade_id = ?",
        [row["trade_id"]],
    ).fetchone()
    payload = [
        values.get("strategy_tag") or "",
        values.get("sub_strategy_tag") or "",
        bool(values.get("planned")),
        values.get("buy_reason") or "",
        values.get("sell_reason") or "",
        values.get("market_state") or "",
        values.get("error_type") or "",
        values.get("emotion_state") or "",
        bool(values.get("is_limit_up")),
        values.get("theme") or "",
        values.get("review_note") or "",
    ]
    if existing:
        con.execute(
            """
            UPDATE trade_annotations
            SET strategy_tag = ?, sub_strategy_tag = ?, planned = ?, buy_reason = ?, sell_reason = ?,
                market_state = ?, error_type = ?, emotion_state = ?, is_limit_up = ?, theme = ?,
                review_note = ?, updated_at = current_timestamp
            WHERE trade_id = ?
            """,
            payload + [row["trade_id"]],
        )
    else:
        con.execute(
            """
            INSERT INTO trade_annotations
            (annotation_id, trade_id, strategy_tag, sub_strategy_tag, planned, buy_reason, sell_reason,
             market_state, error_type, emotion_state, is_limit_up, theme, review_note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [str(uuid.uuid4()), row["trade_id"]] + payload,
        )


def _save_annotation_bulk(edit: dict) -> None:
    existing = con.execute(
        "SELECT annotation_id FROM trade_annotations WHERE trade_id = ?",
        [edit["trade_id"]],
    ).fetchone()
    values = [
        edit.get("strategy_tag") or "",
        edit.get("sub_strategy_tag") or "",
        bool(edit.get("planned")),
        edit.get("market_state") or "",
        edit.get("error_type") or "",
        edit.get("emotion_state") or "",
        bool(edit.get("is_limit_up")),
        edit.get("theme") or "",
    ]
    if existing:
        con.execute(
            """
            UPDATE trade_annotations
            SET strategy_tag = ?, sub_strategy_tag = ?, planned = ?,
                market_state = ?, error_type = ?, emotion_state = ?,
                is_limit_up = ?, theme = ?, updated_at = current_timestamp
            WHERE trade_id = ?
            """,
            values + [edit["trade_id"]],
        )
    else:
        con.execute(
            """
            INSERT INTO trade_annotations
            (annotation_id, trade_id, strategy_tag, sub_strategy_tag, planned,
             market_state, error_type, emotion_state, is_limit_up, theme)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [str(uuid.uuid4()), edit["trade_id"]] + values,
        )


trades = _load_trades()
tabs = st.tabs(["交易流水", "批量复盘", "单笔详情", "复盘覆盖"])

with tabs[0]:
    if trades.empty:
        st.info("暂无交易记录。")
    else:
        display = trades.copy()
        for col in ["side", "security_code", "security_name", "strategy_tag", "market_state", "error_type"]:
            if col in display.columns:
                display[col] = display[col].fillna("")

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            sides = ["全部"] + sorted([x for x in display["side"].dropna().astype(str).unique().tolist() if x])
            side = st.selectbox("方向", sides)
        with c2:
            codes = ["全部"] + sorted([x for x in display["security_code"].dropna().astype(str).unique().tolist() if x])
            code = st.selectbox("证券代码", codes)
        with c3:
            strategies = ["全部"] + sorted([x for x in display["strategy_tag"].dropna().astype(str).unique().tolist() if x])
            strategy = st.selectbox("策略", strategies)
        with c4:
            max_rows = st.number_input("显示行数", min_value=20, max_value=1000, value=200, step=20)

        filtered = display.copy()
        if side != "全部":
            filtered = filtered[filtered["side"].astype(str).eq(side)]
        if code != "全部":
            filtered = filtered[filtered["security_code"].astype(str).eq(code)]
        if strategy != "全部":
            filtered = filtered[filtered["strategy_tag"].astype(str).eq(strategy)]

        metric_cols = st.columns(4)
        metric_cols[0].metric("交易笔数", len(filtered))
        metric_cols[1].metric("成交额", fmt_currency(filtered.get("amount", pd.Series(dtype=float)).sum()))
        metric_cols[2].metric("费用", fmt_currency(filtered.get("total_fee", pd.Series(dtype=float)).sum()))
        metric_cols[3].metric("证券数", filtered["security_code"].nunique() if "security_code" in filtered else 0)

        cols = [
            "trade_id",
            "trade_date",
            "trade_time",
            "security_code",
            "security_name",
            "side",
            "price",
            "quantity",
            "amount",
            "total_fee",
            "strategy_tag",
            "market_state",
            "error_type",
            "planned",
        ]
        st.dataframe(filtered[[col for col in cols if col in filtered.columns]].head(int(max_rows)), width="stretch", hide_index=True)

with tabs[1]:
    if trades.empty:
        st.info("暂无交易记录。")
    else:
        bulk_cols = [
            "trade_id",
            "trade_date",
            "trade_time",
            "security_code",
            "security_name",
            "side",
            "price",
            "quantity",
            "strategy_tag",
            "sub_strategy_tag",
            "planned",
            "market_state",
            "error_type",
            "emotion_state",
            "is_limit_up",
            "theme",
        ]
        bulk = trades[[col for col in bulk_cols if col in trades.columns]].copy()
        for col in ["strategy_tag", "sub_strategy_tag", "market_state", "error_type", "emotion_state", "theme"]:
            if col not in bulk:
                bulk[col] = ""
            bulk[col] = bulk[col].fillna("")
        for col in ["planned", "is_limit_up"]:
            if col not in bulk:
                bulk[col] = False
            bulk[col] = bulk[col].fillna(False).astype(bool)

        edited_bulk = st.data_editor(
            bulk,
            width="stretch",
            hide_index=True,
            disabled=[
                "trade_id",
                "trade_date",
                "trade_time",
                "security_code",
                "security_name",
                "side",
                "price",
                "quantity",
            ],
            column_config={
                "trade_id": st.column_config.TextColumn("trade_id"),
                "trade_date": st.column_config.DateColumn("日期"),
                "trade_time": st.column_config.TextColumn("时间"),
                "security_code": st.column_config.TextColumn("证券代码"),
                "security_name": st.column_config.TextColumn("证券名称"),
                "side": st.column_config.TextColumn("方向"),
                "price": st.column_config.NumberColumn("价格"),
                "quantity": st.column_config.NumberColumn("数量"),
                "strategy_tag": st.column_config.TextColumn("策略标签"),
                "sub_strategy_tag": st.column_config.TextColumn("子策略"),
                "planned": st.column_config.CheckboxColumn("计划内"),
                "market_state": st.column_config.SelectboxColumn("市场状态", options=["", "强势", "震荡", "弱势", "退潮", "冰点"]),
                "error_type": st.column_config.TextColumn("错误类型"),
                "emotion_state": st.column_config.SelectboxColumn("情绪状态", options=["", "冷静", "犹豫", "冲动", "恐惧", "贪婪", "疲惫"]),
                "is_limit_up": st.column_config.CheckboxColumn("打板"),
                "theme": st.column_config.TextColumn("题材"),
            },
        )

        if st.button("保存批量复盘", type="primary"):
            try:
                con.execute("BEGIN TRANSACTION")
                for edit in edited_bulk.to_dict(orient="records"):
                    _save_annotation_bulk(edit)
                con.execute("COMMIT")
                st.success("批量复盘已保存。")
                st.rerun()
            except Exception as exc:
                try:
                    con.execute("ROLLBACK")
                except Exception:
                    pass
                st.error(f"批量保存失败：{exc}")

with tabs[2]:
    if trades.empty:
        st.info("暂无交易记录。")
    else:
        display = trades.copy()
        display["label"] = (
            display["trade_date"].astype(str).str[:10]
            + " "
            + display["trade_time"].fillna("").astype(str)
            + " "
            + display["side"].fillna("").astype(str)
            + " "
            + display["security_code"].fillna("").astype(str)
            + " "
            + display["security_name"].fillna("").astype(str)
            + " "
            + display["price"].fillna(0).astype(str)
            + " "
            + display["quantity"].fillna(0).astype(int).astype(str)
            + "股"
        )
        label_map = dict(zip(display["trade_id"], display["label"]))
        trade_id = st.selectbox(
            "交易",
            display["trade_id"].tolist(),
            format_func=lambda tid: label_map.get(tid, str(tid)),
        )
        row = display[display["trade_id"] == trade_id].iloc[0]

        with st.form("trade_workbench_annotation_form"):
            col1, col2, col3 = st.columns(3)
            with col1:
                strategy_tag = st.text_input("策略标签", value=_text(row.get("strategy_tag")))
                sub_strategy_tag = st.text_input("子策略标签", value=_text(row.get("sub_strategy_tag")))
                planned = st.checkbox("计划内", value=bool(row.get("planned")) if pd.notna(row.get("planned")) else False)
                is_limit_up = st.checkbox("打板", value=bool(row.get("is_limit_up")) if pd.notna(row.get("is_limit_up")) else False)
            with col2:
                market_options = ["", "强势", "震荡", "弱势", "退潮", "冰点"]
                emotion_options = ["", "冷静", "犹豫", "冲动", "恐惧", "贪婪", "疲惫"]
                market_state = st.selectbox("市场状态", market_options, index=market_options.index(row.get("market_state")) if row.get("market_state") in market_options else 0)
                error_type = st.text_input("错误类型", value=_text(row.get("error_type")))
                emotion_state = st.selectbox("情绪状态", emotion_options, index=emotion_options.index(row.get("emotion_state")) if row.get("emotion_state") in emotion_options else 0)
                theme = st.text_input("题材", value=_text(row.get("theme")))
            with col3:
                buy_reason = st.text_area("买入理由", value=_text(row.get("buy_reason")), height=90)
                sell_reason = st.text_area("卖出原因", value=_text(row.get("sell_reason")), height=90)

            review_note = st.text_area("复盘笔记", value=_text(row.get("review_note")), height=130)
            submitted = st.form_submit_button("保存复盘", type="primary")

        if submitted:
            try:
                _save_annotation(
                    row.to_dict(),
                    {
                        "strategy_tag": strategy_tag,
                        "sub_strategy_tag": sub_strategy_tag,
                        "planned": planned,
                        "buy_reason": buy_reason,
                        "sell_reason": sell_reason,
                        "market_state": market_state,
                        "error_type": error_type,
                        "emotion_state": emotion_state,
                        "is_limit_up": is_limit_up,
                        "theme": theme,
                        "review_note": review_note,
                    },
                )
                st.success("复盘已保存。")
                st.rerun()
            except Exception as exc:
                st.error(f"保存失败：{exc}")

with tabs[3]:
    coverage = _safe_df(
        """
        SELECT
          COUNT(*) AS total_trades,
          SUM(CASE WHEN a.annotation_id IS NOT NULL THEN 1 ELSE 0 END) AS annotated_trades,
          SUM(CASE WHEN a.strategy_tag IS NOT NULL AND a.strategy_tag <> '' THEN 1 ELSE 0 END) AS strategy_tagged,
          SUM(CASE WHEN COALESCE(a.planned, FALSE) THEN 1 ELSE 0 END) AS planned_trades
        FROM trades t
        LEFT JOIN trade_annotations a ON t.trade_id = a.trade_id
        """
    )
    if coverage.empty:
        st.info("暂无复盘覆盖数据。")
    else:
        st.dataframe(coverage, width="stretch", hide_index=True)
