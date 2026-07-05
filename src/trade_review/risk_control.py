from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

import pandas as pd


DEFAULT_ACCOUNT_ID = "默认账户"

GEAR_POLICIES = {
    0: {
        "risk_level": "normal",
        "gear_label": "0档 正常",
        "status": "正常",
        "position_limit_factor": 1.00,
        "position_limit_cap": None,
        "fixed_max_position_limit": None,
        "allow_new_position": True,
        "banned_actions": "无计划外、无随意追高",
        "required_actions": "按计划交易",
        "fixed_reminder": "",
        "trading_permission": "full",
        "go_no_go": "go",
        "recommended_max_position_ratio": 1.00,
        "max_single_stock_ratio": 0.20,
        "max_theme_ratio": 0.35,
        "max_new_trades": 4,
        "max_buy_trades": 3,
        "daily_loss_limit_pct": 0.025,
        "weekly_loss_limit_pct": 0.060,
    },
    1: {
        "risk_level": "green",
        "gear_label": "1档 第一次风控",
        "status": "第一次风控",
        "position_limit_factor": 0.70,
        "position_limit_cap": None,
        "fixed_max_position_limit": None,
        "allow_new_position": True,
        "banned_actions": "禁止模式外、实验仓暂停",
        "required_actions": "降低进攻",
        "fixed_reminder": "",
        "trading_permission": "full",
        "go_no_go": "go",
        "recommended_max_position_ratio": 0.70,
        "max_single_stock_ratio": 0.15,
        "max_theme_ratio": 0.30,
        "max_new_trades": 3,
        "max_buy_trades": 2,
        "daily_loss_limit_pct": 0.020,
        "weekly_loss_limit_pct": 0.050,
    },
    2: {
        "risk_level": "yellow",
        "gear_label": "2档 第二次风控",
        "status": "第二次风控",
        "position_limit_factor": 0.50,
        "position_limit_cap": None,
        "fixed_max_position_limit": None,
        "allow_new_position": True,
        "banned_actions": "禁止临盘新方向、禁止模式外",
        "required_actions": "只做核心模式",
        "fixed_reminder": "",
        "trading_permission": "reduced",
        "go_no_go": "cautious",
        "recommended_max_position_ratio": 0.50,
        "max_single_stock_ratio": 0.10,
        "max_theme_ratio": 0.20,
        "max_new_trades": 2,
        "max_buy_trades": 1,
        "daily_loss_limit_pct": 0.012,
        "weekly_loss_limit_pct": 0.030,
    },
    3: {
        "risk_level": "red",
        "gear_label": "3档 最严格风控",
        "status": "最严格风控",
        "position_limit_factor": 0.30,
        "position_limit_cap": 0.30,
        "fixed_max_position_limit": None,
        "allow_new_position": False,
        "banned_actions": "原则上不新开仓",
        "required_actions": "只处理持仓，极少数A+机会小仓",
        "fixed_reminder": "",
        "trading_permission": "no_new_buy",
        "go_no_go": "no_new_buy",
        "recommended_max_position_ratio": 0.30,
        "max_single_stock_ratio": 0.05,
        "max_theme_ratio": 0.10,
        "max_new_trades": 1,
        "max_buy_trades": 0,
        "daily_loss_limit_pct": 0.006,
        "weekly_loss_limit_pct": 0.015,
    },
    4: {
        "risk_level": "black",
        "gear_label": "4档 黑色风控",
        "status": "黑色风控",
        "position_limit_factor": None,
        "position_limit_cap": None,
        "fixed_max_position_limit": 0.10,
        "allow_new_position": False,
        "banned_actions": "新开仓、模式外、补亏交易、抄底冲动、外部信息驱动交易",
        "required_actions": "只处理已有持仓、降低风险、复盘、恢复睡眠和执行力",
        "fixed_reminder": "今天不是问我想不想交易，而是问我有没有资格交易。",
        "trading_permission": "no_trade",
        "go_no_go": "no_trade",
        "recommended_max_position_ratio": 0.10,
        "max_single_stock_ratio": 0.00,
        "max_theme_ratio": 0.00,
        "max_new_trades": 0,
        "max_buy_trades": 0,
        "daily_loss_limit_pct": 0.000,
        "weekly_loss_limit_pct": 0.000,
    },
}

MARKET_VETO_LABELS = {
    "extreme_selloff": "极端杀跌",
    "liquidity_crisis": "流动性危机",
    "major_range_break_warning": "大中枢破位预兆初期",
    "major_structure_break_warning": "大中枢破位预兆初期",
}

MARKET_GEAR_LABELS = {
    0: "0档 正常",
    1: "1档 第一次风控",
    2: "2档 第二次风控",
    3: "3档 最严格风控",
    4: "4档 黑色风控",
}

PERSONAL_SCORE_FIELDS = [
    "sleep_score",
    "energy_score",
    "emotion_score",
    "event_score",
    "fomo_score",
    "money_pressure_score",
    "plan_clarity_score",
    "noise_score",
    "discipline_score",
    "no_trade_acceptance_score",
]

PERSONAL_VETO_FIELDS = [
    "veto_sleep_lt4",
    "veto_prev_loss_5",
    "veto_prev_loss_8",
    "veto_two_days_off_plan",
    "veto_major_event_recent",
    "veto_revenge_trading",
    "veto_uncontrollable_urge",
]

PERSONAL_SCORE_OPTIONS = {
    "energy_score": {
        "精力正常": 0,
        "一般": 4,
        "疲惫/头晕/反应慢": 8,
    },
    "emotion_score": {
        "平静": 0,
        "轻微焦虑/烦躁": 6,
        "明显愤怒/难过/恐惧": 12,
    },
    "event_score": {
        "无": 0,
        "有但已处理": 5,
        "仍在影响判断": 10,
    },
    "fomo_score": {
        "无": 0,
        "有一点": 5,
        "明显想赚回来": 10,
        "控制不住想出手": 15,
    },
    "money_pressure_score": {
        "无": 0,
        "有一点": 5,
        "强烈觉得必须赚钱/不能再亏": 10,
    },
    "plan_clarity_score": {
        "很清晰": 0,
        "大概清楚": 5,
        "模糊/没有计划": 10,
    },
    "noise_score": {
        "未看噪音": 0,
        "看了一点": 3,
        "被观点明显影响": 5,
    },
    "discipline_score": {
        "无违规": 0,
        "轻微违规": 5,
        "模式外/失控交易": 10,
    },
    "no_trade_acceptance_score": {
        "能": 0,
        "有点难": 3,
        "完全不能接受": 5,
    },
}

