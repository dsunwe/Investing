import streamlit_bootstrap  # noqa: F401
import streamlit as st
import pandas as pd

from datetime import date
from typing import Any

from trade_review.pre_market import (
    create_or_update_plan,
    ensure_pre_market_schema,
    generate_pre_market_markdown,
    get_latest_holdings,
    get_latest_nav_snapshot,
    load_daily_risk_control,
    load_plan_by_date,
    load_position_action_plans,
    load_pre_trade_candidates,
    lock_plan,
    save_candidates,
    save_position_actions,
    save_risk_controls,
)
from trade_review.risk_control import (
    MARKET_GEAR_LABELS,
    PERSONAL_SCORE_OPTIONS,
    calculate_final_risk_gear,
    calculate_personal_risk_score,
    ensure_risk_control_schema,
    get_daily_personal_risk_checkin,
    get_risk_control_for_date,
    upsert_daily_personal_risk_checkin,
    upsert_daily_risk_assessment,
)
try:
    from trade_review.emotion_cycle import ensure_emotion_cycle_schema, get_emotion_cycle_summary_for_premarket
except Exception:
    ensure_emotion_cycle_schema = None
    get_emotion_cycle_summary_for_premarket = None
try:
    from trade_review import source_rating as source_rating_service
except Exception:
    source_rating_service = None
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


def _date_ymd(value: Any) -> str:
    if value is None:
        return "-"
    try:
        parsed = pd.to_datetime(value)
        if pd.isna(parsed):
            return "-"
        return parsed.date().isoformat()
    except (TypeError, ValueError):
        return str(value)[:10]


def _compact_value(column: Any, label: str, value: Any) -> None:
    column.caption(label)
    column.markdown(f"**{value}**")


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


def _score_option_index(field: str, score: Any) -> int:
    options = list(PERSONAL_SCORE_OPTIONS[field].keys())
    score_value = _int_value(score, PERSONAL_SCORE_OPTIONS[field][options[0]])
    for index, option in enumerate(options):
        if PERSONAL_SCORE_OPTIONS[field][option] == score_value:
            return index
    return 0


def _selected_score(field: str, option: str) -> int:
    return int(PERSONAL_SCORE_OPTIONS[field][option])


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


