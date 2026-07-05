from __future__ import annotations

import uuid
from typing import Any

import pandas as pd


TIER_ROWS = [
    ("hang", "夯爆了", 100, 1, "极高质量，强相关，有独立信息增量，必须关注", "must_watch"),
    ("top", "顶级", 80, 2, "高质量，长期有参考价值，优先关注", "priority"),
    ("elite", "人上人", 60, 3, "有价值，但需要筛选场景", "normal"),
    ("npc", "NPC", 35, 4, "泛泛而谈、参考有限，默认折叠", "filter"),
    ("bad", "拉完了", 10, 5, "噪音或误导，默认过滤或静音", "mute"),
]

TIER_NAMES = [row[1] for row in TIER_ROWS]
TIER_CODE_TO_NAME = {row[0]: row[1] for row in TIER_ROWS}
TIER_NAME_TO_CODE = {row[1]: row[0] for row in TIER_ROWS}
TIER_NAME_TO_CODE["夯"] = "hang"

MARKET_SCOPE_OPTIONS = ["A股", "美股", "港股", "期货", "可转债", "ETF", "跨市场", "其他"]
TRADING_STYLE_OPTIONS = ["价值投资", "趋势交易", "技术分析", "短线交易", "打板", "低吸", "半路", "情绪周期", "基本面研究", "宏观择时", "其他"]
VISIBILITY_OPTIONS = ["always", "matched_only", "hidden"]
ATTENTION_POLICY_OPTIONS = ["must_watch", "normal", "filter", "mute"]

__all__ = [
    "TIER_NAMES",
    "MARKET_SCOPE_OPTIONS",
    "TRADING_STYLE_OPTIONS",
    "VISIBILITY_OPTIONS",
    "ATTENTION_POLICY_OPTIONS",
    "ensure_source_rating_schema",
    "tier_to_score",
    "list_source_rating_tiers",
    "upsert_information_source",
    "list_information_sources",
    "get_information_source",
    "soft_delete_information_source",
    "hard_delete_information_source",
    "sync_sources_from_snowball_authors",
    "tier_name",
]


SOURCE_RATING_TIERS_SQL = """
CREATE TABLE IF NOT EXISTS source_rating_tiers (
    tier_name VARCHAR PRIMARY KEY,
    score INTEGER,
    sort_order INTEGER,
    description TEXT,
    default_policy TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""

INFORMATION_SOURCES_SQL = """
CREATE TABLE IF NOT EXISTS information_sources (
    source_id VARCHAR PRIMARY KEY,

    source_name VARCHAR,
    source_type VARCHAR,
    platform VARCHAR,
    handle VARCHAR,
    homepage_url TEXT,

    global_tier VARCHAR,
    global_score DOUBLE,

    main_markets TEXT,
    main_styles TEXT,
    main_topics TEXT,

    strengths TEXT,
    weaknesses TEXT,
    when_to_reference TEXT,
    when_to_ignore TEXT,

    premarket_visibility VARCHAR,
    attention_policy VARCHAR,

    mute BOOLEAN,
    active BOOLEAN,

    manual_note TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""

INFORMATION_SOURCE_COLUMNS = {
    "source_id": "VARCHAR",
    "source_name": "VARCHAR",
    "source_type": "VARCHAR",
    "platform": "VARCHAR",
    "handle": "VARCHAR",
    "homepage_url": "TEXT",
    "global_tier": "VARCHAR",
    "global_score": "DOUBLE",
    "main_markets": "TEXT",
    "main_styles": "TEXT",
    "main_topics": "TEXT",
    "strengths": "TEXT",
    "weaknesses": "TEXT",
    "when_to_reference": "TEXT",
    "when_to_ignore": "TEXT",
    "premarket_visibility": "VARCHAR",
    "attention_policy": "VARCHAR",
    "mute": "BOOLEAN",
    "active": "BOOLEAN",
    "manual_note": "TEXT",
    "created_at": "TIMESTAMP",
    "updated_at": "TIMESTAMP",
}

SOURCE_RELATED_TABLES = (
    "source_manual_ratings",
    "source_domain_ratings",
    "source_rating_history",
    "source_rating_manual_ratings",
    "source_rating_domain_ratings",
)


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _none_if_empty(value: Any) -> str | None:
    text = _text(value)
    return text or None


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "是"}
    return bool(value)


