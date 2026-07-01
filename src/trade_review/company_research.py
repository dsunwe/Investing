from __future__ import annotations

import os
import re
import uuid
import hashlib
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from .config import DATA_DIR


COMPANIES_TABLE = "companies"
COMPANY_ALIASES_TABLE = "company_aliases"
RESEARCH_DOCUMENTS_TABLE = "research_documents"
RESEARCH_SUMMARIES_TABLE = "research_summaries"
INVESTMENT_THESES_TABLE = "investment_theses"
RESEARCH_DOCUMENT_LINKS_TABLE = "research_document_links"
COMPANY_RESEARCH_SUBDIRS = [
    "00_company_profile",
    "01_announcements",
    "02_financial_reports",
    "03_research_reports",
    "04_news",
    "05_rumors",
    "06_meeting_notes",
    "07_snowball",
    "08_my_notes",
    "09_ai_outputs",
]
DOCUMENT_TYPE_SUBDIRS = {
    "announcement": "01_announcements",
    "financial_report": "02_financial_reports",
    "research_report": "03_research_reports",
    "news": "04_news",
    "rumor": "05_rumors",
    "meeting_note": "06_meeting_notes",
    "snowball": "07_snowball",
    "my_note": "08_my_notes",
    "other": "08_my_notes",
    "公司资料": "00_company_profile",
    "公司简介": "00_company_profile",
    "公告": "01_announcements",
    "财报": "02_financial_reports",
    "财务报告": "02_financial_reports",
    "年报": "02_financial_reports",
    "季报": "02_financial_reports",
    "研报": "03_research_reports",
    "研究报告": "03_research_reports",
    "新闻": "04_news",
    "传闻": "05_rumors",
    "调研纪要": "06_meeting_notes",
    "会议纪要": "06_meeting_notes",
    "雪球": "07_snowball",
    "雪球观点": "07_snowball",
    "雪球日报": "07_snowball",
    "个人笔记": "08_my_notes",
    "我的笔记": "08_my_notes",
    "AI输出": "09_ai_outputs",
    "AI 输出": "09_ai_outputs",
}
SOURCE_TYPE_OPTIONS = {
    "announcement",
    "financial_report",
    "research_report",
    "news",
    "rumor",
    "meeting_note",
    "snowball",
    "my_note",
    "other",
}
SOURCE_TYPE_ALIASES = {
    "公司资料": "other",
    "公司简介": "other",
    "公告": "announcement",
    "财报": "financial_report",
    "财务报告": "financial_report",
    "年报": "financial_report",
    "季报": "financial_report",
    "研报": "research_report",
    "研究报告": "research_report",
    "新闻": "news",
    "传闻": "rumor",
    "调研纪要": "meeting_note",
    "会议纪要": "meeting_note",
    "雪球": "snowball",
    "雪球观点": "snowball",
    "雪球日报": "snowball",
    "个人笔记": "my_note",
    "我的笔记": "my_note",
    "AI输出": "other",
    "AI 输出": "other",
    "pdf": "other",
    "txt": "my_note",
    "md": "my_note",
    "pasted_text": "my_note",
}
ALIAS_TYPE_OPTIONS = {"official", "short_name", "ticker", "nickname", "product", "brand", "snowball", "other"}
ALIAS_TYPE_ALIASES = {
    "证券简称": "short_name",
    "简称": "short_name",
    "曾用名": "official",
    "拼音": "nickname",
    "英文名": "official",
    "代码": "ticker",
    "股票代码": "ticker",
    "产品": "product",
    "品牌": "brand",
    "雪球": "snowball",
    "雪球账号": "snowball",
    "雪球昵称": "snowball",
    "其他": "other",
}


# Extension points reserved for later phases:
# 1. AI company research agent can read research_documents and write ai_summary / ai_tags.
# 2. Research documents can later link to investment_thesis_id.
# 3. Rumor pool can later write rumor_id and enforce low-credibility blocking.
# 4. Pre-market plans can later link to pre_market_plan_id / pre_trade_candidate_id.


