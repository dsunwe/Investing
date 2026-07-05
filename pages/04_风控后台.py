from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st
import streamlit_bootstrap  # noqa: F401

from trade_review.pre_market import ensure_pre_market_schema, list_accounts
from trade_review.risk_control import (
    GEAR_POLICIES,
    MARKET_GEAR_LABELS,
    PERSONAL_SCORE_OPTIONS,
    calculate_final_risk_gear,
    calculate_personal_risk_score,
    ensure_risk_control_schema,
    get_daily_drawdown_gear,
    get_daily_final_risk_control,
    get_daily_market_gear,
    get_daily_personal_risk_checkin,
    list_risk_table_records,
    list_risk_assessments,
    resolve_daily_drawdown_gear,
    save_daily_risk_review,
    upsert_daily_drawdown_gear,
    upsert_daily_final_risk_control,
    upsert_daily_market_gear,
    upsert_daily_personal_risk_checkin,
)
from trade_review.ui import fmt_currency, fmt_pct, get_connection, setup_page

try:
    from trade_review.emotion_cycle import (
        ensure_emotion_cycle_schema,
        get_emotion_cycle_summary_for_premarket,
    )
except Exception:  # pragma: no cover - optional module in old deployments
    ensure_emotion_cycle_schema = None
    get_emotion_cycle_summary_for_premarket = None


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return bool(value)