def _table_exists(con, table_name: str) -> bool:
    return table_name in {row[0] for row in con.execute("SHOW TABLES").fetchall()}


def _columns(con, table_name: str) -> set[str]:
    if not _table_exists(con, table_name):
        return set()
    return {row[1] for row in con.execute(f"PRAGMA table_info('{table_name}')").fetchall()}


def _has_column(con, table_name: str, column_name: str) -> bool:
    return column_name in _columns(con, table_name)


def _migrate_columns(con, table_name: str, columns: dict[str, str]) -> None:
    existing = _columns(con, table_name)
    for column, column_type in columns.items():
        if column not in existing:
            con.execute(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS {column} {column_type}")


def _sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    return "'" + str(value).replace("'", "''") + "'"


def _coalesce_expr(existing_columns: set[str], candidates: list[str], fallback: Any = None) -> str:
    parts = [column for column in candidates if column in existing_columns]
    if fallback is not None:
        parts.append(_sql_literal(fallback))
    if not parts:
        return "NULL"
    if len(parts) == 1:
        return parts[0]
    return f"COALESCE({', '.join(parts)})"


def _information_sources_create_sql(table_name: str) -> str:
    return INFORMATION_SOURCES_SQL.replace("information_sources", table_name, 1)


def _quote_identifier(identifier: str) -> str:
    return '"' + str(identifier).replace('"', '""') + '"'


def _drop_information_source_indexes(con) -> None:
    if not _table_exists(con, "information_sources"):
        return
    try:
        indexes = con.execute(
            "SELECT index_name FROM duckdb_indexes() WHERE table_name = 'information_sources'"
        ).fetchall()
    except Exception:
        return
    for (index_name,) in indexes:
        con.execute(f"DROP INDEX IF EXISTS {_quote_identifier(index_name)}")


def _rebuild_legacy_information_sources(con) -> None:
    if not _table_exists(con, "information_sources"):
        return
    existing = _columns(con, "information_sources")
    required = set(INFORMATION_SOURCE_COLUMNS)
    if not existing - required:
        return

    rebuild_table = "information_sources_light_rebuild"
    backup_table = f"information_sources_legacy_backup_{uuid.uuid4().hex[:8]}"
    con.execute(f"DROP TABLE IF EXISTS {rebuild_table}")
    con.execute(_information_sources_create_sql(rebuild_table))

    expressions = {
        "source_id": _coalesce_expr(existing, ["source_id", "person_id"], str(uuid.uuid4())),
        "source_name": _coalesce_expr(existing, ["source_name"], "未命名来源"),
        "source_type": _coalesce_expr(existing, ["source_type"], "other"),
        "platform": _coalesce_expr(existing, ["platform"], "其他"),
        "handle": _coalesce_expr(existing, ["handle"]),
        "homepage_url": _coalesce_expr(existing, ["homepage_url"]),
        "global_tier": _coalesce_expr(existing, ["global_tier", "manual_tier", "current_tier", "default_tier"], "elite"),
        "global_score": _coalesce_expr(existing, ["global_score", "manual_score", "current_score"]),
        "main_markets": _coalesce_expr(existing, ["main_markets"]),
        "main_styles": _coalesce_expr(existing, ["main_styles"]),
        "main_topics": _coalesce_expr(existing, ["main_topics"]),
        "strengths": _coalesce_expr(existing, ["strengths"]),
        "weaknesses": _coalesce_expr(existing, ["weaknesses"]),
        "when_to_reference": _coalesce_expr(existing, ["when_to_reference", "typical_use"]),
        "when_to_ignore": _coalesce_expr(existing, ["when_to_ignore", "avoid_use"]),
        "premarket_visibility": _coalesce_expr(existing, ["premarket_visibility"], "matched_only"),
        "attention_policy": _coalesce_expr(existing, ["attention_policy"], "normal"),
        "mute": "COALESCE(mute, FALSE)" if "mute" in existing else "FALSE",
        "active": "COALESCE(active, TRUE)" if "active" in existing else "TRUE",
        "manual_note": _coalesce_expr(existing, ["manual_note", "manual_rating_reason"]),
        "created_at": "COALESCE(created_at, current_timestamp)" if "created_at" in existing else "current_timestamp",
        "updated_at": (
            "COALESCE(updated_at, rating_updated_at, current_timestamp)"
            if "updated_at" in existing and "rating_updated_at" in existing
            else "COALESCE(updated_at, current_timestamp)"
            if "updated_at" in existing
            else "COALESCE(rating_updated_at, current_timestamp)"
            if "rating_updated_at" in existing
            else "current_timestamp"
        ),
    }
    columns = list(INFORMATION_SOURCE_COLUMNS)
    select_exprs = ", ".join(f"{expressions[column]} AS {column}" for column in columns)
    con.execute(
        f"""
        INSERT INTO {rebuild_table} ({', '.join(columns)})
        SELECT {select_exprs}
        FROM information_sources
        """
    )
    try:
        indexes = con.execute(
            "SELECT index_name FROM duckdb_indexes() WHERE table_name = 'information_sources'"
        ).fetchall()
        for (index_name,) in indexes:
            con.execute(f"DROP INDEX IF EXISTS {index_name}")
    except Exception:
        pass
    con.execute(f"ALTER TABLE information_sources RENAME TO {backup_table}")
    con.execute(f"ALTER TABLE {rebuild_table} RENAME TO information_sources")
    try:
        con.execute(f"DROP TABLE IF EXISTS {backup_table}")
    except Exception:
        pass


def normalize_tier_code(value: Any, default: str = "npc") -> str:
    text = _text(value)
    if not text:
        return default
    lowered = text.lower()
    if lowered in TIER_CODE_TO_NAME:
        return lowered
    if text in TIER_NAME_TO_CODE:
        return TIER_NAME_TO_CODE[text]
    return default


def tier_name(value: Any) -> str:
    text = _text(value)
    if not text:
        return ""
    code = normalize_tier_code(text, default="")
    return TIER_CODE_TO_NAME.get(code, text if text in TIER_NAME_TO_CODE else "")


def tier_to_score(tier_name: str) -> int:
    code = normalize_tier_code(tier_name, default="npc")
    return next((row[2] for row in TIER_ROWS if row[0] == code), 35)


def _init_tiers(con) -> None:
    for code, name, score, sort_order, description, default_policy in TIER_ROWS:
        exists = con.execute("SELECT COUNT(*) FROM source_rating_tiers WHERE tier_name = ?", [name]).fetchone()[0] > 0
        if exists:
            con.execute(
                """
                UPDATE source_rating_tiers
                SET score = ?, sort_order = ?, description = ?, default_policy = ?, updated_at = current_timestamp
                WHERE tier_name = ?
                """,
                [score, sort_order, description, default_policy, name],
            )
        else:
            con.execute(
                """
                INSERT INTO source_rating_tiers (
                    tier_name, score, sort_order, description, default_policy, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, current_timestamp, current_timestamp)
                """,
                [name, score, sort_order, description, default_policy],
            )


def _migrate_tier_values(con) -> None:
    if not _table_exists(con, "information_sources"):
        return
    for code, name, *_ in TIER_ROWS:
        con.execute("UPDATE information_sources SET global_tier = ? WHERE global_tier = ?", [code, name])
    con.execute("UPDATE information_sources SET global_tier = 'hang' WHERE global_tier = '夯'")
    con.execute("UPDATE information_sources SET global_tier = COALESCE(global_tier, 'elite')")
    for code, _name, score, *_ in TIER_ROWS:
        con.execute("UPDATE information_sources SET global_score = ? WHERE global_tier = ?", [score, code])


def _migrate_legacy_values(con) -> None:
    if not _table_exists(con, "information_sources"):
        return
    if _has_column(con, "information_sources", "manual_tier"):
        con.execute("UPDATE information_sources SET global_tier = COALESCE(global_tier, manual_tier)")
    if _has_column(con, "information_sources", "current_tier"):
        con.execute("UPDATE information_sources SET global_tier = COALESCE(global_tier, current_tier)")
    if _has_column(con, "information_sources", "default_tier"):
        con.execute("UPDATE information_sources SET global_tier = COALESCE(global_tier, default_tier)")
    if _has_column(con, "information_sources", "manual_score"):
        con.execute("UPDATE information_sources SET global_score = COALESCE(global_score, manual_score)")
    if _has_column(con, "information_sources", "current_score"):
        con.execute("UPDATE information_sources SET global_score = COALESCE(global_score, current_score)")


def _insert_default_source(con, name: str, source_type: str, platform: str, global_tier: str) -> None:
    exists = con.execute(
        "SELECT COUNT(*) FROM information_sources WHERE platform = ? AND source_name = ?",
        [platform, name],
    ).fetchone()[0] > 0
    if exists:
        return
    code = normalize_tier_code(global_tier, default="elite")
    con.execute(
        """
        INSERT INTO information_sources (
            source_id, source_name, source_type, platform, global_tier, global_score,
            premarket_visibility, attention_policy, mute, active, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'matched_only', 'normal', FALSE, TRUE, current_timestamp, current_timestamp)
        """,
        [str(uuid.uuid4()), name, source_type, platform, code, tier_to_score(code)],
    )


def _init_default_sources(con) -> None:
    _insert_default_source(con, "自己", "self", "自己", "人上人")
    _insert_default_source(con, "Codex", "ai", "Codex", "顶级")
    _insert_default_source(con, "GPT", "ai", "GPT", "顶级")


def ensure_source_rating_schema(con) -> None:
    con.execute(SOURCE_RATING_TIERS_SQL)
    con.execute(INFORMATION_SOURCES_SQL)
    _drop_information_source_indexes(con)
    _rebuild_legacy_information_sources(con)
    _migrate_columns(con, "information_sources", INFORMATION_SOURCE_COLUMNS)
    _init_tiers(con)
    _migrate_legacy_values(con)
    _migrate_tier_values(con)
    con.execute("UPDATE information_sources SET active = COALESCE(active, TRUE)")
    con.execute("UPDATE information_sources SET mute = COALESCE(mute, FALSE)")
    con.execute("UPDATE information_sources SET source_type = COALESCE(source_type, 'other')")
    con.execute("UPDATE information_sources SET platform = COALESCE(platform, '其他')")
    con.execute("UPDATE information_sources SET premarket_visibility = COALESCE(premarket_visibility, 'matched_only')")
    con.execute("UPDATE information_sources SET attention_policy = COALESCE(attention_policy, 'normal')")
    con.execute("UPDATE information_sources SET created_at = COALESCE(created_at, current_timestamp)")
    con.execute("UPDATE information_sources SET updated_at = COALESCE(updated_at, created_at)")


def list_source_rating_tiers(con) -> pd.DataFrame:
    ensure_source_rating_schema(con)
    return con.execute(
        """
        SELECT tier_name, score, sort_order, description, default_policy, created_at, updated_at
        FROM source_rating_tiers
        ORDER BY sort_order
        """
    ).df()


def _find_existing_source_id(con, data: dict[str, Any]) -> str | None:
    source_id = _text(data.get("source_id") or data.get("person_id"))
    if source_id:
        row = con.execute("SELECT source_id FROM information_sources WHERE source_id = ? LIMIT 1", [source_id]).fetchone()
        if row:
            return row[0]

    platform = _text(data.get("platform")) or "其他"
    handle = _text(data.get("handle"))
    source_name = _text(data.get("source_name"))
    if handle:
        row = con.execute(
            "SELECT source_id FROM information_sources WHERE platform = ? AND handle = ? LIMIT 1",
            [platform, handle],
        ).fetchone()
        if row:
            return row[0]
    if source_name:
        row = con.execute(
            "SELECT source_id FROM information_sources WHERE platform = ? AND source_name = ? LIMIT 1",
            [platform, source_name],
        ).fetchone()
        if row:
            return row[0]
    return None


def upsert_information_source(con, data: dict[str, Any]) -> str:
    ensure_source_rating_schema(con)
    source_name = _text(data.get("source_name"))
    if not source_name:
        raise ValueError("source_name is required")

    global_tier = normalize_tier_code(data.get("global_tier"), default="elite")
    values = {
        "source_name": source_name,
        "source_type": _text(data.get("source_type")) or "other",
        "platform": _text(data.get("platform")) or "其他",
        "handle": _none_if_empty(data.get("handle")),
        "homepage_url": _none_if_empty(data.get("homepage_url")),
        "global_tier": global_tier,
        "global_score": tier_to_score(global_tier),
        "main_markets": _none_if_empty(data.get("main_markets")),
        "main_styles": _none_if_empty(data.get("main_styles")),
        "main_topics": _none_if_empty(data.get("main_topics")),
        "strengths": _none_if_empty(data.get("strengths")),
        "weaknesses": _none_if_empty(data.get("weaknesses")),
        "when_to_reference": _none_if_empty(data.get("when_to_reference")),
        "when_to_ignore": _none_if_empty(data.get("when_to_ignore")),
        "premarket_visibility": _text(data.get("premarket_visibility")) or "matched_only",
        "attention_policy": _text(data.get("attention_policy")) or "normal",
        "mute": _bool(data.get("mute"), False),
        "active": _bool(data.get("active"), True),
        "manual_note": _none_if_empty(data.get("manual_note")),
    }

    source_id = _find_existing_source_id(con, data) or str(uuid.uuid4())
    exists = con.execute("SELECT COUNT(*) FROM information_sources WHERE source_id = ?", [source_id]).fetchone()[0] > 0
    columns = list(values)
    params = [values[column] for column in columns]
    if exists:
        assignments = ", ".join([f"{column} = ?" for column in columns])
        con.execute(
            f"UPDATE information_sources SET {assignments}, updated_at = current_timestamp WHERE source_id = ?",
            [*params, source_id],
        )
    else:
        con.execute(
            f"""
            INSERT INTO information_sources (
                source_id, {', '.join(columns)}, created_at, updated_at
            ) VALUES (?, {', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)
            """,
            [source_id, *params],
        )
    return source_id


def list_information_sources(
    con,
    active_only: bool = True,
    include_muted: bool = True,
    limit: int = 500,
) -> pd.DataFrame:
    ensure_source_rating_schema(con)
    filters: list[str] = []
    params: list[Any] = []
    if active_only:
        filters.append("COALESCE(active, TRUE)")
    if not include_muted:
        filters.append("NOT COALESCE(mute, FALSE)")
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    limit_value = max(1, int(limit or 500))
    return con.execute(
        f"""
        SELECT
            source_id,
            source_name,
            source_type,
            platform,
            handle,
            homepage_url,
            global_tier,
            global_score,
            main_markets,
            main_styles,
            main_topics,
            left(COALESCE(strengths, ''), 240) AS strengths,
            left(COALESCE(weaknesses, ''), 240) AS weaknesses,
            left(COALESCE(when_to_reference, ''), 240) AS when_to_reference,
            left(COALESCE(when_to_ignore, ''), 240) AS when_to_ignore,
            premarket_visibility,
            attention_policy,
            mute,
            active,
            NULL AS manual_note,
            created_at,
            updated_at
        FROM information_sources
        {where_sql}
        ORDER BY COALESCE(active, TRUE) DESC, COALESCE(global_score, 0) DESC, updated_at DESC NULLS LAST, source_name
        LIMIT {limit_value}
        """,
        params,
    ).df()


def get_information_source(con, source_id: str) -> dict[str, Any] | None:
    ensure_source_rating_schema(con)
    source_id = _text(source_id)
    if not source_id:
        return None
    df = con.execute("SELECT * FROM information_sources WHERE source_id = ? LIMIT 1", [source_id]).df()
    if df.empty:
        return None
    return df.iloc[0].to_dict()


def soft_delete_information_source(con, source_id: str) -> None:
    ensure_source_rating_schema(con)
    con.execute(
        "UPDATE information_sources SET active = FALSE, updated_at = current_timestamp WHERE source_id = ?",
        [_text(source_id)],
    )


def hard_delete_information_source(con, source_id: str) -> dict[str, int]:
    ensure_source_rating_schema(con)
    normalized_source_id = _text(source_id)
    deleted: dict[str, int] = {}
    if not normalized_source_id:
        return deleted

    for table_name in SOURCE_RELATED_TABLES:
        if not _table_exists(con, table_name):
            continue
        columns = _columns(con, table_name)
        match_columns = [column for column in ("source_id", "person_id") if column in columns]
        if not match_columns:
            continue

        where_sql = " OR ".join(f"{column} = ?" for column in match_columns)
        params = [normalized_source_id] * len(match_columns)
        row_count = con.execute(f"SELECT COUNT(*) FROM {table_name} WHERE {where_sql}", params).fetchone()[0]
        if row_count:
            con.execute(f"DELETE FROM {table_name} WHERE {where_sql}", params)
        deleted[table_name] = int(row_count)

    source_count = con.execute(
        "SELECT COUNT(*) FROM information_sources WHERE source_id = ?",
        [normalized_source_id],
    ).fetchone()[0]
    if source_count:
        con.execute("DELETE FROM information_sources WHERE source_id = ?", [normalized_source_id])
    deleted["information_sources"] = int(source_count)
    return deleted


def sync_sources_from_snowball_authors(con) -> int:
    ensure_source_rating_schema(con)
    if not _table_exists(con, "snowball_author_sources"):
        return 0
    columns = _columns(con, "snowball_author_sources")
    name_col = "author_name" if "author_name" in columns else "name" if "name" in columns else None
    slug_col = "author_slug" if "author_slug" in columns else "slug" if "slug" in columns else None
    if not name_col or not slug_col:
        return 0

    homepage_expr = "homepage_url" if "homepage_url" in columns else "NULL"
    tag_expr = "tag" if "tag" in columns else "NULL"
    rows = con.execute(
        f"""
        SELECT {name_col} AS author_name, {slug_col} AS author_slug, {homepage_expr} AS homepage_url, {tag_expr} AS tag
        FROM snowball_author_sources
        WHERE {name_col} IS NOT NULL AND {slug_col} IS NOT NULL
        """
    ).df()
    count = 0
    for row in rows.to_dict(orient="records"):
        handle = _text(row.get("author_slug"))
        existing_id = _find_existing_source_id(con, {"platform": "雪球", "handle": handle})
        existing = get_information_source(con, existing_id) if existing_id else None
        global_tier = existing.get("global_tier") if existing and _text(existing.get("global_tier")) else "elite"
        upsert_information_source(
            con,
            {
                "source_id": existing_id,
                "source_name": _text(row.get("author_name")),
                "source_type": "big_v",
                "platform": "雪球",
                "handle": handle,
                "homepage_url": row.get("homepage_url"),
                "main_topics": row.get("tag"),
                "global_tier": global_tier,
                "premarket_visibility": existing.get("premarket_visibility") if existing else "matched_only",
                "attention_policy": existing.get("attention_policy") if existing else "normal",
                "mute": existing.get("mute") if existing else False,
                "active": existing.get("active") if existing else True,
                "strengths": existing.get("strengths") if existing else None,
                "weaknesses": existing.get("weaknesses") if existing else None,
                "when_to_reference": existing.get("when_to_reference") if existing else None,
                "when_to_ignore": existing.get("when_to_ignore") if existing else None,
                "manual_note": existing.get("manual_note") if existing else None,
            },
        )
        count += 1
    return count
