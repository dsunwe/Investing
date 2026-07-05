import streamlit_bootstrap  # noqa: F401

from datetime import date, timedelta
from typing import Any

import pandas as pd
import streamlit as st

from trade_review import emotion_cycle as emotion_cycle_service
from trade_review.ui import get_connection, setup_page


DEFAULT_ACCOUNT_ID = getattr(emotion_cycle_service, "DEFAULT_ACCOUNT_ID", "默认账户")
MOMENTUM_SCORE_MIN = getattr(emotion_cycle_service, "MOMENTUM_SCORE_MIN", -12.0)
MOMENTUM_SCORE_MAX = getattr(emotion_cycle_service, "MOMENTUM_SCORE_MAX", 12.0)
POTENTIAL_SCORE_MIN = getattr(emotion_cycle_service, "POTENTIAL_SCORE_MIN", -10.0)
POTENTIAL_SCORE_MAX = getattr(emotion_cycle_service, "POTENTIAL_SCORE_MAX", 10.0)
build_cycle_stage_score_chart = emotion_cycle_service.build_cycle_stage_score_chart
build_momentum_potential_chart = emotion_cycle_service.build_momentum_potential_chart
ensure_emotion_cycle_schema = emotion_cycle_service.ensure_emotion_cycle_schema
get_cycle_stage_score = emotion_cycle_service.get_cycle_stage_score
get_daily_emotion_cycle = emotion_cycle_service.get_daily_emotion_cycle
get_emotion_cycle_summary_for_premarket = emotion_cycle_service.get_emotion_cycle_summary_for_premarket
list_cycle_stage_mappings = emotion_cycle_service.list_cycle_stage_mappings
list_daily_emotion_cycle = emotion_cycle_service.list_daily_emotion_cycle
upsert_daily_emotion_cycle = emotion_cycle_service.upsert_daily_emotion_cycle

TREND_OPTIONS = ["向上", "震荡偏强", "震荡", "震荡偏弱", "向下"]
HISTORY_COLUMNS = [
    "trade_date",
    "account_id",
    "momentum_score",
    "potential_score",
    "cycle_stage",
    "cycle_stage_score",
    "leader_exists",
    "leader_broken",
    "leader_big_loss",
    "sh_below_ma5",
    "cyb_below_ma5",
    "sh_trend_direction",
    "note",
    "updated_at",
]


def _text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return str(value)


def _number(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return float(value)


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return bool(value)


def _history_view(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=HISTORY_COLUMNS)
    result = df.copy()
    for column in HISTORY_COLUMNS:
        if column not in result:
            result[column] = None
    return result[HISTORY_COLUMNS]


def _summary_table(summary: dict[str, Any]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"项目": "来源日期", "内容": summary.get("source_date") or "-"},
            {"项目": "是否为当天记录", "内容": "是" if summary.get("is_exact_date") else "否"},
            {"项目": "动能", "内容": summary.get("momentum_score")},
            {"项目": "势能", "内容": summary.get("potential_score")},
            {"项目": "周期阶段", "内容": summary.get("cycle_stage") or "-"},
            {"项目": "阶段分数", "内容": summary.get("cycle_stage_score")},
            {"项目": "总龙头是否出现", "内容": "是" if summary.get("leader_exists") else "否"},
            {"项目": "总龙头是否断板", "内容": "是" if summary.get("leader_broken") else "否"},
            {"项目": "总龙头是否大面", "内容": "是" if summary.get("leader_big_loss") else "否"},
            {"项目": "上证是否跌破5日线", "内容": "是" if summary.get("sh_below_ma5") else "否"},
            {"项目": "创业板是否跌破5日线", "内容": "是" if summary.get("cyb_below_ma5") else "否"},
            {"项目": "上证趋势方向", "内容": summary.get("sh_trend_direction") or "-"},
            {"项目": "备注", "内容": summary.get("note") or "-"},
        ]
    )


setup_page("09 情绪周期面板")
con = get_connection()
ensure_emotion_cycle_schema(con)

st.title("09 情绪周期面板")
tabs = st.tabs(["每日录入", "图表", "历史记录", "盘前引用预览"])
stage_df = list_cycle_stage_mappings(con)
stage_options = stage_df["stage_name"].tolist() if not stage_df.empty else []
if not stage_options:
    st.error("情绪周期阶段映射表为空，请先初始化 cycle_stage_mappings。")
    st.stop()

