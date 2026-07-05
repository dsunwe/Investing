from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
import plotly.graph_objects as go


DEFAULT_ACCOUNT_ID = "默认账户"
MOMENTUM_SCORE_MIN = -12.0
MOMENTUM_SCORE_MAX = 12.0
POTENTIAL_SCORE_MIN = -10.0
POTENTIAL_SCORE_MAX = 10.0

STAGE_MAPPINGS = [
    ("冰点期", 0, "低位起点；若次日不启动，需要反查冰点判断"),
    ("衰退期", 1, "市场赢面偏低，防守优先"),
    ("龙死亡期", 2, "总龙头大面，本轮周期结束"),
    ("弱启动", 3, "指数弱势中常见，赚钱效应集中"),
    ("正常启动", 4, "冰点后正常修复/启动"),
    ("强启动", 5, "启动当天直接高潮"),
    ("转弱期", 5, "高潮后开始走弱，风险上升"),
    ("主升期", 4, "启动后进入赚钱效应扩散阶段"),
    ("主升期延续", 6, "东汉西汉/次高位卡位后的延续"),
    ("半高潮期", 7, "可能以半高潮形式结束周期"),
    ("高潮期1", 8, "动能=12且势能=10"),
    ("高潮期2", 8, "首板、连板红盘比均>=0.8"),
]

PHASE_OPTIONS = [stage_name for stage_name, _, _ in STAGE_MAPPINGS]
SH_TREND_OPTIONS = ["", "up", "flat", "down", "震荡", "向上", "走平", "向下"]


def ensure_emotion_cycle_schema(con) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS cycle_stage_mappings (
            stage_name VARCHAR PRIMARY KEY,
            stage_score INTEGER,
            description TEXT,
            created_at TIMESTAMP,
            updated_at TIMESTAMP
        )
        """
    )
    _initialize_stage_mappings(con)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_emotion_cycle (
            record_id VARCHAR PRIMARY KEY,

            trade_date DATE,
            account_id VARCHAR,

            momentum_score DOUBLE,
            potential_score DOUBLE,

            cycle_stage VARCHAR,
            cycle_stage_score INTEGER,

            leader_exists BOOLEAN,
            leader_broken BOOLEAN,
            leader_big_loss BOOLEAN,

            sh_below_ma5 BOOLEAN,
            cyb_below_ma5 BOOLEAN,
            sh_trend_direction VARCHAR,

            note TEXT,

            created_at TIMESTAMP,
            updated_at TIMESTAMP
        )
        """
    )

def list_cycle_stage_mappings(con) -> pd.DataFrame:
    ensure_emotion_cycle_schema(con)
    return con.execute(
        """
        SELECT stage_name, stage_score, description, created_at, updated_at
        FROM cycle_stage_mappings
        ORDER BY stage_score, stage_name
        """
    ).df()


def get_cycle_stage_score(con, cycle_stage: str | None) -> int | None:
    ensure_emotion_cycle_schema(con)
    stage = _clean_text(cycle_stage)
    if not stage:
        return None
    row = con.execute(
        "SELECT stage_score FROM cycle_stage_mappings WHERE stage_name = ?",
        [stage],
    ).fetchone()
    return None if row is None else int(row[0])


def validate_momentum_score(value: Any) -> float | None:
    score = _coerce_float(value)
    if score is None:
        return None
    if score < MOMENTUM_SCORE_MIN or score > MOMENTUM_SCORE_MAX:
        raise ValueError("动能数值必须在 -12 到 12 之间")
    return score


def validate_potential_score(value: Any) -> float | None:
    score = _coerce_float(value)
    if score is None:
        return None
    if score < POTENTIAL_SCORE_MIN or score > POTENTIAL_SCORE_MAX:
        raise ValueError("势能数值必须在 -10 到 10 之间")
    return score