COMPANIES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS companies (
    company_id VARCHAR PRIMARY KEY,
    security_code VARCHAR,
    company_name VARCHAR,
    short_name VARCHAR,
    exchange VARCHAR,
    industry VARCHAR,
    sector VARCHAR,
    theme_tags TEXT,
    watch_status VARCHAR,
    research_status VARCHAR,
    folder_path TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


COMPANY_ALIASES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS company_aliases (
    alias_id VARCHAR PRIMARY KEY,
    company_id VARCHAR,
    alias VARCHAR,
    alias_type VARCHAR,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


RESEARCH_DOCUMENTS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS research_documents (
    document_id VARCHAR PRIMARY KEY,
    company_id VARCHAR,
    security_code VARCHAR,
    company_name VARCHAR,
    doc_date DATE,
    imported_at TIMESTAMP,
    source_type VARCHAR,
    source_name VARCHAR,
    source_url TEXT,
    upstream_type VARCHAR,
    upstream_id VARCHAR,
    title TEXT,
    local_path TEXT,
    file_name TEXT,
    file_ext VARCHAR,
    content_hash VARCHAR,
    text_hash VARCHAR,
    raw_text TEXT,
    language VARCHAR,
    is_public BOOLEAN,
    is_rumor BOOLEAN,
    materiality VARCHAR,
    reliability_level VARCHAR,
    processing_status VARCHAR,
    notes TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


RESEARCH_SUMMARIES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS research_summaries (
    summary_id VARCHAR PRIMARY KEY,
    document_id VARCHAR,
    company_id VARCHAR,
    one_line_summary TEXT,
    key_points TEXT,
    business_impact TEXT,
    financial_impact TEXT,
    risk_impact TEXT,
    catalyst_impact TEXT,
    sentiment VARCHAR,
    impact_score INTEGER,
    confidence_score INTEGER,
    thesis_changed BOOLEAN,
    change_summary TEXT,
    questions_to_verify TEXT,
    created_by VARCHAR,
    ai_model VARCHAR,
    prompt_version VARCHAR,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


INVESTMENT_THESES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS investment_theses (
    thesis_id VARCHAR PRIMARY KEY,
    company_id VARCHAR,
    security_code VARCHAR,
    company_name VARCHAR,
    thesis_date DATE,
    thesis_version INTEGER,
    bull_case TEXT,
    base_case TEXT,
    bear_case TEXT,
    key_assumptions TEXT,
    key_risks TEXT,
    key_catalysts TEXT,
    valuation_view TEXT,
    rating VARCHAR,
    conviction_score INTEGER,
    time_horizon VARCHAR,
    changed_from_previous BOOLEAN,
    change_reason TEXT,
    source_document_ids TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


RESEARCH_DOCUMENT_LINKS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS research_document_links (
    link_id VARCHAR PRIMARY KEY,
    document_id VARCHAR,
    linked_type VARCHAR,
    linked_id VARCHAR,
    relation_type VARCHAR,
    note TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


COMPANY_RESEARCH_MIGRATIONS = [
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS security_code VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS company_name VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS short_name VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS exchange VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS industry VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS sector VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS theme_tags TEXT",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS watch_status VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS research_status VARCHAR",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS folder_path TEXT",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE companies ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE company_aliases ADD COLUMN IF NOT EXISTS company_id VARCHAR",
    "ALTER TABLE company_aliases ADD COLUMN IF NOT EXISTS alias VARCHAR",
    "ALTER TABLE company_aliases ADD COLUMN IF NOT EXISTS alias_type VARCHAR",
    "ALTER TABLE company_aliases ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE company_aliases ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS company_id VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS security_code VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS company_name VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS doc_date DATE",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS imported_at TIMESTAMP",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS source_type VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS source_name VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS source_url TEXT",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS upstream_type VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS upstream_id VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS title TEXT",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS local_path TEXT",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS file_name TEXT",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS file_ext VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS content_hash VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS text_hash VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS raw_text TEXT",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS language VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS is_public BOOLEAN",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS is_rumor BOOLEAN",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS materiality VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS reliability_level VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS processing_status VARCHAR",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS notes TEXT",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE research_documents ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS document_id VARCHAR",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS company_id VARCHAR",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS one_line_summary TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS key_points TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS business_impact TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS financial_impact TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS risk_impact TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS catalyst_impact TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS sentiment VARCHAR",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS impact_score INTEGER",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS confidence_score INTEGER",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS thesis_changed BOOLEAN",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS change_summary TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS questions_to_verify TEXT",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS created_by VARCHAR",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS ai_model VARCHAR",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS prompt_version VARCHAR",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE research_summaries ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS company_id VARCHAR",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS security_code VARCHAR",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS company_name VARCHAR",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS thesis_date DATE",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS thesis_version INTEGER",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS bull_case TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS base_case TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS bear_case TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS key_assumptions TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS key_risks TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS key_catalysts TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS valuation_view TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS rating VARCHAR",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS conviction_score INTEGER",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS time_horizon VARCHAR",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS changed_from_previous BOOLEAN",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS change_reason TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS source_document_ids TEXT",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE investment_theses ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE research_document_links ADD COLUMN IF NOT EXISTS document_id VARCHAR",
    "ALTER TABLE research_document_links ADD COLUMN IF NOT EXISTS linked_type VARCHAR",
    "ALTER TABLE research_document_links ADD COLUMN IF NOT EXISTS linked_id VARCHAR",
    "ALTER TABLE research_document_links ADD COLUMN IF NOT EXISTS relation_type VARCHAR",
    "ALTER TABLE research_document_links ADD COLUMN IF NOT EXISTS note TEXT",
    "ALTER TABLE research_document_links ADD COLUMN IF NOT EXISTS created_at TIMESTAMP",
    "ALTER TABLE research_document_links ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
]


def ensure_company_research_schema(con) -> None:
    con.execute(COMPANIES_SCHEMA_SQL)
    con.execute(COMPANY_ALIASES_SCHEMA_SQL)
    con.execute(RESEARCH_DOCUMENTS_SCHEMA_SQL)
    con.execute(RESEARCH_SUMMARIES_SCHEMA_SQL)
    con.execute(INVESTMENT_THESES_SCHEMA_SQL)
    con.execute(RESEARCH_DOCUMENT_LINKS_SCHEMA_SQL)
    for statement in COMPANY_RESEARCH_MIGRATIONS:
        con.execute(statement)
    company_columns = _table_columns(con, "companies")
    if "folder_path" in company_columns and "research_folder" in company_columns:
        con.execute("UPDATE companies SET folder_path = COALESCE(folder_path, research_folder) WHERE folder_path IS NULL")
    con.execute("UPDATE companies SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE companies SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE companies SET watch_status = '普通观察' WHERE watch_status IS NULL")
    con.execute("UPDATE companies SET watch_status = '持仓' WHERE watch_status = 'holding'")
    con.execute("UPDATE companies SET watch_status = '普通观察' WHERE watch_status = 'watching'")
    con.execute("UPDATE companies SET watch_status = '已剔除' WHERE watch_status = 'archived'")
    con.execute("UPDATE companies SET research_status = COALESCE(research_status, '未研究') WHERE research_status IS NULL")
    con.execute("UPDATE company_aliases SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE company_aliases SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    _normalize_company_aliases(con)
    _normalize_research_documents(con)
    con.execute("UPDATE research_documents SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE research_documents SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE research_documents SET imported_at = COALESCE(imported_at, created_at, current_timestamp) WHERE imported_at IS NULL")
    con.execute("UPDATE research_documents SET content_hash = COALESCE(content_hash, text_hash) WHERE content_hash IS NULL")
    con.execute("UPDATE research_documents SET text_hash = COALESCE(text_hash, content_hash) WHERE text_hash IS NULL")
    con.execute("UPDATE research_documents SET materiality = COALESCE(materiality, 'unknown') WHERE materiality IS NULL")
    con.execute("UPDATE research_documents SET reliability_level = COALESCE(reliability_level, 'unknown') WHERE reliability_level IS NULL")
    con.execute("UPDATE research_documents SET processing_status = COALESCE(processing_status, 'pending') WHERE processing_status IS NULL")
    con.execute("UPDATE research_documents SET language = COALESCE(language, 'zh') WHERE language IS NULL")
    con.execute("UPDATE research_documents SET is_public = COALESCE(is_public, FALSE) WHERE is_public IS NULL")
    con.execute("UPDATE research_documents SET is_rumor = COALESCE(is_rumor, source_type = 'rumor', FALSE) WHERE is_rumor IS NULL")
    con.execute("UPDATE research_summaries SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE research_summaries SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE research_summaries SET created_by = COALESCE(created_by, 'human') WHERE created_by IS NULL")
    con.execute("UPDATE research_summaries SET sentiment = COALESCE(sentiment, 'uncertain') WHERE sentiment IS NULL")
    con.execute("UPDATE research_summaries SET confidence_score = COALESCE(confidence_score, 50) WHERE confidence_score IS NULL")
    con.execute("UPDATE research_summaries SET thesis_changed = COALESCE(thesis_changed, FALSE) WHERE thesis_changed IS NULL")
    _dedupe_research_summaries(con)
    con.execute("UPDATE investment_theses SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE investment_theses SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("UPDATE investment_theses SET changed_from_previous = COALESCE(changed_from_previous, FALSE) WHERE changed_from_previous IS NULL")
    con.execute("UPDATE research_document_links SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE research_document_links SET updated_at = COALESCE(updated_at, created_at, current_timestamp) WHERE updated_at IS NULL")
    con.execute("CREATE INDEX IF NOT EXISTS idx_companies_security_code ON companies(security_code)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_company_aliases_company ON company_aliases(company_id)")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_company_aliases_company_alias ON company_aliases(company_id, alias)")
    document_columns = _table_columns(con, "research_documents")
    if "document_date" in document_columns:
        con.execute("CREATE INDEX IF NOT EXISTS idx_research_documents_company_date ON research_documents(company_id, document_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_documents_company_doc_date ON research_documents(company_id, doc_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_documents_text_hash ON research_documents(text_hash)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_documents_content_hash ON research_documents(content_hash)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_summaries_document ON research_summaries(document_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_summaries_company ON research_summaries(company_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_investment_theses_company_version ON investment_theses(company_id, thesis_version)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_document_links_document ON research_document_links(document_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_document_links_linked ON research_document_links(linked_type, linked_id)")


def get_company_research_root() -> Path:
    configured = (
        os.environ.get("TRADE_REVIEW_RESEARCH_ROOT")
        or os.environ.get("TRADE_REVIEW_COMPANY_RESEARCH_ROOT")
        or os.environ.get("COMPANY_RESEARCH_ROOT")
    )
    root = Path(configured).expanduser() if configured else DATA_DIR / "research" / "companies"
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_path_part(value: Any, fallback: str = "unknown", max_length: int = 80) -> str:
    text = _text(value)
    text = re.sub(r'[\\/:*?"<>|\r\n\t]+', "", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    if not text:
        text = fallback
    return text[:max_length].strip(" .") or fallback


def list_companies(con) -> pd.DataFrame:
    ensure_company_research_schema(con)
    return con.execute(
        """
        SELECT *
        FROM companies
        ORDER BY COALESCE(security_code, ''), COALESCE(company_name, ''), created_at
        """
    ).df()


def load_company(con, company_id: str) -> dict[str, Any] | None:
    ensure_company_research_schema(con)
    if not _text(company_id):
        return None
    df = con.execute("SELECT * FROM companies WHERE company_id = ? LIMIT 1", [company_id]).df()
    if df.empty:
        return None
    row = _row_to_dict(df.iloc[0].to_dict())
    if not row.get("folder_path") and row.get("research_folder"):
        row["folder_path"] = row.get("research_folder")
    if row.get("folder_path") and not row.get("research_folder"):
        row["research_folder"] = row.get("folder_path")
    return row


def upsert_company(con, data: dict[str, Any]) -> str:
    ensure_company_research_schema(con)
    company_id = _text(data.get("company_id"))
    security_code = _none_if_empty(data.get("security_code"))
    company_name = _none_if_empty(data.get("company_name"))
    existing_record = None
    if company_id:
        existing_record = load_company(con, company_id)
        company_name = company_name or (existing_record or {}).get("company_name")
        security_code = security_code if "security_code" in data else (existing_record or {}).get("security_code")
    if not company_name:
        raise ValueError("company_name 不能为空。")

    if not company_id:
        if security_code:
            existing = con.execute(
                """
                SELECT company_id
                FROM companies
                WHERE COALESCE(security_code, '') = ?
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                [security_code],
            ).fetchone()
        else:
            existing = con.execute(
                """
                SELECT company_id
                FROM companies
                WHERE company_name = ?
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                [company_name],
            ).fetchone()
        if existing:
            company_id = existing[0]
            existing_record = load_company(con, company_id)
    if not company_id:
        company_id = str(uuid.uuid4())

    def value_for(key: str, default: Any = None) -> Any:
        if key in data:
            value = _none_if_empty(data.get(key))
            if value is not None:
                return value
        if existing_record:
            return existing_record.get(key)
        return default

    row = {
        "company_id": company_id,
        "security_code": security_code,
        "company_name": company_name,
        "short_name": value_for("short_name"),
        "exchange": value_for("exchange"),
        "industry": value_for("industry"),
        "sector": value_for("sector"),
        "theme_tags": value_for("theme_tags"),
        "watch_status": value_for("watch_status", "普通观察") or "普通观察",
        "research_status": value_for("research_status", "未研究") or "未研究",
    }
    folder = (
        _none_if_empty(data.get("folder_path"))
        or _none_if_empty(data.get("research_folder"))
        or (existing_record or {}).get("folder_path")
        or (existing_record or {}).get("research_folder")
    )
    folder_path = _resolve_company_folder(row, folder)
    _ensure_company_subfolders(folder_path)
    row["folder_path"] = str(folder_path)

    exists = con.execute("SELECT COUNT(*) FROM companies WHERE company_id = ?", [company_id]).fetchone()[0] > 0
    if exists:
        con.execute(
            """
            UPDATE companies
            SET security_code = ?, company_name = ?, short_name = ?, exchange = ?, industry = ?,
                sector = ?, theme_tags = ?, watch_status = ?, research_status = ?, folder_path = ?,
                updated_at = current_timestamp
            WHERE company_id = ?
            """,
            [
                row["security_code"],
                row["company_name"],
                row["short_name"],
                row["exchange"],
                row["industry"],
                row["sector"],
                row["theme_tags"],
                row["watch_status"],
                row["research_status"],
                row["folder_path"],
                company_id,
            ],
        )
    else:
        con.execute(
            """
            INSERT INTO companies (
                company_id, security_code, company_name, short_name, exchange, industry,
                sector, theme_tags, watch_status, research_status, folder_path, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp, current_timestamp)
            """,
            [
                row["company_id"],
                row["security_code"],
                row["company_name"],
                row["short_name"],
                row["exchange"],
                row["industry"],
                row["sector"],
                row["theme_tags"],
                row["watch_status"],
                row["research_status"],
                row["folder_path"],
            ],
        )
    return company_id


def ensure_company_folder(con, company_id: str) -> Path:
    company = load_company(con, company_id)
    if not company:
        raise ValueError("公司不存在，请先保存公司主数据。")
    folder = _none_if_empty(company.get("folder_path")) or _none_if_empty(company.get("research_folder"))
    if not folder:
        folder_path = _resolve_company_folder(company, None)
        _ensure_company_subfolders(folder_path)
        con.execute(
            "UPDATE companies SET folder_path = ?, updated_at = current_timestamp WHERE company_id = ?",
            [str(folder_path), company_id],
        )
        return folder_path
    folder_path = Path(folder).expanduser()
    _ensure_company_subfolders(folder_path)
    return folder_path


def load_aliases(con, company_id: str) -> pd.DataFrame:
    ensure_company_research_schema(con)
    if not _text(company_id):
        return pd.DataFrame(columns=["alias_id", "company_id", "alias", "alias_type", "created_at", "updated_at"])
    return con.execute(
        """
        SELECT *
        FROM company_aliases
        WHERE company_id = ?
        ORDER BY COALESCE(alias_type, ''), COALESCE(alias, '')
        """,
        [company_id],
    ).df()


def save_aliases(con, company_id: str, aliases_df: pd.DataFrame) -> int:
    ensure_company_research_schema(con)
    if not _text(company_id):
        raise ValueError("company_id 不能为空。")
    con.execute("DELETE FROM company_aliases WHERE company_id = ?", [company_id])
    if aliases_df is None or aliases_df.empty:
        return 0
    inserted = 0
    seen_aliases: set[str] = set()
    for row in aliases_df.to_dict(orient="records"):
        alias = _none_if_empty(row.get("alias"))
        if not alias:
            continue
        if alias in seen_aliases:
            continue
        seen_aliases.add(alias)
        con.execute(
            """
            INSERT INTO company_aliases (
                alias_id, company_id, alias, alias_type, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, current_timestamp, current_timestamp)
            """,
            [str(uuid.uuid4()), company_id, alias, normalize_alias_type(row.get("alias_type"))],
        )
        inserted += 1
    return inserted


def archive_uploaded_document(
    con,
    company_id: str,
    uploaded_file: Any | None = None,
    pasted_text: str = "",
    metadata: dict[str, Any] | None = None,
) -> str:
    file_bytes = None
    original_filename = None
    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        original_filename = getattr(uploaded_file, "name", None)
    return archive_research_document(
        con,
        company_id=company_id,
        metadata=metadata or {},
        file_bytes=file_bytes,
        original_filename=original_filename,
        pasted_text=pasted_text,
    )


def archive_research_document(
    con,
    company_id: str,
    metadata: dict[str, Any],
    file_bytes: bytes | str | None = None,
    original_filename: str | None = None,
    pasted_text: str = "",
) -> str:
    ensure_company_research_schema(con)
    company = load_company(con, company_id)
    if not company:
        raise ValueError("公司不存在，请先保存公司主数据。")

    pasted_text = _text(pasted_text)
    if isinstance(file_bytes, str):
        file_bytes = file_bytes.encode("utf-8")
    if file_bytes is None and not pasted_text.strip():
        raise ValueError("请上传文件或粘贴文本。")

    original_filename = Path(original_filename).name if original_filename else None
    suffix = Path(original_filename).suffix.lower() if original_filename else ""
    source_type = normalize_source_type(metadata.get("source_type") or metadata.get("document_type"))
    if not suffix:
        suffix = ".md" if pasted_text and file_bytes is None else ".txt"
    if suffix not in {".pdf", ".txt", ".md"}:
        suffix = ".txt"

    doc_date = _coerce_date(metadata.get("doc_date") or metadata.get("document_date")) or date.today()
    title = _none_if_empty(metadata.get("title"))
    if not title:
        title = Path(original_filename).stem if original_filename else f"{doc_date.isoformat()} 粘贴文本"

    raw_text = pasted_text.strip()
    if not raw_text and file_bytes is not None and suffix in {".txt", ".md"}:
        raw_text = _decode_text(file_bytes)
    bytes_to_write = file_bytes if file_bytes is not None else raw_text.encode("utf-8")
    content_hash = compute_document_hash(raw_text=raw_text, file_bytes=bytes_to_write)
    text_hash = content_hash
    upstream_type = _none_if_empty(metadata.get("upstream_type"))
    if not upstream_type:
        upstream_type = "upload" if file_bytes is not None else "manual"

    folder = ensure_company_folder(con, company_id)
    document_folder = folder / _document_subdir(source_type)
    document_folder.mkdir(parents=True, exist_ok=True)
    file_name = _document_file_name(document_folder, doc_date, source_type, title, suffix)
    stored_path = document_folder / file_name
    stored_path.write_bytes(bytes_to_write)

    document_id = str(uuid.uuid4())
    con.execute(
        """
        INSERT INTO research_documents (
            document_id, company_id, security_code, company_name, doc_date, imported_at,
            source_type, source_name, source_url, upstream_type, upstream_id, title,
            local_path, file_name, file_ext, content_hash, text_hash, raw_text, language,
            is_public, is_rumor, materiality, reliability_level, processing_status,
            notes, created_at, updated_at
        )
        VALUES (
            ?, ?, ?, ?, ?, current_timestamp,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            current_timestamp, current_timestamp
        )
        """,
        [
            document_id,
            company_id,
            company.get("security_code"),
            company.get("company_name") or company.get("short_name"),
            doc_date,
            source_type,
            _none_if_empty(metadata.get("source_name")),
            _none_if_empty(metadata.get("source_url")),
            upstream_type,
            _none_if_empty(metadata.get("upstream_id")),
            title,
            str(stored_path),
            file_name,
            suffix.lstrip("."),
            content_hash,
            text_hash,
            raw_text,
            _none_if_empty(metadata.get("language")) or "zh",
            _bool_or_false(metadata.get("is_public")),
            _bool_or_false(metadata.get("is_rumor")) or source_type == "rumor",
            normalize_materiality(metadata.get("materiality")),
            normalize_reliability_level(metadata.get("reliability_level") or metadata.get("credibility")),
            normalize_processing_status(metadata.get("processing_status")),
            _none_if_empty(metadata.get("notes")),
        ],
    )
    return document_id


def list_research_documents(con, company_id: str | None = None, search_text: str = "") -> pd.DataFrame:
    ensure_company_research_schema(con)
    where = []
    params: list[Any] = []
    if _text(company_id):
        where.append("company_id = ?")
        params.append(_text(company_id))
    search = _text(search_text).lower()
    if search:
        where.append(
            """
            lower(
                COALESCE(security_code, '') || ' ' ||
                COALESCE(company_name, '') || ' ' ||
                COALESCE(title, '') || ' ' ||
                COALESCE(source_type, '') || ' ' ||
                COALESCE(source_name, '') || ' ' ||
                COALESCE(source_url, '') || ' ' ||
                COALESCE(raw_text, '')
            ) LIKE ?
            """
        )
        params.append(f"%{search}%")
    sql = "SELECT * FROM research_documents"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY doc_date DESC NULLS LAST, imported_at DESC NULLS LAST, created_at DESC"
    df = con.execute(sql, params).df()
    return _compat_documents_df(df)


def load_research_document(con, document_id: str) -> dict[str, Any] | None:
    ensure_company_research_schema(con)
    if not _text(document_id):
        return None
    df = con.execute("SELECT * FROM research_documents WHERE document_id = ? LIMIT 1", [document_id]).df()
    if df.empty:
        return None
    row = _row_to_dict(df.iloc[0].to_dict())
    _add_document_compat_keys(row)
    return row


def update_research_document_metadata(con, document_id: str, data: dict[str, Any]) -> None:
    ensure_company_research_schema(con)
    if not _text(document_id):
        raise ValueError("document_id 不能为空。")
    field_aliases = {
        "document_date": "doc_date",
        "document_type": "source_type",
        "credibility": "reliability_level",
        "stored_path": "local_path",
        "content_text": "raw_text",
    }
    allowed_fields = [
        "doc_date",
        "title",
        "source_type",
        "source_name",
        "source_url",
        "upstream_type",
        "upstream_id",
        "local_path",
        "file_name",
        "file_ext",
        "content_hash",
        "text_hash",
        "raw_text",
        "language",
        "is_public",
        "is_rumor",
        "materiality",
        "reliability_level",
        "processing_status",
        "notes",
    ]
    values: dict[str, Any] = {}
    normalized_data = {field_aliases.get(key, key): value for key, value in data.items()}
    for field in allowed_fields:
        if field not in normalized_data:
            continue
        if field == "doc_date":
            values[field] = _coerce_date(normalized_data.get(field))
        elif field == "source_type":
            values[field] = normalize_source_type(normalized_data.get(field))
        elif field in {"is_public", "is_rumor"}:
            values[field] = _bool_or_false(normalized_data.get(field))
        elif field == "materiality":
            values[field] = normalize_materiality(normalized_data.get(field))
        elif field == "reliability_level":
            values[field] = normalize_reliability_level(normalized_data.get(field))
        elif field == "processing_status":
            values[field] = normalize_processing_status(normalized_data.get(field))
        else:
            values[field] = _none_if_empty(normalized_data.get(field))
    if "raw_text" in values and "content_hash" not in values and "text_hash" not in values:
        values["content_hash"] = compute_document_hash(raw_text=values.get("raw_text") or "")
        values["text_hash"] = values["content_hash"]
    if "content_hash" in values and "text_hash" not in values:
        values["text_hash"] = values["content_hash"]
    if "text_hash" in values and "content_hash" not in values:
        values["content_hash"] = values["text_hash"]
    if not values:
        return
    set_clause = ", ".join([f"{field} = ?" for field in values])
    con.execute(
        f"UPDATE research_documents SET {set_clause}, updated_at = current_timestamp WHERE document_id = ?",
        list(values.values()) + [document_id],
    )


def list_research_summaries(con, company_id: str | None = None, document_id: str | None = None) -> pd.DataFrame:
    ensure_company_research_schema(con)
    where = []
    params: list[Any] = []
    if _text(company_id):
        where.append("s.company_id = ?")
        params.append(_text(company_id))
    if _text(document_id):
        where.append("s.document_id = ?")
        params.append(_text(document_id))
    sql = """
        SELECT
            s.*,
            d.doc_date,
            d.source_type,
            d.title,
            d.source_name
        FROM research_summaries s
        LEFT JOIN research_documents d ON s.document_id = d.document_id
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY s.updated_at DESC NULLS LAST, s.created_at DESC NULLS LAST"
    return con.execute(sql, params).df()


def load_research_summary(con, document_id: str, created_by: str | None = None) -> dict[str, Any] | None:
    summaries = list_research_summaries(con, document_id=document_id)
    if created_by:
        summaries = summaries[summaries["created_by"] == normalize_summary_created_by(created_by)]
    if summaries.empty:
        return None
    return _row_to_dict(summaries.iloc[0].to_dict())


def save_research_summary(con, document_id: str, data: dict[str, Any]) -> str:
    ensure_company_research_schema(con)
    document = load_research_document(con, document_id)
    if not document:
        raise ValueError("研究资料不存在。")

    created_by = normalize_summary_created_by(data.get("created_by"))
    existing = con.execute(
        """
        SELECT summary_id
        FROM research_summaries
        WHERE document_id = ?
        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [document_id],
    ).fetchone()
    summary_id = existing[0] if existing else _none_if_empty(data.get("summary_id"))

    row = {
        "summary_id": summary_id or str(uuid.uuid4()),
        "document_id": document_id,
        "company_id": document.get("company_id"),
        "one_line_summary": _none_if_empty(data.get("one_line_summary")),
        "key_points": _none_if_empty(data.get("key_points")),
        "business_impact": _none_if_empty(data.get("business_impact")),
        "financial_impact": _none_if_empty(data.get("financial_impact")),
        "risk_impact": _none_if_empty(data.get("risk_impact")),
        "catalyst_impact": _none_if_empty(data.get("catalyst_impact")),
        "sentiment": normalize_sentiment(data.get("sentiment")),
        "impact_score": _clamp_int(data.get("impact_score"), -5, 5, 0),
        "confidence_score": _clamp_int(data.get("confidence_score"), 0, 100, 50),
        "thesis_changed": _bool_or_false(data.get("thesis_changed")),
        "change_summary": _none_if_empty(data.get("change_summary")),
        "questions_to_verify": _none_if_empty(data.get("questions_to_verify")),
        "created_by": created_by,
        "ai_model": _none_if_empty(data.get("ai_model")),
        "prompt_version": _none_if_empty(data.get("prompt_version")),
    }

    exists = con.execute("SELECT COUNT(*) FROM research_summaries WHERE summary_id = ?", [row["summary_id"]]).fetchone()[0] > 0
    if exists:
        con.execute(
            """
            UPDATE research_summaries
            SET document_id = ?, company_id = ?, one_line_summary = ?, key_points = ?,
                business_impact = ?, financial_impact = ?, risk_impact = ?, catalyst_impact = ?,
                sentiment = ?, impact_score = ?, confidence_score = ?, thesis_changed = ?,
                change_summary = ?, questions_to_verify = ?, created_by = ?, ai_model = ?,
                prompt_version = ?, updated_at = current_timestamp
            WHERE summary_id = ?
            """,
            [
                row["document_id"],
                row["company_id"],
                row["one_line_summary"],
                row["key_points"],
                row["business_impact"],
                row["financial_impact"],
                row["risk_impact"],
                row["catalyst_impact"],
                row["sentiment"],
                row["impact_score"],
                row["confidence_score"],
                row["thesis_changed"],
                row["change_summary"],
                row["questions_to_verify"],
                row["created_by"],
                row["ai_model"],
                row["prompt_version"],
                row["summary_id"],
            ],
        )
    else:
        con.execute(
            """
            INSERT INTO research_summaries (
                summary_id, document_id, company_id, one_line_summary, key_points,
                business_impact, financial_impact, risk_impact, catalyst_impact,
                sentiment, impact_score, confidence_score, thesis_changed, change_summary,
                questions_to_verify, created_by, ai_model, prompt_version, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp, current_timestamp)
            """,
            [
                row["summary_id"],
                row["document_id"],
                row["company_id"],
                row["one_line_summary"],
                row["key_points"],
                row["business_impact"],
                row["financial_impact"],
                row["risk_impact"],
                row["catalyst_impact"],
                row["sentiment"],
                row["impact_score"],
                row["confidence_score"],
                row["thesis_changed"],
                row["change_summary"],
                row["questions_to_verify"],
                row["created_by"],
                row["ai_model"],
                row["prompt_version"],
            ],
        )
    con.execute(
        "DELETE FROM research_summaries WHERE document_id = ? AND summary_id <> ?",
        [document_id, row["summary_id"]],
    )
    return row["summary_id"]


def generate_ai_stub_summary(con, document_id: str, seed: dict[str, Any] | None = None) -> dict[str, Any]:
    ensure_company_research_schema(con)
    document = load_research_document(con, document_id)
    if not document:
        raise ValueError("研究资料不存在。")
    seed = seed or {}
    title = _text(document.get("title")) or "未命名资料"
    source_type = _text(document.get("source_type")) or "other"
    source_name = _text(document.get("source_name")) or "未知来源"
    raw_text = _text(document.get("raw_text"))
    excerpt = raw_text[:160] + ("..." if len(raw_text) > 160 else "")
    impact_score = _clamp_int(seed.get("impact_score"), -5, 5, 0)
    sentiment = normalize_sentiment(seed.get("sentiment") or _sentiment_from_score(impact_score))
    one_line = _text(seed.get("one_line_summary")) or f"{title}：{source_type} 资料已归档，初步情绪为 {sentiment}，影响评分 {impact_score}。"
    key_points = _text(seed.get("key_points")) or "\n".join(
        [
            f"- 资料类型：{source_type}",
            f"- 来源：{source_name}",
            f"- 标题：{title}",
            f"- 原文摘录：{excerpt or 'PDF 或文件资料暂未解析正文。'}",
        ]
    )
    return {
        "document_id": document_id,
        "one_line_summary": one_line,
        "key_points": key_points,
        "business_impact": _text(seed.get("business_impact")) or "业务影响：待结合主营业务、订单、产品或竞争格局进一步人工确认。",
        "financial_impact": _text(seed.get("financial_impact")) or "财务影响：待结合收入、利润率、现金流或估值假设进一步量化。",
        "risk_impact": _text(seed.get("risk_impact")) or "风险影响：待核对信息来源、时间敏感性和反向证据。",
        "catalyst_impact": _text(seed.get("catalyst_impact")) or "催化影响：待观察后续公告、业绩、产业事件或市场反馈。",
        "sentiment": sentiment,
        "impact_score": impact_score,
        "confidence_score": _clamp_int(seed.get("confidence_score"), 0, 100, 50),
        "thesis_changed": _bool_or_false(seed.get("thesis_changed")),
        "change_summary": _text(seed.get("change_summary")),
        "questions_to_verify": _text(seed.get("questions_to_verify")) or "1. 信息源是否可靠？\n2. 对收入、利润或估值的影响是否可量化？\n3. 是否存在反向证据？",
        "created_by": "ai_stub",
        "ai_model": "local_template",
        "prompt_version": "research_summary_stub_v1",
    }


def _resolve_company_folder(company: dict[str, Any], folder: str | None) -> Path:
    root = get_company_research_root()
    if folder:
        path = Path(folder).expanduser()
        return path if path.is_absolute() else root / path
    code = sanitize_path_part(company.get("security_code"), fallback="")
    name = sanitize_path_part(company.get("company_name") or company.get("short_name"), fallback="unknown_company")
    folder_name = f"{code}_{name}" if code else f"UNKNOWN_{name}"
    return root / folder_name


def _ensure_company_subfolders(folder_path: Path) -> None:
    folder_path.mkdir(parents=True, exist_ok=True)
    for subdir in COMPANY_RESEARCH_SUBDIRS:
        (folder_path / subdir).mkdir(parents=True, exist_ok=True)


def _document_subdir(document_type: str) -> str:
    return DOCUMENT_TYPE_SUBDIRS.get(_text(document_type), "08_my_notes")


def _document_file_name(target_dir: Path, document_date: date, document_type: str, title: str, suffix: str) -> str:
    max_length = 120
    suffix = suffix if suffix.startswith(".") else f".{suffix}"
    stem = sanitize_path_part(
        f"{document_date.isoformat()}_{document_type}_{title}",
        fallback=f"{document_date.isoformat()}_资料",
        max_length=max_length - len(suffix),
    )
    candidate = f"{stem}{suffix}"
    if not (target_dir / candidate).exists():
        return candidate
    index = 2
    while True:
        marker = f"_{index}"
        max_stem_length = max_length - len(marker) - len(suffix)
        candidate = f"{stem[:max_stem_length].rstrip(' .')}{marker}{suffix}"
        if not (target_dir / candidate).exists():
            return candidate
        index += 1


def _infer_source_type(suffix: str, pasted_only: bool) -> str:
    if pasted_only:
        return "pasted_text"
    suffix = suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if suffix == ".md":
        return "md"
    if suffix == ".txt":
        return "txt"
    return "other"


def normalize_source_type(value: Any) -> str:
    text = _text(value)
    if not text:
        return "other"
    if text in SOURCE_TYPE_OPTIONS:
        return text
    return SOURCE_TYPE_ALIASES.get(text, "other")


def normalize_materiality(value: Any) -> str:
    text = _text(value)
    return text if text in {"high", "medium", "low", "unknown"} else "unknown"


def normalize_reliability_level(value: Any) -> str:
    text = _text(value)
    return text if text in {"A", "B", "C", "D", "E", "unknown"} else "unknown"


def normalize_processing_status(value: Any) -> str:
    text = _text(value)
    return text if text in {"pending", "summarized", "reviewed", "ignored", "error"} else "pending"


def normalize_sentiment(value: Any) -> str:
    text = _text(value)
    return text if text in {"positive", "negative", "neutral", "mixed", "uncertain"} else "uncertain"


def normalize_summary_created_by(value: Any) -> str:
    text = _text(value)
    return text if text in {"human", "ai_stub"} else "human"


def compute_document_hash(raw_text: str = "", file_bytes: bytes | None = None) -> str | None:
    raw_text = _text(raw_text)
    if raw_text:
        return hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    if file_bytes:
        return hashlib.sha256(file_bytes).hexdigest()
    return None


def _sentiment_from_score(score: int) -> str:
    if score > 0:
        return "positive"
    if score < 0:
        return "negative"
    return "uncertain"


def _clamp_int(value: Any, low: int, high: int, default: int) -> int:
    try:
        if value is None or pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def find_duplicate_documents(con, text_hash: str | None, company_id: str | None = None) -> pd.DataFrame:
    ensure_company_research_schema(con)
    if not _text(text_hash):
        return pd.DataFrame()
    params: list[Any] = [text_hash, text_hash]
    sql = "SELECT * FROM research_documents WHERE (content_hash = ? OR text_hash = ?)"
    if _text(company_id):
        sql += " AND company_id = ?"
        params.append(_text(company_id))
    sql += " ORDER BY imported_at DESC NULLS LAST, created_at DESC"
    return _compat_documents_df(con.execute(sql, params).df())


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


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


def _int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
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
        return value.strip().lower() in {"1", "true", "yes", "y", "是", "改变"}
    return bool(value)


def normalize_alias_type(value: Any) -> str:
    text = _text(value)
    if not text:
        return "other"
    if text in ALIAS_TYPE_OPTIONS:
        return text
    return ALIAS_TYPE_ALIASES.get(text, "other")


def _normalize_company_aliases(con) -> None:
    aliases = con.execute("SELECT alias_id, company_id, alias, alias_type FROM company_aliases").df()
    if aliases.empty:
        return
    seen_keys: set[tuple[str, str]] = set()
    for row in aliases.to_dict(orient="records"):
        alias_id = _text(row.get("alias_id"))
        company_id = _text(row.get("company_id"))
        alias = _text(row.get("alias"))
        if not alias_id:
            continue
        alias_type = normalize_alias_type(row.get("alias_type"))
        if not company_id or not alias:
            con.execute("DELETE FROM company_aliases WHERE alias_id = ?", [alias_id])
            continue
        key = (company_id, alias)
        if key in seen_keys:
            con.execute("DELETE FROM company_aliases WHERE alias_id = ?", [alias_id])
            continue
        seen_keys.add(key)
        con.execute(
            """
            UPDATE company_aliases
            SET alias = ?, alias_type = ?, updated_at = current_timestamp
            WHERE alias_id = ?
            """,
            [alias, alias_type, alias_id],
        )


def _normalize_research_documents(con) -> None:
    columns = _table_columns(con, "research_documents")
    if not columns:
        return
    documents = con.execute("SELECT * FROM research_documents").df()
    if documents.empty:
        return
    for row in documents.to_dict(orient="records"):
        document_id = _text(row.get("document_id"))
        if not document_id:
            continue
        doc_date = _coerce_date(row.get("doc_date") or row.get("document_date"))
        imported_at = row.get("imported_at") or row.get("created_at")
        source_type = normalize_source_type(row.get("source_type") if row.get("source_type") in SOURCE_TYPE_OPTIONS else row.get("document_type") or row.get("source_type"))
        local_path = _none_if_empty(row.get("local_path")) or _none_if_empty(row.get("stored_path"))
        file_name = _none_if_empty(row.get("file_name")) or _none_if_empty(row.get("original_filename"))
        if not file_name and local_path:
            file_name = Path(local_path).name
        file_ext = _none_if_empty(row.get("file_ext"))
        if not file_ext and file_name:
            file_ext = Path(file_name).suffix.lower().lstrip(".")
        raw_text = _text(row.get("raw_text") or row.get("content_text"))
        content_hash = (
            _none_if_empty(row.get("content_hash"))
            or _none_if_empty(row.get("text_hash"))
            or compute_document_hash(raw_text=raw_text)
        )
        text_hash = _none_if_empty(row.get("text_hash")) or content_hash
        con.execute(
            """
            UPDATE research_documents
            SET doc_date = COALESCE(doc_date, ?),
                imported_at = COALESCE(imported_at, ?),
                source_type = ?,
                local_path = COALESCE(local_path, ?),
                file_name = COALESCE(file_name, ?),
                file_ext = COALESCE(file_ext, ?),
                content_hash = COALESCE(content_hash, ?),
                text_hash = COALESCE(text_hash, ?),
                raw_text = COALESCE(raw_text, ?),
                language = COALESCE(language, ?),
                is_public = COALESCE(is_public, ?),
                is_rumor = COALESCE(is_rumor, ?),
                materiality = ?,
                reliability_level = ?,
                processing_status = ?,
                updated_at = COALESCE(updated_at, current_timestamp)
            WHERE document_id = ?
            """,
            [
                doc_date,
                imported_at,
                source_type,
                local_path,
                file_name,
                file_ext,
                content_hash,
                text_hash,
                raw_text,
                _none_if_empty(row.get("language")) or "zh",
                _bool_or_false(row.get("is_public")),
                _bool_or_false(row.get("is_rumor")) or source_type == "rumor",
                normalize_materiality(row.get("materiality")),
                normalize_reliability_level(row.get("reliability_level") or row.get("credibility")),
                normalize_processing_status(row.get("processing_status") or row.get("research_agent_status")),
                document_id,
            ],
        )


def _dedupe_research_summaries(con) -> None:
    columns = _table_columns(con, "research_summaries")
    if not columns:
        return
    con.execute(
        """
        DELETE FROM research_summaries
        WHERE summary_id IN (
            SELECT summary_id
            FROM (
                SELECT
                    summary_id,
                    row_number() OVER (
                        PARTITION BY document_id
                        ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, summary_id DESC
                    ) AS rn
                FROM research_summaries
                WHERE document_id IS NOT NULL AND document_id <> ''
            )
            WHERE rn > 1
        )
        """
    )


def _compat_documents_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    result = df.copy()
    compat_map = {
        "document_date": "doc_date",
        "document_type": "source_type",
        "stored_path": "local_path",
        "content_text": "raw_text",
        "credibility": "reliability_level",
        "original_filename": "file_name",
    }
    for old_field, new_field in compat_map.items():
        if old_field not in result.columns and new_field in result.columns:
            result[old_field] = result[new_field]
    if "content_hash" not in result.columns and "text_hash" in result.columns:
        result["content_hash"] = result["text_hash"]
    if "text_hash" not in result.columns and "content_hash" in result.columns:
        result["text_hash"] = result["content_hash"]
    return result


def _add_document_compat_keys(row: dict[str, Any]) -> None:
    compat_map = {
        "document_date": "doc_date",
        "document_type": "source_type",
        "stored_path": "local_path",
        "content_text": "raw_text",
        "credibility": "reliability_level",
        "original_filename": "file_name",
    }
    for old_field, new_field in compat_map.items():
        if old_field not in row and new_field in row:
            row[old_field] = row.get(new_field)
    if "content_hash" not in row and "text_hash" in row:
        row["content_hash"] = row.get("text_hash")
    if "text_hash" not in row and "content_hash" in row:
        row["text_hash"] = row.get("content_hash")


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _none_if_empty(value: Any) -> Any | None:
    text = _text(value)
    return text if text else None


def _table_columns(con, table_name: str) -> set[str]:
    try:
        info = con.execute(f"PRAGMA table_info('{table_name}')").df()
    except Exception:
        return set()
    return set(info["name"].tolist()) if "name" in info.columns else set()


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