with tabs[0]:
    st.subheader("每日录入")
    top_cols = st.columns(2)
    with top_cols[0]:
        trade_date = st.date_input("日期", value=date.today(), key="emotion_cycle_input_date")
    with top_cols[1]:
        account_id = st.text_input("账户", value=DEFAULT_ACCOUNT_ID, key="emotion_cycle_input_account")

    entry = get_daily_emotion_cycle(con, trade_date, account_id=account_id) or {}
    current_stage = _text(entry.get("cycle_stage"), stage_options[0] if stage_options else "")
    stage_index = stage_options.index(current_stage) if current_stage in stage_options else 0

    score_cols = st.columns(4)
    with score_cols[0]:
        momentum_score = st.number_input(
            "动能数值",
            min_value=MOMENTUM_SCORE_MIN,
            max_value=MOMENTUM_SCORE_MAX,
            value=_number(entry.get("momentum_score"), 0.0),
            step=1.0,
            help="正值代表短线进攻动能、赚钱效应和主动性增强；0代表中性；负值代表退潮、亏钱效应、追涨负反馈和短线风险释放。",
        )
    with score_cols[1]:
        potential_score = st.number_input(
            "势能数值",
            min_value=POTENTIAL_SCORE_MIN,
            max_value=POTENTIAL_SCORE_MAX,
            value=_number(entry.get("potential_score"), 0.0),
            step=1.0,
            help="正值代表周期延续基础、主线持续性和结构承接较好；0代表中性；负值代表主线衰减、结构破坏、承接不足和持续性下降。",
        )
    with score_cols[2]:
        cycle_stage = st.selectbox("情绪周期阶段", stage_options, index=stage_index)
    with score_cols[3]:
        cycle_stage_score = get_cycle_stage_score(con, cycle_stage)
        st.metric("阶段分数", "-" if cycle_stage_score is None else cycle_stage_score)
    st.caption("正值代表进攻和赚钱效应，0 代表中性，负值代表退潮、亏钱效应和周期衰减。")

    leader_cols = st.columns(3)
    with leader_cols[0]:
        leader_exists = st.checkbox("总龙头是否出现", value=_bool(entry.get("leader_exists")))
    with leader_cols[1]:
        leader_broken = st.checkbox("总龙头是否断板", value=_bool(entry.get("leader_broken")))
    with leader_cols[2]:
        leader_big_loss = st.checkbox("总龙头是否大面", value=_bool(entry.get("leader_big_loss")))

    index_cols = st.columns(3)
    with index_cols[0]:
        sh_below_ma5 = st.checkbox("上证指数是否跌破5日线", value=_bool(entry.get("sh_below_ma5")))
    with index_cols[1]:
        cyb_below_ma5 = st.checkbox("创业板指是否跌破5日线", value=_bool(entry.get("cyb_below_ma5")))
    with index_cols[2]:
        trend_value = _text(entry.get("sh_trend_direction"), "震荡")
        trend_index = TREND_OPTIONS.index(trend_value) if trend_value in TREND_OPTIONS else 2
        sh_trend_direction = st.selectbox("上证指数趋势方向", TREND_OPTIONS, index=trend_index)

    if cycle_stage == "高潮期1" and (float(momentum_score) != 12.0 or float(potential_score) != 10.0):
        st.warning("当前阶段选择为高潮期1，但动能/势能未满足 动能=12、势能=10，请确认是否录入一致。")
    if cycle_stage == "龙死亡期" and not leader_big_loss:
        st.warning("当前阶段为龙死亡期，但未勾选总龙头大面，请确认是否录入一致。")
    if leader_big_loss and cycle_stage not in ["龙死亡期", "衰退期", "转弱期"]:
        st.warning("总龙头大面已出现，但当前阶段并非龙死亡期/衰退期/转弱期，请确认周期阶段是否需要调整。")
    if sh_below_ma5 and cyb_below_ma5 and sh_trend_direction == "向下":
        st.warning("上证与创业板均跌破5日线，且上证趋势向下，指数环境不支持主动放大进攻。")

    note = st.text_area("备注", value=_text(entry.get("note")), height=120)

    if st.button("保存/更新记录", type="primary"):
        record_id = upsert_daily_emotion_cycle(
            con,
            {
                "trade_date": trade_date,
                "account_id": account_id,
                "momentum_score": momentum_score,
                "potential_score": potential_score,
                "cycle_stage": cycle_stage,
                "leader_exists": leader_exists,
                "leader_broken": leader_broken,
                "leader_big_loss": leader_big_loss,
                "sh_below_ma5": sh_below_ma5,
                "cyb_below_ma5": cyb_below_ma5,
                "sh_trend_direction": sh_trend_direction,
                "note": note,
            },
        )
        saved = get_daily_emotion_cycle(con, trade_date, account_id=account_id) or {}
        st.success("已保存")
        st.metric("当前阶段分数", saved.get("cycle_stage_score"))
        st.info(
            f"{saved.get('trade_date')} | {saved.get('account_id')} | "
            f"{saved.get('cycle_stage')} | 动能 {saved.get('momentum_score')} | "
            f"势能 {saved.get('potential_score')} | record_id={record_id}"
        )