PERSONAL_OPTION_ALIASES = {
    "energy_score": ["energy_status", "energy_level"],
    "emotion_score": ["emotion_status", "emotion_level"],
    "event_score": ["event_status", "major_event_status"],
    "fomo_score": ["fomo_status", "revenge_trading_status"],
    "money_pressure_score": ["money_pressure_status"],
    "plan_clarity_score": ["plan_clarity_status"],
    "noise_score": ["noise_status", "noise_exposure_status"],
    "discipline_score": ["discipline_status", "yesterday_discipline_status"],
    "no_trade_acceptance_score": ["no_trade_acceptance_status"],
}

TABLE_COLUMNS = {
    "daily_personal_risk_checkins": {
        "checkin_id": "VARCHAR",
        "checkin_date": "DATE",
        "account_id": "VARCHAR",
        "sleep_hours": "DOUBLE",
        "sleep_score": "INTEGER",
        "energy_score": "INTEGER",
        "emotion_score": "INTEGER",
        "event_score": "INTEGER",
        "fomo_score": "INTEGER",
        "money_pressure_score": "INTEGER",
        "plan_clarity_score": "INTEGER",
        "noise_score": "INTEGER",
        "discipline_score": "INTEGER",
        "no_trade_acceptance_score": "INTEGER",
        "personal_risk_score": "DOUBLE",
        "personal_state_score": "INTEGER",
        "personal_gear": "INTEGER",
        "veto_sleep_lt4": "BOOLEAN",
        "veto_prev_loss_5": "BOOLEAN",
        "veto_prev_loss_8": "BOOLEAN",
        "veto_two_days_off_plan": "BOOLEAN",
        "veto_major_event_recent": "BOOLEAN",
        "veto_revenge_trading": "BOOLEAN",
        "veto_uncontrollable_urge": "BOOLEAN",
        "veto_min_gear": "INTEGER",
        "veto_reasons": "TEXT",
        "notes": "TEXT",
        "gear_label": "VARCHAR",
        "trading_permission": "VARCHAR",
        "human_note": "TEXT",
        "created_at": "TIMESTAMP",
        "updated_at": "TIMESTAMP",
    },
    "daily_drawdown_gears": {
        "drawdown_id": "VARCHAR",
        "account_id": "VARCHAR",
        "gear_date": "DATE",
        "drawdown_date": "DATE",
        "equity": "DOUBLE",
        "high_watermark": "DOUBLE",
        "current_drawdown": "DOUBLE",
        "drawdown_gear": "INTEGER",
        "source": "VARCHAR",
        "human_note": "TEXT",
        "created_at": "TIMESTAMP",
        "updated_at": "TIMESTAMP",
    },
    "daily_market_gears": {
        "market_id": "VARCHAR",
        "account_id": "VARCHAR",
        "market_date": "DATE",
        "market_score": "INTEGER",
        "market_gear": "INTEGER",
        "extreme_selloff": "BOOLEAN",
        "liquidity_crisis": "BOOLEAN",
        "major_range_break_warning": "BOOLEAN",
        "major_structure_break_warning": "BOOLEAN",
        "extreme_market_risk": "BOOLEAN",
        "extreme_risk_note": "TEXT",
        "market_veto_triggered": "BOOLEAN",
        "market_veto_reasons": "TEXT",
        "human_note": "TEXT",
        "created_at": "TIMESTAMP",
        "updated_at": "TIMESTAMP",
    },
    "daily_final_risk_controls": {
        "control_id": "VARCHAR",
        "account_id": "VARCHAR",
        "control_date": "DATE",
        "drawdown_gear": "INTEGER",
        "market_gear": "INTEGER",
        "personal_gear": "INTEGER",
        "final_gear": "INTEGER",
        "risk_level": "VARCHAR",
        "status": "VARCHAR",
        "gear_label": "VARCHAR",
        "normal_position_limit": "DOUBLE",
        "max_position_limit": "DOUBLE",
        "allow_new_position": "BOOLEAN",
        "banned_actions": "TEXT",
        "required_actions": "TEXT",
        "fixed_reminder": "TEXT",
        "trading_permission": "VARCHAR",
        "go_no_go": "VARCHAR",
        "recommended_max_position_ratio": "DOUBLE",
        "max_single_stock_ratio": "DOUBLE",
        "max_theme_ratio": "DOUBLE",
        "max_new_trades": "INTEGER",
        "max_buy_trades": "INTEGER",
        "daily_loss_limit_pct": "DOUBLE",
        "weekly_loss_limit_pct": "DOUBLE",
        "market_veto_triggered": "BOOLEAN",
        "market_veto_reasons": "TEXT",
        "reason": "TEXT",
        "human_note": "TEXT",
        "created_at": "TIMESTAMP",
        "updated_at": "TIMESTAMP",
    },
    "daily_risk_reviews": {
        "review_id": "VARCHAR",
        "account_id": "VARCHAR",
        "review_date": "DATE",
        "final_gear": "INTEGER",
        "daily_return": "DOUBLE",
        "max_intraday_drawdown": "DOUBLE",
        "had_off_plan_trade": "BOOLEAN",
        "violated_risk_gear": "BOOLEAN",
        "influenced_by_external_info": "BOOLEAN",
        "worst_mistake": "TEXT",
        "tomorrow_suggestion": "TEXT",
        "notes": "TEXT",
        "actual_risk_taken": "BOOLEAN",
        "violated_control": "BOOLEAN",
        "review_note": "TEXT",
        "created_at": "TIMESTAMP",
        "updated_at": "TIMESTAMP",
    },
}


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return pd.to_datetime(value).date()


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return float(value)


def _int(value: Any) -> int | None:
    number = _float(value)
    if number is None:
        return None
    return int(round(number))


def _bool(value: Any) -> bool:
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "是"}
    return bool(value)


def _account_id(value: Any) -> str:
    return _text(value) or DEFAULT_ACCOUNT_ID


def _row_dict(row: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in row.items():
        if value is None:
            result[key] = None
        elif isinstance(value, pd.Timestamp):
            result[key] = value.to_pydatetime()
        else:
            try:
                result[key] = None if pd.isna(value) else value
            except (TypeError, ValueError):
                result[key] = value
    return result


def _table_exists(con, table_name: str) -> bool:
    row = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?",
        [table_name],
    ).fetchone()
    return bool(row and row[0])


