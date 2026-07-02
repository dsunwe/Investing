import streamlit_bootstrap  # noqa: F401
import streamlit as st
import pandas as pd

from datetime import date
from typing import Any

from trade_review.pre_market import (
    compute_personal_state_score,
    create_or_update_plan,
    ensure_pre_market_schema,
    generate_pre_market_markdown,
    get_latest_holdings,
    get_latest_nav_snapshot,
    infer_risk_level,
    load_daily_risk_control,
    load_personal_state_checkin,
    load_plan_by_date,
    load_position_action_plans,
    load_pre_trade_candidates,
    lock_plan,
    recommend_go_no_go,
    save_candidates,
    save_personal_checkin,
    save_position_actions,
    save_risk_controls,
)
try:
    from trade_review.priority import ensure_priority_schema, generate_daily_attention_markdown, get_daily_attention_board
except Exception:
    ensure_priority_schema = None
    get_daily_attention_board = None
    generate_daily_attention_markdown = None
from trade_review.ui import get_connection, setup_page, fmt_pct, fmt_currency


MARKET_STATES = ["", "强势", "偏强", "震荡", "弱势", "退潮", "冰点"]
RISK_LEVELS = ["green", "yellow", "red", "black"]
GO_NO_GO_OPTIONS = ["go", "cautious", "no_new_buy", "sell_only", "no_trade"]
PERMISSION_OPTIONS = ["full", "reduced", "no_new_buy", "sell_only", "no_trade"]
STATE_LEVELS = ["good", "normal", "tired", "unstable", "no_trade"]
PRIORITY_OPTIONS = ["A", "B", "C"]
STRATEGY_OPTIONS = ["低吸", "打板", "半路", "趋势", "反包", "套利", "其他"]
SETUP_OPTIONS = ["买入", "加仓", "减仓", "清仓", "观察"]
DIRECTION_OPTIONS = ["buy", "add", "reduce", "exit", "watch"]
INFO_SOURCE_OPTIONS = ["技术", "公告", "财报", "研报", "新闻", "传闻", "个人判断", "其他"]
RELIABILITY_OPTIONS = ["A", "B", "C", "D", "E", "unknown"]
ACTION_OPTIONS = ["hold", "add", "reduce", "exit", "watch"]
ACTION_PRIORITY_OPTIONS = ["high", "medium", "low"]
THESIS_STATUS_OPTIONS = ["intact", "weakened", "broken", "unknown"]


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def _num(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return float(value)


def _first_present(*values: Any, default: Any = None) -> Any:
    for value in values:
        if value is None:
            continue
        try:
            if pd.isna(value):
                continue
        except (TypeError, ValueError):
            pass
        return value
    return default


def _int_value(value: Any, default: int = 0) -> int:
    return int(round(_num(value, default)))


def _ratio_to_pct(value: Any, default: float | None = 0.0) -> float | None:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return float(value) * 100


def _pct_to_ratio(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return float(value) / 100


def _select_index(options: list[str], value: Any, default: int = 0) -> int:
    value = _text(value)
    return options.index(value) if value in options else default


def _is_non_empty_row(row: dict[str, Any], keys: list[str]) -> bool:
    for key in keys:
        value = row.get(key)
        if value is None:
            continue
        try:
            if pd.isna(value):
                continue
        except (TypeError, ValueError):
            pass
        if isinstance(value, str):
            if value.strip():
                return True
        else:
            return True
    return False


def _candidate_editor_df(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "priority",
        "security_code",
        "security_name",
        "strategy_tag",
        "sub_strategy_tag",
        "theme",
        "setup_type",
        "trade_direction",
        "information_source",
        "information_reliability",
        "thesis",
        "trigger_condition",
        "entry_zone_low",
        "entry_zone_high",
        "invalidation_condition",
        "stop_loss_price",
        "target_price",
        "max_position_ratio",
        "planned_amount",
        "expected_risk_amount",
        "is_allowed",
        "block_reason",
        "notes",
    ]
    if df.empty:
        return pd.DataFrame([{column: None for column in columns}])
    result = df.copy()
    for column in columns:
        if column not in result:
            result[column] = None
    return result[columns]


def _candidate_save_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    records = []
    for row in df.to_dict(orient="records"):
        if not _is_non_empty_row(row, ["security_code", "security_name", "thesis", "trigger_condition", "notes"]):
            continue
        records.append(row)
    return pd.DataFrame(records)


def _holding_column(holdings: pd.DataFrame, *names: str, default: Any = None) -> Any:
    for name in names:
        if name in holdings.columns:
            return holdings[name]
    return default


def _actions_from_holdings(holdings: pd.DataFrame, total_assets: float | None = None) -> pd.DataFrame:
    columns = [
        "security_code",
        "security_name",
        "current_quantity",
        "current_market_value",
        "current_position_ratio",
        "action",
        "action_priority",
        "add_trigger",
        "reduce_trigger",
        "exit_trigger",
        "stop_loss_level",
        "take_profit_level",
        "thesis_status",
        "risk_note",
        "notes",
    ]
    if holdings.empty:
        return pd.DataFrame([{column: None for column in columns}])
    result = pd.DataFrame()
    result["security_code"] = _holding_column(holdings, "security_code", default="")
    result["security_name"] = _holding_column(holdings, "security_name", default="")
    result["current_quantity"] = _holding_column(holdings, "current_quantity", "quantity", default=None)
    result["current_market_value"] = _holding_column(holdings, "current_market_value", "market_value", default=None)
    position_ratio = _holding_column(holdings, "current_position_ratio", "position_ratio", default=None)
    if position_ratio is None and total_assets:
        position_ratio = result["current_market_value"].fillna(0).astype(float) / float(total_assets)
    result["current_position_ratio"] = position_ratio
    result["action"] = "watch"
    result["action_priority"] = "medium"
    result["add_trigger"] = ""
    result["reduce_trigger"] = ""
    result["exit_trigger"] = ""
    result["stop_loss_level"] = None
    result["take_profit_level"] = None
    result["thesis_status"] = "unknown"
    result["risk_note"] = ""
    result["notes"] = ""
    return result[columns]


def _action_editor_df(df: pd.DataFrame, holdings: pd.DataFrame, total_assets: float | None = None) -> pd.DataFrame:
    columns = [
        "security_code",
        "security_name",
        "current_quantity",
        "current_market_value",
        "current_position_ratio",
        "action",
        "action_priority",
        "add_trigger",
        "reduce_trigger",
        "exit_trigger",
        "stop_loss_level",
        "take_profit_level",
        "thesis_status",
        "risk_note",
        "notes",
    ]
    if df.empty:
        return _actions_from_holdings(holdings, total_assets)
    result = df.copy()
    for column in columns:
        if column not in result:
            result[column] = None
    return result[columns]


def _action_save_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    records = []
    for row in df.to_dict(orient="records"):
        if not _is_non_empty_row(row, ["security_code", "security_name", "current_quantity", "current_market_value", "notes"]):
            continue
        records.append(row)
    return pd.DataFrame(records)


def _priority_briefing_df(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "source_name",
        "current_tier",
        "item_tier",
        "item_title",
        "summary",
        "security_code",
        "company_name",
        "reliability_level",
        "suggested_action",
        "block_reason",
        "filter_reason",
        "attention_policy",
        "mute",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    result = df.copy()
    for column in columns:
        if column not in result:
            result[column] = None
    return result[columns]


setup_page("盘前计划")
con = get_connection()
ensure_pre_market_schema(con)

st.title("盘前计划 MVP")
st.caption("一人私募每日交易授权书：锁定后作为盘中交易纪律依据，后续用于判断计划内/计划外、风控违规和当日策略偏离。")

plan_date = st.date_input("计划日期", value=date.today(), key="premarket_plan_date")

st.markdown("### 今日信息优先级提醒")
if ensure_priority_schema is None or get_daily_attention_board is None:
    st.info("信息优先级系统尚未启用。")
else:
    try:
        ensure_priority_schema(con)
        priority_board = get_daily_attention_board(con, plan_date)
        metric_cols = st.columns(3)
        metric_cols[0].metric("今日必须关注数量", len(priority_board["focus"]))
        metric_cols[1].metric("只核验不交易数量", len(priority_board["verify_only"]))
        metric_cols[2].metric("今日过滤数量", len(priority_board["filter"]))

        with st.expander("今日必须关注", expanded=True):
            must_watch = _priority_briefing_df(priority_board["focus"]).head(12)
            if must_watch.empty:
                st.info("今日没有高优先级外部信息，盘前计划应以账户风险、市场状态和已有持仓为主。")
            else:
                st.dataframe(must_watch, width="stretch", hide_index=True)

        with st.expander("今日只核验不交易", expanded=True):
            verify_only = _priority_briefing_df(priority_board["verify_only"]).head(12)
            if verify_only.empty:
                st.caption("暂无")
            else:
                st.warning("这些信息只能核验，不能作为直接买入依据。")
                st.dataframe(verify_only, width="stretch", hide_index=True)

        with st.expander("今日过滤 / 静音", expanded=False):
            filtered = _priority_briefing_df(priority_board["filter"]).head(12)
            if filtered.empty:
                st.caption("暂无")
            else:
                st.warning("以下来源/信息今日默认过滤，盘中不要被其影响。")
                st.dataframe(filtered, width="stretch", hide_index=True)

        if generate_daily_attention_markdown is not None:
            st.download_button(
                "下载今日信息优先级提醒 Markdown",
                data=generate_daily_attention_markdown(con, plan_date),
                file_name=f"{plan_date.isoformat()}_daily_attention.md",
                mime="text/markdown",
            )
        st.caption("信息优先级只做提醒和过滤，不会自动生成交易候选。详细维护请到「17_信息优先级」。")
    except Exception as exc:
        st.info("信息优先级系统尚未启用。")
        st.caption(str(exc))

top_cols = st.columns([1, 1, 1, 1])
with top_cols[0]:
    account_id = st.text_input("账户", value="default")
with top_cols[1]:
    st.metric("计划日期", plan_date.isoformat())
with top_cols[2]:
    reload_clicked = st.button("加载当前日期已有计划")

if reload_clicked:
    st.rerun()

plan = load_plan_by_date(con, plan_date, account_id)
plan_id = plan.get("plan_id") if plan else None
status = _text(plan.get("status")) if plan else "无计划"
locked = status == "locked"

with top_cols[3]:
    st.metric("计划状态", status)

nav = get_latest_nav_snapshot(con, account_id)
has_nav_snapshot = nav.get("nav_date") is not None
holdings = get_latest_holdings(con, account_id)
checkin = load_personal_state_checkin(con, plan_id=plan_id) if plan_id else {}
risk_control = load_daily_risk_control(con, plan_id=plan_id) if plan_id else {}
candidates = load_pre_trade_candidates(con, plan_id=plan_id) if plan_id else pd.DataFrame()
position_actions = load_position_action_plans(con, plan_id=plan_id) if plan_id else pd.DataFrame()
allowed_strategies = _text((plan or {}).get("allowed_strategies"))
banned_strategies = _text((plan or {}).get("banned_strategies"))
no_trade_rules = _text((plan or {}).get("no_trade_rules"))

if locked:
    st.success("今日盘前交易授权书已锁定，盘中交易应以此为纪律依据。")

tabs = st.tabs(["今日总控", "市场环境", "风控与仓位", "个人状态", "持仓处理", "候选交易", "报告与锁定"])

with tabs[0]:
    st.subheader("最新账户状态")
    if not has_nav_snapshot:
        st.info("暂无净值记录，账户状态卡片显示为安全默认值。")

    metric_cols = st.columns(4)
    metric_cols[0].metric("最新净值日期", "-" if nav["nav_date"] is None else str(nav["nav_date"])[:10])
    metric_cols[1].metric("总资产", fmt_currency(nav["total_assets"]))
    metric_cols[2].metric("现金", fmt_currency(nav["cash"]))
    metric_cols[3].metric("股票市值", fmt_currency(nav["stock_market_value"]))

    metric_cols = st.columns(3)
    metric_cols[0].metric("当前仓位", fmt_pct(nav["position_ratio"]))
    metric_cols[1].metric("当前回撤", fmt_pct(nav["current_drawdown"]))
    metric_cols[2].metric("最大回撤", fmt_pct(nav["max_drawdown"]))

    st.subheader("今日总控")
    col1, col2 = st.columns(2)
    with col1:
        market_state = st.selectbox(
            "市场状态",
            MARKET_STATES,
            index=_select_index(MARKET_STATES, (plan or {}).get("market_state"), 0),
            disabled=locked,
        )
    with col2:
        market_score = st.slider("市场评分", 0, 100, _int_value(plan.get("market_score") if plan else 50, 50), disabled=locked)

    personal_state_score_for_auth = _int_value(checkin.get("personal_state_score") or (plan or {}).get("personal_state_score"), 60)
    risk_level = infer_risk_level(market_score)
    recommendation = recommend_go_no_go(market_score, personal_state_score_for_auth, nav["current_drawdown"])
    go_no_go = recommendation["go_no_go"]
    recommended_pct = _ratio_to_pct(recommendation["recommended_max_position_ratio"])
    target_position_pct = _ratio_to_pct((plan or {}).get("target_position_ratio"), recommended_pct)

    suggestion_cols = st.columns(3)
    suggestion_cols[0].metric("自动风险等级", risk_level)
    suggestion_cols[1].metric("自动交易权限", go_no_go)
    suggestion_cols[2].metric("建议最大仓位", "-" if recommended_pct is None else f"{recommended_pct:.1f}%")
    st.info(recommendation["reason"])

    final_plan_summary = st.text_area(
        "今日一句话计划",
        value=_text((plan or {}).get("final_plan_summary")),
        height=100,
        disabled=locked,
        key=f"final_plan_summary_{account_id}_{plan_date}",
    )
    human_note = st.text_area(
        "备注",
        value=_text((plan or {}).get("human_note")),
        height=90,
        disabled=locked,
        key=f"human_note_{account_id}_{plan_date}",
    )
    strategy_cols = st.columns(3)
    with strategy_cols[0]:
        allowed_strategies = st.text_area(
            "今日允许策略",
            value=allowed_strategies,
            height=120,
            disabled=locked,
            key=f"allowed_strategies_{account_id}_{plan_date}",
        )
    with strategy_cols[1]:
        banned_strategies = st.text_area(
            "今日禁止策略",
            value=banned_strategies,
            height=120,
            disabled=locked,
            key=f"banned_strategies_{account_id}_{plan_date}",
        )
    with strategy_cols[2]:
        no_trade_rules = st.text_area(
            "今日禁止事项",
            value=no_trade_rules,
            height=120,
            disabled=locked,
            key=f"no_trade_rules_{account_id}_{plan_date}",
        )

with tabs[1]:
    st.subheader("指数与市场环境")
    st.info("这里先手动填写，后续阶段再接 AI 和行情数据。")
    col1, col2 = st.columns(2)
    with col1:
        index_environment = st.text_area("指数环境", value=_text((plan or {}).get("index_environment")), height=120, disabled=locked)
        current_direction = st.text_area("当前方向", value=_text((plan or {}).get("current_direction")), height=120, disabled=locked)
        main_themes = st.text_area("主线方向", value=_text((plan or {}).get("main_themes")), height=140, disabled=locked)
    with col2:
        key_risks = st.text_area("今日主要风险", value=_text((plan or {}).get("key_risks")), height=120, disabled=locked)
        key_opportunities = st.text_area("今日主要机会", value=_text((plan or {}).get("key_opportunities")), height=120, disabled=locked)

with tabs[2]:
    st.subheader("风控与仓位")
    current_position_ratio_value = _first_present(
        risk_control.get("current_position_ratio"),
        (plan or {}).get("current_position_ratio"),
        nav["position_ratio"],
        default=0.0,
    )
    current_position_pct = _ratio_to_pct(current_position_ratio_value, 0.0)
    display_cols = st.columns(3)
    display_cols[0].metric("当前仓位", fmt_pct(_pct_to_ratio(current_position_pct)))
    display_cols[1].metric("系统建议最大仓位", "-" if recommended_pct is None else f"{recommended_pct:.1f}%")
    display_cols[2].metric("当前回撤", fmt_pct(nav["current_drawdown"]))

    col1, col2, col3 = st.columns(3)
    with col1:
        target_position_pct = st.number_input(
            "目标仓位%",
            min_value=0.0,
            max_value=100.0,
            value=_ratio_to_pct(
                _first_present((plan or {}).get("target_position_ratio"), default=recommendation["recommended_max_position_ratio"]),
                recommended_pct,
            ),
            step=5.0,
            disabled=locked,
        )
        max_position_pct = st.number_input(
            "今日最大总仓位%",
            min_value=0.0,
            max_value=100.0,
            value=_ratio_to_pct(
                _first_present(
                    risk_control.get("max_position_ratio"),
                    (plan or {}).get("max_position_ratio"),
                    default=recommendation["recommended_max_position_ratio"],
                ),
                recommended_pct,
            ),
            step=5.0,
            disabled=locked,
        )
    with col2:
        max_single_stock_pct = st.number_input(
            "单票最大仓位%",
            min_value=0.0,
            max_value=100.0,
            value=_ratio_to_pct(
                _first_present(risk_control.get("max_single_stock_ratio"), (plan or {}).get("max_single_stock_ratio"), default=0.10),
                10.0,
            ),
            step=1.0,
            disabled=locked,
        )
        max_theme_pct = st.number_input(
            "单一题材最大仓位%",
            min_value=0.0,
            max_value=100.0,
            value=_ratio_to_pct(
                _first_present(risk_control.get("max_theme_ratio"), (plan or {}).get("max_theme_ratio"), default=0.25),
                25.0,
            ),
            step=1.0,
            disabled=locked,
        )
    with col3:
        max_new_trades = st.number_input(
            "今日最大新增交易数",
            min_value=0,
            max_value=50,
            value=_int_value(_first_present(risk_control.get("max_new_trades"), (plan or {}).get("max_new_trades"), default=3), 3),
            step=1,
            disabled=locked,
        )
        max_buy_trades = st.number_input(
            "今日最大买入次数",
            min_value=0,
            max_value=50,
            value=_int_value(_first_present(risk_control.get("max_buy_trades"), (plan or {}).get("max_buy_trades"), default=2), 2),
            step=1,
            disabled=locked,
        )

    col1, col2, col3 = st.columns(3)
    with col1:
        daily_loss_limit_pct = st.number_input(
            "日亏损限制%",
            min_value=0.0,
            max_value=100.0,
            value=_ratio_to_pct(_first_present(risk_control.get("daily_loss_limit_pct"), default=0.015), 1.5),
            step=0.1,
            disabled=locked,
        )
    with col2:
        weekly_loss_limit_pct = st.number_input(
            "周亏损限制%",
            min_value=0.0,
            max_value=100.0,
            value=_ratio_to_pct(_first_present(risk_control.get("weekly_loss_limit_pct"), default=0.04), 4.0),
            step=0.1,
            disabled=locked,
        )
    with col3:
        max_allowed_drawdown_pct = st.number_input(
            "最大允许回撤%",
            min_value=0.0,
            max_value=100.0,
            value=_ratio_to_pct(_first_present(risk_control.get("max_allowed_drawdown"), default=0.08), 8.0),
            step=0.5,
            disabled=locked,
        )

    stop_trading_condition = st.text_area("停止交易条件", value=_text(risk_control.get("stop_trading_condition")), height=80, disabled=locked)
    reduce_position_condition = st.text_area("降仓条件", value=_text(risk_control.get("reduce_position_condition")), height=80, disabled=locked)
    force_cash_condition = st.text_area("强制空仓条件", value=_text(risk_control.get("force_cash_condition")), height=80, disabled=locked)

with tabs[3]:
    st.subheader("个人状态评估")
    col1, col2, col3 = st.columns(3)
    with col1:
        sleep_hours = st.number_input("睡眠小时", min_value=0.0, max_value=12.0, value=_num(checkin.get("sleep_hours"), 7.0), step=0.5, disabled=locked)
        energy_score = st.slider("精力", 0, 100, _int_value(checkin.get("energy_score"), 60), disabled=locked)
        focus_score = st.slider("专注", 0, 100, _int_value(checkin.get("focus_score"), 60), disabled=locked)
    with col2:
        emotional_stability_score = st.slider("情绪稳定", 0, 100, _int_value(checkin.get("emotional_stability_score"), 60), disabled=locked)
        anxiety_score = st.slider("焦虑", 0, 100, _int_value(checkin.get("anxiety_score"), 30), disabled=locked)
        impulsiveness_score = st.slider("冲动", 0, 100, _int_value(checkin.get("impulsiveness_score"), 30), disabled=locked)
    with col3:
        fomo_score = st.slider("FOMO", 0, 100, _int_value(checkin.get("fomo_score"), 30), disabled=locked)
        revenge_trading_risk_score = st.slider("复仇交易风险", 0, 100, _int_value(checkin.get("revenge_trading_risk_score"), 20), disabled=locked)
        time_available_score = st.slider("可用时间", 0, 100, _int_value(checkin.get("time_available_score"), 70), disabled=locked)

    personal_data = {
        "sleep_hours": sleep_hours,
        "energy_score": energy_score,
        "focus_score": focus_score,
        "emotional_stability_score": emotional_stability_score,
        "anxiety_score": anxiety_score,
        "impulsiveness_score": impulsiveness_score,
        "fomo_score": fomo_score,
        "revenge_trading_risk_score": revenge_trading_risk_score,
        "time_available_score": time_available_score,
    }
    personal_result = compute_personal_state_score(personal_data)
    metric_cols = st.columns(3)
    metric_cols[0].metric("个人状态评分", personal_result["score"])
    metric_cols[1].metric("状态等级", personal_result["level"])
    metric_cols[2].metric("个人交易权限", personal_result["trading_permission"])
    if personal_result["score"] < 40:
        st.warning("个人状态较差，建议禁止开新仓或只处理持仓。")
    note = st.text_area(
        "备注",
        value=_text(checkin.get("note")),
        height=90,
        disabled=locked,
        key=f"personal_note_{account_id}_{plan_date}",
    )
    personal_note = note

with tabs[4]:
    st.subheader("当前持仓处理计划")
    if holdings.empty:
        st.info("暂无持仓快照。")
    action_editor_df = _action_editor_df(position_actions, holdings, nav["total_assets"])
    edited_actions = st.data_editor(
        action_editor_df,
        width="stretch",
        hide_index=True,
        num_rows="dynamic",
        disabled=locked,
        column_config={
            "current_position_ratio": st.column_config.NumberColumn("current_position_ratio", min_value=0.0, max_value=1.0, step=0.01, format="%.4f"),
            "action": st.column_config.SelectboxColumn("动作", options=ACTION_OPTIONS),
            "action_priority": st.column_config.SelectboxColumn("优先级", options=ACTION_PRIORITY_OPTIONS),
            "thesis_status": st.column_config.SelectboxColumn("逻辑状态", options=THESIS_STATUS_OPTIONS),
        },
        key=f"position_actions_{plan_id or account_id}_{plan_date}",
    )

with tabs[5]:
    st.subheader("今日候选交易池")
    candidate_editor_df = _candidate_editor_df(candidates)
    edited_candidates = st.data_editor(
        candidate_editor_df,
        width="stretch",
        hide_index=True,
        num_rows="dynamic",
        disabled=locked,
        column_config={
            "priority": st.column_config.SelectboxColumn("优先级", options=PRIORITY_OPTIONS),
            "strategy_tag": st.column_config.SelectboxColumn("策略", options=STRATEGY_OPTIONS),
            "setup_type": st.column_config.SelectboxColumn("形态", options=SETUP_OPTIONS),
            "trade_direction": st.column_config.SelectboxColumn("方向", options=DIRECTION_OPTIONS),
            "information_source": st.column_config.SelectboxColumn("信息源", options=INFO_SOURCE_OPTIONS),
            "information_reliability": st.column_config.SelectboxColumn("可靠性", options=RELIABILITY_OPTIONS),
            "max_position_ratio": st.column_config.NumberColumn("max_position_ratio", min_value=0.0, max_value=1.0, step=0.01, format="%.4f"),
            "planned_amount": st.column_config.NumberColumn("计划金额", min_value=0.0, step=1000.0, format="%.2f"),
            "expected_risk_amount": st.column_config.NumberColumn("预期风险金额", min_value=0.0, step=100.0, format="%.2f"),
            "is_allowed": st.column_config.CheckboxColumn("允许"),
        },
        key=f"pre_trade_candidates_{plan_id or account_id}_{plan_date}",
    )
    if not edited_candidates.empty:
        # 后续接入传闻池后，可按 rumor_id 和可信度做合规阻断；MVP 只提示。
        rumor_mask = (
            edited_candidates["information_source"].fillna("").eq("传闻")
            & edited_candidates["information_reliability"].fillna("unknown").isin(["D", "E", "unknown"])
        )
        if rumor_mask.any():
            st.warning("未验证传闻不应作为直接交易依据。")


recommendation_for_current_inputs = recommend_go_no_go(market_score, personal_result["score"], nav["current_drawdown"])
recommended_max_position_pct_for_current_inputs = _ratio_to_pct(recommendation_for_current_inputs["recommended_max_position_ratio"], 0.0)
if (
    not locked
    and _pct_to_ratio(max_position_pct) is not None
    and _pct_to_ratio(max_position_pct) > recommendation_for_current_inputs["recommended_max_position_ratio"]
):
    st.warning(
        f"今日最大总仓位高于系统建议值 {recommended_max_position_pct_for_current_inputs:.1f}%。MVP 阶段仅提示，不强制拦截。"
    )


def _save_current_draft() -> str:
    recommendation_for_save = recommend_go_no_go(market_score, personal_result["score"], nav["current_drawdown"])
    max_position_ratio_for_save = _pct_to_ratio(max_position_pct)
    if max_position_ratio_for_save is not None and max_position_ratio_for_save > recommendation_for_save["recommended_max_position_ratio"]:
        st.warning(
            f"今日最大总仓位高于系统建议值 {_ratio_to_pct(recommendation_for_save['recommended_max_position_ratio'], 0.0):.1f}%。MVP 阶段仅提示，不强制拦截。"
        )
    plan_data = {
        "account_id": account_id,
        "plan_date": plan_date,
        "status": "draft",
        "market_state": market_state,
        "market_score": market_score,
        "risk_level": risk_level,
        "index_environment": index_environment,
        "current_direction": current_direction,
        "main_themes": main_themes,
        "key_risks": key_risks,
        "key_opportunities": key_opportunities,
        "current_position_ratio": _pct_to_ratio(current_position_pct),
        "target_position_ratio": _pct_to_ratio(target_position_pct),
        "max_position_ratio": max_position_ratio_for_save,
        "max_single_stock_ratio": _pct_to_ratio(max_single_stock_pct),
        "max_theme_ratio": _pct_to_ratio(max_theme_pct),
        "max_new_trades": max_new_trades,
        "max_buy_trades": max_buy_trades,
        "allowed_strategies": allowed_strategies,
        "banned_strategies": banned_strategies,
        "no_trade_rules": no_trade_rules,
        "personal_state_score": personal_result["score"],
        "personal_state_level": personal_result["level"],
        "trading_permission": personal_result["trading_permission"],
        "go_no_go": recommendation_for_save["go_no_go"],
        "final_plan_summary": final_plan_summary,
        "human_note": human_note,
    }
    try:
        con.execute("BEGIN TRANSACTION")
        saved_plan_id = create_or_update_plan(con, plan_data)
        save_personal_checkin(con, saved_plan_id, {**personal_data, "note": personal_note})
        save_risk_controls(
            con,
            saved_plan_id,
            {
                "current_drawdown": nav["current_drawdown"],
                "current_position_ratio": _pct_to_ratio(current_position_pct),
                "daily_loss_limit_pct": _pct_to_ratio(daily_loss_limit_pct),
                "weekly_loss_limit_pct": _pct_to_ratio(weekly_loss_limit_pct),
                "max_allowed_drawdown": _pct_to_ratio(max_allowed_drawdown_pct),
                "max_position_ratio": _pct_to_ratio(max_position_pct),
                "max_single_stock_ratio": _pct_to_ratio(max_single_stock_pct),
                "max_theme_ratio": _pct_to_ratio(max_theme_pct),
                "max_new_trades": max_new_trades,
                "max_buy_trades": max_buy_trades,
                "stop_trading_condition": stop_trading_condition,
                "reduce_position_condition": reduce_position_condition,
                "force_cash_condition": force_cash_condition,
            },
        )
        save_position_actions(con, saved_plan_id, _action_save_df(edited_actions))
        save_candidates(con, saved_plan_id, _candidate_save_df(edited_candidates))
        con.execute("COMMIT")
        return saved_plan_id
    except Exception:
        try:
            con.execute("ROLLBACK")
        except Exception:
            pass
        raise


with tabs[6]:
    st.subheader("报告与锁定")
    st.info("锁定后的盘前计划就是今日交易授权书，盘中交易应以已授权的策略、仓位、候选池和持仓处理计划为准。")
    report_key = f"pre_market_markdown_{account_id}_{plan_date.isoformat()}"
    button_cols = st.columns(4)
    with button_cols[0]:
        save_clicked = st.button("保存草稿", type="primary", disabled=locked)
    with button_cols[1]:
        generate_report_clicked = st.button("生成报告")
    with button_cols[2]:
        lock_clicked = st.button("锁定今日计划", disabled=locked)

    if save_clicked:
        try:
            plan_id = _save_current_draft()
            st.success("盘前计划草稿已保存。")
        except Exception as exc:
            st.error(f"保存失败：{exc}")

    if generate_report_clicked:
        try:
            if locked:
                if not plan_id:
                    raise ValueError("锁定计划不存在，无法生成报告。")
                report_plan_id = plan_id
            else:
                report_plan_id = plan_id or _save_current_draft()
            markdown = generate_pre_market_markdown(con, report_plan_id)
            st.session_state[report_key] = markdown
            st.success("盘前计划报告已生成。")
        except Exception as exc:
            st.error(f"生成报告失败：{exc}")

    if lock_clicked:
        try:
            saved_plan_id = _save_current_draft()
            lock_plan(con, saved_plan_id)
            st.success("今日盘前交易授权书已锁定，盘中交易应以此为纪律依据。")
            st.rerun()
        except Exception as exc:
            st.error(f"锁定失败：{exc}")

    markdown = st.session_state.get(report_key, "")
    with button_cols[3]:
        st.download_button(
            "下载盘前计划 Markdown",
            markdown.encode("utf-8"),
            file_name=f"pre_market_plan_{plan_date.isoformat()}.md",
            mime="text/markdown",
            disabled=not bool(markdown),
        )

    if markdown:
        st.markdown(markdown)
    else:
        st.info("保存草稿后点击生成报告，可以预览并下载 Markdown。")