with tabs[1]:
    st.subheader("图表")
    filter_cols = st.columns(3)
    with filter_cols[0]:
        chart_account = st.text_input("账户", value=DEFAULT_ACCOUNT_ID, key="emotion_cycle_chart_account")
    with filter_cols[1]:
        date_from = st.date_input("开始日期", value=date.today() - timedelta(days=60), key="emotion_cycle_chart_from")
    with filter_cols[2]:
        date_to = st.date_input("结束日期", value=date.today(), key="emotion_cycle_chart_to")

    chart_df = list_daily_emotion_cycle(con, account_id=chart_account, date_from=date_from, date_to=date_to)
    if chart_df.empty:
        st.info("当前日期范围内暂无情绪周期数据。")
    else:
        st.caption("0 轴以上代表正反馈环境，0 轴以下代表负反馈环境。")
        st.caption("动能为负时，说明短线追涨反馈偏差；势能为负时，说明周期延续基础不足。")
        latest = chart_df.sort_values("trade_date").iloc[-1]
        latest_momentum = latest.get("momentum_score")
        latest_potential = latest.get("potential_score")
        momentum_negative = latest_momentum is not None and not pd.isna(latest_momentum) and float(latest_momentum) < 0
        potential_negative = latest_potential is not None and not pd.isna(latest_potential) and float(latest_potential) < 0
        if momentum_negative and potential_negative:
            st.warning("动能和势能均为负，当前环境应优先防守或只处理持仓。")
        elif momentum_negative:
            st.warning("当前动能为负，短线追涨负反馈偏强。")
        elif potential_negative:
            st.warning("当前势能为负，周期延续基础不足。")
        st.plotly_chart(build_momentum_potential_chart(chart_df), width="stretch")
        st.plotly_chart(build_cycle_stage_score_chart(chart_df), width="stretch")

with tabs[2]:
    st.subheader("历史记录")
    history_cols = st.columns(3)
    with history_cols[0]:
        history_account = st.text_input("账户", value=DEFAULT_ACCOUNT_ID, key="emotion_cycle_history_account")
    with history_cols[1]:
        history_from = st.date_input("开始日期", value=date.today() - timedelta(days=120), key="emotion_cycle_history_from")
    with history_cols[2]:
        history_to = st.date_input("结束日期", value=date.today(), key="emotion_cycle_history_to")

    history = list_daily_emotion_cycle(con, account_id=history_account, date_from=history_from, date_to=history_to)
    history_view = _history_view(history).sort_values("trade_date", ascending=False) if not history.empty else _history_view(history)
    if history_view.empty:
        st.info("暂无历史记录。")
    else:
        st.dataframe(history_view, width="stretch", hide_index=True)
        csv_data = history_view.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "导出 CSV",
            data=csv_data,
            file_name=f"{history_account}_emotion_cycle.csv",
            mime="text/csv",
        )

with tabs[3]:
    st.subheader("盘前引用预览")
    preview_cols = st.columns(2)
    with preview_cols[0]:
        preview_date = st.date_input("计划日期", value=date.today(), key="emotion_cycle_preview_date")
    with preview_cols[1]:
        preview_account = st.text_input("账户", value=DEFAULT_ACCOUNT_ID, key="emotion_cycle_preview_account")

    summary = get_emotion_cycle_summary_for_premarket(con, preview_date, account_id=preview_account)
    if summary["source_date"] is None:
        st.info("暂无可引用的情绪周期记录。")
    else:
        if not summary["is_exact_date"]:
            st.warning("今日尚未录入情绪周期数据，当前显示最近一次记录。")
        st.dataframe(_summary_table(summary), width="stretch", hide_index=True)
