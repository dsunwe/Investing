from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from .config import EXPORT_DIR, ensure_dirs
from .db import table_columns as db_table_columns


DEFAULT_ACCOUNT = "默认账户"
PLAN_TABLE = "pre_market_plans"

# 后续扩展预留：
# 1. 盘前 AI 投委会可读取 pre_market_plans、daily_nav、holding_snapshots、
#    公司研究和传闻池，生成 AI 盘前计划草稿。
# 2. 公司研究模块可让候选交易关联 research_document_id / investment_thesis_id。
# 3. 传闻池可让候选交易关联 rumor_id，并对低可信传闻做交易阻断。
# 4. 计划内/计划外自动归因可在 trade_annotations 侧增加
#    plan_id / candidate_id / plan_match_status，本阶段不迁移该表。
# 5. 周度投资委员会报告可统计计划内外收益、盘前判断准确率、
#    以及个人状态和交易结果的关系。

PRE_MARKET_PLAN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS pre_market_plans (
    plan_id VARCHAR PRIMARY KEY,
    account_id VARCHAR,
    plan_date DATE,

    status VARCHAR,

    market_state VARCHAR,
    market_score INTEGER,
    risk_level VARCHAR,

    index_environment TEXT,
    current_direction TEXT,
    main_themes TEXT,
    key_risks TEXT,
    key_opportunities TEXT,

    current_position_ratio DOUBLE,
    target_position_ratio DOUBLE,
    max_position_ratio DOUBLE,
    max_single_stock_ratio DOUBLE,
    max_theme_ratio DOUBLE,

    max_new_trades INTEGER,
    max_buy_trades INTEGER,

    allowed_strategies TEXT,
    banned_strategies TEXT,
    no_trade_rules TEXT,

    personal_state_score INTEGER,
    personal_state_level VARCHAR,
    trading_permission VARCHAR,
    go_no_go VARCHAR,

    final_plan_summary TEXT,
    human_note TEXT,

    locked_at TIMESTAMP,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""

PERSONAL_STATE_CHECKIN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS personal_state_checkins (
    checkin_id VARCHAR PRIMARY KEY,
    plan_id VARCHAR,
    account_id VARCHAR,
    checkin_date DATE,

    sleep_hours DOUBLE,
    energy_score INTEGER,
    focus_score INTEGER,
    emotional_stability_score INTEGER,
    anxiety_score INTEGER,
    impulsiveness_score INTEGER,
    fomo_score INTEGER,
    revenge_trading_risk_score INTEGER,
    time_available_score INTEGER,

    personal_state_score INTEGER,
    personal_state_level VARCHAR,
    trading_permission VARCHAR,

    note TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""

DAILY_RISK_CONTROL_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS daily_risk_controls (
    risk_control_id VARCHAR PRIMARY KEY,
    plan_id VARCHAR,
    account_id VARCHAR,
    plan_date DATE,

    current_drawdown DOUBLE,
    current_position_ratio DOUBLE,

    daily_loss_limit_pct DOUBLE,
    weekly_loss_limit_pct DOUBLE,
    max_allowed_drawdown DOUBLE,

    max_position_ratio DOUBLE,
    max_single_stock_ratio DOUBLE,
    max_theme_ratio DOUBLE,

    max_new_trades INTEGER,
    max_buy_trades INTEGER,

    stop_trading_condition TEXT,
    reduce_position_condition TEXT,
    force_cash_condition TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""

PRE_TRADE_CANDIDATE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS pre_trade_candidates (
    candidate_id VARCHAR PRIMARY KEY,
    plan_id VARCHAR,
    account_id VARCHAR,
    plan_date DATE,

    security_code VARCHAR,
    security_name VARCHAR,

    priority VARCHAR,
    strategy_tag VARCHAR,
    sub_strategy_tag VARCHAR,
    theme VARCHAR,

    setup_type VARCHAR,
    trade_direction VARCHAR,

    information_source VARCHAR,
    information_reliability VARCHAR,

    thesis TEXT,
    trigger_condition TEXT,
    entry_zone_low DOUBLE,
    entry_zone_high DOUBLE,
    invalidation_condition TEXT,
    stop_loss_price DOUBLE,
    target_price DOUBLE,

    max_position_ratio DOUBLE,
    planned_amount DECIMAL(18, 2),
    expected_risk_amount DECIMAL(18, 2),

    is_allowed BOOLEAN,
    block_reason TEXT,
    notes TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""

POSITION_ACTION_PLAN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS position_action_plans (
    action_plan_id VARCHAR PRIMARY KEY,
    plan_id VARCHAR,
    account_id VARCHAR,
    plan_date DATE,

    security_code VARCHAR,
    security_name VARCHAR,

    current_quantity INTEGER,
    current_market_value DECIMAL(18, 2),
    current_position_ratio DOUBLE,

    action VARCHAR,
    action_priority VARCHAR,

    add_trigger TEXT,
    reduce_trigger TEXT,
    exit_trigger TEXT,

    stop_loss_level DOUBLE,
    take_profit_level DOUBLE,

    thesis_status VARCHAR,
    risk_note TEXT,
    notes TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""

PRE_MARKET_PLAN_COLUMNS = [
    "plan_id",
    "account_id",
    "plan_date",
    "status",
    "market_state",
    "market_score",
    "risk_level",
    "index_environment",
    "current_direction",
    "main_themes",
    "key_risks",
    "key_opportunities",
    "current_position_ratio",
    "target_position_ratio",
    "max_position_ratio",
    "max_single_stock_ratio",
    "max_theme_ratio",
    "max_new_trades",
    "max_buy_trades",
    "allowed_strategies",
    "banned_strategies",
    "no_trade_rules",
    "personal_state_score",
    "personal_state_level",
    "trading_permission",
    "go_no_go",
    "final_plan_summary",
    "human_note",
    "locked_at",
    "created_at",
    "updated_at",
]

DAILY_RISK_CONTROL_COLUMNS = [
    "risk_control_id",
    "plan_id",
    "account_id",
    "plan_date",
    "current_drawdown",
    "current_position_ratio",
    "daily_loss_limit_pct",
    "weekly_loss_limit_pct",
    "max_allowed_drawdown",
    "max_position_ratio",
    "max_single_stock_ratio",
    "max_theme_ratio",
    "max_new_trades",
    "max_buy_trades",
    "stop_trading_condition",
    "reduce_position_condition",
    "force_cash_condition",
    "created_at",
    "updated_at",
]

DAILY_RISK_CONTROL_WRITE_COLUMNS = [
    "plan_id",
    "account_id",
    "plan_date",
    "current_drawdown",
    "current_position_ratio",
    "daily_loss_limit_pct",
    "weekly_loss_limit_pct",
    "max_allowed_drawdown",
    "max_position_ratio",
    "max_single_stock_ratio",
    "max_theme_ratio",
    "max_new_trades",
    "max_buy_trades",
    "stop_trading_condition",
    "reduce_position_condition",
    "force_cash_condition",
]

PRE_TRADE_CANDIDATE_COLUMNS = [
    "candidate_id",
    "plan_id",
    "account_id",
    "plan_date",
    "security_code",
    "security_name",
    "priority",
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
    "created_at",
    "updated_at",
]

PRE_TRADE_CANDIDATE_WRITE_COLUMNS = [
    "plan_id",
    "account_id",
    "plan_date",
    "security_code",
    "security_name",
    "priority",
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

POSITION_ACTION_PLAN_COLUMNS = [
    "action_plan_id",
    "plan_id",
    "account_id",
    "plan_date",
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
    "created_at",
    "updated_at",
]

POSITION_ACTION_PLAN_WRITE_COLUMNS = [
    "plan_id",
    "account_id",
    "plan_date",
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

PERSONAL_STATE_CHECKIN_COLUMNS = [
    "checkin_id",
    "plan_id",
    "account_id",
    "checkin_date",
    "sleep_hours",
    "energy_score",
    "focus_score",
    "emotional_stability_score",
    "anxiety_score",
    "impulsiveness_score",
    "fomo_score",
    "revenge_trading_risk_score",
    "time_available_score",
    "personal_state_score",
    "personal_state_level",
    "trading_permission",
    "note",
    "created_at",
    "updated_at",
]

PERSONAL_STATE_CHECKIN_WRITE_COLUMNS = [
    "plan_id",
    "account_id",
    "checkin_date",
    "sleep_hours",
    "energy_score",
    "focus_score",
    "emotional_stability_score",
    "anxiety_score",
    "impulsiveness_score",
    "fomo_score",
    "revenge_trading_risk_score",
    "time_available_score",
    "personal_state_score",
    "personal_state_level",
    "trading_permission",
    "note",
]

PRE_MARKET_WRITE_COLUMNS = [
    "status",
    "market_state",
    "market_score",
    "risk_level",
    "index_environment",
    "current_direction",
    "main_themes",
    "key_risks",
    "key_opportunities",
    "current_position_ratio",
    "target_position_ratio",
    "max_position_ratio",
    "max_single_stock_ratio",
    "max_theme_ratio",
    "max_new_trades",
    "max_buy_trades",
    "allowed_strategies",
    "banned_strategies",
    "no_trade_rules",
    "personal_state_score",
    "personal_state_level",
    "trading_permission",
    "go_no_go",
    "final_plan_summary",
    "human_note",
]

MARKET_SCORE_BY_STATE = {
    "强势": 85,
    "偏强": 75,
    "震荡偏强": 70,
    "震荡": 55,
    "震荡偏弱": 40,
    "弱势": 35,
    "退潮": 25,
    "冰点": 15,
    "冰点/退潮": 20,
}

RISK_LEVEL_ALIASES = {
    "green": "green",
    "yellow": "yellow",
    "red": "red",
    "black": "black",
    "低": "green",
    "中": "yellow",
    "高": "red",
    "极高/防守": "black",
}

PLAN_FIELDS = [
    "market_environment",
    "market_summary",
    "index_view",
    "themes_to_watch",
    "risk_level",
    "risk_notes",
    "max_total_position",
    "max_single_position",
    "max_trades",
    "max_daily_loss",
    "allowed_strategies",
    "forbidden_strategies",
    "personal_energy",
    "personal_focus",
    "personal_emotion",
    "personal_state_notes",
    "plan_notes",
]

TEXT_PLAN_FIELDS = {
    "market_environment",
    "market_summary",
    "index_view",
    "themes_to_watch",
    "risk_level",
    "risk_notes",
    "allowed_strategies",
    "forbidden_strategies",
    "personal_emotion",
    "personal_state_notes",
    "plan_notes",
}
FLOAT_PLAN_FIELDS = {"max_total_position", "max_single_position", "max_daily_loss"}
INT_PLAN_FIELDS = {"max_trades", "personal_energy", "personal_focus"}

CANDIDATE_COLUMNS = [
    "security_code",
    "security_name",
    "theme",
    "strategy",
    "planned_action",
    "trigger_condition",
    "invalidation_condition",
    "max_position",
    "notes",
]

HOLDING_PLAN_COLUMNS = [
    "security_code",
    "security_name",
    "source_snapshot_date",
    "current_quantity",
    "current_market_value",
    "current_position_ratio",
    "plan_action",
    "trigger_condition",
    "stop_loss_price",
    "take_profit_price",
    "notes",
]


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return pd.to_datetime(value).date()


def _optional_date(value: Any) -> date | None:
    value = _none_if_blank(value)
    if value is None:
        return None
    return _as_date(value)


def _none_if_blank(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return value


def _text(value: Any) -> str:
    value = _none_if_blank(value)
    return "" if value is None else str(value).strip()


def _float(value: Any) -> float | None:
    value = _none_if_blank(value)
    if value is None:
        return None
    return float(value)


def _int(value: Any) -> int | None:
    value = _none_if_blank(value)
    if value is None:
        return None
    return int(value)


def _account(account_id: Any) -> str:
    account = _text(account_id)
    return account or DEFAULT_ACCOUNT


def _row_dict(row: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in row.items():
        if _none_if_blank(value) is None:
            result[key] = None
        elif isinstance(value, pd.Timestamp):
            result[key] = value.to_pydatetime()
        else:
            result[key] = value
    return result


def _empty_frame(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def _market_score(market_state: Any, explicit_score: Any = None) -> int | None:
    score = _int(explicit_score)
    if score is not None:
        return max(0, min(score, 100))
    state = _text(market_state)
    return MARKET_SCORE_BY_STATE.get(state)


def _canonical_risk_level(value: Any) -> str:
    risk = _text(value)
    return RISK_LEVEL_ALIASES.get(risk, risk or "yellow")


def _clamp_score(value: Any) -> int | None:
    score = _int(value)
    if score is None:
        return None
    return max(0, min(score, 100))


def _legacy_slider_score(value: Any) -> int | None:
    score = _int(value)
    if score is None:
        return None
    return max(0, min(score * 10, 100))


def _score_from_fields(fields: dict[str, Any], score_field: str, legacy_field: str | None = None) -> int | None:
    if fields.get(score_field) is not None:
        return _clamp_score(fields.get(score_field))
    if legacy_field is not None and fields.get(legacy_field) is not None:
        return _legacy_slider_score(fields.get(legacy_field))
    return None


def _status_locked(status: Any) -> bool:
    return _text(status).lower() == "locked"


def _personal_state_score(fields: dict[str, Any]) -> int | None:
    explicit = _int(fields.get("personal_state_score"))
    if explicit is not None:
        return max(0, min(explicit, 100))
    values = [
        _score_from_fields(fields, "energy_score", "personal_energy"),
        _score_from_fields(fields, "focus_score", "personal_focus"),
        _score_from_fields(fields, "emotional_stability_score"),
        _score_from_fields(fields, "time_available_score"),
    ]
    values = [value for value in values if value is not None]
    if not values:
        return None
    penalties = [
        _score_from_fields(fields, "anxiety_score"),
        _score_from_fields(fields, "impulsiveness_score"),
        _score_from_fields(fields, "fomo_score"),
        _score_from_fields(fields, "revenge_trading_risk_score"),
    ]
    penalties = [value for value in penalties if value is not None]
    base = round(sum(values) / len(values))
    if penalties:
        base -= round(sum(penalties) / len(penalties) * 0.35)
    return max(0, min(base, 100))


def _personal_state_level(score: int | None, explicit_level: Any = None, emotion: Any = None) -> str:
    level = _text(explicit_level)
    if level:
        return level
    emotion_text = _text(emotion)
    if emotion_text in {"冲动", "焦虑"}:
        return "unstable"
    if emotion_text == "疲惫":
        return "tired"
    if score is None:
        return "normal"
    if score >= 80:
        return "good"
    if score >= 55:
        return "normal"
    if score >= 35:
        return "tired"
    return "no_trade"


def _trading_permission(risk_level: str, personal_level: str, explicit_permission: Any = None) -> str:
    permission = _text(explicit_permission)
    if permission:
        return permission
    if risk_level == "black" or personal_level == "no_trade":
        return "no_trade"
    if personal_level == "unstable":
        return "sell_only"
    if risk_level == "red" or personal_level == "tired":
        return "no_new_buy"
    if risk_level == "yellow":
        return "reduced"
    return "full"


def _go_no_go(permission: str, explicit_go_no_go: Any = None) -> str:
    go_no_go = _text(explicit_go_no_go)
    if go_no_go:
        return go_no_go
    mapping = {
        "full": "go",
        "reduced": "cautious",
        "no_new_buy": "no_new_buy",
        "sell_only": "sell_only",
        "no_trade": "no_trade",
    }
    return mapping.get(permission, "cautious")


def _canonical_plan_values(
    fields: dict[str, Any],
    plan_date: date,
    account_id: str,
    current_position_ratio: float | None = None,
) -> dict[str, Any]:
    market_state = _text(fields.get("market_state") or fields.get("market_environment"))
    risk_level = _canonical_risk_level(fields.get("risk_level"))
    personal_score = _personal_state_score(fields)
    personal_level = _personal_state_level(personal_score, fields.get("personal_state_level"), fields.get("personal_emotion"))
    permission = _trading_permission(risk_level, personal_level, fields.get("trading_permission"))
    go_no_go = _go_no_go(permission, fields.get("go_no_go"))

    return {
        "status": _text(fields.get("status")) or "draft",
        "market_state": market_state,
        "market_score": _market_score(market_state, fields.get("market_score")),
        "risk_level": risk_level,
        "index_environment": _text(fields.get("index_environment") or fields.get("index_view")),
        "current_direction": _text(fields.get("current_direction")),
        "main_themes": _text(fields.get("main_themes") or fields.get("themes_to_watch")),
        "key_risks": _text(fields.get("key_risks") or fields.get("risk_notes")),
        "key_opportunities": _text(fields.get("key_opportunities")),
        "current_position_ratio": _float(fields.get("current_position_ratio")) if fields.get("current_position_ratio") is not None else current_position_ratio,
        "target_position_ratio": _float(fields.get("target_position_ratio") or fields.get("max_total_position")),
        "max_position_ratio": _float(fields.get("max_position_ratio") or fields.get("max_total_position")),
        "max_single_stock_ratio": _float(fields.get("max_single_stock_ratio") or fields.get("max_single_position")),
        "max_theme_ratio": _float(fields.get("max_theme_ratio")),
        "max_new_trades": _int(fields.get("max_new_trades") if fields.get("max_new_trades") is not None else fields.get("max_trades")),
        "max_buy_trades": _int(fields.get("max_buy_trades") if fields.get("max_buy_trades") is not None else fields.get("max_trades")),
        "allowed_strategies": _text(fields.get("allowed_strategies")),
        "banned_strategies": _text(fields.get("banned_strategies") or fields.get("forbidden_strategies")),
        "no_trade_rules": _text(fields.get("no_trade_rules")),
        "personal_state_score": personal_score,
        "personal_state_level": personal_level,
        "trading_permission": permission,
        "go_no_go": go_no_go,
        "final_plan_summary": _text(fields.get("final_plan_summary") or fields.get("market_summary")),
        "human_note": _text(fields.get("human_note") or fields.get("plan_notes") or fields.get("personal_state_notes")),
    }


def _emotion_stability_score(emotion: Any) -> int | None:
    emotion_text = _text(emotion)
    if not emotion_text:
        return None
    mapping = {
        "冷静": 85,
        "normal": 65,
        "good": 80,
        "兴奋": 55,
        "犹豫": 55,
        "疲惫": 40,
        "焦虑": 30,
        "冲动": 25,
        "unstable": 30,
        "tired": 40,
        "no_trade": 20,
    }
    return mapping.get(emotion_text)


def _canonical_checkin_values(
    fields: dict[str, Any],
    plan_id: str,
    account_id: str,
    checkin_date: date,
    plan_values: dict[str, Any],
) -> dict[str, Any]:
    emotional_score = _score_from_fields(fields, "emotional_stability_score")
    if emotional_score is None:
        emotional_score = _emotion_stability_score(fields.get("personal_emotion") or plan_values.get("personal_state_level"))
    return {
        "plan_id": plan_id,
        "account_id": account_id,
        "checkin_date": checkin_date,
        "sleep_hours": _float(fields.get("sleep_hours")),
        "energy_score": _score_from_fields(fields, "energy_score", "personal_energy"),
        "focus_score": _score_from_fields(fields, "focus_score", "personal_focus"),
        "emotional_stability_score": emotional_score,
        "anxiety_score": _score_from_fields(fields, "anxiety_score"),
        "impulsiveness_score": _score_from_fields(fields, "impulsiveness_score"),
        "fomo_score": _score_from_fields(fields, "fomo_score"),
        "revenge_trading_risk_score": _score_from_fields(fields, "revenge_trading_risk_score"),
        "time_available_score": _score_from_fields(fields, "time_available_score"),
        "personal_state_score": _clamp_score(plan_values.get("personal_state_score")),
        "personal_state_level": _text(plan_values.get("personal_state_level")) or "normal",
        "trading_permission": _text(plan_values.get("trading_permission")) or "reduced",
        "note": _text(fields.get("note") or fields.get("personal_state_notes") or fields.get("human_note")),
    }


def _canonical_risk_control_values(
    fields: dict[str, Any],
    plan_id: str,
    account_id: str,
    plan_date: date,
    plan_values: dict[str, Any],
    nav: dict[str, Any] | None = None,
) -> dict[str, Any]:
    nav = nav or {}
    current_drawdown = _float(fields.get("current_drawdown"))
    if current_drawdown is None:
        current_drawdown = _float(nav.get("current_drawdown"))
    current_position_ratio = _float(fields.get("current_position_ratio"))
    if current_position_ratio is None:
        current_position_ratio = _float(plan_values.get("current_position_ratio"))
    if current_position_ratio is None:
        current_position_ratio = _float(nav.get("position_ratio"))

    return {
        "plan_id": plan_id,
        "account_id": account_id,
        "plan_date": plan_date,
        "current_drawdown": current_drawdown,
        "current_position_ratio": current_position_ratio,
        "daily_loss_limit_pct": _float(fields.get("daily_loss_limit_pct") or fields.get("max_daily_loss")),
        "weekly_loss_limit_pct": _float(fields.get("weekly_loss_limit_pct")),
        "max_allowed_drawdown": _float(fields.get("max_allowed_drawdown")),
        "max_position_ratio": _float(fields.get("max_position_ratio") or plan_values.get("max_position_ratio")),
        "max_single_stock_ratio": _float(fields.get("max_single_stock_ratio") or plan_values.get("max_single_stock_ratio")),
        "max_theme_ratio": _float(fields.get("max_theme_ratio") or plan_values.get("max_theme_ratio")),
        "max_new_trades": _int(fields.get("max_new_trades") if fields.get("max_new_trades") is not None else plan_values.get("max_new_trades")),
        "max_buy_trades": _int(fields.get("max_buy_trades") if fields.get("max_buy_trades") is not None else plan_values.get("max_buy_trades")),
        "stop_trading_condition": _text(fields.get("stop_trading_condition")),
        "reduce_position_condition": _text(fields.get("reduce_position_condition")),
        "force_cash_condition": _text(fields.get("force_cash_condition")),
    }


def _trade_direction(setup_type: Any, explicit_direction: Any = None) -> str:
    direction = _text(explicit_direction)
    if direction:
        return direction
    setup = _text(setup_type)
    mapping = {
        "买入": "buy",
        "低吸": "buy",
        "追涨": "buy",
        "打板": "buy",
        "加仓": "add",
        "减仓": "reduce",
        "清仓": "exit",
        "止盈": "exit",
        "止损": "exit",
        "观察": "watch",
        "持有": "watch",
    }
    return mapping.get(setup, "watch")


def _canonical_candidate_values(
    record: dict[str, Any],
    plan_id: str,
    account_id: str,
    plan_date: date,
) -> dict[str, Any]:
    setup_type = _text(record.get("setup_type") or record.get("planned_action"))
    block_reason = _text(record.get("block_reason"))
    is_allowed_value = record.get("is_allowed")
    if is_allowed_value is None:
        is_allowed = not bool(block_reason)
    else:
        is_allowed = bool(is_allowed_value)
    return {
        "plan_id": plan_id,
        "account_id": account_id,
        "plan_date": plan_date,
        "security_code": _text(record.get("security_code")),
        "security_name": _text(record.get("security_name")),
        "priority": _text(record.get("priority")) or "C",
        "strategy_tag": _text(record.get("strategy_tag") or record.get("strategy")),
        "sub_strategy_tag": _text(record.get("sub_strategy_tag")),
        "theme": _text(record.get("theme")),
        "setup_type": setup_type,
        "trade_direction": _trade_direction(setup_type, record.get("trade_direction")),
        "information_source": _text(record.get("information_source")),
        "information_reliability": _text(record.get("information_reliability")) or "unknown",
        "thesis": _text(record.get("thesis")),
        "trigger_condition": _text(record.get("trigger_condition")),
        "entry_zone_low": _float(record.get("entry_zone_low")),
        "entry_zone_high": _float(record.get("entry_zone_high")),
        "invalidation_condition": _text(record.get("invalidation_condition")),
        "stop_loss_price": _float(record.get("stop_loss_price")),
        "target_price": _float(record.get("target_price")),
        "max_position_ratio": _float(record.get("max_position_ratio") if record.get("max_position_ratio") is not None else record.get("max_position")),
        "planned_amount": _float(record.get("planned_amount")),
        "expected_risk_amount": _float(record.get("expected_risk_amount")),
        "is_allowed": is_allowed,
        "block_reason": block_reason,
        "notes": _text(record.get("notes")),
    }


def _position_action(action: Any, explicit_action: Any = None) -> str:
    value = _text(explicit_action)
    if value:
        return value
    action_text = _text(action)
    mapping = {
        "持有": "hold",
        "加仓": "add",
        "减仓": "reduce",
        "清仓": "exit",
        "止盈": "exit",
        "止损": "exit",
        "观察": "watch",
        "hold": "hold",
        "add": "add",
        "reduce": "reduce",
        "exit": "exit",
        "watch": "watch",
    }
    return mapping.get(action_text, "watch")


def _canonical_position_action_values(
    record: dict[str, Any],
    plan_id: str,
    account_id: str,
    plan_date: date,
) -> dict[str, Any]:
    action = _position_action(record.get("plan_action"), record.get("action"))
    trigger = _text(record.get("trigger_condition"))
    add_trigger = _text(record.get("add_trigger"))
    reduce_trigger = _text(record.get("reduce_trigger"))
    exit_trigger = _text(record.get("exit_trigger"))
    if trigger:
        if action == "add" and not add_trigger:
            add_trigger = trigger
        elif action == "reduce" and not reduce_trigger:
            reduce_trigger = trigger
        elif action == "exit" and not exit_trigger:
            exit_trigger = trigger
        elif not reduce_trigger:
            reduce_trigger = trigger

    return {
        "plan_id": plan_id,
        "account_id": account_id,
        "plan_date": plan_date,
        "security_code": _text(record.get("security_code")),
        "security_name": _text(record.get("security_name")),
        "current_quantity": _int(record.get("current_quantity")),
        "current_market_value": _float(record.get("current_market_value")),
        "current_position_ratio": _float(record.get("current_position_ratio")),
        "action": action,
        "action_priority": _text(record.get("action_priority")) or "medium",
        "add_trigger": add_trigger,
        "reduce_trigger": reduce_trigger,
        "exit_trigger": exit_trigger,
        "stop_loss_level": _float(record.get("stop_loss_level") if record.get("stop_loss_level") is not None else record.get("stop_loss_price")),
        "take_profit_level": _float(record.get("take_profit_level") if record.get("take_profit_level") is not None else record.get("take_profit_price")),
        "thesis_status": _text(record.get("thesis_status")) or "unknown",
        "risk_note": _text(record.get("risk_note")),
        "notes": _text(record.get("notes")),
    }


def _with_legacy_plan_aliases(plan: dict[str, Any]) -> dict[str, Any]:
    status = _text(plan.get("status")) or "draft"
    result = dict(plan)
    result["exists"] = True
    result["is_locked"] = _status_locked(status)
    result["market_environment"] = result.get("market_state") or ""
    result["market_summary"] = result.get("final_plan_summary") or ""
    result["index_view"] = result.get("index_environment") or ""
    result["themes_to_watch"] = result.get("main_themes") or ""
    result["risk_notes"] = result.get("key_risks") or ""
    result["max_total_position"] = result.get("max_position_ratio")
    result["max_single_position"] = result.get("max_single_stock_ratio")
    result["max_trades"] = result.get("max_new_trades")
    result["max_daily_loss"] = None
    result["forbidden_strategies"] = result.get("banned_strategies") or ""
    result["personal_energy"] = round((result.get("personal_state_score") or 50) / 10)
    result["personal_focus"] = round((result.get("personal_state_score") or 50) / 10)
    result["personal_emotion"] = result.get("personal_state_level") or "normal"
    result["personal_state_notes"] = result.get("human_note") or ""
    result["plan_notes"] = result.get("human_note") or ""
    return result


def ensure_pre_market_schema(con) -> None:
    con.execute(PRE_MARKET_PLAN_SCHEMA_SQL)
    con.execute(PERSONAL_STATE_CHECKIN_SCHEMA_SQL)
    con.execute(DAILY_RISK_CONTROL_SCHEMA_SQL)
    con.execute(PRE_TRADE_CANDIDATE_SCHEMA_SQL)
    con.execute(POSITION_ACTION_PLAN_SCHEMA_SQL)
    migrations = [
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS account_id VARCHAR",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS plan_date DATE",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS status VARCHAR",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS market_state VARCHAR",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS market_score INTEGER",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS risk_level VARCHAR",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS index_environment TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS current_direction TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS main_themes TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS key_risks TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS key_opportunities TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS current_position_ratio DOUBLE",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS target_position_ratio DOUBLE",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS max_position_ratio DOUBLE",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS max_single_stock_ratio DOUBLE",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS max_theme_ratio DOUBLE",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS max_new_trades INTEGER",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS max_buy_trades INTEGER",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS allowed_strategies TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS banned_strategies TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS no_trade_rules TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS personal_state_score INTEGER",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS personal_state_level VARCHAR",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS trading_permission VARCHAR",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS go_no_go VARCHAR",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS final_plan_summary TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS human_note TEXT",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS locked_at TIMESTAMP",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
        "ALTER TABLE pre_market_plans ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS plan_id VARCHAR",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS account_id VARCHAR",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS checkin_date DATE",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS sleep_hours DOUBLE",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS energy_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS focus_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS emotional_stability_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS anxiety_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS impulsiveness_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS fomo_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS revenge_trading_risk_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS time_available_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS personal_state_score INTEGER",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS personal_state_level VARCHAR",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS trading_permission VARCHAR",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS note TEXT",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
        "ALTER TABLE personal_state_checkins ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS plan_id VARCHAR",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS account_id VARCHAR",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS plan_date DATE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS current_drawdown DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS current_position_ratio DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS daily_loss_limit_pct DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS weekly_loss_limit_pct DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS max_allowed_drawdown DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS max_position_ratio DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS max_single_stock_ratio DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS max_theme_ratio DOUBLE",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS max_new_trades INTEGER",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS max_buy_trades INTEGER",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS stop_trading_condition TEXT",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS reduce_position_condition TEXT",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS force_cash_condition TEXT",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
        "ALTER TABLE daily_risk_controls ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS plan_id VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS account_id VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS plan_date DATE",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS security_code VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS security_name VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS priority VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS strategy_tag VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS sub_strategy_tag VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS theme VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS setup_type VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS trade_direction VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS information_source VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS information_reliability VARCHAR",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS thesis TEXT",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS trigger_condition TEXT",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS entry_zone_low DOUBLE",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS entry_zone_high DOUBLE",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS invalidation_condition TEXT",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS stop_loss_price DOUBLE",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS target_price DOUBLE",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS max_position_ratio DOUBLE",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS planned_amount DECIMAL(18, 2)",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS expected_risk_amount DECIMAL(18, 2)",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS is_allowed BOOLEAN",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS block_reason TEXT",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS notes TEXT",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
        "ALTER TABLE pre_trade_candidates ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS plan_id VARCHAR",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS account_id VARCHAR",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS plan_date DATE",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS security_code VARCHAR",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS security_name VARCHAR",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS current_quantity INTEGER",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS current_market_value DECIMAL(18, 2)",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS current_position_ratio DOUBLE",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS action VARCHAR",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS action_priority VARCHAR",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS add_trigger TEXT",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS reduce_trigger TEXT",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS exit_trigger TEXT",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS stop_loss_level DOUBLE",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS take_profit_level DOUBLE",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS thesis_status VARCHAR",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS risk_note TEXT",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS notes TEXT",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
        "ALTER TABLE position_action_plans ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    ]
    for statement in migrations:
        con.execute(statement)
    con.execute("UPDATE pre_market_plans SET account_id = COALESCE(account_id, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE pre_market_plans SET status = COALESCE(status, 'draft') WHERE status IS NULL")
    con.execute("UPDATE pre_market_plans SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE pre_market_plans SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE personal_state_checkins SET account_id = COALESCE(account_id, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE personal_state_checkins SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE personal_state_checkins SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE daily_risk_controls SET account_id = COALESCE(account_id, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE daily_risk_controls SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE daily_risk_controls SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE pre_trade_candidates SET account_id = COALESCE(account_id, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE pre_trade_candidates SET information_reliability = COALESCE(information_reliability, 'unknown') WHERE information_reliability IS NULL")
    con.execute("UPDATE pre_trade_candidates SET is_allowed = COALESCE(is_allowed, TRUE) WHERE is_allowed IS NULL")
    con.execute("UPDATE pre_trade_candidates SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE pre_trade_candidates SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE position_action_plans SET account_id = COALESCE(account_id, '默认账户') WHERE account_id IS NULL")
    con.execute("UPDATE position_action_plans SET action = COALESCE(action, 'watch') WHERE action IS NULL")
    con.execute("UPDATE position_action_plans SET action_priority = COALESCE(action_priority, 'medium') WHERE action_priority IS NULL")
    con.execute("UPDATE position_action_plans SET thesis_status = COALESCE(thesis_status, 'unknown') WHERE thesis_status IS NULL")
    con.execute("UPDATE position_action_plans SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE position_action_plans SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_pre_market_plans_account_date
        ON pre_market_plans(account_id, plan_date)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_personal_state_checkins_plan
        ON personal_state_checkins(plan_id)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_personal_state_checkins_account_date
        ON personal_state_checkins(account_id, checkin_date)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_daily_risk_controls_plan
        ON daily_risk_controls(plan_id)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_daily_risk_controls_account_date
        ON daily_risk_controls(account_id, plan_date)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_pre_trade_candidates_plan
        ON pre_trade_candidates(plan_id)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_pre_trade_candidates_account_date
        ON pre_trade_candidates(account_id, plan_date)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_position_action_plans_plan
        ON position_action_plans(plan_id)
        """
    )
    con.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_position_action_plans_account_date
        ON position_action_plans(account_id, plan_date)
        """
    )


def list_accounts(con) -> list[str]:
    ensure_pre_market_schema(con)
    accounts: set[str] = set()
    for table_name in ["daily_nav", "holding_snapshots", "account_snapshots", "trades", "pre_market_plans"]:
        columns = _table_columns(con, table_name)
        if not columns:
            continue
        candidates = [column for column in ["account_id", "broker"] if column in columns]
        if not candidates:
            continue
        expressions = " UNION ".join([f"SELECT {column} AS account_id FROM {table_name}" for column in candidates])
        try:
            df = con.execute(expressions).df()
        except Exception:
            continue
        if "account_id" not in df.columns:
            continue
        accounts.update(_text(value) for value in df["account_id"].tolist() if _text(value))
    return sorted(accounts) or [DEFAULT_ACCOUNT]


def _fetch_plan(con, plan_date: date, account_id: str) -> dict[str, Any] | None:
    ensure_pre_market_schema(con)
    df = con.execute(
        """
        SELECT *
        FROM pre_market_plans
        WHERE plan_date = ? AND COALESCE(account_id, '默认账户') = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [_as_date(plan_date), _account(account_id)],
    ).df()
    if df.empty:
        return None
    return _with_legacy_plan_aliases(_row_dict(df.iloc[0].to_dict()))


def _fetch_personal_state_checkin(
    con,
    plan_id: str | None = None,
    account_id: str = DEFAULT_ACCOUNT,
    checkin_date: date | None = None,
) -> dict[str, Any] | None:
    if plan_id:
        df = con.execute(
            """
            SELECT *
            FROM personal_state_checkins
            WHERE plan_id = ?
            ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
            LIMIT 1
            """,
            [plan_id],
        ).df()
    elif checkin_date is not None:
        df = con.execute(
            """
            SELECT *
            FROM personal_state_checkins
            WHERE COALESCE(account_id, '默认账户') = ? AND checkin_date = ?
            ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
            LIMIT 1
            """,
            [_account(account_id), _as_date(checkin_date)],
        ).df()
    else:
        return None
    if df.empty:
        return None
    return _row_dict(df.iloc[0].to_dict())


def _fetch_daily_risk_control(
    con,
    plan_id: str | None = None,
    account_id: str = DEFAULT_ACCOUNT,
    plan_date: date | None = None,
) -> dict[str, Any] | None:
    if plan_id:
        df = con.execute(
            """
            SELECT *
            FROM daily_risk_controls
            WHERE plan_id = ?
            ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
            LIMIT 1
            """,
            [plan_id],
        ).df()
    elif plan_date is not None:
        df = con.execute(
            """
            SELECT *
            FROM daily_risk_controls
            WHERE COALESCE(account_id, '默认账户') = ? AND plan_date = ?
            ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
            LIMIT 1
            """,
            [_account(account_id), _as_date(plan_date)],
        ).df()
    else:
        return None
    if df.empty:
        return None
    return _row_dict(df.iloc[0].to_dict())


def _apply_personal_checkin_aliases(plan: dict[str, Any], checkin: dict[str, Any] | None) -> dict[str, Any]:
    if not checkin:
        plan["personal_checkin"] = None
        return plan
    result = dict(plan)
    result["personal_checkin"] = checkin
    if checkin.get("personal_state_score") is not None:
        result["personal_state_score"] = checkin.get("personal_state_score")
    if checkin.get("personal_state_level"):
        result["personal_state_level"] = checkin.get("personal_state_level")
        result["personal_emotion"] = checkin.get("personal_state_level")
    if checkin.get("trading_permission"):
        result["trading_permission"] = checkin.get("trading_permission")
    if checkin.get("energy_score") is not None:
        result["personal_energy"] = round(float(checkin["energy_score"]) / 10)
    if checkin.get("focus_score") is not None:
        result["personal_focus"] = round(float(checkin["focus_score"]) / 10)
    if checkin.get("note"):
        result["personal_state_notes"] = checkin.get("note")
    return result


def _apply_risk_control_aliases(plan: dict[str, Any], risk_control: dict[str, Any] | None) -> dict[str, Any]:
    if not risk_control:
        plan["daily_risk_control"] = None
        return plan
    result = dict(plan)
    result["daily_risk_control"] = risk_control
    for field in [
        "current_position_ratio",
        "max_position_ratio",
        "max_single_stock_ratio",
        "max_theme_ratio",
        "max_new_trades",
        "max_buy_trades",
    ]:
        if risk_control.get(field) is not None:
            result[field] = risk_control[field]
    result["max_total_position"] = result.get("max_position_ratio")
    result["max_single_position"] = result.get("max_single_stock_ratio")
    result["max_trades"] = result.get("max_new_trades")
    if risk_control.get("daily_loss_limit_pct") is not None:
        result["max_daily_loss"] = risk_control["daily_loss_limit_pct"]
    return result


def get_premarket_plan(con, plan_date: date, account_id: str = DEFAULT_ACCOUNT) -> dict[str, Any]:
    plan_date = _as_date(plan_date)
    account_id = _account(account_id)
    defaults: dict[str, Any] = {
        "plan_id": None,
        "plan_date": plan_date,
        "account_id": account_id,
        "exists": False,
        "status": "draft",
        "market_state": "",
        "market_score": None,
        "risk_level": "yellow",
        "index_environment": "",
        "current_direction": "",
        "main_themes": "",
        "key_risks": "",
        "key_opportunities": "",
        "current_position_ratio": None,
        "target_position_ratio": 0.6,
        "max_position_ratio": 0.6,
        "max_single_stock_ratio": 0.1,
        "max_theme_ratio": None,
        "max_new_trades": 3,
        "max_buy_trades": 3,
        "banned_strategies": "",
        "no_trade_rules": "",
        "personal_state_score": 50,
        "personal_state_level": "normal",
        "trading_permission": "reduced",
        "go_no_go": "cautious",
        "final_plan_summary": "",
        "human_note": "",
        "market_environment": "",
        "market_summary": "",
        "index_view": "",
        "themes_to_watch": "",
        "risk_notes": "",
        "max_total_position": 0.6,
        "max_single_position": 0.1,
        "max_trades": 3,
        "max_daily_loss": 0.02,
        "allowed_strategies": "",
        "forbidden_strategies": "",
        "personal_energy": 5,
        "personal_focus": 5,
        "personal_emotion": "冷静",
        "personal_state_notes": "",
        "plan_notes": "",
        "is_locked": False,
        "locked_at": None,
    }
    existing = _fetch_plan(con, plan_date, account_id)
    if not existing:
        return defaults
    defaults.update(existing)
    defaults["exists"] = True
    defaults["is_locked"] = bool(defaults.get("is_locked"))
    checkin = _fetch_personal_state_checkin(con, plan_id=defaults.get("plan_id"), account_id=account_id, checkin_date=plan_date)
    risk_control = _fetch_daily_risk_control(con, plan_id=defaults.get("plan_id"), account_id=account_id, plan_date=plan_date)
    defaults = _apply_personal_checkin_aliases(defaults, checkin)
    return _apply_risk_control_aliases(defaults, risk_control)


def load_personal_state_checkin(
    con,
    plan_id: str | None = None,
    account_id: str = DEFAULT_ACCOUNT,
    checkin_date: date | None = None,
) -> dict[str, Any]:
    ensure_pre_market_schema(con)
    checkin = _fetch_personal_state_checkin(plan_id=plan_id, account_id=account_id, checkin_date=checkin_date, con=con)
    defaults = {column: None for column in PERSONAL_STATE_CHECKIN_COLUMNS}
    defaults["account_id"] = _account(account_id)
    defaults["checkin_date"] = _as_date(checkin_date) if checkin_date else None
    defaults["exists"] = False
    if not checkin:
        return defaults
    defaults.update(checkin)
    defaults["exists"] = True
    return defaults


def load_daily_risk_control(
    con,
    plan_id: str | None = None,
    account_id: str = DEFAULT_ACCOUNT,
    plan_date: date | None = None,
) -> dict[str, Any]:
    ensure_pre_market_schema(con)
    risk_control = _fetch_daily_risk_control(con=con, plan_id=plan_id, account_id=account_id, plan_date=plan_date)
    defaults = {column: None for column in DAILY_RISK_CONTROL_COLUMNS}
    defaults["account_id"] = _account(account_id)
    defaults["plan_date"] = _as_date(plan_date) if plan_date else None
    defaults["exists"] = False
    if not risk_control:
        return defaults
    defaults.update(risk_control)
    defaults["exists"] = True
    return defaults


def latest_nav(con, account_id: str = DEFAULT_ACCOUNT) -> dict[str, Any] | None:
    nav = get_latest_nav_snapshot(con, account_id)
    if not nav.get("nav_date"):
        return None
    return nav


def latest_holding_template(con, account_id: str = DEFAULT_ACCOUNT) -> pd.DataFrame:
    try:
        holdings = get_latest_holdings(con, account_id)
        if holdings.empty:
            return _empty_frame(HOLDING_PLAN_COLUMNS)

        def column(*names: str, default: Any = None) -> Any:
            for name in names:
                if name in holdings.columns:
                    return holdings[name]
            return default

        df = pd.DataFrame()
        df["security_code"] = column("security_code", default="")
        df["security_name"] = column("security_name", default="")
        df["source_snapshot_date"] = column("snapshot_date", "source_snapshot_date", default=None)
        df["current_quantity"] = column("quantity", "current_quantity", default=None)
        df["current_market_value"] = column("market_value", "current_market_value", default=None)

        position_ratio = column("current_position_ratio", "position_ratio", default=None)
        nav = latest_nav(con, account_id)
        total_assets = _float(nav.get("total_assets")) if nav else None
        if position_ratio is None and total_assets:
            market_value = pd.to_numeric(df["current_market_value"], errors="coerce").fillna(0)
            position_ratio = market_value / total_assets
        df["current_position_ratio"] = position_ratio

        df["plan_action"] = ""
        df["trigger_condition"] = ""
        df["stop_loss_price"] = None
        df["take_profit_price"] = None
        df["notes"] = ""
        return df[HOLDING_PLAN_COLUMNS]
    except Exception:
        return _empty_frame(HOLDING_PLAN_COLUMNS)


def load_premarket_candidates(con, plan_id: str | None) -> pd.DataFrame:
    if not plan_id:
        return _empty_frame(CANDIDATE_COLUMNS)
    ensure_pre_market_schema(con)
    df = con.execute(
        """
        SELECT
            security_code,
            security_name,
            theme,
            strategy_tag AS strategy,
            setup_type AS planned_action,
            trigger_condition,
            invalidation_condition,
            max_position_ratio AS max_position,
            notes
        FROM pre_trade_candidates
        WHERE plan_id = ?
        ORDER BY
            CASE priority WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'C' THEN 3 ELSE 4 END,
            created_at,
            security_code
        """,
        [plan_id],
    ).df()
    return df if not df.empty else _empty_frame(CANDIDATE_COLUMNS)


def load_pre_trade_candidates(con, plan_id: str | None = None, account_id: str = DEFAULT_ACCOUNT, plan_date: date | None = None) -> pd.DataFrame:
    ensure_pre_market_schema(con)
    if plan_id:
        df = con.execute(
            """
            SELECT *
            FROM pre_trade_candidates
            WHERE plan_id = ?
            ORDER BY CASE priority WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'C' THEN 3 ELSE 4 END, created_at, security_code
            """,
            [plan_id],
        ).df()
    elif plan_date is not None:
        df = con.execute(
            """
            SELECT *
            FROM pre_trade_candidates
            WHERE COALESCE(account_id, '默认账户') = ? AND plan_date = ?
            ORDER BY CASE priority WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'C' THEN 3 ELSE 4 END, created_at, security_code
            """,
            [_account(account_id), _as_date(plan_date)],
        ).df()
    else:
        return _empty_frame(PRE_TRADE_CANDIDATE_COLUMNS)
    return df if not df.empty else _empty_frame(PRE_TRADE_CANDIDATE_COLUMNS)


def load_premarket_holding_plans(con, plan_id: str | None) -> pd.DataFrame:
    if not plan_id:
        return _empty_frame(HOLDING_PLAN_COLUMNS)
    ensure_pre_market_schema(con)
    df = con.execute(
        """
        SELECT
            security_code,
            security_name,
            CAST(NULL AS DATE) AS source_snapshot_date,
            current_quantity,
            current_market_value,
            current_position_ratio,
            CASE action
                WHEN 'hold' THEN '持有'
                WHEN 'add' THEN '加仓'
                WHEN 'reduce' THEN '减仓'
                WHEN 'exit' THEN '清仓'
                WHEN 'watch' THEN '观察'
                ELSE action
            END AS plan_action,
            COALESCE(add_trigger, reduce_trigger, exit_trigger, '') AS trigger_condition,
            stop_loss_level AS stop_loss_price,
            take_profit_level AS take_profit_price,
            notes
        FROM position_action_plans
        WHERE plan_id = ?
        ORDER BY CASE action_priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END, created_at, security_code
        """,
        [plan_id],
    ).df()
    return df if not df.empty else _empty_frame(HOLDING_PLAN_COLUMNS)


def load_position_action_plans(con, plan_id: str | None = None, account_id: str = DEFAULT_ACCOUNT, plan_date: date | None = None) -> pd.DataFrame:
    ensure_pre_market_schema(con)
    if plan_id:
        df = con.execute(
            """
            SELECT *
            FROM position_action_plans
            WHERE plan_id = ?
            ORDER BY CASE action_priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END, created_at, security_code
            """,
            [plan_id],
        ).df()
    elif plan_date is not None:
        df = con.execute(
            """
            SELECT *
            FROM position_action_plans
            WHERE COALESCE(account_id, '默认账户') = ? AND plan_date = ?
            ORDER BY CASE action_priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END, created_at, security_code
            """,
            [_account(account_id), _as_date(plan_date)],
        ).df()
    else:
        return _empty_frame(POSITION_ACTION_PLAN_COLUMNS)
    return df if not df.empty else _empty_frame(POSITION_ACTION_PLAN_COLUMNS)


def _has_text(value: Any) -> bool:
    return bool(_text(value))


def _line_count(value: Any) -> int:
    return len([line for line in _text(value).splitlines() if line.strip()])


def _score_plan_completeness(plan: dict[str, Any], candidates: pd.DataFrame, holding_plans: pd.DataFrame) -> int:
    score = 0
    score += 6 if _has_text(plan.get("market_environment")) else 0
    score += 6 if _has_text(plan.get("market_summary")) else 0
    score += 5 if _has_text(plan.get("index_view")) else 0
    score += 5 if _has_text(plan.get("themes_to_watch")) else 0
    score += 5 if _has_text(plan.get("risk_level")) else 0
    score += 5 if _float(plan.get("max_total_position")) is not None else 0
    score += 4 if _float(plan.get("max_single_position")) is not None else 0
    score += 4 if _int(plan.get("max_trades")) is not None else 0
    score += 5 if _line_count(plan.get("allowed_strategies")) > 0 else 0
    score += 5 if _line_count(plan.get("forbidden_strategies")) > 0 else 0
    score += 5 if not candidates.empty else 0
    score += 5 if not holding_plans.empty else 0
    return min(score, 60)


def _score_risk_control(plan: dict[str, Any]) -> int:
    score = 0
    risk_level = _canonical_risk_level(plan.get("risk_level"))
    max_total = _float(plan.get("max_total_position"))
    max_single = _float(plan.get("max_single_position"))
    max_loss = _float(plan.get("max_daily_loss"))
    max_trades = _int(plan.get("max_trades"))

    if max_total is not None:
        score += 8 if max_total <= 0.6 else 4 if max_total <= 0.8 else 1
    if max_single is not None:
        score += 7 if max_single <= 0.15 else 4 if max_single <= 0.25 else 1
    if max_loss is not None:
        score += 6 if max_loss <= 0.02 else 3 if max_loss <= 0.04 else 1
    if max_trades is not None:
        score += 5 if max_trades <= 3 else 3 if max_trades <= 5 else 1
    if _has_text(plan.get("forbidden_strategies")):
        score += 4

    if risk_level in {"red", "black"} and max_total is not None and max_total > 0.5:
        score -= 5
    if risk_level == "green" and max_total is not None and max_total < 0.2:
        score -= 2
    return max(0, min(score, 30))


def _score_personal_state(plan: dict[str, Any]) -> int:
    energy = _int(plan.get("personal_energy"))
    focus = _int(plan.get("personal_focus"))
    emotion = _text(plan.get("personal_emotion"))
    values = [value for value in [energy, focus] if value is not None]
    if not values:
        score = 4
    else:
        score = round(sum(values) / len(values))
    if emotion in {"冲动", "兴奋", "焦虑", "疲惫"}:
        score -= 2
    elif emotion == "冷静":
        score += 1
    return max(0, min(int(score), 10))


def _grade(score: int) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    return "D"


def score_pre_market_plan(
    plan: dict[str, Any],
    candidates: pd.DataFrame | None = None,
    holding_plans: pd.DataFrame | None = None,
) -> dict[str, Any]:
    candidates = candidates if candidates is not None else _empty_frame(CANDIDATE_COLUMNS)
    holding_plans = holding_plans if holding_plans is not None else _empty_frame(HOLDING_PLAN_COLUMNS)
    completeness = _score_plan_completeness(plan, candidates, holding_plans)
    risk_control = _score_risk_control(plan)
    personal_state = _score_personal_state(plan)
    lock_bonus = 5 if plan.get("is_locked") else 0
    total = min(100, completeness + risk_control + personal_state + lock_bonus)
    return {
        "total_score": int(total),
        "grade": _grade(int(total)),
        "completeness_score": int(completeness),
        "risk_control_score": int(risk_control),
        "personal_state_score": int(personal_state),
        "lock_bonus": int(lock_bonus),
    }


def recommend_pre_market_actions(
    plan: dict[str, Any],
    candidates: pd.DataFrame | None = None,
    holding_plans: pd.DataFrame | None = None,
) -> list[str]:
    candidates = candidates if candidates is not None else _empty_frame(CANDIDATE_COLUMNS)
    holding_plans = holding_plans if holding_plans is not None else _empty_frame(HOLDING_PLAN_COLUMNS)
    recommendations: list[str] = []

    if not _has_text(plan.get("market_summary")):
        recommendations.append("补充盘前结论，明确今天是进攻、防守还是观察。")
    if not _has_text(plan.get("allowed_strategies")):
        recommendations.append("写清今日允许策略，避免盘中临时扩大交易范围。")
    if not _has_text(plan.get("forbidden_strategies")):
        recommendations.append("写清今日禁止策略，特别是容易冲动执行的场景。")
    if candidates.empty:
        recommendations.append("候选交易池为空，盘中应默认不做临时新增标的。")
    if holding_plans.empty:
        recommendations.append("当前持仓处理计划为空，建议至少为已有持仓写明持有、减仓或止损条件。")

    risk_level = _canonical_risk_level(plan.get("risk_level"))
    max_total = _float(plan.get("max_total_position"))
    max_single = _float(plan.get("max_single_position"))
    max_loss = _float(plan.get("max_daily_loss"))
    max_trades = _int(plan.get("max_trades"))
    energy = _int(plan.get("personal_energy"))
    focus = _int(plan.get("personal_focus"))
    emotion = _text(plan.get("personal_emotion"))

    if risk_level in {"red", "black"} and max_total is not None and max_total > 0.5:
        recommendations.append("风险等级偏高时，建议把最大总仓位压到 50% 以下。")
    if max_single is not None and max_single > 0.2:
        recommendations.append("单票仓位授权偏高，建议确认是否需要降到 20% 以下。")
    if max_loss is not None and max_loss > 0.03:
        recommendations.append("日内最大亏损授权偏宽，建议确认是否符合当前账户回撤承受力。")
    if max_trades is not None and max_trades > 5:
        recommendations.append("最大交易次数偏多，建议减少盘中决策噪音。")
    if (energy is not None and energy <= 4) or (focus is not None and focus <= 4):
        recommendations.append("个人精力或专注偏低，建议降低交易次数和仓位授权。")
    if emotion in {"冲动", "兴奋", "焦虑", "疲惫"}:
        recommendations.append(f"当前情绪为{emotion}，建议只执行触发条件最清晰的计划内交易。")

    if not recommendations:
        recommendations.append("计划结构完整，盘中重点执行已锁定的策略、仓位和触发条件。")
    return recommendations


def evaluate_pre_market_plan(con, plan_date: date, account_id: str = DEFAULT_ACCOUNT) -> dict[str, Any]:
    plan = get_premarket_plan(con, plan_date, account_id)
    candidates = load_premarket_candidates(con, plan.get("plan_id"))
    holding_plans = load_premarket_holding_plans(con, plan.get("plan_id"))
    score = score_pre_market_plan(plan, candidates, holding_plans)
    recommendations = recommend_pre_market_actions(plan, candidates, holding_plans)
    return {
        "score": score,
        "recommendations": recommendations,
        "plan": plan,
        "candidates": candidates,
        "holding_plans": holding_plans,
    }


def _normalize_plan_field(field: str, value: Any) -> Any:
    if field in TEXT_PLAN_FIELDS:
        return _text(value)
    if field in FLOAT_PLAN_FIELDS:
        return _float(value)
    if field in INT_PLAN_FIELDS:
        return _int(value)
    return _none_if_blank(value)


def _meaningful_candidate(row: dict[str, Any]) -> bool:
    return any(_none_if_blank(row.get(column)) is not None for column in CANDIDATE_COLUMNS)


def _meaningful_holding_plan(row: dict[str, Any]) -> bool:
    return any(_none_if_blank(row.get(column)) is not None for column in HOLDING_PLAN_COLUMNS)


def _insert_candidates(
    con,
    plan_id: str,
    account_id: str,
    plan_date: date,
    records: list[dict[str, Any]] | None,
) -> None:
    con.execute("DELETE FROM pre_trade_candidates WHERE plan_id = ?", [plan_id])
    for record in records or []:
        normalized = _canonical_candidate_values(record, plan_id, account_id, plan_date)
        if not _meaningful_candidate(normalized):
            continue
        columns = ["candidate_id"] + PRE_TRADE_CANDIDATE_WRITE_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        con.execute(
            f"""
            INSERT INTO pre_trade_candidates ({", ".join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, current_timestamp, current_timestamp)
            """,
            [str(uuid.uuid4())] + [normalized[field] for field in PRE_TRADE_CANDIDATE_WRITE_COLUMNS],
        )


def _insert_holding_plans(
    con,
    plan_id: str,
    account_id: str,
    plan_date: date,
    records: list[dict[str, Any]] | None,
) -> None:
    con.execute("DELETE FROM position_action_plans WHERE plan_id = ?", [plan_id])
    for record in records or []:
        normalized = _canonical_position_action_values(record, plan_id, account_id, plan_date)
        if not _meaningful_holding_plan(normalized):
            continue
        columns = ["action_plan_id"] + POSITION_ACTION_PLAN_WRITE_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        con.execute(
            f"""
            INSERT INTO position_action_plans ({", ".join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, current_timestamp, current_timestamp)
            """,
            [str(uuid.uuid4())] + [normalized[field] for field in POSITION_ACTION_PLAN_WRITE_COLUMNS],
        )


def _upsert_personal_state_checkin(
    con,
    plan_id: str,
    account_id: str,
    checkin_date: date,
    fields: dict[str, Any],
    plan_values: dict[str, Any],
) -> str:
    values = _canonical_checkin_values(fields, plan_id, account_id, checkin_date, plan_values)
    existing = con.execute(
        """
        SELECT checkin_id
        FROM personal_state_checkins
        WHERE plan_id = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [plan_id],
    ).fetchone()
    if existing:
        checkin_id = str(existing[0])
        assignments = ", ".join([f"{field} = ?" for field in PERSONAL_STATE_CHECKIN_WRITE_COLUMNS])
        con.execute(
            f"""
            UPDATE personal_state_checkins
            SET {assignments}, updated_at = current_timestamp
            WHERE checkin_id = ?
            """,
            [values[field] for field in PERSONAL_STATE_CHECKIN_WRITE_COLUMNS] + [checkin_id],
        )
        return checkin_id

    checkin_id = str(uuid.uuid4())
    columns = ["checkin_id"] + PERSONAL_STATE_CHECKIN_WRITE_COLUMNS
    placeholders = ", ".join(["?"] * len(columns))
    con.execute(
        f"""
        INSERT INTO personal_state_checkins ({", ".join(columns)}, created_at, updated_at)
        VALUES ({placeholders}, current_timestamp, current_timestamp)
        """,
        [checkin_id] + [values[field] for field in PERSONAL_STATE_CHECKIN_WRITE_COLUMNS],
    )
    return checkin_id


def _upsert_daily_risk_control(
    con,
    plan_id: str,
    account_id: str,
    plan_date: date,
    fields: dict[str, Any],
    plan_values: dict[str, Any],
    nav: dict[str, Any] | None = None,
) -> str:
    values = _canonical_risk_control_values(fields, plan_id, account_id, plan_date, plan_values, nav)
    existing = con.execute(
        """
        SELECT risk_control_id
        FROM daily_risk_controls
        WHERE plan_id = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [plan_id],
    ).fetchone()
    if existing:
        risk_control_id = str(existing[0])
        assignments = ", ".join([f"{field} = ?" for field in DAILY_RISK_CONTROL_WRITE_COLUMNS])
        con.execute(
            f"""
            UPDATE daily_risk_controls
            SET {assignments}, updated_at = current_timestamp
            WHERE risk_control_id = ?
            """,
            [values[field] for field in DAILY_RISK_CONTROL_WRITE_COLUMNS] + [risk_control_id],
        )
        return risk_control_id

    risk_control_id = str(uuid.uuid4())
    columns = ["risk_control_id"] + DAILY_RISK_CONTROL_WRITE_COLUMNS
    placeholders = ", ".join(["?"] * len(columns))
    con.execute(
        f"""
        INSERT INTO daily_risk_controls ({", ".join(columns)}, created_at, updated_at)
        VALUES ({placeholders}, current_timestamp, current_timestamp)
        """,
        [risk_control_id] + [values[field] for field in DAILY_RISK_CONTROL_WRITE_COLUMNS],
    )
    return risk_control_id


def save_premarket_plan(
    con,
    plan_date: date,
    account_id: str,
    fields: dict[str, Any],
    candidates: list[dict[str, Any]] | None = None,
    holding_plans: list[dict[str, Any]] | None = None,
) -> str:
    ensure_pre_market_schema(con)
    plan_date = _as_date(plan_date)
    account_id = _account(account_id)
    existing = _fetch_plan(con, plan_date, account_id)
    if existing and _status_locked(existing.get("status")):
        raise ValueError("盘前计划已锁定，不能继续修改。")

    plan_id = str(existing["plan_id"]) if existing else str(uuid.uuid4())
    nav = latest_nav(con, account_id)
    current_position_ratio = _float(nav.get("position_ratio")) if nav else None
    values = _canonical_plan_values(fields, plan_date, account_id, current_position_ratio)
    values["status"] = "draft"

    try:
        con.execute("BEGIN TRANSACTION")
        if existing:
            assignments = ", ".join([f"{field} = ?" for field in PRE_MARKET_WRITE_COLUMNS])
            con.execute(
                f"""
                UPDATE pre_market_plans
                SET {assignments}, locked_at = NULL, updated_at = current_timestamp
                WHERE plan_id = ?
                """,
                [values[field] for field in PRE_MARKET_WRITE_COLUMNS] + [plan_id],
            )
        else:
            columns = ["plan_id", "plan_date", "account_id"] + PRE_MARKET_WRITE_COLUMNS
            placeholders = ", ".join(["?"] * len(columns))
            con.execute(
                f"""
                INSERT INTO pre_market_plans ({", ".join(columns)}, created_at, updated_at)
                VALUES ({placeholders}, current_timestamp, current_timestamp)
                """,
                [plan_id, plan_date, account_id] + [values[field] for field in PRE_MARKET_WRITE_COLUMNS],
            )
        _insert_candidates(con, plan_id, account_id, plan_date, candidates)
        _insert_holding_plans(con, plan_id, account_id, plan_date, holding_plans)
        _upsert_personal_state_checkin(con, plan_id, account_id, plan_date, fields, values)
        _upsert_daily_risk_control(con, plan_id, account_id, plan_date, fields, values, nav)
        con.execute("COMMIT")
    except Exception:
        try:
            con.execute("ROLLBACK")
        except Exception:
            pass
        raise
    return plan_id


def lock_premarket_plan(con, plan_date: date, account_id: str) -> str:
    ensure_pre_market_schema(con)
    existing = _fetch_plan(con, _as_date(plan_date), _account(account_id))
    if not existing:
        raise ValueError("请先保存盘前计划，再锁定。")
    plan_id = str(existing["plan_id"])
    if _status_locked(existing.get("status")):
        return plan_id
    con.execute(
        """
        UPDATE pre_market_plans
        SET status = 'locked', locked_at = current_timestamp, updated_at = current_timestamp
        WHERE plan_id = ?
        """,
        [plan_id],
    )
    return plan_id


def _fmt_date(value: Any) -> str:
    value = _none_if_blank(value)
    if value is None:
        return "-"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:16]


def _fmt_money(value: Any) -> str:
    value = _float(value)
    return "-" if value is None else f"{value:,.2f}"


def _fmt_pct(value: Any) -> str:
    value = _float(value)
    return "-" if value is None else f"{value:.1%}"


def _fmt_num(value: Any, digits: int = 2) -> str:
    value = _float(value)
    return "-" if value is None else f"{value:,.{digits}f}"


def _dash(value: Any) -> str:
    text = _text(value)
    return text if text else "-"


def _md_escape(value: Any) -> str:
    return _dash(value).replace("|", "\\|").replace("\n", "<br>")


def _bullets(text: str) -> list[str]:
    lines = [_text(line) for line in _text(text).splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return ["- 未填写"]
    return [f"- {line}" for line in lines]


def _md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    if not rows:
        return ["- 未填写"]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_md_escape(value) for value in row) + " |")
    return lines


def _safe_nav_snapshot() -> dict[str, Any]:
    return {
        "nav_date": None,
        "total_assets": 0.0,
        "cash": 0.0,
        "stock_market_value": 0.0,
        "position_ratio": 0.0,
        "unit_nav": None,
        "daily_return": None,
        "cumulative_return": None,
        "current_drawdown": None,
        "max_drawdown": None,
    }


def _table_columns(con, table_name: str) -> set[str]:
    return db_table_columns(con, table_name)


def _normalize_public_account(account_id: Any = "default") -> str:
    account = _text(account_id)
    return account or "default"


def _load_plan_by_id(con, plan_id: str) -> dict[str, Any] | None:
    ensure_pre_market_schema(con)
    df = con.execute("SELECT * FROM pre_market_plans WHERE plan_id = ? LIMIT 1", [plan_id]).df()
    if df.empty:
        return None
    return _row_dict(df.iloc[0].to_dict())


def _plan_context(con, plan_id: str) -> dict[str, Any]:
    plan = _load_plan_by_id(con, plan_id)
    if not plan:
        raise ValueError(f"盘前计划不存在: {plan_id}")
    return plan


def _non_empty_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df is None or df.empty:
        return []
    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        clean = {key: _none_if_blank(value) for key, value in row.items()}
        if any(value is not None for value in clean.values()):
            records.append(clean)
    return records


def get_latest_nav_snapshot(con, account_id: str = "default") -> dict:
    default = _safe_nav_snapshot()
    try:
        columns = _table_columns(con, "daily_nav")
        if not columns:
            return default
        sql = "SELECT * FROM daily_nav"
        params: list[Any] = []
        if "account_id" in columns:
            sql += " WHERE account_id = ?"
            params.append(_normalize_public_account(account_id))
        sql += " ORDER BY nav_date DESC NULLS LAST LIMIT 1"
        df = con.execute(sql, params).df()
        if df.empty and "account_id" in columns:
            df = con.execute("SELECT * FROM daily_nav ORDER BY nav_date DESC NULLS LAST LIMIT 1").df()
        if df.empty:
            return default
        row = _row_dict(df.iloc[0].to_dict())
        result = dict(default)
        for key in result:
            if key in row and row[key] is not None:
                result[key] = row[key]
        for key in ["total_assets", "cash", "stock_market_value", "position_ratio"]:
            result[key] = float(result[key] or 0.0)
        return result
    except Exception:
        return default


def get_latest_holdings(con, account_id: str = "default") -> pd.DataFrame:
    try:
        columns = _table_columns(con, "holding_snapshots")
        if not columns:
            return pd.DataFrame()
        where_parts: list[str] = []
        params: list[Any] = []
        account_filtered = False
        if "account_id" in columns:
            where_parts.append("account_id = ?")
            params.append(_normalize_public_account(account_id))
            account_filtered = True
        if "snapshot_date" in columns:
            snapshot_sql = "SELECT MAX(snapshot_date) FROM holding_snapshots"
            snapshot_params: list[Any] = []
            if account_filtered:
                snapshot_sql += " WHERE account_id = ?"
                snapshot_params.append(_normalize_public_account(account_id))
            snapshot = con.execute(snapshot_sql, snapshot_params).fetchone()
            if (not snapshot or snapshot[0] is None) and account_filtered:
                snapshot = con.execute("SELECT MAX(snapshot_date) FROM holding_snapshots").fetchone()
                where_parts = []
                params = []
            if not snapshot or snapshot[0] is None:
                return pd.DataFrame()
            where_parts.append("snapshot_date = ?")
            params.append(snapshot[0])
        elif account_filtered:
            probe = con.execute("SELECT COUNT(*) FROM holding_snapshots WHERE account_id = ?", params).fetchone()
            if not probe or not probe[0]:
                where_parts = []
                params = []
        sql = "SELECT * FROM holding_snapshots"
        if where_parts:
            sql += " WHERE " + " AND ".join(where_parts)
        order_cols = []
        if "market_value" in columns:
            order_cols.append("market_value DESC NULLS LAST")
        elif "current_market_value" in columns:
            order_cols.append("current_market_value DESC NULLS LAST")
        if "security_code" in columns:
            order_cols.append("security_code")
        if order_cols:
            sql += " ORDER BY " + ", ".join(order_cols)
        return con.execute(sql, params).df()
    except Exception:
        return pd.DataFrame()


def _score_input(data: dict, key: str) -> float:
    value = _float(data.get(key))
    return max(0.0, min(value if value is not None else 0.0, 100.0))


def compute_personal_state_score(data: dict) -> dict:
    sleep_hours = _float(data.get("sleep_hours")) or 0.0
    sleep_score = min(max(sleep_hours / 8 * 100, 0), 100)
    score = round(
        0.15 * sleep_score
        + 0.15 * _score_input(data, "energy_score")
        + 0.15 * _score_input(data, "focus_score")
        + 0.15 * _score_input(data, "emotional_stability_score")
        + 0.10 * _score_input(data, "time_available_score")
        + 0.10 * (100 - _score_input(data, "anxiety_score"))
        + 0.10 * (100 - _score_input(data, "impulsiveness_score"))
        + 0.05 * (100 - _score_input(data, "fomo_score"))
        + 0.05 * (100 - _score_input(data, "revenge_trading_risk_score"))
    )
    if score >= 80:
        level, permission = "good", "full"
    elif score >= 60:
        level, permission = "normal", "reduced"
    elif score >= 40:
        level, permission = "tired", "no_new_buy"
    elif score >= 20:
        level, permission = "unstable", "sell_only"
    else:
        level, permission = "no_trade", "no_trade"
    return {"score": int(score), "level": level, "trading_permission": permission}


def _personal_result_from_score(score: int) -> dict:
    score = max(0, min(int(score), 100))
    if score >= 80:
        level, permission = "good", "full"
    elif score >= 60:
        level, permission = "normal", "reduced"
    elif score >= 40:
        level, permission = "tired", "no_new_buy"
    elif score >= 20:
        level, permission = "unstable", "sell_only"
    else:
        level, permission = "no_trade", "no_trade"
    return {"score": score, "level": level, "trading_permission": permission}


def infer_risk_level(market_score: int) -> str:
    score = _int(market_score) or 0
    if score >= 70:
        return "green"
    if score >= 50:
        return "yellow"
    if score >= 30:
        return "red"
    return "black"


def recommend_go_no_go(market_score: int, personal_state_score: int, current_drawdown: float | None) -> dict:
    market_score = _int(market_score) or 0
    personal_state_score = _int(personal_state_score) or 0
    drawdown = _float(current_drawdown)

    if market_score < 20 or personal_state_score < 20 or (drawdown is not None and drawdown <= -0.12):
        go_no_go = "no_trade"
        reason = "市场、个人状态或回撤已触发停止交易条件。"
    elif market_score < 30 or personal_state_score < 40 or (drawdown is not None and drawdown <= -0.08):
        go_no_go = "sell_only"
        reason = "风险偏高，建议只处理卖出和降风险动作。"
    elif market_score < 50 or personal_state_score < 60 or (drawdown is not None and drawdown <= -0.05):
        go_no_go = "no_new_buy"
        reason = "环境或状态不足，建议暂停新增买入。"
    elif market_score < 70:
        go_no_go = "cautious"
        reason = "环境中性偏谨慎，建议降低仓位和交易频率。"
    else:
        go_no_go = "go"
        reason = "市场和个人状态允许按计划交易。"

    if market_score >= 80:
        market_base = 0.80
    elif market_score >= 70:
        market_base = 0.70
    elif market_score >= 60:
        market_base = 0.60
    elif market_score >= 50:
        market_base = 0.50
    elif market_score >= 40:
        market_base = 0.40
    elif market_score >= 30:
        market_base = 0.30
    elif market_score >= 20:
        market_base = 0.20
    else:
        market_base = 0.00

    if drawdown is None:
        drawdown_cap = 1.00
    elif drawdown <= -0.12:
        drawdown_cap = 0.00
    elif drawdown <= -0.08:
        drawdown_cap = 0.20
    elif drawdown <= -0.05:
        drawdown_cap = 0.35
    elif drawdown <= -0.03:
        drawdown_cap = 0.50
    else:
        drawdown_cap = 1.00

    if personal_state_score >= 80:
        personal_multiplier = 1.00
    elif personal_state_score >= 60:
        personal_multiplier = 0.80
    elif personal_state_score >= 40:
        personal_multiplier = 0.50
    elif personal_state_score >= 20:
        personal_multiplier = 0.25
    else:
        personal_multiplier = 0.00

    recommended = min(market_base, drawdown_cap) * personal_multiplier
    return {
        "go_no_go": go_no_go,
        "recommended_max_position_ratio": float(round(recommended, 4)),
        "reason": reason,
    }


def load_plan_by_date(con, plan_date, account_id: str = "default") -> dict | None:
    ensure_pre_market_schema(con)
    df = con.execute(
        """
        SELECT *
        FROM pre_market_plans
        WHERE plan_date = ? AND COALESCE(account_id, 'default') = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [_as_date(plan_date), _normalize_public_account(account_id)],
    ).df()
    if df.empty:
        return None
    return _row_dict(df.iloc[0].to_dict())


def create_or_update_plan(con, plan_data: dict) -> str:
    ensure_pre_market_schema(con)
    plan_date = _as_date(plan_data.get("plan_date") or date.today())
    account_id = _normalize_public_account(plan_data.get("account_id"))
    existing = load_plan_by_date(con, plan_date, account_id)
    if existing and _text(existing.get("status")) == "locked":
        raise ValueError("盘前计划已锁定，不能覆盖。")
    if existing and _text(existing.get("status")) != "draft":
        raise ValueError(f"当前计划状态为 {existing.get('status')}，不能作为 draft 覆盖。")

    nav = get_latest_nav_snapshot(con, account_id)
    market_score = _int(plan_data.get("market_score"))
    if market_score is None:
        market_score = _market_score(plan_data.get("market_state")) or 50
    personal_score = _int(plan_data.get("personal_state_score"))
    if personal_score is None:
        personal_result = compute_personal_state_score(plan_data)
        personal_score = personal_result["score"]
    else:
        personal_result = _personal_result_from_score(personal_score)
    risk_level = _text(plan_data.get("risk_level")) or infer_risk_level(market_score)
    recommendation = recommend_go_no_go(market_score, personal_score, nav.get("current_drawdown"))

    values = {
        "status": "draft",
        "market_state": _text(plan_data.get("market_state")),
        "market_score": market_score,
        "risk_level": risk_level,
        "index_environment": _text(plan_data.get("index_environment")),
        "current_direction": _text(plan_data.get("current_direction")),
        "main_themes": _text(plan_data.get("main_themes")),
        "key_risks": _text(plan_data.get("key_risks")),
        "key_opportunities": _text(plan_data.get("key_opportunities")),
        "current_position_ratio": _float(plan_data.get("current_position_ratio"))
        if plan_data.get("current_position_ratio") is not None
        else _float(nav.get("position_ratio")),
        "target_position_ratio": _float(plan_data.get("target_position_ratio")),
        "max_position_ratio": _float(plan_data.get("max_position_ratio"))
        if plan_data.get("max_position_ratio") is not None
        else recommendation["recommended_max_position_ratio"],
        "max_single_stock_ratio": _float(plan_data.get("max_single_stock_ratio")),
        "max_theme_ratio": _float(plan_data.get("max_theme_ratio")),
        "max_new_trades": _int(plan_data.get("max_new_trades")),
        "max_buy_trades": _int(plan_data.get("max_buy_trades")),
        "allowed_strategies": _text(plan_data.get("allowed_strategies")),
        "banned_strategies": _text(plan_data.get("banned_strategies")),
        "no_trade_rules": _text(plan_data.get("no_trade_rules")),
        "personal_state_score": personal_score,
        "personal_state_level": _text(plan_data.get("personal_state_level"))
        or personal_result["level"],
        "trading_permission": _text(plan_data.get("trading_permission"))
        or personal_result["trading_permission"],
        "go_no_go": _text(plan_data.get("go_no_go")) or recommendation["go_no_go"],
        "final_plan_summary": _text(plan_data.get("final_plan_summary")),
        "human_note": _text(plan_data.get("human_note")),
    }

    plan_id = str(existing["plan_id"]) if existing else str(uuid.uuid4())
    if existing:
        assignments = ", ".join([f"{field} = ?" for field in PRE_MARKET_WRITE_COLUMNS])
        con.execute(
            f"""
            UPDATE pre_market_plans
            SET {assignments}, locked_at = NULL, updated_at = current_timestamp
            WHERE plan_id = ?
            """,
            [values[field] for field in PRE_MARKET_WRITE_COLUMNS] + [plan_id],
        )
    else:
        columns = ["plan_id", "account_id", "plan_date"] + PRE_MARKET_WRITE_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        con.execute(
            f"""
            INSERT INTO pre_market_plans ({", ".join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, current_timestamp, current_timestamp)
            """,
            [plan_id, account_id, plan_date] + [values[field] for field in PRE_MARKET_WRITE_COLUMNS],
        )
    return plan_id


def save_personal_checkin(con, plan_id: str, data: dict) -> str:
    ensure_pre_market_schema(con)
    plan = _plan_context(con, plan_id)
    score = compute_personal_state_score(data)
    values = {
        "plan_id": plan_id,
        "account_id": _normalize_public_account(data.get("account_id") or plan.get("account_id")),
        "checkin_date": _as_date(data.get("checkin_date") or plan.get("plan_date") or date.today()),
        "sleep_hours": _float(data.get("sleep_hours")),
        "energy_score": _clamp_score(data.get("energy_score")),
        "focus_score": _clamp_score(data.get("focus_score")),
        "emotional_stability_score": _clamp_score(data.get("emotional_stability_score")),
        "anxiety_score": _clamp_score(data.get("anxiety_score")),
        "impulsiveness_score": _clamp_score(data.get("impulsiveness_score")),
        "fomo_score": _clamp_score(data.get("fomo_score")),
        "revenge_trading_risk_score": _clamp_score(data.get("revenge_trading_risk_score")),
        "time_available_score": _clamp_score(data.get("time_available_score")),
        "personal_state_score": score["score"],
        "personal_state_level": score["level"],
        "trading_permission": score["trading_permission"],
        "note": _text(data.get("note")),
    }
    existing = con.execute("SELECT checkin_id FROM personal_state_checkins WHERE plan_id = ? LIMIT 1", [plan_id]).fetchone()
    if existing:
        checkin_id = str(existing[0])
        assignments = ", ".join([f"{field} = ?" for field in PERSONAL_STATE_CHECKIN_WRITE_COLUMNS])
        con.execute(
            f"UPDATE personal_state_checkins SET {assignments}, updated_at = current_timestamp WHERE checkin_id = ?",
            [values[field] for field in PERSONAL_STATE_CHECKIN_WRITE_COLUMNS] + [checkin_id],
        )
    else:
        checkin_id = str(uuid.uuid4())
        columns = ["checkin_id"] + PERSONAL_STATE_CHECKIN_WRITE_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        con.execute(
            f"""
            INSERT INTO personal_state_checkins ({", ".join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, current_timestamp, current_timestamp)
            """,
            [checkin_id] + [values[field] for field in PERSONAL_STATE_CHECKIN_WRITE_COLUMNS],
        )
    con.execute(
        """
        UPDATE pre_market_plans
        SET personal_state_score = ?, personal_state_level = ?, trading_permission = ?, updated_at = current_timestamp
        WHERE plan_id = ?
        """,
        [score["score"], score["level"], score["trading_permission"], plan_id],
    )
    return checkin_id


def save_risk_controls(con, plan_id: str, data: dict) -> str:
    ensure_pre_market_schema(con)
    plan = _plan_context(con, plan_id)
    account_id = _normalize_public_account(data.get("account_id") or plan.get("account_id"))
    plan_date = _as_date(data.get("plan_date") or plan.get("plan_date") or date.today())
    values = {
        "plan_id": plan_id,
        "account_id": account_id,
        "plan_date": plan_date,
        "current_drawdown": _float(data.get("current_drawdown")),
        "current_position_ratio": _float(data.get("current_position_ratio")),
        "daily_loss_limit_pct": _float(data.get("daily_loss_limit_pct")),
        "weekly_loss_limit_pct": _float(data.get("weekly_loss_limit_pct")),
        "max_allowed_drawdown": _float(data.get("max_allowed_drawdown")),
        "max_position_ratio": _float(data.get("max_position_ratio")),
        "max_single_stock_ratio": _float(data.get("max_single_stock_ratio")),
        "max_theme_ratio": _float(data.get("max_theme_ratio")),
        "max_new_trades": _int(data.get("max_new_trades")),
        "max_buy_trades": _int(data.get("max_buy_trades")),
        "stop_trading_condition": _text(data.get("stop_trading_condition")),
        "reduce_position_condition": _text(data.get("reduce_position_condition")),
        "force_cash_condition": _text(data.get("force_cash_condition")),
    }
    existing = con.execute("SELECT risk_control_id FROM daily_risk_controls WHERE plan_id = ? LIMIT 1", [plan_id]).fetchone()
    if existing:
        risk_control_id = str(existing[0])
        assignments = ", ".join([f"{field} = ?" for field in DAILY_RISK_CONTROL_WRITE_COLUMNS])
        con.execute(
            f"UPDATE daily_risk_controls SET {assignments}, updated_at = current_timestamp WHERE risk_control_id = ?",
            [values[field] for field in DAILY_RISK_CONTROL_WRITE_COLUMNS] + [risk_control_id],
        )
    else:
        risk_control_id = str(uuid.uuid4())
        columns = ["risk_control_id"] + DAILY_RISK_CONTROL_WRITE_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        con.execute(
            f"""
            INSERT INTO daily_risk_controls ({", ".join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, current_timestamp, current_timestamp)
            """,
            [risk_control_id] + [values[field] for field in DAILY_RISK_CONTROL_WRITE_COLUMNS],
        )
    con.execute(
        """
        UPDATE pre_market_plans
        SET current_position_ratio = COALESCE(?, current_position_ratio),
            max_position_ratio = COALESCE(?, max_position_ratio),
            max_single_stock_ratio = COALESCE(?, max_single_stock_ratio),
            max_theme_ratio = COALESCE(?, max_theme_ratio),
            max_new_trades = COALESCE(?, max_new_trades),
            max_buy_trades = COALESCE(?, max_buy_trades),
            updated_at = current_timestamp
        WHERE plan_id = ?
        """,
        [
            values["current_position_ratio"],
            values["max_position_ratio"],
            values["max_single_stock_ratio"],
            values["max_theme_ratio"],
            values["max_new_trades"],
            values["max_buy_trades"],
            plan_id,
        ],
    )
    return risk_control_id


def save_candidates(con, plan_id: str, candidates_df: pd.DataFrame) -> int:
    ensure_pre_market_schema(con)
    plan = _plan_context(con, plan_id)
    con.execute("DELETE FROM pre_trade_candidates WHERE plan_id = ?", [plan_id])
    count = 0
    for record in _non_empty_records(candidates_df):
        values = _canonical_candidate_values(
            record,
            plan_id,
            _normalize_public_account(plan.get("account_id")),
            _as_date(plan.get("plan_date")),
        )
        if not _meaningful_candidate(values):
            continue
        candidate_id = str(uuid.uuid4())
        columns = ["candidate_id"] + PRE_TRADE_CANDIDATE_WRITE_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        con.execute(
            f"""
            INSERT INTO pre_trade_candidates ({", ".join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, current_timestamp, current_timestamp)
            """,
            [candidate_id] + [values[field] for field in PRE_TRADE_CANDIDATE_WRITE_COLUMNS],
        )
        count += 1
    return count


def save_position_actions(con, plan_id: str, actions_df: pd.DataFrame) -> int:
    ensure_pre_market_schema(con)
    plan = _plan_context(con, plan_id)
    con.execute("DELETE FROM position_action_plans WHERE plan_id = ?", [plan_id])
    count = 0
    for record in _non_empty_records(actions_df):
        values = _canonical_position_action_values(
            record,
            plan_id,
            _normalize_public_account(plan.get("account_id")),
            _as_date(plan.get("plan_date")),
        )
        if not _meaningful_holding_plan(values):
            continue
        action_plan_id = str(uuid.uuid4())
        columns = ["action_plan_id"] + POSITION_ACTION_PLAN_WRITE_COLUMNS
        placeholders = ", ".join(["?"] * len(columns))
        con.execute(
            f"""
            INSERT INTO position_action_plans ({", ".join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, current_timestamp, current_timestamp)
            """,
            [action_plan_id] + [values[field] for field in POSITION_ACTION_PLAN_WRITE_COLUMNS],
        )
        count += 1
    return count


def lock_plan(con, plan_id: str) -> None:
    ensure_pre_market_schema(con)
    con.execute(
        """
        UPDATE pre_market_plans
        SET status = 'locked', locked_at = current_timestamp, updated_at = current_timestamp
        WHERE plan_id = ?
        """,
        [plan_id],
    )


def _markdown_for_plan_id(con, plan_id: str) -> str:
    plan = _plan_context(con, plan_id)
    risk = load_daily_risk_control(con, plan_id=plan_id)
    checkin = load_personal_state_checkin(con, plan_id=plan_id)
    candidates = load_pre_trade_candidates(con, plan_id=plan_id)
    actions = load_position_action_plans(con, plan_id=plan_id)
    plan_date = _as_date(plan.get("plan_date")).isoformat() if plan.get("plan_date") is not None else "-"

    lines = [
        f"# {plan_date} 盘前交易授权书",
        "",
        "> 本授权书锁定后作为盘中交易纪律依据；后续系统可据此判断交易是否计划内、是否违反风控、是否偏离当日策略。",
        "",
        "## 1. 今日交易授权",
        f"- 计划状态: {_dash(plan.get('status'))}",
        f"- 今日交易权限: {_dash(plan.get('go_no_go') or plan.get('trading_permission'))}",
        f"- 市场状态: {_dash(plan.get('market_state'))}",
        f"- 风险等级: {_dash(plan.get('risk_level'))}",
        f"- 当前仓位: {_fmt_pct(risk.get('current_position_ratio') or plan.get('current_position_ratio'))}",
        f"- 最大仓位: {_fmt_pct(risk.get('max_position_ratio') or plan.get('max_position_ratio'))}",
        f"- 单票最大仓位: {_fmt_pct(risk.get('max_single_stock_ratio') or plan.get('max_single_stock_ratio'))}",
        f"- 今日最大新增交易数: {_fmt_num(risk.get('max_new_trades') or plan.get('max_new_trades'), 0)}",
        f"- 今日最大买入次数: {_fmt_num(risk.get('max_buy_trades') or plan.get('max_buy_trades'), 0)}",
        "",
        "## 2. 指数与市场环境",
        f"- 指数环境: {_dash(plan.get('index_environment'))}",
        f"- 当前方向: {_dash(plan.get('current_direction'))}",
        f"- 主线方向: {_dash(plan.get('main_themes'))}",
        f"- 今日主要风险: {_dash(plan.get('key_risks'))}",
        f"- 今日主要机会: {_dash(plan.get('key_opportunities'))}",
        "",
        "## 3. 今日允许策略",
    ]
    lines.extend(_bullets(plan.get("allowed_strategies") or ""))
    lines.extend(["", "## 4. 今日禁止策略与禁止事项"])
    lines.extend(_bullets(plan.get("banned_strategies") or ""))
    lines.extend(_bullets(plan.get("no_trade_rules") or ""))

    action_rows = [
        [
            row.get("security_code"),
            row.get("security_name"),
            _fmt_num(row.get("current_quantity"), 0),
            _fmt_money(row.get("current_market_value")),
            _fmt_pct(row.get("current_position_ratio")),
            row.get("action"),
            row.get("action_priority"),
            row.get("add_trigger"),
            row.get("reduce_trigger"),
            row.get("exit_trigger"),
            _fmt_num(row.get("stop_loss_level"), 3),
            _fmt_num(row.get("take_profit_level"), 3),
            row.get("thesis_status"),
            row.get("risk_note"),
            row.get("notes"),
        ]
        for row in actions.to_dict(orient="records")
    ]
    lines.extend(["", "## 5. 当前持仓处理计划"])
    lines.extend(
        _md_table(
            ["代码", "名称", "数量", "市值", "仓位", "动作", "优先级", "加仓触发", "减仓触发", "清仓触发", "止损", "止盈", "逻辑状态", "风险备注", "备注"],
            action_rows,
        )
    )

    candidate_rows = [
        [
            row.get("security_code"),
            row.get("security_name"),
            row.get("priority"),
            row.get("strategy_tag"),
            row.get("sub_strategy_tag"),
            row.get("theme"),
            row.get("setup_type"),
            row.get("trade_direction"),
            row.get("information_source"),
            row.get("information_reliability"),
            row.get("thesis"),
            row.get("trigger_condition"),
            _fmt_num(row.get("entry_zone_low"), 3),
            _fmt_num(row.get("entry_zone_high"), 3),
            row.get("invalidation_condition"),
            _fmt_num(row.get("stop_loss_price"), 3),
            _fmt_num(row.get("target_price"), 3),
            _fmt_pct(row.get("max_position_ratio")),
            _fmt_money(row.get("planned_amount")),
            _fmt_money(row.get("expected_risk_amount")),
            row.get("is_allowed"),
            row.get("block_reason"),
            row.get("notes"),
        ]
        for row in candidates.to_dict(orient="records")
    ]
    lines.extend(["", "## 6. 今日候选交易池"])
    lines.extend(
        _md_table(
            ["代码", "名称", "优先级", "策略", "子策略", "题材", "形态", "方向", "信息源", "可靠性", "逻辑", "触发", "买区低", "买区高", "失效", "止损", "目标", "最大仓位", "计划金额", "预期风险", "允许", "阻断原因", "备注"],
            candidate_rows,
        )
    )

    lines.extend(
        [
            "",
            "## 7. 个人状态评估",
            f"- 睡眠: {_fmt_num(checkin.get('sleep_hours'), 1)}",
            f"- 精力: {_fmt_num(checkin.get('energy_score'), 0)}",
            f"- 专注: {_fmt_num(checkin.get('focus_score'), 0)}",
            f"- 情绪稳定: {_fmt_num(checkin.get('emotional_stability_score'), 0)}",
            f"- 焦虑: {_fmt_num(checkin.get('anxiety_score'), 0)}",
            f"- 冲动: {_fmt_num(checkin.get('impulsiveness_score'), 0)}",
            f"- FOMO: {_fmt_num(checkin.get('fomo_score'), 0)}",
            f"- 复仇交易风险: {_fmt_num(checkin.get('revenge_trading_risk_score'), 0)}",
            f"- 个人状态评分: {_fmt_num(checkin.get('personal_state_score') or plan.get('personal_state_score'), 0)}",
            f"- 个人交易权限: {_dash(checkin.get('trading_permission') or plan.get('trading_permission'))}",
            "",
            "## 8. 今日最终计划摘要",
            _dash(plan.get("final_plan_summary")),
            "",
            _dash(plan.get("human_note")),
        ]
    )
    return "\n".join(lines)


def generate_pre_market_markdown(con, plan_id: str, account_id: str | None = None) -> str:
    if isinstance(plan_id, (date, datetime)):
        return generate_premarket_markdown(con, plan_id, account_id or DEFAULT_ACCOUNT)
    plan = _load_plan_by_id(con, str(plan_id))
    if plan:
        return _markdown_for_plan_id(con, str(plan_id))
    try:
        maybe_date = _as_date(plan_id)
    except Exception as exc:
        raise ValueError(f"盘前计划不存在: {plan_id}") from exc
    return generate_premarket_markdown(con, maybe_date, account_id or DEFAULT_ACCOUNT)


def generate_premarket_markdown(con, plan_date: date, account_id: str = DEFAULT_ACCOUNT) -> str:
    plan = get_premarket_plan(con, plan_date, account_id)
    candidates = load_premarket_candidates(con, plan.get("plan_id"))
    holding_plans = load_premarket_holding_plans(con, plan.get("plan_id"))
    score = score_pre_market_plan(plan, candidates, holding_plans)
    recommendations = recommend_pre_market_actions(plan, candidates, holding_plans)
    nav = latest_nav(con, account_id)

    status = "已锁定" if plan.get("is_locked") else "草稿" if plan.get("exists") else "未保存"
    lines = [
        f"# 盘前交易授权书 - {_fmt_date(plan['plan_date'])}",
        "",
        "> 本授权书锁定后作为盘中交易纪律依据；后续系统可据此判断交易是否计划内、是否违反风控、是否偏离当日策略。",
        "",
        f"- 账户: {_dash(plan.get('account_id'))}",
        f"- 状态: {status}",
        f"- 锁定时间: {_fmt_date(plan.get('locked_at'))}",
        "",
        "## 最新账户状态",
    ]

    if nav:
        lines.extend(
            [
                f"- 净值日期: {_fmt_date(nav.get('nav_date'))}",
                f"- 总资产: {_fmt_money(nav.get('total_assets'))}",
                f"- 现金: {_fmt_money(nav.get('cash'))}",
                f"- 股票市值: {_fmt_money(nav.get('stock_market_value'))}",
                f"- 当前仓位: {_fmt_pct(nav.get('position_ratio'))}",
            ]
        )
    else:
        lines.append("- 暂无净值记录")

    lines.extend(
        [
            "",
            "## 规则评分与建议",
            f"- 总分: {score['total_score']}/100",
            f"- 等级: {score['grade']}",
            f"- 完整度: {score['completeness_score']}/60",
            f"- 风险控制: {score['risk_control_score']}/30",
            f"- 个人状态: {score['personal_state_score']}/10",
            f"- 锁定加分: {score['lock_bonus']}/5",
        ]
    )
    lines.extend([f"- {item}" for item in recommendations])

    lines.extend(
        [
            "",
            "## 市场环境判断",
            f"- 环境: {_dash(plan.get('market_environment'))}",
            f"- 指数观察: {_dash(plan.get('index_view'))}",
            f"- 主线/题材: {_dash(plan.get('themes_to_watch'))}",
            f"- 盘前结论: {_dash(plan.get('market_summary'))}",
            "",
            "## 今日风险授权",
            f"- 风险等级: {_dash(plan.get('risk_level'))}",
            f"- 最大总仓位: {_fmt_pct(plan.get('max_total_position'))}",
            f"- 单票最大仓位: {_fmt_pct(plan.get('max_single_position'))}",
            f"- 最大交易次数: {_fmt_num(plan.get('max_trades'), 0)}",
            f"- 日内最大亏损授权: {_fmt_pct(plan.get('max_daily_loss'))}",
            f"- 风险备注: {_dash(plan.get('risk_notes'))}",
            "",
            "## 今日允许策略",
        ]
    )
    lines.extend(_bullets(plan.get("allowed_strategies") or ""))
    lines.extend(["", "## 今日禁止策略"])
    lines.extend(_bullets(plan.get("forbidden_strategies") or ""))

    lines.extend(["", "## 今日候选交易池"])
    candidate_rows = []
    for row in candidates.to_dict(orient="records"):
        candidate_rows.append(
            [
                row.get("security_code"),
                row.get("security_name"),
                row.get("theme"),
                row.get("strategy"),
                row.get("planned_action"),
                row.get("trigger_condition"),
                row.get("invalidation_condition"),
                _fmt_pct(row.get("max_position")),
                row.get("notes"),
            ]
        )
    lines.extend(
        _md_table(
            ["代码", "名称", "题材", "策略", "动作", "触发条件", "失效条件", "最大仓位", "备注"],
            candidate_rows,
        )
    )

    lines.extend(["", "## 当前持仓处理计划"])
    holding_rows = []
    for row in holding_plans.to_dict(orient="records"):
        holding_rows.append(
            [
                row.get("security_code"),
                row.get("security_name"),
                _fmt_num(row.get("current_quantity"), 0),
                _fmt_money(row.get("current_market_value")),
                _fmt_pct(row.get("current_position_ratio")),
                row.get("plan_action"),
                row.get("trigger_condition"),
                _fmt_num(row.get("stop_loss_price"), 3),
                _fmt_num(row.get("take_profit_price"), 3),
                row.get("notes"),
            ]
        )
    lines.extend(
        _md_table(
            ["代码", "名称", "数量", "市值", "仓位", "处理", "触发条件", "止损价", "止盈价", "备注"],
            holding_rows,
        )
    )

    lines.extend(
        [
            "",
            "## 个人状态评估",
            f"- 精力: {_fmt_num(plan.get('personal_energy'), 0)}/10",
            f"- 专注: {_fmt_num(plan.get('personal_focus'), 0)}/10",
            f"- 情绪: {_dash(plan.get('personal_emotion'))}",
            f"- 个人状态分: {_fmt_num(plan.get('personal_state_score'), 0)}/100",
            f"- 状态等级: {_dash(plan.get('personal_state_level'))}",
            f"- 交易权限: {_dash(plan.get('trading_permission'))}",
            f"- 状态备注: {_dash(plan.get('personal_state_notes'))}",
        ]
    )
    checkin = plan.get("personal_checkin") or {}
    if checkin:
        lines.extend(
            [
                f"- 睡眠小时: {_fmt_num(checkin.get('sleep_hours'), 1)}",
                f"- 情绪稳定: {_fmt_num(checkin.get('emotional_stability_score'), 0)}/100",
                f"- 焦虑: {_fmt_num(checkin.get('anxiety_score'), 0)}/100",
                f"- 冲动: {_fmt_num(checkin.get('impulsiveness_score'), 0)}/100",
                f"- FOMO: {_fmt_num(checkin.get('fomo_score'), 0)}/100",
                f"- 报复交易风险: {_fmt_num(checkin.get('revenge_trading_risk_score'), 0)}/100",
                f"- 可用时间: {_fmt_num(checkin.get('time_available_score'), 0)}/100",
            ]
        )
    risk_control = plan.get("daily_risk_control") or {}
    lines.extend(["", "## 每日风控授权"])
    if risk_control:
        lines.extend(
            [
                f"- 当前回撤: {_fmt_pct(risk_control.get('current_drawdown'))}",
                f"- 当前仓位: {_fmt_pct(risk_control.get('current_position_ratio'))}",
                f"- 日亏损限制: {_fmt_pct(risk_control.get('daily_loss_limit_pct'))}",
                f"- 周亏损限制: {_fmt_pct(risk_control.get('weekly_loss_limit_pct'))}",
                f"- 最大允许回撤: {_fmt_pct(risk_control.get('max_allowed_drawdown'))}",
                f"- 最大总仓位: {_fmt_pct(risk_control.get('max_position_ratio'))}",
                f"- 单票最大仓位: {_fmt_pct(risk_control.get('max_single_stock_ratio'))}",
                f"- 单题材最大仓位: {_fmt_pct(risk_control.get('max_theme_ratio'))}",
                f"- 最大新增交易数: {_fmt_num(risk_control.get('max_new_trades'), 0)}",
                f"- 最大买入次数: {_fmt_num(risk_control.get('max_buy_trades'), 0)}",
                f"- 停止交易条件: {_dash(risk_control.get('stop_trading_condition'))}",
                f"- 降仓条件: {_dash(risk_control.get('reduce_position_condition'))}",
                f"- 强制空仓条件: {_dash(risk_control.get('force_cash_condition'))}",
            ]
        )
    else:
        lines.append("- 未填写")
    lines.extend(["", "## 盘前纪律", f"- 执行备注: {_dash(plan.get('plan_notes'))}"])
    return "\n".join(lines)


def export_premarket_markdown(con, plan_date: date, account_id: str = DEFAULT_ACCOUNT) -> Path:
    ensure_dirs()
    markdown = generate_premarket_markdown(con, plan_date, account_id)
    safe_account = re.sub(r"[^A-Za-z0-9_.-]+", "_", _account(account_id)).strip("_") or "account"
    filename = f"premarket_plan_{safe_account}_{_as_date(plan_date).isoformat()}_{datetime.now().strftime('%H%M%S')}.md"
    path = EXPORT_DIR / filename
    path.write_text(markdown, encoding="utf-8")
    return path


get_pre_market_plan = get_premarket_plan
load_pre_market_personal_state_checkin = load_personal_state_checkin
load_pre_market_daily_risk_control = load_daily_risk_control
load_pre_market_candidates = load_premarket_candidates
load_pre_market_holding_plans = load_premarket_holding_plans
load_pre_market_position_action_plans = load_position_action_plans
save_pre_market_plan = save_premarket_plan
lock_pre_market_plan = lock_premarket_plan
export_pre_market_markdown = export_premarket_markdown