def upsert_daily_emotion_cycle(con, data: dict[str, Any]) -> str:
    ensure_emotion_cycle_schema(con)
    trade_date = _coerce_date(data.get("trade_date") or data.get("cycle_date") or date.today())
    account_id = _clean_text(data.get("account_id")) or DEFAULT_ACCOUNT_ID
    cycle_stage = _clean_text(data.get("cycle_stage") or data.get("phase"))
    cycle_stage_score = get_cycle_stage_score(con, cycle_stage)
    record = con.execute(
        """
        SELECT record_id
        FROM daily_emotion_cycle
        WHERE account_id = ? AND trade_date = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [account_id, trade_date],
    ).fetchone()
    values = {
        "record_id": record[0] if record else str(uuid.uuid4()),
        "trade_date": trade_date,
        "account_id": account_id,
        "momentum_score": validate_momentum_score(data.get("momentum_score")),
        "potential_score": validate_potential_score(data.get("potential_score")),
        "cycle_stage": cycle_stage,
        "cycle_stage_score": cycle_stage_score,
        "leader_exists": _coerce_bool(data.get("leader_exists")),
        "leader_broken": _coerce_bool(data.get("leader_broken")),
        "leader_big_loss": _coerce_bool(data.get("leader_big_loss")),
        "sh_below_ma5": _coerce_bool(data.get("sh_below_ma5")),
        "cyb_below_ma5": _coerce_bool(data.get("cyb_below_ma5")),
        "sh_trend_direction": _clean_text(data.get("sh_trend_direction")),
        "note": _clean_text(data.get("note")),
    }
    if record:
        con.execute(
            """
            UPDATE daily_emotion_cycle
            SET momentum_score = ?, potential_score = ?,
                cycle_stage = ?, cycle_stage_score = ?,
                leader_exists = ?, leader_broken = ?, leader_big_loss = ?,
                sh_below_ma5 = ?, cyb_below_ma5 = ?, sh_trend_direction = ?,
                note = ?, updated_at = now()
            WHERE record_id = ?
            """,
            [
                values["momentum_score"],
                values["potential_score"],
                values["cycle_stage"],
                values["cycle_stage_score"],
                values["leader_exists"],
                values["leader_broken"],
                values["leader_big_loss"],
                values["sh_below_ma5"],
                values["cyb_below_ma5"],
                values["sh_trend_direction"],
                values["note"],
                values["record_id"],
            ],
        )
    else:
        con.execute(
            """
            INSERT INTO daily_emotion_cycle (
                record_id, trade_date, account_id,
                momentum_score, potential_score,
                cycle_stage, cycle_stage_score,
                leader_exists, leader_broken, leader_big_loss,
                sh_below_ma5, cyb_below_ma5, sh_trend_direction,
                note, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, now(), now())
            """,
            [
                values["record_id"],
                values["trade_date"],
                values["account_id"],
                values["momentum_score"],
                values["potential_score"],
                values["cycle_stage"],
                values["cycle_stage_score"],
                values["leader_exists"],
                values["leader_broken"],
                values["leader_big_loss"],
                values["sh_below_ma5"],
                values["cyb_below_ma5"],
                values["sh_trend_direction"],
                values["note"],
            ],
        )
    return values["record_id"]


def get_daily_emotion_cycle(con, trade_date: Any, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    ensure_emotion_cycle_schema(con)
    day = _coerce_date(trade_date)
    df = con.execute(
        """
        SELECT *
        FROM daily_emotion_cycle
        WHERE account_id = ? AND trade_date = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [_clean_text(account_id) or DEFAULT_ACCOUNT_ID, day],
    ).df()
    if df.empty:
        return None
    return _row_to_dict(df.iloc[0])