def _source_rating_attention_df(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "source_name",
        "platform",
        "handle",
        "global_tier",
        "market_scope",
        "trading_style",
        "rating_tier",
        "reference_rule",
        "ignore_rule",
        "attention_policy",
        "mute",
        "homepage_url",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    result = df.copy()
    for column in columns:
        if column not in result:
            result[column] = None
    result = result[columns].copy()
    if source_rating_service is not None:
        if "global_tier" in result:
            result["global_tier"] = result["global_tier"].map(source_rating_service.tier_name)
        if "rating_tier" in result:
            result["rating_tier"] = result["rating_tier"].map(source_rating_service.tier_name)
    return result


def _render_today_final_risk_card(con, account_id: str, plan_date: date) -> dict[str, Any]:
    st.markdown("### 今日最终风控档位")
    try:
        ensure_risk_control_schema(con)
        risk = get_risk_control_for_date(con, plan_date, account_id)
    except Exception as exc:
        st.info("暂无今日风控档位，请先到「04_风控后台」完成盘前风控评估。")
        st.caption(str(exc))
        return {}

    if not risk:
        st.info("暂无今日风控档位，请先到「04_风控后台」完成盘前风控评估。")
        return {}

    with st.container(border=True):
        row1 = st.columns(4)
        row1[0].metric("账户回撤档位", f"{_int_value(risk.get('drawdown_gear'), 0)}档")
        row1[1].metric("市场状态档位", f"{_int_value(risk.get('market_gear'), 0)}档")
        row1[2].metric("个人状态档位", f"{_int_value(risk.get('personal_gear'), 0)}档")
        row1[3].metric("最终风控档位", risk.get("gear_label") or f"{_int_value(risk.get('final_gear'), 0)}档")

        row2 = st.columns(3)
        row2[0].metric("今日状态", risk.get("status") or "-")
        row2[1].metric("仓位上限", fmt_pct(risk.get("max_position_limit")))
        row2[2].metric("是否允许新开仓", "是" if risk.get("allow_new_position") else "否")

        st.markdown(f"**禁止事项：** {_text(risk.get('banned_actions')) or '-'}")
        st.markdown(f"**必须执行事项：** {_text(risk.get('required_actions')) or '-'}")

        final_gear = _int_value(risk.get("final_gear"), 0)
        if final_gear >= 3:
            st.warning("今日处于高风控状态，请严格遵守仓位和模式限制。")
        if final_gear == 4:
            st.error("黑色风控：今天不是问我想不想交易，而是问我有没有资格交易。")
    return risk


setup_page("盘前计划")
con = get_connection()
ensure_pre_market_schema(con)

st.title("盘前计划")
st.caption("一人私募每日交易授权书：锁定后作为盘中交易纪律依据，后续用于判断计划内/计划外、风控违规和当日策略偏离。")

plan_date = st.date_input("计划日期", value=date.today(), key="premarket_plan_date")
if "premarket_account_id" not in st.session_state:
    st.session_state["premarket_account_id"] = "默认账户"
account_id = st.session_state["premarket_account_id"]

with st.container(border=True):
    st.markdown("### 情绪周期环境因子")
    if ensure_emotion_cycle_schema is None or get_emotion_cycle_summary_for_premarket is None:
        st.info("情绪周期模块尚未启用。")
    else:
        try:
            ensure_emotion_cycle_schema(con)
            summary = get_emotion_cycle_summary_for_premarket(con, plan_date, account_id)
            if summary["source_date"] is None:
                st.info("暂无情绪周期记录。盘前计划先按账户风险、市场状态和已有持仓判断。")
            else:
                source_date_text = _date_ymd(summary["source_date"])
                expected_source_date_text = _date_ymd(summary.get("expected_source_date"))
                days_old = summary.get("days_old")
                row1 = st.columns(6)
                _compact_value(row1[0], "数据日期", source_date_text)
                row1[1].metric("距计划日", "-" if days_old is None else f"{days_old} 天")
                row1[2].metric("动能", "-" if summary["momentum_score"] is None else f"{float(summary['momentum_score']):.1f}")
                row1[3].metric("势能", "-" if summary["potential_score"] is None else f"{float(summary['potential_score']):.1f}")
                _compact_value(row1[4], "周期阶段", summary["cycle_stage"] or "-")
                row1[5].metric("阶段分数", "-" if summary["cycle_stage_score"] is None else summary["cycle_stage_score"])

                row2 = st.columns(6)
                row2[0].metric("总龙头是否出现", "是" if summary["leader_exists"] else "否")
                row2[1].metric("总龙头是否断板", "是" if summary["leader_broken"] else "否")
                row2[2].metric("总龙头是否大面", "是" if summary["leader_big_loss"] else "否")
                row2[3].metric("上证跌破5日线", "是" if summary["sh_below_ma5"] else "否")
                row2[4].metric("创业板跌破5日线", "是" if summary["cyb_below_ma5"] else "否")
                row2[5].metric("上证趋势方向", summary["sh_trend_direction"] or "-")

                st.caption(
                    f"情绪周期为收盘后统计；{plan_date.isoformat()} 盘前计划默认读取 "
                    f"{expected_source_date_text} 或之前最近一条已录入数据。"
                )
                if days_old is not None and days_old > 3:
                    st.warning(f"当前情绪周期数据距计划日 {days_old} 天，请确认是否需要到『09 情绪周期面板』更新。")
                elif not summary.get("is_expected_source_date"):
                    st.caption(f"未找到 {expected_source_date_text} 记录，已使用最近可用数据 {source_date_text}。")
                momentum_negative = summary["momentum_score"] is not None and float(summary["momentum_score"]) < 0
                potential_negative = summary["potential_score"] is not None and float(summary["potential_score"]) < 0
                if momentum_negative and potential_negative:
                    st.warning("动能和势能均为负，盘前计划应优先防守或只处理持仓。")
                elif momentum_negative:
                    st.warning("动能为负，短线追涨负反馈偏强，谨慎进攻。")
                elif potential_negative:
                    st.warning("势能为负，周期延续基础不足，优先防守。")
                if summary["note"]:
                    st.caption(f"备注：{summary['note']}")
        except Exception as exc:
            st.info("情绪周期模块尚未启用。")
            st.caption(str(exc))
    st.caption("情绪周期只作为盘前环境因子，不会自动生成交易候选。")
    st.caption("动能 / 势能：正值代表进攻和赚钱效应，0 代表中性，负值代表退潮和周期衰减。")

top_cols = st.columns([1, 1, 1, 1])
with top_cols[0]:
    account_id = st.text_input("账户", key="premarket_account_id")
with top_cols[1]:
    st.metric("计划日期", plan_date.isoformat())
with top_cols[2]:
    reload_clicked = st.button("加载当前日期已有计划")

if reload_clicked:
    st.rerun()

today_final_risk_control = _render_today_final_risk_card(con, account_id, plan_date)

st.markdown("### 今日信息源关注 / 过滤提醒")
if source_rating_service is None:
    st.info("信息源评级系统尚未启用。")
else:
    try:
        source_rating_service.ensure_source_rating_schema(con)
        source_people = source_rating_service.list_information_sources(con, active_only=True, include_muted=True)
        if source_people.empty:
            source_board = {
                "must_watch": pd.DataFrame(),
                "optional": pd.DataFrame(),
                "filter": pd.DataFrame(),
            }
        else:
            tier_names = source_people["global_tier"].fillna("").map(source_rating_service.tier_name)
            muted = source_people["mute"].fillna(False).astype(bool)
            policies = source_people["attention_policy"].fillna("normal")
            visibility = source_people["premarket_visibility"].fillna("matched_only")
            filter_mask = muted | policies.isin(["filter", "mute"]) | tier_names.isin(["NPC", "拉完了"])
            must_watch_mask = ~filter_mask & tier_names.isin(["夯爆了", "顶级"]) & visibility.ne("hidden")
            optional_mask = ~filter_mask & ~must_watch_mask
            source_board = {
                "must_watch": source_people[must_watch_mask].copy(),
                "optional": source_people[optional_mask].copy(),
                "filter": source_people[filter_mask].copy(),
            }
        metric_cols = st.columns(3)
        metric_cols[0].metric("今日必须关注", len(source_board["must_watch"]))
        metric_cols[1].metric("今日可看但需筛选", len(source_board["optional"]))
        metric_cols[2].metric("今日过滤 / 静音", len(source_board["filter"]))

        has_rating_data = any(not source_board[key].empty for key in ["must_watch", "optional", "filter"])
        if not has_rating_data:
            st.info("暂无信息源评级，请先到「10信息与人物评级」维护高手评级库。")

        with st.expander("今日必须关注", expanded=True):
            focus_people = _source_rating_attention_df(source_board["must_watch"]).head(12)
            if focus_people.empty:
                st.info("今日暂无必须重点关注的信息源。")
            else:
                st.dataframe(focus_people, width="stretch", hide_index=True)

        with st.expander("今日可看但需筛选", expanded=True):
            reference_people = _source_rating_attention_df(source_board["optional"]).head(12)
            if reference_people.empty:
                st.caption("暂无")
            else:
                st.warning("这些信息源只可参考或核验，不能直接作为买入依据。")
                st.dataframe(reference_people, width="stretch", hide_index=True)

        with st.expander("今日过滤 / 静音", expanded=False):
            filtered_people = _source_rating_attention_df(source_board["filter"]).head(12)
            if filtered_people.empty:
                st.caption("暂无")
            else:
                st.warning("以下信息源今日默认过滤，盘中不要被其影响。")
                st.dataframe(filtered_people, width="stretch", hide_index=True)

        st.caption("信息源评级只做关注和过滤提醒，不会自动生成交易候选。详细维护请到「10信息与人物评级」。")
    except Exception as exc:
        st.info("信息源评级系统尚未启用。")
        st.caption(str(exc))

plan = load_plan_by_date(con, plan_date, account_id)
plan_id = plan.get("plan_id") if plan else None
status = _text(plan.get("status")) if plan else "无计划"
locked = status == "locked"

with top_cols[3]:
    st.metric("计划状态", status)

nav = get_latest_nav_snapshot(con, account_id)
has_nav_snapshot = nav.get("nav_date") is not None
holdings = get_latest_holdings(con, account_id)
risk_control = load_daily_risk_control(con, plan_id=plan_id) if plan_id else {}
risk_assessment = today_final_risk_control or {}
personal_risk_checkin = get_daily_personal_risk_checkin(con, plan_date, account_id) or {}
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
        market_gear_choice = st.selectbox(
            "市场状态档位",
            list(MARKET_GEAR_LABELS.keys()),
            index=max(0, min(_int_value(risk_assessment.get("market_gear"), 0), 4)),
            format_func=lambda value: MARKET_GEAR_LABELS.get(value, str(value)),
            disabled=locked,
        )
        market_score = max(0, 100 - market_gear_choice * 25)
        st.caption("情绪周期阶段属于盘前环境判断的重要参考因子。")

    st.markdown("#### 市场风险一票否决")
    veto_cols = st.columns(3)
    extreme_selloff = veto_cols[0].checkbox(
        "极端杀跌",
        value=bool(risk_assessment.get("extreme_selloff") or False),
        disabled=locked,
        key=f"extreme_selloff_{account_id}_{plan_date}",
    )
    liquidity_crisis = veto_cols[1].checkbox(
        "流动性危机",
        value=bool(risk_assessment.get("liquidity_crisis") or False),
        disabled=locked,
        key=f"liquidity_crisis_{account_id}_{plan_date}",
    )
    major_range_break_warning = veto_cols[2].checkbox(
        "大中枢破位预兆初期",
        value=bool(risk_assessment.get("major_range_break_warning") or risk_assessment.get("major_structure_break_warning") or False),
        disabled=locked,
        key=f"major_range_break_warning_{account_id}_{plan_date}",
    )

    personal_risk_score_for_auth = _num(personal_risk_checkin.get("personal_risk_score"), 0.0)
    personal_gear_for_auth = personal_risk_checkin.get("personal_gear")
    recommendation = calculate_final_risk_gear(
        {
            "market_score": market_score,
            "market_gear": market_gear_choice,
            "personal_risk_score": personal_risk_score_for_auth,
            "personal_gear": personal_gear_for_auth,
            "veto_min_gear": personal_risk_checkin.get("veto_min_gear"),
            "current_drawdown": nav["current_drawdown"],
            "extreme_selloff": extreme_selloff,
            "liquidity_crisis": liquidity_crisis,
            "major_range_break_warning": major_range_break_warning,
        }
    )
    risk_level = recommendation["risk_level"]
    go_no_go = recommendation["go_no_go"]
    recommended_pct = _ratio_to_pct(recommendation["recommended_max_position_ratio"])
    target_position_pct = _ratio_to_pct((plan or {}).get("target_position_ratio"), recommended_pct)

    suggestion_cols = st.columns(4)
    suggestion_cols[0].metric("最终风控档位", recommendation["gear_label"])
    suggestion_cols[1].metric("回撤/市场/个人", f"{recommendation['drawdown_gear']}/{recommendation['market_gear']}/{recommendation['personal_gear']}")
    suggestion_cols[2].metric("自动交易权限", go_no_go)
    suggestion_cols[3].metric("建议最大仓位", "-" if recommended_pct is None else f"{recommended_pct:.1f}%")
    action_cols = st.columns(3)
    action_cols[0].metric("风控状态", recommendation["status"])
    action_cols[1].metric("允许新开仓", "是" if recommendation["allow_new_position"] else "否")
    action_cols[2].metric("最大仓位上限", fmt_pct(recommendation["max_position_limit"]))
    st.caption(f"禁止动作：{recommendation['banned_actions']}")
    st.caption(f"必做动作：{recommendation['required_actions']}")
    if recommendation.get("fixed_reminder"):
        st.error(recommendation["fixed_reminder"])
    if recommendation["market_veto_triggered"]:
        st.error(
            "市场一票否决已触发："
            f"{recommendation.get('market_veto_reasons') or '极端杀跌 / 流动性危机 / 大中枢破位预兆初期'}。"
            "今日进入黑色风控，禁止新开仓，只允许处理已有风险。"
        )
    else:
        st.info(recommendation["reason"])
    personal_veto_reasons = _text(
        recommendation.get("personal_veto_reasons")
        or risk_assessment.get("personal_veto_reasons")
        or risk_assessment.get("veto_reasons")
    )
    if personal_veto_reasons:
        st.warning("个人状态一票否决已触发：")
        for reason in personal_veto_reasons.split("；"):
            st.write(f"- {reason}")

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
    st.subheader("盘前个人风险自测")
    st.caption("本页与「04_风控后台」共用 daily_personal_risk_checkins，不再维护旧的个人状态分表单。")

    col_sleep, col_note = st.columns([1, 2])
    with col_sleep:
        sleep_hours = st.number_input(
            "睡眠小时",
            min_value=0.0,
            max_value=14.0,
            value=_num(personal_risk_checkin.get("sleep_hours"), 7.0),
            step=0.5,
            disabled=locked,
        )
    with col_note:
        personal_note = st.text_area(
            "备注",
            value=_text(personal_risk_checkin.get("notes")),
            height=80,
            disabled=locked,
            key=f"personal_note_{account_id}_{plan_date}",
        )

    score_cols_1 = st.columns(3)
    energy_option = score_cols_1[0].selectbox(
        "身体能量",
        list(PERSONAL_SCORE_OPTIONS["energy_score"].keys()),
        index=_score_option_index("energy_score", personal_risk_checkin.get("energy_score")),
        disabled=locked,
    )
    emotion_option = score_cols_1[1].selectbox(
        "情绪稳定",
        list(PERSONAL_SCORE_OPTIONS["emotion_score"].keys()),
        index=_score_option_index("emotion_score", personal_risk_checkin.get("emotion_score")),
        disabled=locked,
    )
    event_option = score_cols_1[2].selectbox(
        "重大情绪事件",
        list(PERSONAL_SCORE_OPTIONS["event_score"].keys()),
        index=_score_option_index("event_score", personal_risk_checkin.get("event_score")),
        disabled=locked,
    )

    score_cols_2 = st.columns(3)
    fomo_option = score_cols_2[0].selectbox(
        "FOMO / 报复交易",
        list(PERSONAL_SCORE_OPTIONS["fomo_score"].keys()),
        index=_score_option_index("fomo_score", personal_risk_checkin.get("fomo_score")),
        disabled=locked,
    )
    money_option = score_cols_2[1].selectbox(
        "资金压力",
        list(PERSONAL_SCORE_OPTIONS["money_pressure_score"].keys()),
        index=_score_option_index("money_pressure_score", personal_risk_checkin.get("money_pressure_score")),
        disabled=locked,
    )
    plan_option = score_cols_2[2].selectbox(
        "盘前计划清晰度",
        list(PERSONAL_SCORE_OPTIONS["plan_clarity_score"].keys()),
        index=_score_option_index("plan_clarity_score", personal_risk_checkin.get("plan_clarity_score")),
        disabled=locked,
    )

    score_cols_3 = st.columns(3)
    noise_option = score_cols_3[0].selectbox(
        "噪音暴露",
        list(PERSONAL_SCORE_OPTIONS["noise_score"].keys()),
        index=_score_option_index("noise_score", personal_risk_checkin.get("noise_score")),
        disabled=locked,
    )
    discipline_option = score_cols_3[1].selectbox(
        "昨日纪律",
        list(PERSONAL_SCORE_OPTIONS["discipline_score"].keys()),
        index=_score_option_index("discipline_score", personal_risk_checkin.get("discipline_score")),
        disabled=locked,
    )
    no_trade_option = score_cols_3[2].selectbox(
        "是否能接受今天空仓",
        list(PERSONAL_SCORE_OPTIONS["no_trade_acceptance_score"].keys()),
        index=_score_option_index("no_trade_acceptance_score", personal_risk_checkin.get("no_trade_acceptance_score")),
        disabled=locked,
    )

    st.markdown("#### 一票否决")
    veto_cols_1 = st.columns(3)
    veto_prev_loss_5 = veto_cols_1[0].checkbox("前一日单日亏损超过 -5%", value=bool(personal_risk_checkin.get("veto_prev_loss_5") or False), disabled=locked)
    veto_prev_loss_8 = veto_cols_1[1].checkbox("前一日单日亏损超过 -8%", value=bool(personal_risk_checkin.get("veto_prev_loss_8") or False), disabled=locked)
    veto_two_days_off_plan = veto_cols_1[2].checkbox("连续2天模式外交易", value=bool(personal_risk_checkin.get("veto_two_days_off_plan") or False), disabled=locked)
    veto_cols_2 = st.columns(3)
    veto_major_event_recent = veto_cols_2[0].checkbox("重大情绪事件后3-5个交易日", value=bool(personal_risk_checkin.get("veto_major_event_recent") or False), disabled=locked)
    veto_revenge_trading = veto_cols_2[1].checkbox("明显想赚回来", value=bool(personal_risk_checkin.get("veto_revenge_trading") or False), disabled=locked)
    veto_uncontrollable_urge = veto_cols_2[2].checkbox("承认控制不住想交易", value=bool(personal_risk_checkin.get("veto_uncontrollable_urge") or False), disabled=locked)

    personal_data = {
        "account_id": account_id,
        "checkin_date": plan_date,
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
        "notes": personal_note,
    }
    personal_result = calculate_personal_risk_score(personal_data)
    metric_cols = st.columns(4)
    metric_cols[0].metric("个人风险分", f"{personal_result['personal_risk_score']:.0f}")
    metric_cols[1].metric("个人风控档位", f"{personal_result['personal_gear']}档")
    metric_cols[2].metric("状态分", personal_result["personal_state_score"])
    metric_cols[3].metric("一票否决最低档", f"{personal_result['veto_min_gear']}档")
    personal_veto_text = _text(personal_result.get("veto_reasons"))
    if personal_veto_text:
        st.warning("个人状态一票否决已触发：")
        for reason in personal_veto_text.split("；"):
            if reason.strip():
                st.write(f"- {reason.strip()}")
    else:
        st.success("未触发个人状态一票否决。")
    if not locked and st.button("保存盘前个人风险自测", type="primary"):
        checkin_id = upsert_daily_personal_risk_checkin(con, personal_data)
        st.success(f"已保存盘前个人风险自测：{checkin_id}")
        st.rerun()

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


recommendation_for_current_inputs = calculate_final_risk_gear(
    {
        "market_score": market_score,
        "market_gear": market_gear_choice,
        "personal_risk_score": personal_result["personal_risk_score"],
        "personal_gear": personal_result["personal_gear"],
        "veto_min_gear": personal_result["veto_min_gear"],
        "current_drawdown": nav["current_drawdown"],
        "extreme_selloff": extreme_selloff,
        "liquidity_crisis": liquidity_crisis,
        "major_range_break_warning": major_range_break_warning,
    }
)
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
    recommendation_for_save = calculate_final_risk_gear(
        {
            "market_score": market_score,
            "market_gear": market_gear_choice,
            "personal_risk_score": personal_result["personal_risk_score"],
            "personal_gear": personal_result["personal_gear"],
            "veto_min_gear": personal_result["veto_min_gear"],
            "current_drawdown": nav["current_drawdown"],
            "extreme_selloff": extreme_selloff,
            "liquidity_crisis": liquidity_crisis,
            "major_range_break_warning": major_range_break_warning,
        }
    )
    max_position_ratio_for_save = _pct_to_ratio(max_position_pct)
    if max_position_ratio_for_save is not None and max_position_ratio_for_save > recommendation_for_save["recommended_max_position_ratio"]:
        st.warning(
            f"今日最大总仓位高于最终风控档位上限 {_ratio_to_pct(recommendation_for_save['recommended_max_position_ratio'], 0.0):.1f}%，保存时已按风控上限封顶。"
        )
        max_position_ratio_for_save = recommendation_for_save["recommended_max_position_ratio"]
    target_position_ratio_for_save = _pct_to_ratio(target_position_pct)
    if target_position_ratio_for_save is not None and target_position_ratio_for_save > recommendation_for_save["recommended_max_position_ratio"]:
        target_position_ratio_for_save = recommendation_for_save["recommended_max_position_ratio"]
    plan_data = {
        "account_id": account_id,
        "plan_date": plan_date,
        "status": "draft",
        "market_state": market_state,
        "market_score": market_score,
        "risk_level": recommendation_for_save["risk_level"],
        "index_environment": index_environment,
        "current_direction": current_direction,
        "main_themes": main_themes,
        "key_risks": key_risks,
        "key_opportunities": key_opportunities,
        "current_position_ratio": _pct_to_ratio(current_position_pct),
        "target_position_ratio": target_position_ratio_for_save,
        "max_position_ratio": max_position_ratio_for_save,
        "max_single_stock_ratio": _pct_to_ratio(max_single_stock_pct),
        "max_theme_ratio": _pct_to_ratio(max_theme_pct),
        "max_new_trades": max_new_trades,
        "max_buy_trades": max_buy_trades,
        "allowed_strategies": allowed_strategies,
        "banned_strategies": banned_strategies,
        "no_trade_rules": no_trade_rules,
        "personal_state_score": personal_result["personal_state_score"],
        "personal_state_level": f"{personal_result['personal_gear']}档风险",
        "trading_permission": recommendation_for_save["trading_permission"],
        "go_no_go": recommendation_for_save["go_no_go"],
        "final_plan_summary": final_plan_summary,
        "human_note": human_note,
    }
    try:
        con.execute("BEGIN TRANSACTION")
        saved_plan_id = create_or_update_plan(con, plan_data)
        upsert_daily_personal_risk_checkin(con, personal_data)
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
        upsert_daily_risk_assessment(
            con,
            {
                "account_id": account_id,
                "assessment_date": plan_date,
                "current_drawdown": nav["current_drawdown"],
                "market_score": market_score,
                "market_gear": market_gear_choice,
                "personal_risk_score": personal_result["personal_risk_score"],
                "personal_gear": personal_result["personal_gear"],
                "veto_min_gear": personal_result["veto_min_gear"],
                "extreme_selloff": extreme_selloff,
                "liquidity_crisis": liquidity_crisis,
                "major_range_break_warning": major_range_break_warning,
                "human_note": key_risks,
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