def _float_value(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return float(value)


def _int_value(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return int(round(float(value)))


def _ratio_to_pct(value: Any, default: float = 0.0) -> float:
    return _float_value(value, default) * 100


def _pct_to_ratio(value: Any) -> float:
    return float(value) / 100


def _score_option_index(field: str, score: Any) -> int:
    options = list(PERSONAL_SCORE_OPTIONS[field].keys())
    score_value = _int_value(score, PERSONAL_SCORE_OPTIONS[field][options[0]])
    for index, option in enumerate(options):
        if PERSONAL_SCORE_OPTIONS[field][option] == score_value:
            return index
    return 0


def _selected_score(field: str, option: str) -> int:
    return int(PERSONAL_SCORE_OPTIONS[field][option])


def _reasons(text: Any) -> list[str]:
    value = str(text or "").strip()
    if not value:
        return []
    parts: list[str] = []
    for chunk in value.replace("、", "；").split("；"):
        chunk = chunk.strip()
        if chunk:
            parts.append(chunk)
    return parts


def _yes_no(value: Any) -> str:
    return "是" if _bool(value) else "否"


def _component_metric(label: str, value: Any) -> None:
    if value is None:
        st.metric(label, "未保存")
    else:
        st.metric(label, f"{_int_value(value)}档")


def _black_recovery_plan() -> None:
    st.error("黑色风控恢复方案")
    st.markdown(
        """
        - 第1-3个交易日：不新开仓，只处理已有风险，盘前自测，不看P3噪音。
        - 第4-7个交易日：如果个人状态分低于35，可用正常仓位20%-30%试运行，只做核心模式。任何模式外，立刻恢复黑色风控。
        - 第2周：如果连续5个交易日没有模式外，且个人状态稳定，再恢复到50%权限。
        - 净值没有恢复前，不恢复满血交易。
        """
    )


def _history_display(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "assessment_date",
        "account_id",
        "final_gear",
        "status",
        "max_position_limit",
        "allow_new_position",
        "drawdown_gear",
        "current_drawdown",
        "market_gear",
        "market_veto_reasons",
        "personal_gear",
        "personal_risk_score",
        "personal_veto_reasons",
        "banned_actions",
        "required_actions",
        "human_note",
        "updated_at",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)
    result = df.copy()
    for column in columns:
        if column not in result:
            result[column] = None
    return result[columns]


def _show_history_table(label: str, table_name: str, date_from: date, date_to: date) -> None:
    df = list_risk_table_records(
        con,
        table_name,
        account_id=account_id,
        date_from=date_from,
        date_to=date_to,
        limit=500,
    )
    st.markdown(f"#### {label}")
    if df.empty:
        st.info(f"暂无 {label} 记录。")
        return
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.download_button(
        f"下载 {label} CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{account_id}_{table_name}.csv",
        mime="text/csv",
        key=f"download_{table_name}",
    )


setup_page("一人私募风控后台")
con = get_connection()
ensure_pre_market_schema(con)
ensure_risk_control_schema(con)

st.title("一人私募风控后台")
st.error("今天不是问我想不想交易，而是问我有没有资格交易。")

account_options = list_accounts(con) or ["默认账户"]
top_cols = st.columns([1, 1, 2])
selected_date = top_cols[0].date_input("风控日期", value=date.today())
account_id = top_cols[1].selectbox("账户", account_options, index=0)
top_cols[2].caption("最终风控档位只授权风险承担能力，不生成交易候选。")

personal_row = get_daily_personal_risk_checkin(con, selected_date, account_id) or {}
drawdown_row = get_daily_drawdown_gear(con, selected_date, account_id) or {}
market_row = get_daily_market_gear(con, selected_date, account_id) or {}
final_row = get_daily_final_risk_control(con, selected_date, account_id) or {}

tabs = st.tabs(
    [
        "盘前自测",
        "账户回撤档位",
        "市场状态档位",
        "最终风控档位",
        "噪音规则",
        "盘后风控日报",
        "历史记录",
    ]
)

with tabs[0]:
    st.subheader("盘前个人状态自测")
    col_sleep, col_note = st.columns([1, 2])
    sleep_hours = col_sleep.number_input(
        "睡眠小时",
        min_value=0.0,
        max_value=14.0,
        value=_float_value(personal_row.get("sleep_hours"), 7.0),
        step=0.5,
    )
    notes = col_note.text_area("个人状态备注", value=str(personal_row.get("notes") or ""), height=80)

    score_cols_1 = st.columns(3)
    energy_option = score_cols_1[0].selectbox(
        "身体能量",
        list(PERSONAL_SCORE_OPTIONS["energy_score"].keys()),
        index=_score_option_index("energy_score", personal_row.get("energy_score")),
    )
    emotion_option = score_cols_1[1].selectbox(
        "情绪稳定",
        list(PERSONAL_SCORE_OPTIONS["emotion_score"].keys()),
        index=_score_option_index("emotion_score", personal_row.get("emotion_score")),
    )
    event_option = score_cols_1[2].selectbox(
        "重大情绪事件",
        list(PERSONAL_SCORE_OPTIONS["event_score"].keys()),
        index=_score_option_index("event_score", personal_row.get("event_score")),
    )

    score_cols_2 = st.columns(3)
    fomo_option = score_cols_2[0].selectbox(
        "FOMO / 报复交易",
        list(PERSONAL_SCORE_OPTIONS["fomo_score"].keys()),
        index=_score_option_index("fomo_score", personal_row.get("fomo_score")),
    )
    money_option = score_cols_2[1].selectbox(
        "资金压力",
        list(PERSONAL_SCORE_OPTIONS["money_pressure_score"].keys()),
        index=_score_option_index("money_pressure_score", personal_row.get("money_pressure_score")),
    )
    plan_option = score_cols_2[2].selectbox(
        "盘前计划清晰度",
        list(PERSONAL_SCORE_OPTIONS["plan_clarity_score"].keys()),
        index=_score_option_index("plan_clarity_score", personal_row.get("plan_clarity_score")),
    )

    score_cols_3 = st.columns(3)
    noise_option = score_cols_3[0].selectbox(
        "噪音暴露",
        list(PERSONAL_SCORE_OPTIONS["noise_score"].keys()),
        index=_score_option_index("noise_score", personal_row.get("noise_score")),
    )
    discipline_option = score_cols_3[1].selectbox(
        "昨日纪律",
        list(PERSONAL_SCORE_OPTIONS["discipline_score"].keys()),
        index=_score_option_index("discipline_score", personal_row.get("discipline_score")),
    )
    no_trade_option = score_cols_3[2].selectbox(
        "是否能接受今天空仓",
        list(PERSONAL_SCORE_OPTIONS["no_trade_acceptance_score"].keys()),
        index=_score_option_index("no_trade_acceptance_score", personal_row.get("no_trade_acceptance_score")),
    )

    st.markdown("#### 一票否决")
    veto_cols_1 = st.columns(3)
    veto_prev_loss_5 = veto_cols_1[0].checkbox("前一日单日亏损超过 -5%", value=_bool(personal_row.get("veto_prev_loss_5")))
    veto_prev_loss_8 = veto_cols_1[1].checkbox("前一日单日亏损超过 -8%", value=_bool(personal_row.get("veto_prev_loss_8")))
    veto_two_days_off_plan = veto_cols_1[2].checkbox("连续2天模式外交易", value=_bool(personal_row.get("veto_two_days_off_plan")))
    veto_cols_2 = st.columns(3)
    veto_major_event_recent = veto_cols_2[0].checkbox("重大情绪事件后3-5个交易日", value=_bool(personal_row.get("veto_major_event_recent")))
    veto_revenge_trading = veto_cols_2[1].checkbox("明显想赚回来", value=_bool(personal_row.get("veto_revenge_trading")))
    veto_uncontrollable_urge = veto_cols_2[2].checkbox("承认控制不住想交易", value=_bool(personal_row.get("veto_uncontrollable_urge")))

    personal_data = {
        "account_id": account_id,
        "checkin_date": selected_date,
        "sleep_hours": sleep_hours,
        "energy_score": _selected_score("energy_score", energy_option),
        "emotion_score": _selected_score("emotion_score", emotion_option),
        "event_score": _selected_score("event_score", event_option),
        "fomo_score": _selected_score("fomo_score", fomo_option),
        "money_pressure_score": _selected_score("money_pressure_score", money_option),
        "plan_clarity_score": _selected_score("plan_clarity_score", plan_option),
        "noise_score": _selected_score("noise_score", noise_option),
        "discipline_score": _selected_score("discipline_score", discipline_option),
        "no_trade_acceptance_score": _selected_score("no_trade_acceptance_score", no_trade_option),
        "veto_prev_loss_5": veto_prev_loss_5,
        "veto_prev_loss_8": veto_prev_loss_8,
        "veto_two_days_off_plan": veto_two_days_off_plan,
        "veto_major_event_recent": veto_major_event_recent,
        "veto_revenge_trading": veto_revenge_trading,
        "veto_uncontrollable_urge": veto_uncontrollable_urge,
        "notes": notes,
    }
    personal_summary = calculate_personal_risk_score(personal_data)

    metric_cols = st.columns(4)
    metric_cols[0].metric("个人风险分", f"{personal_summary['personal_risk_score']:.0f}")
    metric_cols[1].metric("个人档位", f"{personal_summary['personal_gear']}档")
    metric_cols[2].metric("状态分", personal_summary["personal_state_score"])
    metric_cols[3].metric("一票否决最低档", f"{personal_summary['veto_min_gear']}档")
    reasons = _reasons(personal_summary.get("veto_reasons"))
    if reasons:
        st.error("已触发个人状态一票否决：")
        for reason in reasons:
            st.write(f"- {reason}")
    else:
        st.success("未触发个人状态一票否决。")

    if st.button("保存盘前自测", type="primary"):
        record_id = upsert_daily_personal_risk_checkin(con, personal_data)
        st.success(f"已保存盘前自测：{record_id}")
        st.rerun()

with tabs[1]:
    st.subheader("账户回撤档位")
    auto_values = resolve_daily_drawdown_gear(con, account_id, selected_date, drawdown_row)
    st.caption(f"自动读取来源：{auto_values.get('source') or 'manual'}")
    auto_cols = st.columns(4)
    auto_cols[0].metric("账户权益", fmt_currency(auto_values.get("equity")))
    auto_cols[1].metric("历史高水位", fmt_currency(auto_values.get("high_watermark")))
    auto_cols[2].metric("当前回撤", fmt_pct(auto_values.get("current_drawdown")))
    auto_cols[3].metric("回撤档位", f"{auto_values.get('drawdown_gear')}档")

    manual_override = st.checkbox("手工覆盖 equity / high_watermark", value=(drawdown_row.get("source") == "manual"))
    manual_cols = st.columns(3)
    equity = manual_cols[0].number_input(
        "手工账户权益",
        min_value=0.0,
        value=_float_value(drawdown_row.get("equity"), _float_value(auto_values.get("equity"), 0.0)),
        step=1000.0,
    )
    high_watermark = manual_cols[1].number_input(
        "手工历史高水位",
        min_value=0.0,
        value=_float_value(drawdown_row.get("high_watermark"), max(equity, _float_value(auto_values.get("high_watermark"), 0.0))),
        step=1000.0,
    )
    manual_drawdown_pct = manual_cols[2].number_input(
        "手工当前回撤%",
        min_value=-100.0,
        max_value=100.0,
        value=_ratio_to_pct(drawdown_row.get("current_drawdown"), _ratio_to_pct(auto_values.get("current_drawdown"), 0.0)),
        step=0.5,
    )
    drawdown_note = st.text_area("回撤备注", value=str(drawdown_row.get("human_note") or ""), height=80)
    preview_drawdown = resolve_daily_drawdown_gear(
        con,
        account_id,
        selected_date,
        {
            "equity": equity,
            "high_watermark": high_watermark,
            "current_drawdown": _pct_to_ratio(manual_drawdown_pct),
            "force_manual": manual_override,
        },
    )
    preview_cols = st.columns(4)
    preview_cols[0].metric("保存后来源", preview_drawdown.get("source"))
    preview_cols[1].metric("保存后回撤", fmt_pct(preview_drawdown.get("current_drawdown")))
    preview_cols[2].metric("保存后档位", f"{preview_drawdown.get('drawdown_gear')}档")
    preview_cols[3].metric("黑色触发", "是" if preview_drawdown.get("drawdown_gear") == 4 else "否")
    if preview_drawdown.get("drawdown_gear") == 4:
        st.error("当前回撤低于 -24%，直接进入 4 档黑色风控。")

    if st.button("保存账户回撤档位", type="primary"):
        record_id = upsert_daily_drawdown_gear(
            con,
            {
                "account_id": account_id,
                "gear_date": selected_date,
                "equity": equity,
                "high_watermark": high_watermark,
                "current_drawdown": _pct_to_ratio(manual_drawdown_pct),
                "force_manual": manual_override,
                "human_note": drawdown_note,
            },
        )
        st.success(f"已保存账户回撤档位：{record_id}")
        st.rerun()

with tabs[2]:
    st.subheader("市场状态档位")
    market_cols = st.columns([1, 2])
    base_market_gear = market_cols[0].selectbox(
        "市场档位",
        list(MARKET_GEAR_LABELS.keys()),
        index=max(0, min(_int_value(market_row.get("market_gear"), 0), 4)),
        format_func=lambda value: MARKET_GEAR_LABELS.get(value, str(value)),
    )
    market_note = market_cols[1].text_area("市场状态理由", value=str(market_row.get("human_note") or ""), height=100)

    st.markdown("#### 市场风险一票否决")
    market_veto_cols = st.columns(3)
    extreme_selloff = market_veto_cols[0].checkbox("极端杀跌", value=_bool(market_row.get("extreme_selloff")))
    liquidity_crisis = market_veto_cols[1].checkbox("流动性危机", value=_bool(market_row.get("liquidity_crisis")))
    major_range_break_warning = market_veto_cols[2].checkbox("大中枢破位预兆初期", value=_bool(market_row.get("major_range_break_warning")))
    extreme_risk_note = st.text_area("极端风险备注", value=str(market_row.get("extreme_risk_note") or ""), height=80)

    forced_market_gear = 4 if (extreme_selloff or liquidity_crisis or major_range_break_warning) else base_market_gear
    if forced_market_gear == 4 and (extreme_selloff or liquidity_crisis or major_range_break_warning):
        triggered = " / ".join(
            label
            for label, flag in [
                ("极端杀跌", extreme_selloff),
                ("流动性危机", liquidity_crisis),
                ("大中枢破位预兆初期", major_range_break_warning),
            ]
            if flag
        )
        st.error(f"市场一票否决已触发：{triggered}。今日进入黑色风控，禁止新开仓，只允许处理已有风险。")
    else:
        st.info(f"当前市场档位：{MARKET_GEAR_LABELS.get(forced_market_gear)}")

    st.markdown("#### 情绪周期参考")
    if ensure_emotion_cycle_schema and get_emotion_cycle_summary_for_premarket:
        try:
            ensure_emotion_cycle_schema(con)
            emotion = get_emotion_cycle_summary_for_premarket(con, selected_date, account_id)
            if emotion:
                emotion_cols = st.columns(5)
                emotion_cols[0].metric("数据日期", emotion.get("source_date"))
                emotion_cols[1].metric("动能", emotion.get("momentum_score"))
                emotion_cols[2].metric("势能", emotion.get("potential_score"))
                emotion_cols[3].metric("周期阶段", emotion.get("cycle_stage") or "-")
                emotion_cols[4].metric("阶段分数", emotion.get("cycle_stage_score"))
                if not emotion.get("is_exact_date"):
                    st.warning("今日尚未录入情绪周期数据，当前显示最近一次记录。")
            else:
                st.info("暂无情绪周期记录。")
        except Exception as exc:
            st.info(f"情绪周期参考暂不可用：{exc}")
    else:
        st.info("情绪周期模块尚未启用。")

    if st.button("保存市场状态档位", type="primary"):
        record_id = upsert_daily_market_gear(
            con,
            {
                "account_id": account_id,
                "market_date": selected_date,
                "market_gear": base_market_gear,
                "extreme_selloff": extreme_selloff,
                "liquidity_crisis": liquidity_crisis,
                "major_range_break_warning": major_range_break_warning,
                "extreme_risk_note": extreme_risk_note,
                "human_note": market_note,
            },
        )
        st.success(f"已保存市场状态档位：{record_id}")
        st.rerun()

with tabs[3]:
    st.subheader("最终风控档位")
    drawdown_component = get_daily_drawdown_gear(con, selected_date, account_id) or {}
    market_component = get_daily_market_gear(con, selected_date, account_id) or {}
    personal_component = get_daily_personal_risk_checkin(con, selected_date, account_id) or {}

    component_cols = st.columns(3)
    with component_cols[0]:
        _component_metric("账户回撤档位", drawdown_component.get("drawdown_gear"))
    with component_cols[1]:
        _component_metric("市场状态档位", market_component.get("market_gear"))
    with component_cols[2]:
        _component_metric("个人状态档位", personal_component.get("personal_gear"))

    normal_position_limit = st.number_input(
        "正常状态总仓位上限",
        min_value=0.0,
        max_value=1.0,
        value=_float_value(final_row.get("normal_position_limit"), 0.8),
        step=0.05,
        format="%.2f",
    )
    final_note = st.text_area("最终风控备注", value=str(final_row.get("human_note") or ""), height=80)

    final_data = {
        "current_drawdown": drawdown_component.get("current_drawdown", 0),
        "market_gear": market_component.get("market_gear", 0),
        "market_score": market_component.get("market_score"),
        "extreme_selloff": market_component.get("extreme_selloff", False),
        "liquidity_crisis": market_component.get("liquidity_crisis", False),
        "major_range_break_warning": market_component.get("major_range_break_warning", False),
        "major_structure_break_warning": market_component.get("major_structure_break_warning", False),
        "extreme_risk_note": market_component.get("extreme_risk_note", ""),
        "personal_risk_score": personal_component.get("personal_risk_score", 0),
        "personal_gear": personal_component.get("personal_gear", 0),
        "veto_min_gear": personal_component.get("veto_min_gear"),
        "normal_position_limit": normal_position_limit,
    }
    final_result = calculate_final_risk_gear(final_data)
    final_cols = st.columns(5)
    final_cols[0].metric("最终档位", final_result["gear_label"])
    final_cols[1].metric("最大总仓位", fmt_pct(final_result["max_position_limit"]))
    final_cols[2].metric("允许新开仓", _yes_no(final_result["allow_new_position"]))
    final_cols[3].metric("状态", final_result["status"])
    final_cols[4].metric("公式", f"max={final_result['final_gear']}")
    st.markdown(f"**禁止动作：** {final_result['banned_actions']}")
    st.markdown(f"**必做动作：** {final_result['required_actions']}")
    st.caption(final_result["reason"])
    if final_result.get("market_veto_triggered"):
        st.error("市场一票否决已触发，final_gear 最低为 4 档黑色风控。")
    if final_result.get("personal_veto_reasons"):
        st.warning(f"个人一票否决：{final_result['personal_veto_reasons']}")
    if final_result["final_gear"] == 4:
        _black_recovery_plan()

    if st.button("保存最终风控档位", type="primary"):
        record_id = upsert_daily_final_risk_control(
            con,
            {
                "account_id": account_id,
                "control_date": selected_date,
                "normal_position_limit": normal_position_limit,
                "human_note": final_note,
                **final_data,
            },
        )
        st.success(f"已保存最终风控档位：{record_id}")
        st.rerun()

with tabs[4]:
    st.subheader("噪音规则")
    noise_rows = [
        {"等级": "P0", "类型": "核心执行信息", "规则": "允许实时看"},
        {"等级": "P1", "类型": "计划内验证信息", "规则": "允许看，只服务已有计划"},
        {"等级": "P2", "类型": "外部参考信息", "规则": "盘中只记录，不允许直接交易"},
        {"等级": "P3", "类型": "噪音信息", "规则": "交易时间禁止"},
    ]
    st.dataframe(pd.DataFrame(noise_rows), use_container_width=True, hide_index=True)
    st.warning("外部信息不能从“看到”直接跳到“下单”。必须经过：记录 → 盘后验证 → 进入明日计划。")

with tabs[5]:
    st.subheader("盘后风控日报")
    saved_final = get_daily_final_risk_control(con, selected_date, account_id) or final_result
    review_df = list_risk_table_records(
        con,
        "daily_risk_reviews",
        account_id=account_id,
        date_from=selected_date,
        date_to=selected_date,
        limit=1,
    )
    review_row = review_df.iloc[0].to_dict() if not review_df.empty else {}
    review_cols = st.columns(3)
    review_cols[0].metric("今日最终档位", saved_final.get("gear_label") or f"{saved_final.get('final_gear', '-') }档")
    review_cols[1].metric("最大总仓位", fmt_pct(saved_final.get("max_position_limit")))
    review_cols[2].metric("允许新开仓", _yes_no(saved_final.get("allow_new_position")))

    return_cols = st.columns(2)
    daily_return_pct = return_cols[0].number_input(
        "daily_return %",
        min_value=-100.0,
        max_value=100.0,
        value=_ratio_to_pct(review_row.get("daily_return"), 0.0),
        step=0.1,
    )
    max_intraday_drawdown_pct = return_cols[1].number_input(
        "max_intraday_drawdown %",
        min_value=-100.0,
        max_value=100.0,
        value=_ratio_to_pct(review_row.get("max_intraday_drawdown"), 0.0),
        step=0.1,
    )
    check_cols = st.columns(3)
    had_off_plan_trade = check_cols[0].checkbox("had_off_plan_trade", value=_bool(review_row.get("had_off_plan_trade")))
    violated_risk_gear = check_cols[1].checkbox("violated_risk_gear", value=_bool(review_row.get("violated_risk_gear")))
    influenced_by_external_info = check_cols[2].checkbox(
        "influenced_by_external_info",
        value=_bool(review_row.get("influenced_by_external_info")),
    )
    worst_mistake = st.text_area("worst_mistake", value=str(review_row.get("worst_mistake") or ""), height=90)
    tomorrow_suggestion = st.text_area("tomorrow_suggestion", value=str(review_row.get("tomorrow_suggestion") or ""), height=90)
    review_notes = st.text_area("notes", value=str(review_row.get("notes") or ""), height=120)

    if st.button("保存盘后风控日报", type="primary"):
        review_id = save_daily_risk_review(
            con,
            {
                "account_id": account_id,
                "review_date": selected_date,
                "final_gear": saved_final.get("final_gear"),
                "daily_return": _pct_to_ratio(daily_return_pct),
                "max_intraday_drawdown": _pct_to_ratio(max_intraday_drawdown_pct),
                "had_off_plan_trade": had_off_plan_trade,
                "violated_risk_gear": violated_risk_gear,
                "influenced_by_external_info": influenced_by_external_info,
                "worst_mistake": worst_mistake,
                "tomorrow_suggestion": tomorrow_suggestion,
                "notes": review_notes,
                "actual_risk_taken": had_off_plan_trade,
                "violated_control": violated_risk_gear,
                "review_note": review_notes,
            },
        )
        st.success(f"已保存盘后风控日报：{review_id}")
        st.rerun()

with tabs[6]:
    st.subheader("历史记录")
    filter_cols = st.columns(3)
    history_from = filter_cols[0].date_input("开始日期", value=date(selected_date.year, 1, 1), key="risk_history_from")
    history_to = filter_cols[1].date_input("结束日期", value=selected_date, key="risk_history_to")
    filter_cols[2].caption("每张表最多显示 500 条，并可单独导出 CSV。")
    if history_from > history_to:
        st.warning("开始日期不能晚于结束日期。")
    else:
        history_tabs = st.tabs(
            [
                "个人自测",
                "回撤档位",
                "市场档位",
                "最终档位",
                "盘后日报",
            ]
        )
        with history_tabs[0]:
            _show_history_table("daily_personal_risk_checkins", "daily_personal_risk_checkins", history_from, history_to)
        with history_tabs[1]:
            _show_history_table("daily_drawdown_gears", "daily_drawdown_gears", history_from, history_to)
        with history_tabs[2]:
            _show_history_table("daily_market_gears", "daily_market_gears", history_from, history_to)
        with history_tabs[3]:
            _show_history_table("daily_final_risk_controls", "daily_final_risk_controls", history_from, history_to)
        with history_tabs[4]:
            _show_history_table("daily_risk_reviews", "daily_risk_reviews", history_from, history_to)