def get_latest_emotion_cycle(con, account_id: str = DEFAULT_ACCOUNT_ID) -> dict[str, Any] | None:
    ensure_emotion_cycle_schema(con)
    df = con.execute(
        """
        SELECT *
        FROM daily_emotion_cycle
        WHERE account_id = ?
        ORDER BY trade_date DESC, updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [_clean_text(account_id) or DEFAULT_ACCOUNT_ID],
    ).df()
    if df.empty:
        return None
    return _row_to_dict(df.iloc[0])


def list_daily_emotion_cycle(
    con,
    account_id: str | None = DEFAULT_ACCOUNT_ID,
    date_from: Any | None = None,
    date_to: Any | None = None,
    limit: int | None = None,
) -> pd.DataFrame:
    ensure_emotion_cycle_schema(con)
    clauses: list[str] = []
    params: list[Any] = []
    if account_id:
        clauses.append("account_id = ?")
        params.append(_clean_text(account_id) or DEFAULT_ACCOUNT_ID)
    if date_from is not None:
        clauses.append("trade_date >= ?")
        params.append(_coerce_date(date_from))
    if date_to is not None:
        clauses.append("trade_date <= ?")
        params.append(_coerce_date(date_to))
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    limit_sql = "LIMIT ?" if limit is not None else ""
    if limit is not None:
        params.append(int(limit))
    df = con.execute(
        f"""
        SELECT *
        FROM daily_emotion_cycle
        {where_sql}
        ORDER BY trade_date DESC
        {limit_sql}
        """,
        params,
    ).df()
    if df.empty:
        return df
    return df.sort_values("trade_date").reset_index(drop=True)


def delete_daily_emotion_cycle(con, record_id: str) -> None:
    raise ValueError("兼容模式下不允许删除已有情绪周期记录")


def _prepare_daily_chart_data(df: pd.DataFrame) -> tuple[pd.DataFrame, list[int], list[str]]:
    data = df.sort_values("trade_date").copy()
    data["chart_date"] = pd.to_datetime(data["trade_date"]).dt.date.map(lambda value: value.isoformat())
    chart_positions = list(range(len(data)))
    chart_dates = data["chart_date"].tolist()
    data["chart_position"] = chart_positions
    return data, chart_positions, chart_dates


def _manual_date_xaxis(chart_positions: list[int], chart_dates: list[str]) -> dict[str, Any]:
    return {
        "type": "linear",
        "tickmode": "array",
        "tickvals": chart_positions,
        "ticktext": chart_dates,
    }


def build_momentum_potential_chart(df: pd.DataFrame):
    fig = go.Figure()
    if df is None or df.empty:
        fig.update_layout(
            height=360,
            margin=dict(l=10, r=10, t=30, b=10),
            xaxis=_manual_date_xaxis([], []),
            yaxis=dict(range=[MOMENTUM_SCORE_MIN, MOMENTUM_SCORE_MAX], zeroline=True),
        )
        return fig
    data, chart_positions, chart_dates = _prepare_daily_chart_data(df)
    hover_data = data[["chart_date", "momentum_score", "potential_score", "cycle_stage", "cycle_stage_score"]]
    fig.add_trace(
        go.Scatter(
            x=data["chart_position"],
            y=data["momentum_score"],
            name="动能",
            mode="lines+markers",
            customdata=hover_data,
            hovertemplate=(
                "trade_date=%{customdata[0]}<br>"
                "momentum_score=%{customdata[1]}<br>"
                "potential_score=%{customdata[2]}<br>"
                "cycle_stage=%{customdata[3]}<br>"
                "cycle_stage_score=%{customdata[4]}<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=data["chart_position"],
            y=data["potential_score"],
            name="势能",
            mode="lines+markers",
            customdata=hover_data,
            hovertemplate=(
                "trade_date=%{customdata[0]}<br>"
                "momentum_score=%{customdata[1]}<br>"
                "potential_score=%{customdata[2]}<br>"
                "cycle_stage=%{customdata[3]}<br>"
                "cycle_stage_score=%{customdata[4]}<extra></extra>"
            ),
        )
    )
    fig.add_hline(y=0, line_dash="dash", annotation_text="中性线")
    fig.update_layout(
        height=380,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis=_manual_date_xaxis(chart_positions, chart_dates),
        yaxis=dict(range=[MOMENTUM_SCORE_MIN, MOMENTUM_SCORE_MAX], zeroline=True),
    )
    return fig


def build_cycle_stage_score_chart(df: pd.DataFrame):
    fig = go.Figure()
    if df is None or df.empty:
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10), xaxis=_manual_date_xaxis([], []))
        return fig
    data, chart_positions, chart_dates = _prepare_daily_chart_data(df)
    fig.add_trace(
        go.Scatter(
            x=data["chart_position"],
            y=data["cycle_stage_score"],
            name="阶段分",
            mode="lines+markers",
            customdata=data[["chart_date", "cycle_stage"]],
            hovertemplate="日期=%{customdata[0]}<br>阶段分=%{y}<br>阶段=%{customdata[1]}<extra></extra>",
        )
    )
    fig.update_layout(
        height=300,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis=_manual_date_xaxis(chart_positions, chart_dates),
    )
    return fig


def get_latest_emotion_cycle_entry(
    con,
    as_of_date: Any | None = None,
    account_id: str = DEFAULT_ACCOUNT_ID,
) -> dict[str, Any] | None:
    ensure_emotion_cycle_schema(con)
    day = _coerce_date(as_of_date or date.today())
    df = con.execute(
        """
        SELECT *
        FROM daily_emotion_cycle
        WHERE account_id = ? AND trade_date <= ?
        ORDER BY trade_date DESC, updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [_clean_text(account_id) or DEFAULT_ACCOUNT_ID, day],
    ).df()
    if df.empty:
        return None
    return _row_to_dict(df.iloc[0])


