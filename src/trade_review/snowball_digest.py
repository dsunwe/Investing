from __future__ import annotations

import json
import hashlib
import os
import re
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from .config import DATA_DIR


class DuplicateSnowballDigestError(ValueError):
    def __init__(self, digest_id: str):
        super().__init__(f"雪球日报内容已存在，digest_id: {digest_id}")
        self.digest_id = digest_id


SNOWBALL_DIGESTS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS snowball_digests (
    digest_id VARCHAR PRIMARY KEY,

    digest_date DATE,
    title TEXT,
    source VARCHAR,
    markdown TEXT,
    local_path TEXT,
    content_hash VARCHAR,

    config_path TEXT,
    config_hash VARCHAR,
    state_path TEXT,
    state_last_run TIMESTAMP,

    item_count INTEGER,
    imported_at TIMESTAMP,
    processing_status VARCHAR,
    notes TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


SNOWBALL_DIGEST_ITEMS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS snowball_digest_items (
    item_id VARCHAR PRIMARY KEY,
    digest_id VARCHAR,

    digest_date DATE,
    author_name VARCHAR,
    author_slug VARCHAR,
    author_tag VARCHAR,
    post_url TEXT,
    post_id VARCHAR,
    published_at TIMESTAMP,

    item_title TEXT,
    raw_text TEXT,
    summary TEXT,

    mentioned_companies TEXT,
    mentioned_symbols TEXT,
    topic_tags TEXT,

    item_type VARCHAR,
    sentiment VARCHAR,
    reliability_level VARCHAR,
    is_rumor BOOLEAN,
    materiality VARCHAR,

    action_suggestion VARCHAR,
    selected_for_research BOOLEAN,
    selected_for_premarket BOOLEAN,

    human_note TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


SNOWBALL_AUTHOR_SOURCES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS snowball_author_sources (
    source_id VARCHAR PRIMARY KEY,
    author_name VARCHAR,
    author_slug VARCHAR,
    homepage_url TEXT,
    tag VARCHAR,
    active BOOLEAN,
    source_from VARCHAR,
    config_hash VARCHAR,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


SNOWBALL_DIGEST_MIGRATIONS = [
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS digest_date DATE",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS source VARCHAR",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS title TEXT",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS markdown TEXT",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS local_path TEXT",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS content_hash VARCHAR",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS config_path TEXT",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS config_hash VARCHAR",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS state_path TEXT",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS state_last_run TIMESTAMP",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS item_count INTEGER",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS imported_at TIMESTAMP",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS processing_status VARCHAR",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS notes TEXT",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE snowball_digests ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS digest_id VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS digest_date DATE",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS author_name VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS author_slug VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS author_tag VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS tag VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS post_url TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS post_id VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS published_at TIMESTAMP",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS item_title TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS raw_text TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS summary TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS mentioned_companies TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS mentioned_symbols TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS topic_tags TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS item_type VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS sentiment VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS reliability_level VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS is_rumor BOOLEAN",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS materiality VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS action_suggestion VARCHAR",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS selected_for_research BOOLEAN",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS selected_for_premarket BOOLEAN",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS human_note TEXT",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE snowball_digest_items ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS source_id VARCHAR",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS author_name VARCHAR",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS author_slug VARCHAR",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS homepage_url TEXT",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS tag VARCHAR",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS active BOOLEAN",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS source_from VARCHAR",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS config_hash VARCHAR",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE snowball_author_sources ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
]


ITEM_COLUMNS = [
    "author_name",
    "author_slug",
    "author_tag",
    "post_url",
    "post_id",
    "published_at",
    "item_title",
    "raw_text",
    "summary",
    "mentioned_companies",
    "mentioned_symbols",
    "topic_tags",
    "item_type",
    "sentiment",
    "reliability_level",
    "is_rumor",
    "materiality",
    "action_suggestion",
    "selected_for_research",
    "selected_for_premarket",
    "human_note",
]


AUTHOR_SOURCE_COLUMNS = [
    "author_name",
    "author_slug",
    "homepage_url",
    "tag",
    "active",
    "source_from",
    "config_hash",
    "updated_at",
]


RESULT_FILE_COLUMNS = ["path", "file_name", "file_ext", "size", "modified_at", "source_location"]
SNOWBALL_HOME_RESULT_SUFFIXES = {".md", ".markdown", ".txt", ".json"}
SNOWBALL_TEMP_RESULT_SUFFIXES = {".md", ".markdown", ".txt"}
ITEM_TYPE_OPTIONS = ["fact", "opinion", "rumor", "data", "macro", "market_sentiment", "other"]
SENTIMENT_OPTIONS = ["positive", "negative", "neutral", "mixed", "uncertain"]
RELIABILITY_OPTIONS = ["A", "B", "C", "D", "E", "unknown"]
MATERIALITY_OPTIONS = ["high", "medium", "low", "unknown"]
ACTION_SUGGESTION_OPTIONS = ["ignore", "monitor", "verify", "research", "pre_market_watch"]

RUMOR_KEYWORDS = ["传闻", "据说", "听说", "小作文", "未经证实", "网传", "市场传", "消息称"]
FACT_KEYWORDS = ["公告", "财报", "业绩", "订单", "合同", "回购", "减持", "增持", "披露", "发布", "数据显示", "确认"]
SENTIMENT_KEYWORDS = ["情绪", "恐慌", "亢奋", "一致", "退潮", "分歧", "悲观", "乐观", "fomo", "FOMO"]
OPINION_KEYWORDS = ["认为", "看好", "不看好", "判断", "预计", "可能", "逻辑", "观点", "建议", "倾向"]
POSITIVE_KEYWORDS = ["利好", "超预期", "增长", "上修", "放量", "订单", "涨价"]
NEGATIVE_KEYWORDS = ["利空", "低于预期", "下滑", "砍单", "降价", "风险", "处罚"]
HIGH_MATERIALITY_KEYWORDS = ["业绩", "订单", "并购", "监管", "处罚", "核心客户", "股权", "重组", "停牌"]
TOPIC_KEYWORDS = {
    "AI": ["AI", "人工智能", "大模型"],
    "算力": ["算力", "服务器", "GPU", "英伟达", "NVDA"],
    "半导体": ["半导体", "芯片", "晶圆", "封测"],
    "存储": ["存储", "HBM", "DRAM", "NAND"],
    "新能源": ["新能源", "锂电", "光伏", "风电", "储能"],
    "机器人": ["机器人", "具身智能"],
    "医药": ["医药", "创新药", "CXO", "疫苗"],
    "消费": ["消费", "白酒", "食品", "旅游"],
    "金融": ["银行", "券商", "保险", "金融"],
    "地产": ["地产", "房地产"],
    "美股": ["美股", "纳斯达克", "标普", "NASDAQ"],
    "港股": ["港股", "恒生", "HK"],
    "指数": ["指数", "大盘", "上证", "创业板"],
    "黄金": ["黄金", "贵金属"],
    "军工": ["军工", "航空", "航天"],
    "汽车": ["汽车", "智能驾驶", "新能源车"],
}


# Future loose-coupling integration notes:
# - Company research: rows with selected_for_research = TRUE can later be promoted into
#   research_documents. mentioned_symbols and mentioned_companies are the intended matching
#   handles for linking digest items back to companies.
# - Rumor pool: rows with is_rumor = TRUE can later enter company_rumors. Rumors with
#   reliability_level in D/E/unknown should stay in monitor/verify workflows and must not
#   become direct trading evidence.
# - Pre-market planning: rows with selected_for_premarket = TRUE can later surface as
#   pre-market watch items. Low-confidence rumors must not be inserted directly into
#   pre_trade_candidates.
# MVP boundary: this module does not automatically create research documents, rumor records,
# pre-market candidates, trade annotations, or report entries. It also does not call external
# AI/API services.


def ensure_snowball_schema(con) -> None:
    con.execute(SNOWBALL_DIGESTS_SCHEMA_SQL)
    con.execute(SNOWBALL_DIGEST_ITEMS_SCHEMA_SQL)
    con.execute(SNOWBALL_AUTHOR_SOURCES_SCHEMA_SQL)
    for statement in SNOWBALL_DIGEST_MIGRATIONS:
        con.execute(statement)
    _backfill_digest_hashes(con)
    con.execute("UPDATE snowball_digests SET source = COALESCE(source, 'snowball-follow-skill') WHERE source IS NULL")
    con.execute("UPDATE snowball_digests SET processing_status = COALESCE(processing_status, 'imported') WHERE processing_status IS NULL")
    con.execute("UPDATE snowball_digests SET item_count = COALESCE(item_count, 0) WHERE item_count IS NULL")
    con.execute("UPDATE snowball_digests SET imported_at = COALESCE(imported_at, created_at, current_timestamp) WHERE imported_at IS NULL")
    con.execute("UPDATE snowball_digests SET created_at = COALESCE(created_at, imported_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE snowball_digests SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    if _has_column(con, "snowball_digest_items", "tag"):
        con.execute("UPDATE snowball_digest_items SET author_tag = COALESCE(author_tag, tag) WHERE author_tag IS NULL")
    con.execute("UPDATE snowball_digest_items SET reliability_level = COALESCE(reliability_level, 'unknown') WHERE reliability_level IS NULL")
    con.execute("UPDATE snowball_digest_items SET is_rumor = COALESCE(is_rumor, FALSE) WHERE is_rumor IS NULL")
    con.execute("UPDATE snowball_digest_items SET materiality = COALESCE(materiality, 'unknown') WHERE materiality IS NULL")
    con.execute("UPDATE snowball_digest_items SET selected_for_research = COALESCE(selected_for_research, FALSE) WHERE selected_for_research IS NULL")
    con.execute("UPDATE snowball_digest_items SET selected_for_premarket = COALESCE(selected_for_premarket, FALSE) WHERE selected_for_premarket IS NULL")
    con.execute("UPDATE snowball_digest_items SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE snowball_digest_items SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE snowball_digest_items SET item_type = COALESCE(NULLIF(item_type, 'unknown'), CASE WHEN is_rumor THEN 'rumor' ELSE 'other' END) WHERE item_type IS NULL OR item_type = 'unknown'")
    con.execute("UPDATE snowball_digest_items SET action_suggestion = COALESCE(action_suggestion, 'ignore') WHERE action_suggestion IS NULL")
    if _has_column(con, "snowball_author_sources", "is_active"):
        con.execute("UPDATE snowball_author_sources SET active = COALESCE(active, is_active) WHERE active IS NULL")
    if _has_column(con, "snowball_author_sources", "profile_url"):
        con.execute("UPDATE snowball_author_sources SET homepage_url = COALESCE(homepage_url, profile_url) WHERE homepage_url IS NULL")
    if _has_column(con, "snowball_author_sources", "source_config"):
        con.execute("UPDATE snowball_author_sources SET source_from = COALESCE(source_from, CASE WHEN source_config IS NOT NULL THEN 'config' ELSE NULL END) WHERE source_from IS NULL")
    con.execute("UPDATE snowball_author_sources SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE snowball_author_sources SET homepage_url = COALESCE(homepage_url, CASE WHEN author_slug IS NOT NULL AND author_slug <> '' THEN 'https://xueqiu.com/' || author_slug ELSE NULL END) WHERE homepage_url IS NULL")
    con.execute("UPDATE snowball_author_sources SET source_from = COALESCE(source_from, 'manual') WHERE source_from IS NULL")
    con.execute("UPDATE snowball_author_sources SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE snowball_author_sources SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("CREATE INDEX IF NOT EXISTS idx_snowball_digests_date ON snowball_digests(digest_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_snowball_digests_content_hash ON snowball_digests(content_hash)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_snowball_digest_items_digest ON snowball_digest_items(digest_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_snowball_digest_items_date ON snowball_digest_items(digest_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_snowball_author_sources_slug ON snowball_author_sources(author_slug)")


def get_snowball_home() -> Path:
    return Path.home() / ".snowball-follow"


def get_snowball_follow_home() -> Path:
    configured = (
        _text(_env("TRADE_REVIEW_SNOWBALL_FOLLOW_HOME"))
        or _text(_env("SNOWBALL_FOLLOW_HOME"))
    )
    return Path(configured).expanduser() if configured else get_snowball_home()


def get_default_config_path() -> Path:
    return get_snowball_home() / "config.json"


def get_default_state_path() -> Path:
    return get_snowball_home() / "state.json"


def get_snowball_digest_root() -> Path:
    configured = _text(_env("TRADE_REVIEW_SNOWBALL_DIGEST_ROOT"))
    root = Path(configured).expanduser() if configured else DATA_DIR / "research" / "snowball"
    follow_home = get_snowball_follow_home()
    if _is_relative_to(_resolve_safely(root), _resolve_safely(follow_home)):
        raise ValueError("雪球日报归档目录不能位于 ~/.snowball-follow 下。")
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_filename(name: str, default: str = "snowball_digest.md") -> str:
    cleaned = re.sub(r'[\/\\:*?"<>|\x00-\x1f]', "", _text(name))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = default
    if len(cleaned) > 120:
        suffix = "".join(Path(cleaned).suffixes)
        stem = cleaned[: max(1, 120 - len(suffix))].rstrip(" .")
        cleaned = f"{stem}{suffix}" if suffix else stem
    return cleaned


def get_snowball_output_dirs() -> list[Path]:
    """Return read-only locations where Snowball-Follow may leave local digest outputs."""
    dirs = [get_snowball_follow_home()]
    configured = _text(_env("TRADE_REVIEW_SNOWBALL_OUTPUT_DIRS"))
    if configured:
        dirs.extend(Path(part).expanduser() for part in configured.split(os.pathsep) if _text(part))
    dirs.extend([Path("/tmp"), Path("/private/tmp")])
    return _unique_paths(dirs)


def load_snowball_config(path: Path | None = None) -> dict[str, Any]:
    config_path = Path(path).expanduser() if path else get_snowball_follow_home() / "config.json"
    info = _read_json_file(config_path)
    data = info.get("data") if isinstance(info.get("data"), dict) else {}
    raw = _text(info.get("raw"))
    return {
        **info,
        "exists": bool(info.get("exists")),
        "path": str(config_path),
        "language": data.get("language"),
        "timezone": data.get("timezone"),
        "delivery": data.get("delivery"),
        "lookbackHours": data.get("lookbackHours"),
        "maxPostsPerAuthor": data.get("maxPostsPerAuthor"),
        "sources": data.get("sources") if isinstance(data.get("sources"), list) else [],
        "config_hash": _sha256_text(raw) if raw else "",
    }


def load_snowball_state(path: Path | None = None) -> dict[str, Any]:
    state_path = Path(path).expanduser() if path else get_snowball_follow_home() / "state.json"
    info = _read_json_file(state_path)
    data = info.get("data") if isinstance(info.get("data"), dict) else {}
    seen = data.get("seen") if isinstance(data.get("seen"), dict) else {}
    return {
        **info,
        "exists": bool(info.get("exists")),
        "path": str(state_path),
        "lastRun": data.get("lastRun") or data.get("last_run"),
        "seen_count": _count_seen_posts(seen),
        "raw": info.get("raw") or "",
    }


def summarize_snowball_state(state_info: dict[str, Any] | None = None) -> dict[str, Any]:
    state_info = state_info or load_snowball_state()
    data = state_info.get("data") if isinstance(state_info, dict) and "data" in state_info else state_info
    if not isinstance(data, dict):
        return {"exists": bool(state_info.get("exists")) if isinstance(state_info, dict) else False, "last_run": None, "tracked_author_count": 0, "seen_post_count": 0}

    seen = data.get("seen") or {}
    author_count = len(seen) if isinstance(seen, dict) else 0
    post_count = _count_seen_posts(seen)
    return {
        "exists": bool(state_info.get("exists", True)) if isinstance(state_info, dict) else True,
        "last_run": data.get("lastRun") or data.get("last_run"),
        "tracked_author_count": author_count,
        "seen_post_count": post_count,
    }


def sync_author_sources_from_config(con, config: dict[str, Any]) -> pd.DataFrame:
    ensure_snowball_schema(con)
    sources = _normalize_author_sources(config)
    if not sources:
        return list_author_sources(con, active_only=True)

    con.execute("UPDATE snowball_author_sources SET active = FALSE, updated_at = current_timestamp WHERE source_from = 'config'")
    synced = 0
    for source in sources:
        author_name = _text(source.get("name") or source.get("author_name"))
        author_slug = _text(source.get("slug") or source.get("author_slug"))
        if not author_slug:
            continue
        tag = _text(source.get("tag"))
        homepage_url = _homepage_url(author_slug)
        config_hash = _source_config_hash(source)
        existing = _find_author_source(con, author_slug, author_name)
        if existing:
            con.execute(
                """
                UPDATE snowball_author_sources
                SET author_name = ?, author_slug = ?, homepage_url = ?, tag = ?,
                    active = TRUE, source_from = 'config', config_hash = ?, updated_at = current_timestamp
                WHERE source_id = ?
                """,
                [
                    author_name or existing.get("author_name"),
                    author_slug or existing.get("author_slug"),
                    homepage_url,
                    tag,
                    config_hash,
                    existing["source_id"],
                ],
            )
        else:
            con.execute(
                """
                INSERT INTO snowball_author_sources (
                    source_id, author_name, author_slug, homepage_url, tag,
                    active, source_from, config_hash, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, TRUE, 'config', ?, current_timestamp, current_timestamp)
                """,
                [str(uuid.uuid4()), author_name, author_slug, homepage_url, tag, config_hash],
            )
        synced += 1
    return list_author_sources(con, active_only=True)


def list_snowball_author_sources(con, active_only: bool = False) -> pd.DataFrame:
    ensure_snowball_schema(con)
    if active_only:
        return con.execute(
            """
            SELECT *
            FROM snowball_author_sources
            WHERE active = TRUE
            ORDER BY author_name, author_slug
            """
        ).df()
    return con.execute(
        """
        SELECT *
        FROM snowball_author_sources
        ORDER BY active DESC, author_name, author_slug
        """
    ).df()


def list_author_sources(con, active_only: bool = True) -> pd.DataFrame:
    return list_snowball_author_sources(con, active_only=active_only)


def make_homepage_url(slug: str) -> str:
    return _homepage_url(slug)


def ensure_snowball_digest_dir(digest_date: date) -> Path:
    root = get_snowball_digest_root()
    digest_day = _coerce_date(digest_date) or date.today()
    local_dir = root / f"{digest_day.year:04d}" / f"{digest_day.month:02d}"
    local_dir.mkdir(parents=True, exist_ok=True)
    return local_dir


def save_digest_markdown_file(markdown: str, digest_date: date, title: str | None = None) -> Path:
    if not _text(markdown):
        raise ValueError("markdown 不能为空。")
    digest_day = _coerce_date(digest_date) or date.today()
    local_dir = ensure_snowball_digest_dir(digest_day)
    filename = sanitize_filename(f"{digest_day.isoformat()}_snowball_digest.md")
    local_path = local_dir / filename
    local_path.write_text(markdown, encoding="utf-8")
    return local_path


def sha256_text(text: str) -> str:
    return _sha256_text(text)


def list_snowball_result_files(max_files: int = 100) -> pd.DataFrame:
    home = get_snowball_follow_home()
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()

    if home.exists():
        ignored = {_resolve_safely(home / "config.json"), _resolve_safely(home / "state.json")}
        for path in home.rglob("*"):
            if not path.is_file():
                continue
            resolved = _resolve_safely(path)
            if resolved in ignored or path.suffix.lower() not in SNOWBALL_HOME_RESULT_SUFFIXES:
                continue
            _append_result_file_row(rows, seen, path, "~/.snowball-follow")

    for output_dir in get_snowball_output_dirs():
        resolved_dir = _resolve_safely(output_dir)
        if resolved_dir == _resolve_safely(home) or not output_dir.exists():
            continue
        for pattern in ("snowball-digest-*", "snowball_digest_*"):
            for path in output_dir.glob(pattern):
                if not path.is_file() or path.suffix.lower() not in SNOWBALL_TEMP_RESULT_SUFFIXES:
                    continue
                _append_result_file_row(rows, seen, path, str(output_dir))

    rows.sort(key=lambda row: row["modified_at"] or datetime.min, reverse=True)
    return pd.DataFrame(rows[:max_files], columns=RESULT_FILE_COLUMNS)


def read_snowball_result_file(path: str | Path, max_chars: int | None = None) -> str:
    file_path = Path(path).expanduser()
    resolved = file_path.resolve()
    if not _is_allowed_result_file(resolved):
        raise ValueError("只能读取 ~/.snowball-follow 或 /tmp 下的 Snowball 运行结果文件。")
    text = resolved.read_text(encoding="utf-8", errors="replace")
    return text[:max_chars] if max_chars else text


def save_snowball_digest(
    con,
    markdown: str | dict[str, Any],
    digest_date: date | None = None,
    title: str = "雪球关注日报",
    source: str = "snowball-follow-skill",
    notes: str = "",
) -> str:
    ensure_snowball_schema(con)
    data = markdown if isinstance(markdown, dict) else {}
    markdown_text = _text(data.get("markdown") if data else markdown)
    if not markdown_text:
        raise ValueError("markdown 不能为空。")
    digest_date = _coerce_date(data.get("digest_date") if data else digest_date) or date.today()
    source = _text(data.get("source") if data else source) or "snowball-follow-skill"
    title = _text(data.get("title") if data else title) or "雪球关注日报"
    notes = _text(data.get("notes") if data else notes)

    content_hash = sha256_text(markdown_text)
    duplicate = con.execute(
        "SELECT digest_id FROM snowball_digests WHERE content_hash = ? LIMIT 1",
        [content_hash],
    ).fetchone()
    if duplicate:
        return duplicate[0]

    processing_status = "imported"
    config_info = load_snowball_config()
    state_info = load_snowball_state()
    config_hash = _text(config_info.get("config_hash"))
    state_last_run = _coerce_datetime(state_info.get("lastRun"))
    local_path = save_digest_markdown_file(markdown_text, digest_date, title)

    digest_id = str(uuid.uuid4())
    con.execute(
        """
        INSERT INTO snowball_digests (
            digest_id, digest_date, title, source, markdown, local_path, content_hash,
            config_path, config_hash, state_path, state_last_run, item_count,
            processing_status, notes, imported_at, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, current_timestamp, current_timestamp, current_timestamp)
        """,
        [
            digest_id,
            digest_date,
            title,
            source,
            markdown_text,
            str(local_path),
            content_hash,
            _text(config_info.get("path")),
            config_hash,
            _text(state_info.get("path")),
            state_last_run,
            processing_status,
            notes,
        ],
    )
    return digest_id


def list_snowball_digests(con, limit: int = 100) -> pd.DataFrame:
    ensure_snowball_schema(con)
    return con.execute(
        """
        SELECT *
        FROM snowball_digests
        ORDER BY digest_date DESC NULLS LAST, imported_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT ?
        """,
        [limit],
    ).df()


def get_snowball_digest(con, digest_id: str) -> dict[str, Any] | None:
    ensure_snowball_schema(con)
    if not _text(digest_id):
        return None
    df = con.execute("SELECT * FROM snowball_digests WHERE digest_id = ? LIMIT 1", [digest_id]).df()
    if df.empty:
        return None
    return _row_to_dict(df.iloc[0].to_dict())


def save_snowball_digest_items(con, digest_id: str, items_df: pd.DataFrame) -> int:
    ensure_snowball_schema(con)
    digest = get_snowball_digest(con, digest_id)
    if not digest:
        raise ValueError("雪球日报不存在。")
    con.execute("DELETE FROM snowball_digest_items WHERE digest_id = ?", [digest_id])
    if items_df is None or items_df.empty:
        con.execute(
            "UPDATE snowball_digests SET item_count = 0, processing_status = 'parsed', updated_at = current_timestamp WHERE digest_id = ?",
            [digest_id],
        )
        return 0

    digest_date = _coerce_date(digest.get("digest_date"))
    inserted = 0
    for row in items_df.to_dict(orient="records"):
        if _is_empty_item(row):
            continue
        con.execute(
            """
            INSERT INTO snowball_digest_items (
                item_id, digest_id, digest_date, author_name, author_slug, author_tag,
                post_url, post_id, published_at, item_title, raw_text, summary,
                mentioned_companies, mentioned_symbols, topic_tags, item_type, sentiment,
                reliability_level, is_rumor, materiality, action_suggestion,
                selected_for_research, selected_for_premarket, human_note, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp, current_timestamp)
            """,
            [
                str(uuid.uuid4()),
                digest_id,
                digest_date,
                _none_if_empty(row.get("author_name")),
                _none_if_empty(row.get("author_slug")),
                _none_if_empty(row.get("author_tag") or row.get("tag")),
                _none_if_empty(row.get("post_url")),
                _none_if_empty(row.get("post_id")),
                _coerce_datetime(row.get("published_at")),
                _none_if_empty(row.get("item_title")),
                _none_if_empty(row.get("raw_text")),
                _none_if_empty(row.get("summary")),
                _none_if_empty(row.get("mentioned_companies")),
                _none_if_empty(row.get("mentioned_symbols")),
                _none_if_empty(row.get("topic_tags")),
                _normalize_item_type(row.get("item_type"), row.get("is_rumor")),
                _none_if_empty(row.get("sentiment")) or "uncertain",
                _none_if_empty(row.get("reliability_level")) or "unknown",
                _bool_or_false(row.get("is_rumor")),
                _none_if_empty(row.get("materiality")) or "unknown",
                _none_if_empty(row.get("action_suggestion")) or "ignore",
                _bool_or_false(row.get("selected_for_research")),
                _bool_or_false(row.get("selected_for_premarket")),
                _none_if_empty(row.get("human_note")),
            ],
        )
        inserted += 1
    con.execute(
        "UPDATE snowball_digests SET item_count = ?, processing_status = 'parsed', updated_at = current_timestamp WHERE digest_id = ?",
        [inserted, digest_id],
    )
    return inserted


def save_digest_items(con, digest_id: str, items_df: pd.DataFrame) -> int:
    return save_snowball_digest_items(con, digest_id, items_df)


def list_snowball_digest_items(con, digest_id: str | None = None) -> pd.DataFrame:
    ensure_snowball_schema(con)
    if _text(digest_id):
        return con.execute(
            """
            SELECT *
            FROM snowball_digest_items
            WHERE digest_id = ?
            ORDER BY created_at, author_name, author_tag
            """,
            [digest_id],
        ).df()
    return con.execute(
        """
        SELECT *
        FROM snowball_digest_items
        ORDER BY digest_date DESC NULLS LAST, created_at DESC NULLS LAST
        """
    ).df()


def update_digest_item(con, item_id: str, data: dict[str, Any]) -> None:
    ensure_snowball_schema(con)
    allowed_fields = {
        "summary",
        "mentioned_companies",
        "mentioned_symbols",
        "topic_tags",
        "item_type",
        "sentiment",
        "reliability_level",
        "is_rumor",
        "materiality",
        "action_suggestion",
        "selected_for_research",
        "selected_for_premarket",
        "human_note",
    }
    assignments = []
    values = []
    for field in allowed_fields:
        if field not in data:
            continue
        assignments.append(f"{field} = ?")
        if field in {"is_rumor", "selected_for_research", "selected_for_premarket"}:
            values.append(_bool_or_false(data.get(field)))
        elif field == "item_type":
            values.append(_normalize_item_type(data.get(field), data.get("is_rumor")))
        else:
            values.append(_none_if_empty(data.get(field)))
    if not assignments:
        return
    values.append(item_id)
    con.execute(
        f"UPDATE snowball_digest_items SET {', '.join(assignments)}, updated_at = current_timestamp WHERE item_id = ?",
        values,
    )


def empty_digest_items_df() -> pd.DataFrame:
    bool_columns = {"is_rumor", "selected_for_research", "selected_for_premarket"}
    return pd.DataFrame([{column: False if column in bool_columns else "" for column in ITEM_COLUMNS}])


def generate_snowball_digest_markdown(con, digest_id: str) -> str:
    ensure_snowball_schema(con)
    digest = get_snowball_digest(con, digest_id)
    if not digest:
        raise ValueError("雪球日报不存在。")

    items = list_snowball_digest_items(con, digest_id)
    digest_date = _text(digest.get("digest_date"))[:10] or "-"
    title = _text(digest.get("title")) or "雪球关注日报"
    lines = [
        f"# {digest_date} 雪球关注日报归档",
        "",
        "## 1. 摘要",
        f"- 日报标题：{title}",
        f"- 导入时间：{_text(digest.get('imported_at')) or '-'}",
        f"- 条目数：{digest.get('item_count') if digest.get('item_count') is not None else len(items)}",
        f"- 来源：{_text(digest.get('source')) or 'snowball-follow-skill'}",
        f"- 配置文件：{_text(digest.get('config_path')) or '-'}",
        "",
        "## 2. 高优先级跟踪",
    ]
    if items.empty:
        lines.append("暂无结构化条目。")
        return "\n".join(lines).rstrip() + "\n"

    high_priority = _high_priority_items(items)
    if high_priority.empty:
        lines.append("暂无高优先级跟踪。")
    else:
        lines.extend(_markdown_table(high_priority, ["author_name", "item_title", "mentioned_symbols", "mentioned_companies", "materiality", "is_rumor", "action_suggestion", "summary"]))

    lines.extend(["", "## 3. 按作者整理"])
    for author_name, group in items.groupby(items["author_name"].fillna("未识别作者"), dropna=False):
        lines.extend(["", f"### {_text(author_name) or '未识别作者'}"])
        lines.extend(_markdown_table(group, ["item_title", "mentioned_symbols", "mentioned_companies", "item_type", "sentiment", "summary"]))

    lines.extend(["", "## 4. 传闻与待验证"])
    rumors = items[items["is_rumor"].fillna(False).astype(bool)] if "is_rumor" in items.columns else pd.DataFrame()
    if rumors.empty:
        lines.append("暂无传闻条目。")
    else:
        lines.extend(_markdown_table(rumors, ["author_name", "item_title", "mentioned_symbols", "mentioned_companies", "reliability_level", "action_suggestion", "summary"]))

    lines.extend(["", "## 5. 股票 / 公司提及"])
    mention_summary = _mention_summary(items)
    if mention_summary.empty:
        lines.append("暂无股票或公司提及。")
    else:
        lines.extend(_markdown_table(mention_summary, ["mention_type", "mention", "item_count"]))
    return "\n".join(lines).rstrip() + "\n"


def export_snowball_digest_items_csv(con, digest_id: str) -> Path:
    ensure_snowball_schema(con)
    digest = get_snowball_digest(con, digest_id)
    if not digest:
        raise ValueError("雪球日报不存在。")
    digest_date = _coerce_date(digest.get("digest_date")) or date.today()
    export_dir = ensure_snowball_digest_dir(digest_date)
    export_path = export_dir / sanitize_filename(f"{digest_date.isoformat()}_snowball_digest_items.csv")
    list_snowball_digest_items(con, digest_id).to_csv(export_path, index=False, encoding="utf-8-sig")
    return export_path


def optional_push_item_to_research_document(con, item_id: str) -> dict[str, Any]:
    ensure_snowball_schema(con)
    try:
        exists = con.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'main' AND table_name = 'research_documents'
            """
        ).fetchone()[0]
    except Exception:
        exists = 0
    if not exists:
        return {"status": "skipped", "reason": "research_documents table not found"}
    return {"status": "skipped", "reason": "research_documents integration not implemented in MVP", "item_id": item_id}


def build_research_document_payload(con, digest_id: str, company_id: str | None = None, company_name: str | None = None) -> dict[str, Any]:
    """Prepare a future company-research import payload without writing research tables."""
    ensure_snowball_schema(con)
    digest = get_snowball_digest(con, digest_id)
    if not digest:
        raise ValueError("雪球日报不存在。")
    return {
        "company_id": _text(company_id),
        "company_name": _text(company_name),
        "doc_date": _coerce_date(digest.get("digest_date")),
        "source_type": "news",
        "source_name": _text(digest.get("source")) or "snowball-follow-skill",
        "source_url": "",
        "title": _text(digest.get("title")) or "雪球关注日报",
        "is_public": True,
        "is_rumor": False,
        "materiality": "unknown",
        "reliability_level": "unknown",
        "language": "zh",
        "pasted_text": _text(digest.get("markdown")),
        "snowball_digest_id": digest_id,
        "snowball_local_path": _text(digest.get("local_path")),
    }


def parse_snowball_digest_markdown(markdown: str, sources: pd.DataFrame | None = None) -> pd.DataFrame:
    """Rule-based MVP splitter. It creates editable item drafts and never calls external AI."""
    text = _text(markdown)
    if not text:
        return pd.DataFrame(columns=ITEM_COLUMNS)

    authors = _normalize_author_sources(sources)
    rows: list[dict[str, Any]] = []
    sections = _split_markdown_sections(text)
    if not sections:
        sections = [{"title": "", "body": text}]

    for section in sections:
        section_title = _text(section.get("title"))
        section_text = _text(section.get("body"))
        section_for_match = "\n".join(part for part in [section_title, section_text] if part)
        section_author = _match_author(section_for_match, authors)
        pieces = _split_content_items(section_text)
        if not pieces and section_text:
            pieces = [section_text]
        if not pieces and section_title:
            pieces = [section_title]
        for piece in pieces:
            raw_text = _compact_text(piece)
            if len(raw_text) < 4:
                continue
            summary = _clean_summary(raw_text)
            author = section_author or _match_author(raw_text, authors)
            item_type = _infer_item_type(summary)
            sentiment = _infer_sentiment(summary)
            symbols = _extract_symbol_mentions(summary)
            companies = _extract_company_mentions(summary)
            topic_tags = _infer_topic_tags(summary)
            is_rumor = item_type == "rumor"
            post_url = _extract_post_url(summary)
            rows.append(
                {
                    "author_name": _author_name(author),
                    "author_slug": _author_slug(author),
                    "author_tag": _author_tag(author),
                    "post_url": post_url,
                    "post_id": _extract_post_id(post_url),
                    "published_at": "",
                    "item_title": _infer_item_title(summary, section_title),
                    "raw_text": raw_text,
                    "summary": summary,
                    "mentioned_companies": ", ".join(companies),
                    "mentioned_symbols": ", ".join(symbols),
                    "topic_tags": ", ".join(topic_tags),
                    "item_type": item_type,
                    "sentiment": sentiment,
                    "reliability_level": "unknown",
                    "is_rumor": is_rumor,
                    "materiality": _infer_materiality(summary, symbols, companies),
                    "action_suggestion": _infer_action_suggestion(item_type, sentiment, symbols, companies),
                    "selected_for_research": False,
                    "selected_for_premarket": False,
                    "human_note": "",
                }
            )
    if not rows:
        rows.append(_fallback_digest_item(text, authors))
    return pd.DataFrame(rows, columns=ITEM_COLUMNS)


def split_digest_markdown(markdown: str, author_sources: pd.DataFrame | list[dict[str, Any]] | dict[str, Any] | None = None) -> pd.DataFrame:
    return parse_snowball_digest_markdown(markdown, pd.DataFrame(_normalize_author_sources(author_sources)))


def _read_json_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False, "data": None, "raw": "", "error": ""}
    try:
        raw = path.read_text(encoding="utf-8")
        return {"path": str(path), "exists": True, "data": json.loads(raw), "raw": raw, "error": ""}
    except Exception as exc:
        return {"path": str(path), "exists": True, "data": None, "raw": "", "error": str(exc)}


def _count_seen_posts(seen: Any) -> int:
    if not isinstance(seen, dict):
        return 0
    count = 0
    for value in seen.values():
        if isinstance(value, dict):
            count += len(value)
        elif isinstance(value, (list, tuple, set)):
            count += len(value)
        elif value:
            count += 1
    return count


def _backfill_digest_hashes(con) -> None:
    try:
        rows = con.execute(
            """
            SELECT digest_id, markdown
            FROM snowball_digests
            WHERE content_hash IS NULL AND markdown IS NOT NULL AND markdown <> ''
            """
        ).fetchall()
    except Exception:
        rows = []
    for digest_id, markdown in rows:
        con.execute(
            "UPDATE snowball_digests SET content_hash = ? WHERE digest_id = ?",
            [_sha256_text(markdown), digest_id],
        )
    try:
        con.execute(
            """
            UPDATE snowball_digests
            SET item_count = (
                SELECT COUNT(*)
                FROM snowball_digest_items
                WHERE snowball_digest_items.digest_id = snowball_digests.digest_id
            )
            WHERE item_count IS NULL
            """
        )
    except Exception:
        pass


def _has_column(con, table_name: str, column_name: str) -> bool:
    try:
        row = con.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = ? AND column_name = ?
            """,
            [table_name, column_name],
        ).fetchone()
        return bool(row and row[0])
    except Exception:
        return False


def _homepage_url(author_slug: str) -> str:
    slug = _text(author_slug)
    return f"https://xueqiu.com/{slug}" if slug else ""


def _source_config_hash(source: dict[str, Any]) -> str:
    raw = json.dumps(source, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return _sha256_text(raw)


def _sha256_text(text: Any) -> str:
    return hashlib.sha256(_text(text).encode("utf-8")).hexdigest()


def _markdown_table(df: pd.DataFrame, columns: list[str]) -> list[str]:
    selected = [column for column in columns if column in df.columns]
    if not selected:
        return ["暂无结构化条目。"]
    lines = [
        "| " + " | ".join(selected) + " |",
        "| " + " | ".join(["---"] * len(selected)) + " |",
    ]
    for row in df[selected].to_dict(orient="records"):
        lines.append("| " + " | ".join(_md_cell(row.get(column)) for column in selected) + " |")
    return lines


def _high_priority_items(items: pd.DataFrame) -> pd.DataFrame:
    if items.empty:
        return items
    mask = pd.Series([False] * len(items), index=items.index)
    if "selected_for_research" in items.columns:
        mask = mask | items["selected_for_research"].fillna(False).astype(bool)
    if "selected_for_premarket" in items.columns:
        mask = mask | items["selected_for_premarket"].fillna(False).astype(bool)
    if "materiality" in items.columns:
        mask = mask | (items["materiality"].fillna("") == "high")
    if {"is_rumor", "action_suggestion"}.issubset(items.columns):
        mask = mask | (items["is_rumor"].fillna(False).astype(bool) & (items["action_suggestion"].fillna("") == "verify"))
    return items[mask].copy()


def _mention_summary(items: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for field, mention_type in [("mentioned_symbols", "symbol"), ("mentioned_companies", "company")]:
        if field not in items.columns:
            continue
        counts: dict[str, int] = {}
        for value in items[field].tolist():
            for mention in _split_mentions(value):
                counts[mention] = counts.get(mention, 0) + 1
        rows.extend({"mention_type": mention_type, "mention": key, "item_count": value} for key, value in sorted(counts.items()))
    return pd.DataFrame(rows, columns=["mention_type", "mention", "item_count"])


def _split_mentions(value: Any) -> list[str]:
    return [part.strip() for part in re.split(r"[,，/、\s]+", _text(value)) if part.strip()]


def _md_cell(value: Any) -> str:
    text = _text(value)
    return text.replace("|", "\\|").replace("\n", " ")


def _find_author_source(con, author_slug: str, author_name: str) -> dict[str, Any] | None:
    if author_slug:
        df = con.execute(
            "SELECT * FROM snowball_author_sources WHERE author_slug = ? LIMIT 1",
            [author_slug],
        ).df()
        if not df.empty:
            return _row_to_dict(df.iloc[0].to_dict())
    if author_name:
        df = con.execute(
            "SELECT * FROM snowball_author_sources WHERE author_name = ? LIMIT 1",
            [author_name],
        ).df()
        if not df.empty:
            return _row_to_dict(df.iloc[0].to_dict())
    return None


def _normalize_author_sources(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, pd.DataFrame):
        records = value.to_dict(orient="records")
    elif isinstance(value, dict) and isinstance(value.get("sources"), list):
        records = value["sources"]
    elif isinstance(value, dict):
        records = [value]
    elif isinstance(value, list):
        records = value
    else:
        return []

    normalized = []
    for record in records:
        if not isinstance(record, dict):
            continue
        name = _text(record.get("name") or record.get("author_name"))
        slug = _text(record.get("slug") or record.get("author_slug"))
        if not name and not slug:
            continue
        normalized.append(
            {
                **record,
                "name": name,
                "slug": slug,
                "tag": _text(record.get("tag")),
            }
        )
    return normalized


def _split_markdown_sections(text: str) -> list[dict[str, str]]:
    """Split digest into heading sections. Only ## and ### are treated as item section heads."""
    sections: list[dict[str, str]] = []
    current_title = ""
    current_lines: list[str] = []
    saw_section_heading = False

    def flush() -> None:
        nonlocal current_title, current_lines
        body = _text("\n".join(current_lines))
        if current_title or body:
            sections.append({"title": current_title, "body": body})
        current_lines = []

    for raw_line in text.splitlines():
        heading_match = re.match(r"^\s{0,3}#{2,3}\s+(.+?)\s*$", raw_line)
        if heading_match:
            if saw_section_heading or _text("\n".join(current_lines)):
                flush()
            current_title = _compact_text(heading_match.group(1).strip("# "))
            saw_section_heading = True
            continue
        if saw_section_heading:
            current_lines.append(raw_line)

    if saw_section_heading:
        flush()
    if sections:
        return [section for section in sections if _text(section.get("title")) or _text(section.get("body"))]

    pieces = _split_content_items(text)
    return [{"title": "", "body": piece} for piece in pieces]


def _split_sections_by_author(text: str, authors: list[dict[str, Any]]) -> list[tuple[dict[str, Any] | None, str]]:
    sections: list[tuple[dict[str, Any] | None, list[str]]] = []
    current_author: dict[str, Any] | None = None
    current_lines: list[str] = []

    def flush() -> None:
        if current_lines:
            sections.append((current_author, current_lines.copy()))
            current_lines.clear()

    for line in text.splitlines():
        stripped = line.strip()
        candidate_title = ""
        heading_match = re.match(r"^\s{0,3}#{1,6}\s+(.+)$", stripped)
        bold_match = re.match(r"^\s*[-*]?\s*\*{0,2}([^*：:]{2,50})\*{0,2}\s*[：:]?\s*$", stripped)
        if heading_match:
            candidate_title = heading_match.group(1)
        elif bold_match and len(stripped) <= 80:
            candidate_title = bold_match.group(1)

        matched = _match_author(candidate_title, authors) if candidate_title else None
        if matched:
            flush()
            current_author = matched
            continue
        current_lines.append(line)

    flush()
    if not sections:
        return [(None, text)]
    return [(author, "\n".join(lines)) for author, lines in sections if _text("\n".join(lines))]


def _split_content_items(text: str) -> list[str]:
    items: list[str] = []
    current: list[str] = []

    def flush() -> None:
        item = _text(" ".join(current))
        if item:
            items.append(item)
        current.clear()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if re.match(r"^\s{0,3}#{1,6}\s+", line):
            flush()
            continue
        bullet_match = re.match(r"^([-*+]|\d+[.)])\s+(.+)$", line)
        if bullet_match:
            flush()
            current.append(bullet_match.group(2))
        else:
            current.append(line)
    flush()
    return items


def _match_author(text: str, authors: list[dict[str, Any]]) -> dict[str, Any] | None:
    normalized = _text(text).lower()
    if not normalized:
        return None
    for author in authors:
        for key in ("name", "author_name", "slug", "author_slug"):
            token = _text(author.get(key)).lower()
            if token and token in normalized:
                return author
        slug = _text(author.get("slug") or author.get("author_slug")).lower()
        if slug and f"https://xueqiu.com/{slug}" in normalized:
            return author
    return None


def _author_name(author: dict[str, Any] | None) -> str:
    if not author:
        return "未识别"
    return _text(author.get("name") or author.get("author_name")) or "未识别"


def _author_slug(author: dict[str, Any] | None) -> str:
    if not author:
        return ""
    return _text(author.get("slug") or author.get("author_slug"))


def _author_tag(author: dict[str, Any] | None) -> str:
    if not author:
        return ""
    return _text(author.get("tag") or author.get("author_tag"))


def _compact_text(text: Any) -> str:
    return re.sub(r"\s+", " ", _text(text)).strip()


def _clean_summary(text: str, limit: int = 200) -> str:
    cleaned = _compact_text(text)
    cleaned = re.sub(r"^\*{1,2}(.+?)\*{1,2}[：:]\s*", "", cleaned)
    return cleaned[:limit].rstrip()


def _infer_item_type(text: str) -> str:
    if _contains_any(text, RUMOR_KEYWORDS):
        return "rumor"
    if _contains_any(text, ["CPI", "PPI", "PMI", "利率", "降息", "加息", "汇率", "美元", "通胀", "就业", "GDP", "宏观"]):
        return "macro"
    if _contains_any(text, ["数据", "同比", "环比", "增速", "%", "百分点", "估值", "PE", "PB"]):
        return "data"
    if _contains_any(text, FACT_KEYWORDS):
        return "fact"
    if _contains_any(text, SENTIMENT_KEYWORDS):
        return "market_sentiment"
    if _contains_any(text, OPINION_KEYWORDS):
        return "opinion"
    return "opinion"


def _infer_sentiment(text: str) -> str:
    positive = _contains_any(text, POSITIVE_KEYWORDS)
    negative = _contains_any(text, NEGATIVE_KEYWORDS)
    if positive and negative:
        return "mixed"
    if positive:
        return "positive"
    if negative:
        return "negative"
    return "uncertain"


def _extract_symbol_mentions(text: str) -> list[str]:
    matches: list[str] = []
    for prefix, code in re.findall(r"\b(SH|SZ|BJ)([0368]\d{5})\b", text, flags=re.IGNORECASE):
        matches.append(code)
    matches.extend(re.findall(r"\b[0368]\d{5}\b", text))
    matches.extend(re.findall(r"\b\d{4,5}\.HK\b", text, flags=re.IGNORECASE))
    matches.extend(re.findall(r"\bHK\d{4,5}\b", text, flags=re.IGNORECASE))
    matches.extend(ticker.lstrip("$") for ticker in re.findall(r"\$[A-Z]{1,6}\b", text))
    return _unique_texts(matches)


def _extract_company_mentions(text: str) -> list[str]:
    matches = re.findall(
        r"\$?([\u4e00-\u9fffA-Za-z0-9·]{2,24})[（(]\s*(?:SH|SZ|BJ)?(?:[0368]\d{5}|\d{4,5}\.HK|HK\d{4,5}|\$?[A-Z]{1,6})\s*[）)]\$?",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = []
    for match in matches:
        company = re.sub(r"^(据说|听说|传闻|网传|消息称|市场传)", "", _text(match).strip(" -:："))
        if len(company) >= 2:
            cleaned.append(company)
    return _unique_texts(cleaned)


def _extract_post_url(text: str) -> str:
    match = re.search(r"https://xueqiu\.com/[A-Za-z0-9_]+(?:/\d+)?", text)
    return match.group(0) if match else ""


def _extract_post_id(post_url: str) -> str:
    match = re.search(r"/(\d+)$", _text(post_url))
    return match.group(1) if match else ""


def _infer_topic_tags(text: str) -> list[str]:
    result = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        if _contains_any(text, keywords):
            result.append(topic)
    return result


def _infer_item_title(text: str, section_title: str = "") -> str:
    title = _compact_text(section_title)
    if title:
        return title[:80].rstrip("。；;，,")
    cleaned = _clean_summary(text, limit=40)
    return cleaned.rstrip("。；;，,")


def _infer_materiality(text: str, symbols: list[str], companies: list[str]) -> str:
    if _contains_any(text, HIGH_MATERIALITY_KEYWORDS):
        return "high"
    return "unknown"


def _normalize_item_type(value: Any, is_rumor: Any = None) -> str:
    item_type = _text(value)
    if item_type in ITEM_TYPE_OPTIONS:
        return item_type
    if item_type == "sentiment":
        return "market_sentiment"
    if item_type == "unknown":
        return "other"
    return "rumor" if _bool_or_false(is_rumor) else "other"


def _infer_action_suggestion(item_type: str, sentiment: str, symbols: list[str], companies: list[str]) -> str:
    if item_type == "rumor":
        return "verify"
    if sentiment == "negative":
        return "monitor"
    if sentiment == "positive" and (symbols or companies):
        return "pre_market_watch"
    if symbols or companies:
        return "research"
    return "ignore"


def _fallback_digest_item(text: str, authors: list[dict[str, Any]]) -> dict[str, Any]:
    raw_text = _compact_text(text)
    summary = _clean_summary(raw_text, limit=200)
    author = _match_author(raw_text, authors)
    item_type = _infer_item_type(text)
    is_rumor = item_type == "rumor"
    symbols = _extract_symbol_mentions(text)
    companies = _extract_company_mentions(text)
    topic_tags = _infer_topic_tags(text)
    post_url = _extract_post_url(text)
    sentiment = _infer_sentiment(raw_text)
    return {
        "author_name": _author_name(author),
        "author_slug": _author_slug(author),
        "author_tag": _author_tag(author),
        "post_url": post_url,
        "post_id": _extract_post_id(post_url),
        "published_at": "",
        "item_title": _infer_item_title(summary),
        "raw_text": raw_text,
        "summary": summary,
        "mentioned_companies": ", ".join(companies),
        "mentioned_symbols": ", ".join(symbols),
        "topic_tags": ", ".join(topic_tags),
        "item_type": item_type if item_type != "other" else "opinion",
        "sentiment": sentiment,
        "reliability_level": "unknown",
        "is_rumor": is_rumor,
        "materiality": _infer_materiality(text, symbols, companies),
        "action_suggestion": _infer_action_suggestion(item_type, sentiment, symbols, companies),
        "selected_for_research": False,
        "selected_for_premarket": False,
        "human_note": "",
    }


def _contains_any(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def _unique_texts(values) -> list[str]:
    result = []
    seen = set()
    for value in values:
        text = _text(value)
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def _append_result_file_row(rows: list[dict[str, Any]], seen: set[str], path: Path, source_location: str) -> None:
    resolved = _resolve_safely(path)
    if resolved in seen:
        return
    seen.add(resolved)
    stat = path.stat()
    rows.append(
        {
            "path": str(path),
            "file_name": path.name,
            "file_ext": path.suffix.lower().lstrip("."),
            "size": stat.st_size,
            "modified_at": datetime.fromtimestamp(stat.st_mtime),
            "source_location": source_location,
        }
    )


def _is_allowed_result_file(path: Path) -> bool:
    if not path.is_file():
        return False
    home = get_snowball_follow_home()
    resolved_home = _resolve_safely(home)
    resolved_path = _resolve_safely(path)
    if _is_relative_to(resolved_path, resolved_home):
        if resolved_path in {_resolve_safely(home / "config.json"), _resolve_safely(home / "state.json")}:
            return False
        return path.suffix.lower() in SNOWBALL_HOME_RESULT_SUFFIXES

    for output_dir in get_snowball_output_dirs():
        resolved_dir = _resolve_safely(output_dir)
        if resolved_dir == resolved_home:
            continue
        if _is_relative_to(resolved_path, resolved_dir):
            name = path.name.lower()
            return (
                path.suffix.lower() in SNOWBALL_TEMP_RESULT_SUFFIXES
                and (name.startswith("snowball-digest-") or name.startswith("snowball_digest_"))
            )
    return False


def _is_relative_to(path: Path | str, root: Path | str) -> bool:
    path_obj = Path(path)
    root_obj = Path(root)
    return path_obj == root_obj or root_obj in path_obj.parents


def _unique_paths(paths: list[Path]) -> list[Path]:
    result = []
    seen: set[str] = set()
    for path in paths:
        resolved = _resolve_safely(path)
        if resolved in seen:
            continue
        seen.add(resolved)
        result.append(path)
    return result


def _resolve_safely(path: Path) -> str:
    try:
        return str(path.expanduser().resolve())
    except OSError:
        return str(path.expanduser().absolute())


def _is_empty_item(row: dict[str, Any]) -> bool:
    ignored = {"is_rumor", "selected_for_research", "selected_for_premarket"}
    return not any(_text(row.get(column)) for column in ITEM_COLUMNS if column not in ignored)


def _coerce_date(value: Any) -> date | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        return None
    return pd.to_datetime(text).date()


def _coerce_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, datetime):
        return value
    text = _text(value)
    if not text:
        return None
    try:
        parsed = pd.to_datetime(text)
        if pd.isna(parsed):
            return None
        if hasattr(parsed, "to_pydatetime"):
            result = parsed.to_pydatetime()
            return result.replace(tzinfo=None) if getattr(result, "tzinfo", None) else result
        return parsed
    except Exception:
        return None


def _bool_or_false(value: Any) -> bool:
    if isinstance(value, bool):
        return value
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


def _row_to_dict(row: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for key, value in row.items():
        try:
            if pd.isna(value):
                result[key] = None
                continue
        except (TypeError, ValueError):
            pass
        result[key] = value
    return result


def _none_if_empty(value: Any) -> Any | None:
    text = _text(value)
    return text if text else None


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _env(name: str) -> str:
    return os.environ.get(name, "")