def _table_columns(con, table_name: str) -> set[str]:
    if not _table_exists(con, table_name):
        return set()
    try:
        return set(con.execute(f"PRAGMA table_info('{table_name}')").df()["name"].astype(str))
    except Exception:
        return set()


def _ensure_columns(con) -> None:
    for table_name, columns in TABLE_COLUMNS.items():
        for column, column_type in columns.items():
            con.execute(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS {column} {column_type}")


def ensure_risk_control_schema(con) -> None:
    for table_name, columns in TABLE_COLUMNS.items():
        column_sql = ",\n        ".join(
            f"{column} {column_type}{' PRIMARY KEY' if column.endswith('_id') and column in {'checkin_id', 'drawdown_id', 'market_id', 'control_id', 'review_id'} else ''}"
            for column, column_type in columns.items()
        )
        con.execute(f"CREATE TABLE IF NOT EXISTS {table_name} (\n        {column_sql}\n    )")
    _ensure_columns(con)
    con.execute("CREATE INDEX IF NOT EXISTS idx_daily_personal_risk_checkins_account_date ON daily_personal_risk_checkins(account_id, checkin_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_daily_drawdown_gears_account_date ON daily_drawdown_gears(account_id, gear_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_daily_market_gears_account_date ON daily_market_gears(account_id, market_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_daily_final_risk_controls_account_date ON daily_final_risk_controls(account_id, control_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_daily_risk_reviews_account_date ON daily_risk_reviews(account_id, review_date)")


def _drawdown_ratio(value: Any) -> float:
    drawdown = _float(value) or 0.0
    if abs(drawdown) > 1:
        drawdown = drawdown / 100
    if drawdown > 0:
        drawdown = -drawdown
    return drawdown


def calculate_current_drawdown(equity: Any, high_watermark: Any) -> float:
    equity_value = _float(equity) or 0.0
    watermark_value = _float(high_watermark) or 0.0
    if equity_value <= 0 or watermark_value <= 0:
        return 0.0
    return equity_value / watermark_value - 1


def drawdown_gear(current_drawdown: Any) -> int:
    drawdown = _drawdown_ratio(current_drawdown)
    if drawdown > -0.06:
        return 0
    if drawdown > -0.12:
        return 1
    if drawdown > -0.18:
        return 2
    if drawdown > -0.24:
        return 3
    return 4


def calculate_drawdown_gear(current_drawdown: Any) -> int:
    return drawdown_gear(current_drawdown)


def _bounded_gear(value: Any) -> int | None:
    gear = _int(value)
    if gear is None:
        return None
    return max(0, min(gear, 4))


def market_gear(
    market_score: Any,
    extreme_selloff: Any = False,
    liquidity_crisis: Any = False,
    major_range_break_warning: Any = False,
    market_gear_value: Any = None,
    major_structure_break_warning: Any = False,
) -> int:
    if (
        _bool(extreme_selloff)
        or _bool(liquidity_crisis)
        or _bool(major_range_break_warning)
        or _bool(major_structure_break_warning)
    ):
        return 4
    manual_gear = _bounded_gear(market_gear_value)
    if manual_gear is not None:
        return manual_gear
    score_value = _int(market_score)
    score = max(0, min(score_value if score_value is not None else 50, 100))
    if score >= 90:
        return 0
    if score >= 70:
        return 1
    if score >= 50:
        return 2
    if score >= 30:
        return 3
    return 4


def personal_gear(personal_state_score: Any) -> int:
    score_value = _int(personal_state_score)
    score = max(0, min(score_value if score_value is not None else 60, 100))
    if score >= 80:
        return 1
    if score >= 60:
        return 2
    if score >= 40:
        return 3
    return 4


def sleep_score_from_hours(value: Any) -> int | None:
    hours = _float(value)
    if hours is None:
        return None
    if hours >= 7:
        return 0
    if hours >= 6:
        return 5
    if hours >= 5:
        return 10
    return 15


def calculate_sleep_score(value: Any) -> int | None:
    return sleep_score_from_hours(value)


def personal_risk_gear(personal_risk_score: Any) -> int:
    score_value = _float(personal_risk_score)
    score = max(0.0, min(score_value if score_value is not None else 40.0, 100.0))
    if score <= 20:
        return 0
    if score <= 35:
        return 1
    if score <= 50:
        return 2
    if score <= 65:
        return 3
    return 4


def personal_gear_label(gear: Any) -> str:
    labels = {
        0: "0档 状态健康",
        1: "1档 轻微风险",
        2: "2档 明显风险",
        3: "3档 高风险",
        4: "4档 黑色状态",
    }
    return labels.get(_bounded_gear(gear), "未知个人状态")


def _has_personal_risk_inputs(data: dict[str, Any]) -> bool:
    if data.get("personal_risk_score") is not None or data.get("sleep_hours") is not None:
        return True
    if any(data.get(field) is not None for field in PERSONAL_SCORE_FIELDS):
        return True
    return any(
        data.get(alias) is not None
        for aliases in PERSONAL_OPTION_ALIASES.values()
        for alias in aliases
    )


def _score_from_option(field: str, data: dict[str, Any]) -> int | None:
    direct_score = _int(data.get(field))
    if direct_score is not None:
        return direct_score
    for alias in PERSONAL_OPTION_ALIASES.get(field, []):
        option = _text(data.get(alias))
        if option:
            return PERSONAL_SCORE_OPTIONS.get(field, {}).get(option)
    return None


def _previous_day_loss(data: dict[str, Any]) -> float | None:
    for key in ["prev_day_loss_pct", "previous_day_loss_pct", "prev_day_return", "previous_day_return", "prev_day_loss"]:
        value = _float(data.get(key))
        if value is None:
            continue
        if abs(value) > 1:
            value = value / 100
        if "loss" in key and value > 0:
            value = -value
        return value
    return None


def _triggered_personal_vetoes(data: dict[str, Any], scores: dict[str, int]) -> dict[str, Any]:
    reasons: list[str] = []
    veto_min_gear = 0

    def trigger(gear: int, reason: str) -> None:
        nonlocal veto_min_gear
        veto_min_gear = max(veto_min_gear, gear)
        reasons.append(reason)

    sleep_hours = _float(data.get("sleep_hours"))
    veto_sleep_lt4 = _bool(data.get("veto_sleep_lt4")) or (sleep_hours is not None and sleep_hours < 4)
    if veto_sleep_lt4:
        trigger(2, "睡眠低于4小时 -> 最低2档")

    previous_loss = _previous_day_loss(data)
    veto_prev_loss_8 = _bool(data.get("veto_prev_loss_8")) or (previous_loss is not None and previous_loss <= -0.08)
    veto_prev_loss_5 = _bool(data.get("veto_prev_loss_5")) or veto_prev_loss_8 or (previous_loss is not None and previous_loss <= -0.05)
    if veto_prev_loss_8:
        trigger(3, "前一日单日亏损超过-8% -> 最低3档")
    elif veto_prev_loss_5:
        trigger(2, "前一日单日亏损超过-5% -> 最低2档")

    veto_two_days_off_plan = _bool(data.get("veto_two_days_off_plan"))
    if veto_two_days_off_plan:
        trigger(3, "连续2天模式外交易 -> 最低3档")

    veto_major_event_recent = _bool(data.get("veto_major_event_recent"))
    if veto_major_event_recent:
        trigger(1, "重大情绪事件后3-5个交易日 -> 至少1档")

    fomo_score = scores.get("fomo_score", 0)
    veto_uncontrollable_urge = _bool(data.get("veto_uncontrollable_urge")) or fomo_score >= 15
    veto_revenge_trading = _bool(data.get("veto_revenge_trading")) or fomo_score >= 10 or veto_uncontrollable_urge
    if veto_uncontrollable_urge:
        trigger(4, "自己承认控制不住想交易 -> 4档")
    elif veto_revenge_trading:
        trigger(2, "明显想赚回来 -> 至少2档")

    manual_min_gear = _bounded_gear(data.get("veto_min_gear"))
    if manual_min_gear is not None and manual_min_gear > veto_min_gear:
        trigger(manual_min_gear, f"手动最低个人风控 -> 至少{manual_min_gear}档")

    return {
        "veto_sleep_lt4": veto_sleep_lt4,
        "veto_prev_loss_5": veto_prev_loss_5,
        "veto_prev_loss_8": veto_prev_loss_8,
        "veto_two_days_off_plan": veto_two_days_off_plan,
        "veto_major_event_recent": veto_major_event_recent,
        "veto_revenge_trading": veto_revenge_trading,
        "veto_uncontrollable_urge": veto_uncontrollable_urge,
        "veto_min_gear": veto_min_gear,
        "veto_reasons": "；".join(dict.fromkeys(reasons)),
    }


def calculate_personal_risk_score(data: dict[str, Any]) -> dict[str, Any]:
    scores: dict[str, int] = {}
    sleep_score = _int(data.get("sleep_score"))
    if sleep_score is None:
        sleep_score = sleep_score_from_hours(data.get("sleep_hours"))
    scores["sleep_score"] = max(0, sleep_score or 0)
    for field in PERSONAL_SCORE_FIELDS:
        if field == "sleep_score":
            continue
        scores[field] = max(0, _score_from_option(field, data) or 0)

    explicit_risk_score = _float(data.get("personal_risk_score"))
    risk_score = min(100.0, max(0.0, explicit_risk_score if explicit_risk_score is not None else float(sum(scores.values()))))
    state_score = max(0, int(round(100 - risk_score)))
    veto_summary = _triggered_personal_vetoes(data, scores)
    gear = personal_risk_gear(risk_score)
    explicit_gear = _bounded_gear(data.get("personal_gear"))
    veto_min_gear = _bounded_gear(veto_summary.get("veto_min_gear"))
    if explicit_gear is not None:
        gear = max(gear, explicit_gear)
    if veto_min_gear is not None:
        gear = max(gear, veto_min_gear)
    return {
        **scores,
        "scores": scores,
        "personal_risk_score": risk_score,
        "personal_state_score": state_score,
        "personal_gear": gear,
        **veto_summary,
    }


def _personal_score_value(data: dict[str, Any]) -> int | None:
    if _has_personal_risk_inputs(data):
        return calculate_personal_risk_score(data)["personal_state_score"]
    return _int(data.get("personal_state_score"))


def personal_gear_from_checkin(data: dict[str, Any]) -> int:
    if _has_personal_risk_inputs(data):
        gear = int(calculate_personal_risk_score(data)["personal_gear"])
    else:
        gear = personal_gear(_personal_score_value(data))
    explicit_gear = _bounded_gear(data.get("personal_gear"))
    veto_min_gear = _bounded_gear(data.get("veto_min_gear"))
    if explicit_gear is not None:
        gear = max(gear, explicit_gear)
    if veto_min_gear is not None:
        gear = max(gear, veto_min_gear)
    return gear


def _normal_position_limit(data: dict[str, Any]) -> float:
    value = _float(data.get("normal_position_limit"))
    if value is None:
        value = _float(data.get("normal_position_ratio"))
    if value is None:
        value = 1.0
    if value > 1:
        value = value / 100
    return max(0.0, min(value, 1.0))


def final_gear_action_policy(final_gear: int, data: dict[str, Any] | None = None) -> dict[str, Any]:
    data = data or {}
    policy = dict(GEAR_POLICIES[final_gear])
    normal_position_limit = _normal_position_limit(data)
    fixed_limit = policy.get("fixed_max_position_limit")
    if fixed_limit is not None:
        max_position_limit = float(fixed_limit)
    else:
        factor = _float(policy.get("position_limit_factor")) or 0.0
        max_position_limit = normal_position_limit * factor
        cap = _float(policy.get("position_limit_cap"))
        if cap is not None:
            max_position_limit = min(max_position_limit, cap)
    max_position_limit = max(0.0, min(max_position_limit, 1.0))
    policy["normal_position_limit"] = normal_position_limit
    policy["max_position_limit"] = max_position_limit
    policy["recommended_max_position_ratio"] = max_position_limit
    return policy


def risk_actions_by_gear(final_gear: int, data: dict[str, Any] | None = None) -> dict[str, Any]:
    gear = _bounded_gear(final_gear)
    return final_gear_action_policy(gear if gear is not None else 0, data)


def market_veto_reasons(data: dict[str, Any]) -> list[str]:
    labels = [label for key, label in MARKET_VETO_LABELS.items() if _bool(data.get(key))]
    return list(dict.fromkeys(labels))


def extreme_market_risk(data: dict[str, Any]) -> bool:
    return bool(market_veto_reasons(data))


def calculate_final_risk_gear(data: dict[str, Any]) -> dict[str, Any]:
    veto_reasons = market_veto_reasons(data)
    drawdown_value = data.get("current_drawdown")
    market_score_value = data.get("market_score")
    personal_score_value = _personal_score_value(data)
    drawdown_value_gear = drawdown_gear(drawdown_value)
    market_value_gear = market_gear(
        market_score_value,
        data.get("extreme_selloff"),
        data.get("liquidity_crisis"),
        data.get("major_range_break_warning"),
        data.get("market_gear"),
        data.get("major_structure_break_warning"),
    )
    personal_value_gear = personal_gear_from_checkin(data)
    final_gear = max(drawdown_value_gear, market_value_gear, personal_value_gear)
    policy = final_gear_action_policy(final_gear, data)
    reason = (
        f"final_gear=max(drawdown_gear={drawdown_value_gear}, "
        f"market_gear={market_value_gear}, personal_gear={personal_value_gear})={final_gear}。"
    )
    if veto_reasons:
        reason += f" 市场一票否决已触发：{'、'.join(veto_reasons)}，market_gear=4。"
    else:
        reason += " 未触发市场一票否决。"
    market_score = _int(market_score_value)
    personal_score = _int(personal_score_value)
    personal_summary = calculate_personal_risk_score(data) if _has_personal_risk_inputs(data) else {}
    personal_veto_reasons = _text(personal_summary.get("veto_reasons"))
    if personal_veto_reasons:
        reason += f" 个人状态一票否决已触发：{personal_veto_reasons}。"
    return {
        "current_drawdown": _float(drawdown_value),
        "market_score": market_score if market_score is not None else 50,
        "personal_state_score": personal_score if personal_score is not None else 60,
        "drawdown_gear": drawdown_value_gear,
        "market_gear": market_value_gear,
        "personal_gear": personal_value_gear,
        "final_gear": final_gear,
        "extreme_market_risk": bool(veto_reasons),
        "extreme_risk_note": _text(data.get("extreme_risk_note")),
        "personal_veto_min_gear": personal_summary.get("veto_min_gear"),
        "personal_veto_reasons": personal_veto_reasons,
        "market_veto_triggered": bool(veto_reasons),
        "market_veto_reasons": "、".join(veto_reasons),
        "reason": reason,
        **policy,
    }


def _daily_nav_drawdown_values(con, account_id: str, gear_date: date) -> dict[str, Any] | None:
    columns = _table_columns(con, "daily_nav")
    if not {"nav_date", "total_assets"}.issubset(columns):
        return None

    filters = ["nav_date <= ?"]
    params: list[Any] = [gear_date]
    if "account_id" in columns:
        filters.append("COALESCE(account_id, ?) = ?")
        params.extend([DEFAULT_ACCOUNT_ID, account_id])

    df = con.execute(
        f"""
        SELECT nav_date, total_assets
        FROM daily_nav
        WHERE {" AND ".join(filters)}
          AND total_assets IS NOT NULL
        ORDER BY nav_date
        """,
        params,
    ).df()
    if df.empty:
        return None

    equity = _float(df.iloc[-1]["total_assets"])
    high_watermark = _float(df["total_assets"].max())
    current_drawdown = calculate_current_drawdown(equity, high_watermark)
    return {
        "equity": equity,
        "high_watermark": high_watermark,
        "current_drawdown": current_drawdown,
        "drawdown_gear": drawdown_gear(current_drawdown),
        "source": "daily_nav",
    }


def resolve_daily_drawdown_gear(con, account_id: str, gear_date: Any, data: dict[str, Any] | None = None) -> dict[str, Any]:
    data = data or {}
    resolved_date = _as_date(gear_date)
    if not _bool(data.get("force_manual")):
        nav_values = _daily_nav_drawdown_values(con, account_id, resolved_date)
        if nav_values:
            return {
                "account_id": account_id,
                "gear_date": resolved_date,
                "drawdown_date": resolved_date,
                **nav_values,
            }

    equity = _float(data.get("equity"))
    high_watermark = _float(data.get("high_watermark"))
    current_drawdown = _float(data.get("current_drawdown"))
    if current_drawdown is None and equity is not None and high_watermark is not None:
        current_drawdown = calculate_current_drawdown(equity, high_watermark)
    current_drawdown = _drawdown_ratio(current_drawdown)
    return {
        "account_id": account_id,
        "gear_date": resolved_date,
        "drawdown_date": resolved_date,
        "equity": equity,
        "high_watermark": high_watermark,
        "current_drawdown": current_drawdown,
        "drawdown_gear": drawdown_gear(current_drawdown),
        "source": "manual",
    }


def _upsert_account_date(
    con,
    table_name: str,
    id_column: str,
    date_column: str,
    values: dict[str, Any],
) -> str:
    account_id = _account_id(values.get("account_id"))
    row = con.execute(
        f"""
        SELECT {id_column}
        FROM {table_name}
        WHERE {date_column} = ? AND COALESCE(account_id, ?) = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [values[date_column], DEFAULT_ACCOUNT_ID, account_id],
    ).fetchone()
    record_id = str(row[0]) if row else str(uuid.uuid4())
    write_values = dict(values)
    write_values["account_id"] = account_id
    columns = list(write_values.keys())
    params = [write_values[column] for column in columns]
    if row:
        assignments = ", ".join(f"{column} = ?" for column in columns)
        con.execute(
            f"UPDATE {table_name} SET {assignments}, updated_at = current_timestamp WHERE {id_column} = ?",
            [*params, record_id],
        )
    else:
        insert_columns = [id_column, *columns]
        con.execute(
            f"""
            INSERT INTO {table_name} ({", ".join(insert_columns)}, created_at, updated_at)
            VALUES ({", ".join(["?"] * len(insert_columns))}, current_timestamp, current_timestamp)
            """,
            [record_id, *params],
        )
    return record_id


def _get_account_date_row(con, table_name: str, date_column: str, target_date: Any, account_id: str) -> dict[str, Any] | None:
    ensure_risk_control_schema(con)
    df = con.execute(
        f"""
        SELECT *
        FROM {table_name}
        WHERE {date_column} = ? AND COALESCE(account_id, ?) = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [_as_date(target_date), DEFAULT_ACCOUNT_ID, _account_id(account_id)],
    ).df()
    if df.empty:
        return None
    return _row_dict(df.iloc[0].to_dict())


def _personal_checkin_values(
    data: dict[str, Any],
    account_id: str,
    checkin_date: date,
    human_note: str = "",
) -> dict[str, Any]:
    sleep_hours = _float(data.get("sleep_hours"))
    risk_summary = calculate_personal_risk_score(data) if _has_personal_risk_inputs(data) else {}
    personal_state_score = int(risk_summary.get("personal_state_score") or (_personal_score_value(data) or 60))
    personal_risk_score = float(risk_summary.get("personal_risk_score") or max(0, 100 - personal_state_score))
    personal_gear_value = int(risk_summary.get("personal_gear") if risk_summary.get("personal_gear") is not None else personal_gear_from_checkin(data))
    veto_min_gear = risk_summary.get("veto_min_gear")
    if veto_min_gear is None:
        veto_min_gear = _bounded_gear(data.get("veto_min_gear"))

    values = {
        "account_id": account_id,
        "checkin_date": checkin_date,
        "sleep_hours": sleep_hours,
        "personal_risk_score": personal_risk_score,
        "personal_state_score": personal_state_score,
        "personal_gear": personal_gear_value,
        "veto_sleep_lt4": bool(risk_summary.get("veto_sleep_lt4")) or _bool(data.get("veto_sleep_lt4")) or (sleep_hours is not None and sleep_hours < 4),
        "veto_min_gear": veto_min_gear,
        "veto_reasons": _text(risk_summary.get("veto_reasons")),
        "notes": _text(data.get("notes") or human_note),
        "gear_label": personal_gear_label(personal_gear_value),
        "trading_permission": GEAR_POLICIES[max(1, personal_gear_value)]["trading_permission"],
        "human_note": human_note,
    }
    for field in PERSONAL_SCORE_FIELDS:
        values[field] = int((risk_summary.get("scores") or {}).get(field) or (_int(data.get(field)) or 0))
    for field in PERSONAL_VETO_FIELDS:
        if field != "veto_sleep_lt4":
            values[field] = bool(risk_summary.get(field)) if field in risk_summary else _bool(data.get(field))
    return values


def upsert_daily_personal_risk_checkin(con, data: dict[str, Any]) -> str:
    ensure_risk_control_schema(con)
    account_id = _account_id(data.get("account_id"))
    checkin_date = _as_date(data.get("checkin_date") or data.get("assessment_date") or data.get("plan_date") or date.today())
    human_note = _text(data.get("human_note") or data.get("risk_note") or data.get("notes"))
    return _upsert_account_date(
        con,
        "daily_personal_risk_checkins",
        "checkin_id",
        "checkin_date",
        _personal_checkin_values(data, account_id, checkin_date, human_note),
    )


def upsert_personal_risk_checkin(con, data: dict[str, Any]) -> str:
    return upsert_daily_personal_risk_checkin(con, data)


def get_daily_personal_risk_checkin(con, checkin_date: Any, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    return _get_account_date_row(con, "daily_personal_risk_checkins", "checkin_date", checkin_date, account_id)


def upsert_daily_drawdown_gear(con, data: dict[str, Any]) -> str:
    ensure_risk_control_schema(con)
    account_id = _account_id(data.get("account_id"))
    gear_date = _as_date(data.get("gear_date") or data.get("assessment_date") or data.get("plan_date") or date.today())
    values = resolve_daily_drawdown_gear(con, account_id, gear_date, data)
    values["human_note"] = _text(data.get("human_note") or data.get("risk_note"))
    return _upsert_account_date(con, "daily_drawdown_gears", "drawdown_id", "gear_date", values)


def upsert_drawdown_gear(con, data: dict[str, Any]) -> str:
    return upsert_daily_drawdown_gear(con, data)


def get_daily_drawdown_gear(con, gear_date: Any, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    return _get_account_date_row(con, "daily_drawdown_gears", "gear_date", gear_date, account_id)


def _market_values(data: dict[str, Any], account_id: str, market_date: date, human_note: str = "") -> dict[str, Any]:
    explicit_gear = _bounded_gear(data.get("market_gear"))
    gear = market_gear(
        data.get("market_score"),
        data.get("extreme_selloff"),
        data.get("liquidity_crisis"),
        data.get("major_range_break_warning"),
        explicit_gear,
        data.get("major_structure_break_warning"),
    )
    veto_reasons = market_veto_reasons(data)
    return {
        "account_id": account_id,
        "market_date": market_date,
        "market_score": _int(data.get("market_score")),
        "market_gear": gear,
        "extreme_selloff": _bool(data.get("extreme_selloff")),
        "liquidity_crisis": _bool(data.get("liquidity_crisis")),
        "major_range_break_warning": _bool(data.get("major_range_break_warning")) or _bool(data.get("major_structure_break_warning")),
        "major_structure_break_warning": _bool(data.get("major_structure_break_warning")),
        "extreme_market_risk": bool(veto_reasons),
        "extreme_risk_note": _text(data.get("extreme_risk_note")),
        "market_veto_triggered": bool(veto_reasons),
        "market_veto_reasons": "、".join(veto_reasons),
        "human_note": human_note,
    }


def upsert_daily_market_gear(con, data: dict[str, Any]) -> str:
    ensure_risk_control_schema(con)
    account_id = _account_id(data.get("account_id"))
    market_date = _as_date(data.get("market_date") or data.get("assessment_date") or data.get("plan_date") or date.today())
    human_note = _text(data.get("human_note") or data.get("risk_note"))
    return _upsert_account_date(
        con,
        "daily_market_gears",
        "market_id",
        "market_date",
        _market_values(data, account_id, market_date, human_note),
    )


def upsert_market_gear(con, data: dict[str, Any]) -> str:
    return upsert_daily_market_gear(con, data)


def get_daily_market_gear(con, market_date: Any, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    return _get_account_date_row(con, "daily_market_gears", "market_date", market_date, account_id)


def _calculation_data_from_components(
    con,
    account_id: str,
    control_date: date,
    data: dict[str, Any],
) -> dict[str, Any]:
    drawdown_row = get_daily_drawdown_gear(con, control_date, account_id) or {}
    market_row = get_daily_market_gear(con, control_date, account_id) or {}
    personal_row = get_daily_personal_risk_checkin(con, control_date, account_id) or {}
    return {
        "current_drawdown": data.get("current_drawdown", drawdown_row.get("current_drawdown", 0)),
        "market_gear": data.get("market_gear", market_row.get("market_gear", 0)),
        "market_score": data.get("market_score", market_row.get("market_score")),
        "extreme_selloff": data.get("extreme_selloff", market_row.get("extreme_selloff", False)),
        "liquidity_crisis": data.get("liquidity_crisis", market_row.get("liquidity_crisis", False)),
        "major_range_break_warning": data.get("major_range_break_warning", market_row.get("major_range_break_warning", False)),
        "major_structure_break_warning": data.get("major_structure_break_warning", market_row.get("major_structure_break_warning", False)),
        "extreme_risk_note": data.get("extreme_risk_note", market_row.get("extreme_risk_note", "")),
        "personal_risk_score": data.get("personal_risk_score", personal_row.get("personal_risk_score", 0)),
        "personal_gear": data.get("personal_gear", personal_row.get("personal_gear")),
        "veto_min_gear": data.get("veto_min_gear", personal_row.get("veto_min_gear")),
        "normal_position_limit": data.get("normal_position_limit", data.get("normal_position_ratio", 0.8)),
    }


def _final_control_values(
    account_id: str,
    control_date: date,
    result: dict[str, Any],
    human_note: str = "",
) -> dict[str, Any]:
    return {
        "account_id": account_id,
        "control_date": control_date,
        "drawdown_gear": result["drawdown_gear"],
        "market_gear": result["market_gear"],
        "personal_gear": result["personal_gear"],
        "final_gear": result["final_gear"],
        "risk_level": result["risk_level"],
        "status": result["status"],
        "gear_label": result["gear_label"],
        "normal_position_limit": result["normal_position_limit"],
        "max_position_limit": result["max_position_limit"],
        "allow_new_position": result["allow_new_position"],
        "banned_actions": result["banned_actions"],
        "required_actions": result["required_actions"],
        "fixed_reminder": result["fixed_reminder"],
        "trading_permission": result["trading_permission"],
        "go_no_go": result["go_no_go"],
        "recommended_max_position_ratio": result["recommended_max_position_ratio"],
        "max_single_stock_ratio": result["max_single_stock_ratio"],
        "max_theme_ratio": result["max_theme_ratio"],
        "max_new_trades": result["max_new_trades"],
        "max_buy_trades": result["max_buy_trades"],
        "daily_loss_limit_pct": result["daily_loss_limit_pct"],
        "weekly_loss_limit_pct": result["weekly_loss_limit_pct"],
        "market_veto_triggered": result["market_veto_triggered"],
        "market_veto_reasons": result["market_veto_reasons"],
        "reason": result["reason"],
        "human_note": human_note,
    }


def upsert_daily_final_risk_control(con, data: dict[str, Any]) -> str:
    ensure_risk_control_schema(con)
    account_id = _account_id(data.get("account_id"))
    control_date = _as_date(data.get("control_date") or data.get("assessment_date") or data.get("plan_date") or date.today())
    calculation_data = _calculation_data_from_components(con, account_id, control_date, data)
    result = calculate_final_risk_gear(calculation_data)
    human_note = _text(data.get("human_note") or data.get("risk_note"))
    return _upsert_account_date(
        con,
        "daily_final_risk_controls",
        "control_id",
        "control_date",
        _final_control_values(account_id, control_date, result, human_note),
    )


def upsert_final_risk_control(con, data: dict[str, Any]) -> str:
    return upsert_daily_final_risk_control(con, data)


def upsert_daily_risk_assessment(con, data: dict[str, Any]) -> str:
    ensure_risk_control_schema(con)
    account_id = _account_id(data.get("account_id"))
    assessment_date = _as_date(data.get("assessment_date") or data.get("plan_date") or date.today())
    human_note = _text(data.get("human_note") or data.get("risk_note"))
    drawdown_values = resolve_daily_drawdown_gear(con, account_id, assessment_date, data)
    calculation_data = {**data, "current_drawdown": drawdown_values["current_drawdown"]}
    result = calculate_final_risk_gear(calculation_data)
    drawdown_values["drawdown_gear"] = result["drawdown_gear"]
    drawdown_values["human_note"] = human_note

    personal_values = _personal_checkin_values(calculation_data, account_id, assessment_date, human_note)
    personal_values["personal_state_score"] = result["personal_state_score"]
    personal_values["personal_gear"] = result["personal_gear"]
    personal_values["gear_label"] = personal_gear_label(result["personal_gear"])
    personal_values["trading_permission"] = result["trading_permission"]
    if not _has_personal_risk_inputs(data):
        personal_values["personal_risk_score"] = float(max(0, 100 - result["personal_state_score"]))

    _upsert_account_date(con, "daily_personal_risk_checkins", "checkin_id", "checkin_date", personal_values)
    _upsert_account_date(con, "daily_drawdown_gears", "drawdown_id", "gear_date", drawdown_values)
    _upsert_account_date(
        con,
        "daily_market_gears",
        "market_id",
        "market_date",
        _market_values(data, account_id, assessment_date, human_note),
    )
    return _upsert_account_date(
        con,
        "daily_final_risk_controls",
        "control_id",
        "control_date",
        _final_control_values(account_id, assessment_date, result, human_note),
    )


def get_daily_final_risk_control(con, control_date: Any, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    return _get_account_date_row(con, "daily_final_risk_controls", "control_date", control_date, account_id)


def save_daily_risk_review(con, data: dict[str, Any]) -> str:
    ensure_risk_control_schema(con)
    review_date = _as_date(data.get("review_date") or data.get("assessment_date") or date.today())
    return _upsert_account_date(
        con,
        "daily_risk_reviews",
        "review_id",
        "review_date",
        {
            "account_id": _account_id(data.get("account_id")),
            "review_date": review_date,
            "final_gear": _int(data.get("final_gear")),
            "daily_return": _float(data.get("daily_return")),
            "max_intraday_drawdown": _float(data.get("max_intraday_drawdown")),
            "had_off_plan_trade": _bool(data.get("had_off_plan_trade")),
            "violated_risk_gear": _bool(data.get("violated_risk_gear")),
            "influenced_by_external_info": _bool(data.get("influenced_by_external_info")),
            "worst_mistake": _text(data.get("worst_mistake")),
            "tomorrow_suggestion": _text(data.get("tomorrow_suggestion")),
            "notes": _text(data.get("notes")),
            "actual_risk_taken": _bool(data.get("actual_risk_taken")),
            "violated_control": _bool(data.get("violated_control")),
            "review_note": _text(data.get("review_note") or data.get("human_note")),
        },
    )


RISK_HISTORY_TABLES = {
    "daily_personal_risk_checkins": "checkin_date",
    "daily_drawdown_gears": "gear_date",
    "daily_market_gears": "market_date",
    "daily_final_risk_controls": "control_date",
    "daily_risk_reviews": "review_date",
}


def list_risk_table_records(
    con,
    table_name: str,
    account_id: str = DEFAULT_ACCOUNT_ID,
    date_from: Any | None = None,
    date_to: Any | None = None,
    limit: int = 500,
) -> pd.DataFrame:
    ensure_risk_control_schema(con)
    if table_name not in RISK_HISTORY_TABLES:
        raise ValueError(f"不支持的风控历史表：{table_name}")
    date_column = RISK_HISTORY_TABLES[table_name]
    filters = ["COALESCE(account_id, ?) = ?"]
    params: list[Any] = [DEFAULT_ACCOUNT_ID, _account_id(account_id)]
    if date_from is not None:
        filters.append(f"{date_column} >= ?")
        params.append(_as_date(date_from))
    if date_to is not None:
        filters.append(f"{date_column} <= ?")
        params.append(_as_date(date_to))
    safe_limit = max(1, int(limit or 500))
    return con.execute(
        f"""
        SELECT *
        FROM {table_name}
        WHERE {" AND ".join(filters)}
        ORDER BY {date_column} DESC, updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT {safe_limit}
        """,
        params,
    ).df()


def _daily_assessment_query(where_sql: str, order_sql: str = "") -> str:
    return f"""
        SELECT
            f.control_id AS assessment_id,
            f.account_id,
            f.control_date AS assessment_date,
            d.gear_date,
            d.equity,
            d.high_watermark,
            d.current_drawdown,
            d.source AS drawdown_source,
            m.market_score,
            p.sleep_hours,
            p.sleep_score,
            p.energy_score,
            p.emotion_score,
            p.event_score,
            p.fomo_score,
            p.money_pressure_score,
            p.plan_clarity_score,
            p.noise_score,
            p.discipline_score,
            p.no_trade_acceptance_score,
            p.personal_risk_score,
            p.personal_state_score,
            p.veto_sleep_lt4,
            p.veto_prev_loss_5,
            p.veto_prev_loss_8,
            p.veto_two_days_off_plan,
            p.veto_major_event_recent,
            p.veto_revenge_trading,
            p.veto_uncontrollable_urge,
            p.veto_min_gear,
            p.veto_reasons AS personal_veto_reasons,
            p.notes,
            f.drawdown_gear,
            f.market_gear,
            f.personal_gear,
            f.final_gear,
            f.risk_level,
            f.status,
            f.gear_label,
            f.normal_position_limit,
            f.max_position_limit,
            f.allow_new_position,
            f.banned_actions,
            f.required_actions,
            f.fixed_reminder,
            f.trading_permission,
            f.go_no_go,
            f.recommended_max_position_ratio,
            f.max_single_stock_ratio,
            f.max_theme_ratio,
            f.max_new_trades,
            f.max_buy_trades,
            f.daily_loss_limit_pct,
            f.weekly_loss_limit_pct,
            m.extreme_selloff,
            m.liquidity_crisis,
            m.major_range_break_warning,
            m.major_structure_break_warning,
            m.extreme_market_risk,
            m.extreme_risk_note,
            f.market_veto_triggered,
            f.market_veto_reasons,
            f.reason,
            f.human_note,
            f.created_at,
            f.updated_at
        FROM daily_final_risk_controls f
        LEFT JOIN daily_drawdown_gears d
            ON d.account_id = f.account_id AND d.gear_date = f.control_date
        LEFT JOIN daily_market_gears m
            ON m.account_id = f.account_id AND m.market_date = f.control_date
        LEFT JOIN daily_personal_risk_checkins p
            ON p.account_id = f.account_id AND p.checkin_date = f.control_date
        WHERE {where_sql}
        {order_sql}
    """


def get_daily_risk_assessment(con, assessment_date: Any, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    ensure_risk_control_schema(con)
    df = con.execute(
        _daily_assessment_query(
            "f.control_date = ? AND COALESCE(f.account_id, ?) = ?",
            "ORDER BY f.updated_at DESC NULLS LAST, f.created_at DESC NULLS LAST LIMIT 1",
        ),
        [_as_date(assessment_date), DEFAULT_ACCOUNT_ID, _account_id(account_id)],
    ).df()
    if df.empty:
        return None
    return _row_dict(df.iloc[0].to_dict())


def get_risk_control_for_date(con, control_date: Any, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    return get_daily_risk_assessment(con, control_date, account_id)


def get_latest_risk_assessment(con, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    ensure_risk_control_schema(con)
    df = con.execute(
        _daily_assessment_query(
            "COALESCE(f.account_id, ?) = ?",
            "ORDER BY f.control_date DESC, f.updated_at DESC NULLS LAST LIMIT 1",
        ),
        [DEFAULT_ACCOUNT_ID, _account_id(account_id)],
    ).df()
    if df.empty:
        return None
    return _row_dict(df.iloc[0].to_dict())


def list_risk_assessments(
    con,
    account_id: str = DEFAULT_ACCOUNT_ID,
    date_from: Any | None = None,
    date_to: Any | None = None,
    limit: int = 200,
) -> pd.DataFrame:
    ensure_risk_control_schema(con)
    filters = ["COALESCE(f.account_id, ?) = ?"]
    params: list[Any] = [DEFAULT_ACCOUNT_ID, _account_id(account_id)]
    if date_from is not None:
        filters.append("f.control_date >= ?")
        params.append(_as_date(date_from))
    if date_to is not None:
        filters.append("f.control_date <= ?")
        params.append(_as_date(date_to))
    safe_limit = max(1, int(limit or 200))
    return con.execute(
        _daily_assessment_query(
            " AND ".join(filters),
            f"ORDER BY f.control_date DESC, f.updated_at DESC NULLS LAST LIMIT {safe_limit}",
        ),
        params,
    ).df()