def get_premarket_emotion_factor(
    con,
    plan_date: Any | None = None,
    account_id: str = DEFAULT_ACCOUNT_ID,
) -> dict[str, Any]:
    day = _coerce_date(plan_date or date.today())
    source_cutoff = _premarket_emotion_source_cutoff(day)
    latest = get_latest_emotion_cycle_entry(con, source_cutoff, account_id)
    if latest is None:
        return {
            "available": False,
            "trade_date": None,
            "cycle_date": None,
            "expected_source_date": source_cutoff,
            "account_id": _clean_text(account_id) or DEFAULT_ACCOUNT_ID,
            "phase": "",
            "cycle_stage": "",
            "cycle_stage_score": None,
            "momentum_score": None,
            "potential_score": None,
            "days_old": None,
            "is_stale": False,
            "summary": "暂无情绪周期记录。",
            "note": "",
        }
    trade_day = _coerce_date(latest["trade_date"])
    days_old = max((day - trade_day).days, 0)
    cycle_stage = latest.get("cycle_stage") or "未标注"
    momentum = latest.get("momentum_score")
    potential = latest.get("potential_score")
    summary_parts = [f"阶段：{cycle_stage}"]
    if latest.get("cycle_stage_score") is not None:
        summary_parts.append(f"阶段分：{int(latest['cycle_stage_score'])}")
    if momentum is not None:
        summary_parts.append(f"动能：{float(momentum):.1f}")
    if potential is not None:
        summary_parts.append(f"势能：{float(potential):.1f}")
    if latest.get("leader_big_loss"):
        summary_parts.append("龙头大面")
    elif latest.get("leader_broken"):
        summary_parts.append("龙头断板")
    elif latest.get("leader_exists"):
        summary_parts.append("存在龙头")
    if latest.get("sh_below_ma5"):
        summary_parts.append("上证低于5日线")
    if latest.get("cyb_below_ma5"):
        summary_parts.append("创业板低于5日线")
    if days_old:
        summary_parts.append(f"记录距盘前 {days_old} 天")
    return {
        "available": True,
        "trade_date": trade_day,
        "cycle_date": trade_day,
        "expected_source_date": source_cutoff,
        "account_id": latest.get("account_id"),
        "phase": cycle_stage,
        "cycle_stage": cycle_stage,
        "cycle_stage_score": latest.get("cycle_stage_score"),
        "momentum_score": momentum,
        "potential_score": potential,
        "leader_exists": latest.get("leader_exists"),
        "leader_broken": latest.get("leader_broken"),
        "leader_big_loss": latest.get("leader_big_loss"),
        "sh_below_ma5": latest.get("sh_below_ma5"),
        "cyb_below_ma5": latest.get("cyb_below_ma5"),
        "sh_trend_direction": latest.get("sh_trend_direction"),
        "days_old": days_old,
        "is_stale": days_old > 3,
        "summary": "；".join(summary_parts),
        "note": latest.get("note") or "",
        "entry": latest,
    }


def get_emotion_cycle_summary_for_premarket(
    con,
    plan_date: Any,
    account_id: str = DEFAULT_ACCOUNT_ID,
) -> dict[str, Any]:
    ensure_emotion_cycle_schema(con)
    day = _coerce_date(plan_date)
    source_cutoff = _premarket_emotion_source_cutoff(day)
    record = get_latest_emotion_cycle_entry(con, source_cutoff, account_id)
    if record is None:
        return {
            "source_date": None,
            "expected_source_date": source_cutoff,
            "is_exact_date": False,
            "is_expected_source_date": False,
            "days_old": None,
            "momentum_score": None,
            "potential_score": None,
            "cycle_stage": None,
            "cycle_stage_score": None,
            "leader_exists": None,
            "leader_broken": None,
            "leader_big_loss": None,
            "sh_below_ma5": None,
            "cyb_below_ma5": None,
            "sh_trend_direction": None,
            "note": None,
        }
    source_date = _coerce_date(record.get("trade_date"))
    return {
        "source_date": source_date,
        "expected_source_date": source_cutoff,
        "is_exact_date": source_date == day,
        "is_expected_source_date": source_date == source_cutoff,
        "days_old": max((day - source_date).days, 0),
        "momentum_score": record.get("momentum_score"),
        "potential_score": record.get("potential_score"),
        "cycle_stage": record.get("cycle_stage"),
        "cycle_stage_score": record.get("cycle_stage_score"),
        "leader_exists": record.get("leader_exists"),
        "leader_broken": record.get("leader_broken"),
        "leader_big_loss": record.get("leader_big_loss"),
        "sh_below_ma5": record.get("sh_below_ma5"),
        "cyb_below_ma5": record.get("cyb_below_ma5"),
        "sh_trend_direction": record.get("sh_trend_direction"),
        "note": record.get("note"),
    }


def generate_emotion_cycle_markdown(
    con,
    as_of_date: Any | None = None,
    account_id: str = DEFAULT_ACCOUNT_ID,
) -> str:
    factor = get_premarket_emotion_factor(con, as_of_date or date.today(), account_id)
    day = _coerce_date(as_of_date or date.today())
    lines = [f"# {day.isoformat()} 情绪周期面板", ""]
    if not factor["available"]:
        lines.append("暂无情绪周期记录。")
        return "\n".join(lines)
    entry = factor["entry"]
    rows = [
        ("记录日期", entry.get("trade_date")),
        ("账户", entry.get("account_id")),
        ("情绪周期阶段", entry.get("cycle_stage")),
        ("阶段分", entry.get("cycle_stage_score")),
        ("动能评分", _fmt_score(entry.get("momentum_score"))),
        ("势能评分", _fmt_score(entry.get("potential_score"))),
        ("存在龙头", _fmt_bool(entry.get("leader_exists"))),
        ("龙头断板", _fmt_bool(entry.get("leader_broken"))),
        ("龙头大面", _fmt_bool(entry.get("leader_big_loss"))),
        ("上证低于5日线", _fmt_bool(entry.get("sh_below_ma5"))),
        ("创业板低于5日线", _fmt_bool(entry.get("cyb_below_ma5"))),
        ("上证趋势方向", entry.get("sh_trend_direction")),
        ("备注", entry.get("note")),
    ]
    lines.extend(["| 项目 | 内容 |", "| - | - |"])
    for key, value in rows:
        lines.append(f"| {key} | {_md_value(value)} |")
    lines.extend(["", "> 本模块只记录手工环境判断，不抓行情、不调用外部 AI、不自动生成交易候选。"])
    return "\n".join(lines)


def _premarket_emotion_source_cutoff(plan_date: date) -> date:
    return plan_date - timedelta(days=1)


def _initialize_stage_mappings(con) -> None:
    for stage_name, stage_score, description in STAGE_MAPPINGS:
        con.execute(
            """
            INSERT INTO cycle_stage_mappings (
                stage_name, stage_score, description, created_at, updated_at
            )
            VALUES (?, ?, ?, now(), now())
            ON CONFLICT(stage_name) DO NOTHING
            """,
            [stage_name, stage_score, description],
        )


def _coerce_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return pd.to_datetime(value).date()


def _coerce_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return float(value)


def _coerce_bool(value: Any) -> bool | None:
    if value is None or value == "":
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "是"}:
        return True
    if text in {"0", "false", "no", "n", "否"}:
        return False
    return None


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return text or None


def _row_to_dict(row: pd.Series) -> dict[str, Any]:
    result = row.to_dict()
    for key, value in list(result.items()):
        try:
            if pd.isna(value):
                result[key] = None
        except (TypeError, ValueError):
            pass
    return result


def _fmt_score(value: Any) -> str:
    if value is None:
        return "-"
    return f"{float(value):.1f}"


def _fmt_bool(value: Any) -> str:
    if value is None:
        return "-"
    return "是" if bool(value) else "否"


def _md_value(value: Any) -> str:
    if value is None or value == "":
        return "-"
    return str(value).replace("|", "\\|").replace("\n", "<br>")


# Backward-compatible aliases for the first MVP page draft.
upsert_emotion_cycle_entry = upsert_daily_emotion_cycle
get_emotion_cycle_entry = get_daily_emotion_cycle
list_emotion_cycle_entries = list_daily_emotion_cycle
