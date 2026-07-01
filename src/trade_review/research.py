from __future__ import annotations

import hashlib
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from .company_research import (
    COMPANY_ALIASES_SCHEMA_SQL,
    COMPANY_ALIASES_TABLE,
    COMPANY_RESEARCH_MIGRATIONS,
    COMPANIES_SCHEMA_SQL,
    COMPANIES_TABLE,
    COMPANY_RESEARCH_SUBDIRS,
    DOCUMENT_TYPE_SUBDIRS,
    INVESTMENT_THESES_SCHEMA_SQL,
    INVESTMENT_THESES_TABLE,
    RESEARCH_DOCUMENTS_SCHEMA_SQL,
    RESEARCH_DOCUMENTS_TABLE,
    RESEARCH_SUMMARIES_SCHEMA_SQL,
    RESEARCH_SUMMARIES_TABLE,
    archive_research_document,
    archive_uploaded_document,
    ensure_company_folder as ensure_company_folder_for_id,
    ensure_company_research_schema,
    find_duplicate_documents,
    generate_ai_stub_summary,
    get_company_research_root,
    list_companies as _list_companies,
    list_research_documents as _list_research_documents,
    list_research_summaries as _list_research_summaries,
    load_aliases as _load_aliases,
    load_company as _load_company,
    load_research_document as _load_research_document,
    load_research_summary as _load_research_summary,
    normalize_materiality,
    normalize_reliability_level,
    normalize_source_type,
    normalize_alias_type,
    compute_document_hash,
    sanitize_path_part,
    save_aliases as _save_aliases,
    save_research_summary as _save_research_summary,
    update_research_document_metadata,
    upsert_company,
)


# Reserved integration notes for later phases:
# - Snowball digest: rows with selected_for_research = TRUE can be converted into
#   research_documents via save_research_document() with source_type = "snowball",
#   upstream_type = "snowball_digest_item", and upstream_id = snowball_digest_items.item_id.
# - Rumor pool: source_type = "rumor" or is_rumor = TRUE can later be promoted into
#   company_rumors. Reliability D/E/unknown means monitor/verify only, not a direct
#   trading basis.
# - Pre-market plan: pre_trade_candidates may later add research_document_id /
#   thesis_id / rumor_id. MVP deliberately does not modify pre_trade_candidates and
#   does not automatically generate pre-market candidates.
# - Trade review: trade_annotations may later reference research_document_id /
#   thesis_id. MVP deliberately does not modify trade_annotations.


LOW_RELIABILITY_LEVELS = {"D", "E", "unknown"}


def ensure_research_schema(con) -> None:
    ensure_company_research_schema(con)


def get_research_root() -> Path:
    return get_company_research_root()


def ensure_research_dirs() -> Path:
    root = get_research_root()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_filename(name: str, max_length: int = 120) -> str:
    return sanitize_path_part(name, fallback="untitled", max_length=max_length)


def make_company_folder_name(security_code, company_name) -> str:
    raw_code = str(security_code or "").strip()
    code = sanitize_filename(raw_code) if raw_code else ""
    name = sanitize_filename(str(company_name or "").strip())
    return f"{code}_{name}" if code else f"UNKNOWN_{name}"


def ensure_company_folder(company: dict) -> Path:
    root = ensure_research_dirs()
    folder_path = company.get("folder_path")
    if folder_path:
        folder = Path(folder_path).expanduser()
        if not folder.is_absolute():
            folder = root / folder
    else:
        folder = root / make_company_folder_name(
            company.get("security_code"),
            company.get("company_name") or company.get("short_name"),
        )
    folder.mkdir(parents=True, exist_ok=True)
    for subdir in COMPANY_RESEARCH_SUBDIRS:
        (folder / subdir).mkdir(parents=True, exist_ok=True)
    return folder


def create_or_update_company(con, data: dict) -> str:
    company_id = upsert_company(con, data)
    company = get_company(con, company_id) or {}
    for alias, alias_type in [
        (company.get("company_name"), "official"),
        (company.get("security_code"), "ticker"),
        (company.get("short_name"), "short_name"),
    ]:
        if _text(alias):
            create_alias(con, company_id, _text(alias), alias_type)
    return company_id


def create_company(con, data: dict[str, Any]) -> str:
    return create_or_update_company(con, data)


def update_company(con, company_id: str, data: dict[str, Any]) -> str:
    existing = get_company(con, company_id)
    if not existing:
        raise ValueError("公司不存在。")
    payload = dict(existing)
    payload.update(data)
    payload["company_id"] = company_id
    return upsert_company(con, payload)


def delete_company(con, company_id: str) -> None:
    ensure_research_schema(con)
    if not _text(company_id):
        raise ValueError("company_id 不能为空。")
    con.execute("DELETE FROM research_document_links WHERE document_id IN (SELECT document_id FROM research_documents WHERE company_id = ?)", [company_id])
    con.execute("DELETE FROM research_documents WHERE company_id = ?", [company_id])
    con.execute("DELETE FROM company_aliases WHERE company_id = ?", [company_id])
    con.execute("DELETE FROM investment_theses WHERE company_id = ?", [company_id])
    con.execute("DELETE FROM companies WHERE company_id = ?", [company_id])


def list_companies(con, watch_status: str | None = None) -> pd.DataFrame:
    ensure_research_schema(con)
    params: list[Any] = []
    where = ""
    if _text(watch_status):
        where = "WHERE watch_status = ?"
        params.append(_text(watch_status))
    return con.execute(
        f"""
        SELECT *
        FROM companies
        {where}
        ORDER BY
            CASE watch_status
                WHEN '持仓' THEN 1
                WHEN '重点观察' THEN 2
                WHEN '普通观察' THEN 3
                WHEN '已剔除' THEN 4
                ELSE 5
            END,
            COALESCE(security_code, ''),
            COALESCE(company_name, '')
        """,
        params,
    ).df()


def get_company(con, company_id: str) -> dict | None:
    return _load_company(con, company_id)


load_company = get_company


def find_company_by_code_or_name(con, query: str) -> dict | None:
    ensure_research_schema(con)
    value = _text(query)
    if not value:
        return None
    df = con.execute(
        """
        SELECT *
        FROM companies
        WHERE COALESCE(security_code, '') = ?
           OR company_name = ?
           OR short_name = ?
        LIMIT 1
        """,
        [value, value, value],
    ).df()
    if df.empty:
        df = con.execute(
            """
            SELECT c.*
            FROM company_aliases a
            JOIN companies c ON a.company_id = c.company_id
            WHERE a.alias = ?
            LIMIT 1
            """,
            [value],
        ).df()
    if df.empty:
        return None
    return _row_to_dict(df.iloc[0].to_dict())


def create_alias(con, company_id: str, alias: str, alias_type: str = "other") -> str:
    ensure_research_schema(con)
    if not _text(company_id):
        raise ValueError("company_id 不能为空。")
    if not _text(alias):
        raise ValueError("alias 不能为空。")
    alias = _text(alias)
    normalized_alias_type = normalize_alias_type(alias_type)
    existing = con.execute(
        """
        SELECT alias_id
        FROM company_aliases
        WHERE company_id = ? AND alias = ?
        LIMIT 1
        """,
        [company_id, alias],
    ).fetchone()
    if existing:
        con.execute(
            """
            UPDATE company_aliases
            SET alias_type = ?, updated_at = current_timestamp
            WHERE alias_id = ?
            """,
            [normalized_alias_type, existing[0]],
        )
        return str(existing[0])
    alias_id = str(uuid.uuid4())
    con.execute(
        """
        INSERT INTO company_aliases (
            alias_id, company_id, alias, alias_type, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, current_timestamp, current_timestamp)
        """,
        [alias_id, company_id, alias, normalized_alias_type],
    )
    return alias_id


def save_company_alias(con, company_id: str, alias: str, alias_type: str = "other") -> str:
    return create_alias(con, company_id, alias, alias_type)


def list_company_aliases(con, company_id: str) -> pd.DataFrame:
    return _load_aliases(con, company_id)


def load_aliases(con, company_id: str) -> pd.DataFrame:
    return list_company_aliases(con, company_id)


def save_aliases(con, company_id: str, aliases_df: pd.DataFrame) -> int:
    return _save_aliases(con, company_id, aliases_df)


def update_alias(con, alias_id: str, data: dict[str, Any]) -> None:
    ensure_research_schema(con)
    if not _text(alias_id):
        raise ValueError("alias_id 不能为空。")
    existing = con.execute(
        "SELECT company_id, alias FROM company_aliases WHERE alias_id = ? LIMIT 1",
        [alias_id],
    ).fetchone()
    if not existing:
        raise ValueError("别名不存在。")
    company_id, current_alias = existing
    next_alias = _text(data.get("alias")) if "alias" in data else _text(current_alias)
    if not next_alias:
        raise ValueError("alias 不能为空。")
    duplicate = con.execute(
        """
        SELECT alias_id
        FROM company_aliases
        WHERE company_id = ? AND alias = ? AND alias_id <> ?
        LIMIT 1
        """,
        [company_id, next_alias, alias_id],
    ).fetchone()
    if duplicate:
        raise ValueError("同一公司下别名不能重复。")
    fields = []
    params: list[Any] = []
    if "alias" in data:
        fields.append("alias = ?")
        params.append(next_alias)
    if "alias_type" in data:
        fields.append("alias_type = ?")
        params.append(normalize_alias_type(data.get("alias_type")))
    if not fields:
        return
    con.execute(
        f"UPDATE company_aliases SET {', '.join(fields)}, updated_at = current_timestamp WHERE alias_id = ?",
        params + [alias_id],
    )


def delete_alias(con, alias_id: str) -> None:
    ensure_research_schema(con)
    if not _text(alias_id):
        raise ValueError("alias_id 不能为空。")
    con.execute("DELETE FROM company_aliases WHERE alias_id = ?", [alias_id])


def infer_company_from_text(con, text: str, limit: int = 10) -> pd.DataFrame:
    ensure_research_schema(con)
    haystack = _text(text).lower()
    if not haystack:
        return pd.DataFrame(columns=["company_id", "security_code", "company_name", "matched_text", "match_type", "score"])
    companies = list_companies(con)
    aliases = con.execute("SELECT company_id, alias, alias_type FROM company_aliases").df()
    matches: dict[str, dict[str, Any]] = {}

    def add_match(company: dict[str, Any], matched_text: str, match_type: str, score: int) -> None:
        company_id = str(company.get("company_id"))
        existing = matches.get(company_id)
        if existing and existing["score"] >= score:
            return
        matches[company_id] = {
            "company_id": company.get("company_id"),
            "security_code": company.get("security_code"),
            "company_name": company.get("company_name"),
            "matched_text": matched_text,
            "match_type": match_type,
            "score": score,
        }

    for company in companies.to_dict(orient="records"):
        company_id = company.get("company_id")
        candidates = [
            ("company_name", company.get("company_name"), 100),
            ("short_name", company.get("short_name"), 90),
            ("security_code", company.get("security_code"), 80),
        ]
        for match_type, term, score in candidates:
            term_text = _text(term)
            if term_text and term_text.lower() in haystack:
                add_match(company, term_text, match_type, score)
        company_aliases = aliases[aliases["company_id"] == company_id] if not aliases.empty else pd.DataFrame()
        for alias_row in company_aliases.to_dict(orient="records"):
            alias = _text(alias_row.get("alias"))
            if alias and alias.lower() in haystack:
                add_match(company, alias, f"alias:{normalize_alias_type(alias_row.get('alias_type'))}", 70)
    result = pd.DataFrame(matches.values(), columns=["company_id", "security_code", "company_name", "matched_text", "match_type", "score"])
    if result.empty:
        return result
    return result.sort_values(["score", "security_code", "company_name"], ascending=[False, True, True]).head(max(0, int(limit))).reset_index(drop=True)


def sync_companies_from_holdings_and_trades(con) -> int:
    """Create missing company master records from local holdings/trades.

    This is intentionally loose-coupled: it only seeds companies from existing local
    tables and does not modify trades, holdings, annotations, pre-market candidates,
    or any downstream research/rumor workflows.
    """
    ensure_research_schema(con)
    candidates = _company_candidates_from_portfolio_tables(con)
    created = 0
    updated = 0
    skipped = 0
    for candidate in candidates:
        security_code = _text(candidate.get("security_code"))
        company_name = _text(candidate.get("company_name"))
        if not security_code and not company_name:
            skipped += 1
            continue
        existing = _find_existing_company_for_sync(con, security_code, company_name)
        if existing:
            next_payload = dict(existing)
            changed = False
            if security_code and not _text(next_payload.get("security_code")):
                next_payload["security_code"] = security_code
                changed = True
            if company_name and not _text(next_payload.get("company_name")):
                next_payload["company_name"] = company_name
                changed = True
            if company_name and not _text(next_payload.get("short_name")):
                next_payload["short_name"] = company_name
                changed = True
            if candidate.get("source") == "holding_snapshots" and _text(next_payload.get("watch_status")) in ["", "普通观察"]:
                next_payload["watch_status"] = "持仓"
                changed = True
            next_payload["company_id"] = existing["company_id"]
            if changed:
                create_or_update_company(con, next_payload)
                updated += 1
        else:
            create_or_update_company(
                con,
                {
                    "security_code": security_code,
                    "company_name": company_name or security_code,
                    "short_name": company_name or None,
                    "watch_status": "持仓" if candidate.get("source") == "holding_snapshots" else "普通观察",
                },
            )
            created += 1
    details = {
        "candidate_count": len(candidates),
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "holding_candidates": sum(1 for item in candidates if item.get("source") == "holding_snapshots"),
        "trade_candidates": sum(1 for item in candidates if item.get("source") == "trades"),
    }
    return SyncCompaniesResult(created + updated, details)


sync_companies_from_existing_data = sync_companies_from_holdings_and_trades


def get_source_subfolder(source_type: str) -> str:
    return DOCUMENT_TYPE_SUBDIRS.get(_text(source_type), "08_my_notes")


def build_snowball_research_document_data(item: dict[str, Any], company_id: str) -> dict[str, Any]:
    """Prepare save_research_document() data for a future Snowball digest item push.

    This helper only builds the payload. It does not insert research_documents,
    modify snowball_digest_items, create rumors, or touch pre-market candidates.
    """
    title = _text(item.get("item_title")) or _text(item.get("summary"))[:40] or "雪球观点摘录"
    return {
        "company_id": company_id,
        "doc_date": _coerce_date(item.get("digest_date") or item.get("published_at")) or date.today(),
        "source_type": "snowball",
        "source_name": "雪球",
        "source_url": _none_if_empty(item.get("post_url")),
        "upstream_type": "snowball_digest_item",
        "upstream_id": _none_if_empty(item.get("item_id")),
        "title": title,
        "is_public": True,
        "is_rumor": _bool_or_false(item.get("is_rumor")),
        "materiality": normalize_materiality(item.get("materiality")),
        "reliability_level": normalize_reliability_level(item.get("reliability_level")),
        "language": "zh",
        "notes": _none_if_empty(item.get("human_note")),
    }


def evaluate_rumor_research_policy(data: dict[str, Any]) -> dict[str, Any]:
    """Return rumor handling guidance without enforcing a workflow mutation."""
    source_type = normalize_source_type(data.get("source_type"))
    is_rumor = _bool_or_false(data.get("is_rumor")) or source_type == "rumor"
    reliability_level = normalize_reliability_level(data.get("reliability_level"))
    low_reliability = reliability_level in LOW_RELIABILITY_LEVELS
    return {
        "is_rumor": is_rumor,
        "reliability_level": reliability_level,
        "low_reliability": low_reliability,
        "can_be_trade_basis": not (is_rumor and low_reliability),
        "recommended_action": "monitor_or_verify" if is_rumor and low_reliability else "research_review",
        "future_table": "company_rumors" if is_rumor else None,
    }


def build_pre_market_research_link_payload(
    research_document_id: str | None = None,
    thesis_id: str | None = None,
    rumor_id: str | None = None,
) -> dict[str, Any]:
    """Describe future pre-market linkage fields without altering pre_trade_candidates."""
    return {
        "research_document_id": _none_if_empty(research_document_id),
        "thesis_id": _none_if_empty(thesis_id),
        "rumor_id": _none_if_empty(rumor_id),
        "target_table": "pre_trade_candidates",
        "status": "reserved_only",
    }


def build_trade_review_research_link_payload(
    research_document_id: str | None = None,
    thesis_id: str | None = None,
) -> dict[str, Any]:
    """Describe future trade review linkage fields without altering trade_annotations."""
    return {
        "research_document_id": _none_if_empty(research_document_id),
        "thesis_id": _none_if_empty(thesis_id),
        "target_table": "trade_annotations",
        "status": "reserved_only",
    }


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data or b"").hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(_text(text).encode("utf-8")).hexdigest()


def decode_text_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def import_research_document(
    con,
    company_id: str,
    uploaded_file: Any | None = None,
    pasted_text: str = "",
    metadata: dict[str, Any] | None = None,
) -> str:
    return archive_uploaded_document(
        con,
        company_id=company_id,
        uploaded_file=uploaded_file,
        pasted_text=pasted_text,
        metadata=metadata or {},
    )


def save_research_document(con, data: dict, uploaded_file=None, pasted_text: str | None = None) -> dict[str, Any]:
    ensure_research_schema(con)
    payload = dict(data or {})
    company_id = _text(payload.get("company_id"))
    if not company_id:
        raise ValueError("company_id 不能为空。")
    title = _text(payload.get("title"))
    if not title:
        raise ValueError("title 不能为空。")
    company = get_company(con, company_id)
    if not company:
        raise ValueError("公司不存在。")

    file_bytes = None
    raw_text = ""
    original_filename = ""
    file_ext = ""
    source_type = normalize_source_type(payload.get("source_type") or "other")
    doc_date = _coerce_date(payload.get("doc_date")) or date.today()

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        original_filename = Path(_text(getattr(uploaded_file, "name", ""))).name
        file_ext = Path(original_filename).suffix.lower().lstrip(".") or "txt"
        if file_ext in {"txt", "md"}:
            raw_text = decode_text_bytes(file_bytes).strip()
        payload["upstream_type"] = payload.get("upstream_type") or "upload"
    else:
        raw_text = _text(pasted_text).strip()
        if not raw_text:
            raise ValueError("请上传文件或粘贴文本。")
        file_ext = "md"
        file_bytes = raw_text.encode("utf-8")
        payload["upstream_type"] = payload.get("upstream_type") or "manual"

    content_hash = sha256_text(raw_text) if raw_text else sha256_bytes(file_bytes or b"")
    duplicate = con.execute(
        """
        SELECT document_id, local_path
        FROM research_documents
        WHERE content_hash = ? OR text_hash = ?
        ORDER BY imported_at DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [content_hash, content_hash],
    ).fetchone()
    if duplicate:
        existing_document_id = str(duplicate[0])
        return {
            "document_id": existing_document_id,
            "duplicate": True,
            "existing_document_id": existing_document_id,
            "local_path": duplicate[1],
            "content_hash": content_hash,
            "is_duplicate": True,
            "duplicate_document_id": existing_document_id,
            "text_hash": content_hash,
        }

    folder = ensure_company_folder_for_id(con, company_id)
    target_dir = folder / get_source_subfolder(source_type)
    target_dir.mkdir(parents=True, exist_ok=True)
    file_name = _research_document_file_name(target_dir, doc_date, source_type, title, file_ext)
    local_path = target_dir / file_name
    local_path.write_bytes(file_bytes or b"")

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
            ?, ?, ?, ?, ?,
            ?, current_timestamp, current_timestamp
        )
        """,
        [
            document_id,
            company_id,
            company.get("security_code"),
            company.get("company_name"),
            doc_date,
            source_type,
            _none_if_empty(payload.get("source_name")) or "manual",
            _none_if_empty(payload.get("source_url")),
            _none_if_empty(payload.get("upstream_type")),
            _none_if_empty(payload.get("upstream_id")),
            title,
            str(local_path),
            file_name,
            file_ext,
            content_hash,
            content_hash,
            raw_text,
            _none_if_empty(payload.get("language")) or "zh",
            _bool_or_false(payload.get("is_public")),
            _bool_or_false(payload.get("is_rumor")) or source_type == "rumor",
            normalize_materiality(payload.get("materiality")),
            normalize_reliability_level(payload.get("reliability_level")),
            "pending",
            _none_if_empty(payload.get("notes")),
        ],
    )
    return {
        "document_id": document_id,
        "duplicate": False,
        "existing_document_id": None,
        "local_path": str(local_path),
        "content_hash": content_hash,
        "is_duplicate": False,
        "duplicate_document_id": None,
        "text_hash": content_hash,
    }


def list_research_documents(
    con,
    company_id: str | None = None,
    source_type: str | None = None,
    is_rumor: bool | None = None,
    limit: int = 500,
    search_text: str = "",
) -> pd.DataFrame:
    df = _list_research_documents(con, company_id=company_id, search_text=search_text)
    if source_type and not df.empty and "source_type" in df.columns:
        df = df[df["source_type"] == source_type].copy()
    if is_rumor is not None and not df.empty and "is_rumor" in df.columns:
        df = df[df["is_rumor"].fillna(False).astype(bool) == bool(is_rumor)].copy()
    if limit is not None and limit > 0:
        df = df.head(int(limit)).copy()
    return df


def get_research_document(con, document_id: str) -> dict | None:
    return _load_research_document(con, document_id)


load_research_document = get_research_document


def save_research_summary(con, data: dict | str, maybe_data: dict | None = None) -> str:
    ensure_research_schema(con)
    if maybe_data is not None:
        document_id = _text(data)
        payload = dict(maybe_data)
    else:
        payload = dict(data)
        document_id = _text(payload.get("document_id"))
    if not document_id:
        raise ValueError("document_id 不能为空。")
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
    if existing and not payload.get("summary_id"):
        payload["summary_id"] = existing[0]
    payload["document_id"] = document_id
    summary_id = _save_research_summary(con, document_id, payload)
    update_research_document_metadata(con, document_id, {"processing_status": "summarized"})
    return summary_id


def get_research_summary(con, document_id: str) -> dict | None:
    return _load_research_summary(con, document_id)


def list_research_summaries(con, company_id: str | None = None) -> pd.DataFrame:
    return _list_research_summaries(con, company_id=company_id)


def load_research_summary(con, document_id: str, created_by: str | None = None) -> dict | None:
    return _load_research_summary(con, document_id, created_by)


def create_ai_stub_summary(document: dict) -> dict:
    raw_text = _text(document.get("raw_text") or document.get("content_text"))
    title = _text(document.get("title")) or "未命名资料"
    one_line_summary = raw_text[:120] if raw_text else title
    return {
        "document_id": document.get("document_id"),
        "company_id": document.get("company_id"),
        "one_line_summary": one_line_summary,
        "key_points": "待人工补充。",
        "business_impact": "",
        "financial_impact": "",
        "risk_impact": "",
        "catalyst_impact": "",
        "sentiment": "uncertain",
        "impact_score": 0,
        "confidence_score": 0,
        "thesis_changed": False,
        "change_summary": "",
        "questions_to_verify": "待人工核验。",
        "created_by": "ai_stub",
    }


def generate_ai_stub_summary(con, document_id: str, seed: dict[str, Any] | None = None) -> dict[str, Any]:
    document = get_research_document(con, document_id)
    if not document:
        raise ValueError("研究资料不存在。")
    summary = create_ai_stub_summary(document)
    if seed:
        summary.update({key: value for key, value in seed.items() if value not in [None, ""]})
        summary["created_by"] = "ai_stub"
        summary["ai_model"] = "local_template"
        summary["prompt_version"] = "research_summary_stub_v1"
    return summary


def save_investment_thesis(con, data: dict) -> str:
    ensure_research_schema(con)
    company_id = _text(data.get("company_id"))
    if not company_id:
        raise ValueError("company_id 不能为空。")
    company = get_company(con, company_id)
    if not company:
        raise ValueError("公司不存在。")
    max_version = con.execute(
        "SELECT COALESCE(MAX(thesis_version), 0) FROM investment_theses WHERE company_id = ?",
        [company_id],
    ).fetchone()[0]
    thesis_version = int(max_version or 0) + 1
    thesis_id = str(uuid.uuid4())
    con.execute(
        """
        INSERT INTO investment_theses (
            thesis_id, company_id, security_code, company_name, thesis_date, thesis_version,
            bull_case, base_case, bear_case, key_assumptions, key_risks, key_catalysts,
            valuation_view, rating, conviction_score, time_horizon, changed_from_previous,
            change_reason, source_document_ids, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp, current_timestamp)
        """,
        [
            thesis_id,
            company_id,
            company.get("security_code"),
            company.get("company_name"),
            _coerce_date(data.get("thesis_date")) or date.today(),
            thesis_version,
            _none_if_empty(data.get("bull_case")),
            _none_if_empty(data.get("base_case")),
            _none_if_empty(data.get("bear_case")),
            _none_if_empty(data.get("key_assumptions")),
            _none_if_empty(data.get("key_risks")),
            _none_if_empty(data.get("key_catalysts")),
            _none_if_empty(data.get("valuation_view")),
            _normalize_rating(data.get("rating")),
            _clamp_int(data.get("conviction_score"), 0, 100, 50),
            _none_if_empty(data.get("time_horizon")) or "中线",
            _bool_or_false(data.get("changed_from_previous")),
            _none_if_empty(data.get("change_reason")),
            _none_if_empty(data.get("source_document_ids")),
        ],
    )
    return thesis_id


def get_latest_investment_thesis(con, company_id: str) -> dict | None:
    ensure_research_schema(con)
    if not _text(company_id):
        return None
    df = con.execute(
        """
        SELECT *
        FROM investment_theses
        WHERE company_id = ?
        ORDER BY thesis_version DESC NULLS LAST, thesis_date DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [company_id],
    ).df()
    if df.empty:
        return None
    return _row_to_dict(df.iloc[0].to_dict())


def list_investment_theses(con, company_id: str) -> pd.DataFrame:
    ensure_research_schema(con)
    if not _text(company_id):
        return pd.DataFrame()
    return con.execute(
        """
        SELECT *
        FROM investment_theses
        WHERE company_id = ?
        ORDER BY thesis_version DESC NULLS LAST, thesis_date DESC NULLS LAST, created_at DESC NULLS LAST
        """,
        [company_id],
    ).df()


def save_document_summary(con, document_id: str, data: dict[str, Any]) -> None:
    summary_id = save_research_summary(con, document_id, data)
    update_research_document_metadata(
        con,
        document_id,
        {
            "materiality": data.get("materiality"),
            "reliability_level": data.get("reliability_level"),
            "processing_status": data.get("processing_status", "reviewed"),
            "source_url": data.get("source_url"),
            "language": data.get("language"),
            "is_public": data.get("is_public"),
            "is_rumor": data.get("is_rumor"),
        },
    )
    return summary_id


def query_company_documents(con, company_id: str, search_text: str = "") -> pd.DataFrame:
    return list_research_documents(con, company_id=company_id, search_text=search_text)


def generate_company_research_markdown(con, company_id: str) -> str:
    ensure_research_schema(con)
    company = load_company(con, company_id)
    if not company:
        raise ValueError("公司不存在，无法生成研究摘要。")

    documents = list_research_documents(con, company_id, limit=500)
    summaries = list_research_summaries(con, company_id=company_id)
    latest_thesis = get_latest_investment_thesis(con, company_id)
    title = _text(company.get("company_name") or company.get("short_name")) or _company_display_name(company)

    lines = [
        f"# 公司研究档案 - {title}",
        "",
        "## 1. 公司基本信息",
        f"- 代码：{_md_value(company.get('security_code'))}",
        f"- 名称：{_md_value(company.get('company_name'))}",
        f"- 行业：{_md_value(company.get('industry'))}",
        f"- 题材：{_md_value(company.get('theme_tags'))}",
        f"- 观察状态：{_md_value(company.get('watch_status'))}",
        f"- 研究状态：{_md_value(company.get('research_status'))}",
        f"- 文件夹路径：{_md_value(company.get('folder_path') or company.get('research_folder'))}",
        "",
        "## 2. 最新投资假设",
    ]
    if latest_thesis:
        lines.extend(
            [
                f"- 版本：{_md_value(latest_thesis.get('thesis_version'))}",
                f"- 日期：{_md_value(latest_thesis.get('thesis_date'))}",
                f"- Bull case：{_md_block(latest_thesis.get('bull_case'))}",
                f"- Base case：{_md_block(latest_thesis.get('base_case'))}",
                f"- Bear case：{_md_block(latest_thesis.get('bear_case'))}",
                f"- 核心假设：{_md_block(latest_thesis.get('key_assumptions'))}",
                f"- 核心风险：{_md_block(latest_thesis.get('key_risks'))}",
                f"- 核心催化：{_md_block(latest_thesis.get('key_catalysts'))}",
                f"- 估值观点：{_md_block(latest_thesis.get('valuation_view'))}",
                f"- 评级：{_md_value(latest_thesis.get('rating'))}",
                f"- 置信度：{_md_value(latest_thesis.get('conviction_score'))}",
            ]
        )
    else:
        lines.append("- 暂无投资假设。")

    recent_docs = documents.head(20).copy() if not documents.empty else documents
    lines.extend(["", "## 3. 最近研究资料"])
    if recent_docs.empty:
        lines.append("- 暂无研究资料。")
    else:
        lines.extend(
            _markdown_table(
                recent_docs,
                ["doc_date", "source_type", "title", "source_name", "reliability_level", "is_rumor", "materiality"],
                {
                    "doc_date": "日期",
                    "source_type": "类型",
                    "title": "标题",
                    "source_name": "来源",
                    "reliability_level": "可信度",
                    "is_rumor": "是否传闻",
                    "materiality": "重要性",
                },
            )
        )

    recent_summaries = summaries.head(20).copy() if not summaries.empty else summaries
    lines.extend(["", "## 4. 最近摘要与影响判断"])
    if recent_summaries.empty:
        lines.append("- 暂无资料摘要。")
    else:
        lines.extend(
            _markdown_table(
                recent_summaries,
                ["one_line_summary", "sentiment", "impact_score", "confidence_score", "thesis_changed", "questions_to_verify"],
                {
                    "one_line_summary": "一句话摘要",
                    "sentiment": "情绪",
                    "impact_score": "影响分",
                    "confidence_score": "置信度",
                    "thesis_changed": "是否改变投资假设",
                    "questions_to_verify": "待核验问题",
                },
            )
        )

    if documents.empty:
        rumors = documents
    else:
        rumor_mask = documents["is_rumor"].fillna(False).astype(bool) | (documents["source_type"].fillna("") == "rumor")
        reliability_mask = documents["reliability_level"].fillna("unknown").isin(["D", "E", "unknown"])
        status_mask = documents["processing_status"].fillna("pending") != "reviewed"
        rumors = documents[rumor_mask & reliability_mask & status_mask].copy()
    lines.extend(["", "## 5. 未验证传闻"])
    if rumors.empty:
        lines.append("- 暂无未验证传闻。")
    else:
        lines.extend(
            _markdown_table(
                rumors.head(20),
                ["doc_date", "title", "source_name", "reliability_level", "processing_status"],
                {
                    "doc_date": "日期",
                    "title": "标题",
                    "source_name": "来源",
                    "reliability_level": "可信度",
                    "processing_status": "处理状态",
                },
            )
        )

    lines.extend(["", "## 6. 待核验问题"])
    questions = []
    if not summaries.empty and "questions_to_verify" in summaries.columns:
        questions = [_text(item) for item in summaries["questions_to_verify"].dropna().tolist() if _text(item)]
    if questions:
        for question in questions[:20]:
            lines.append(_md_block(question))
    else:
        lines.append("- 暂无待核验问题。")

    return "\n".join(lines)


def export_company_research_markdown(con, company_id: str) -> Path:
    ensure_research_schema(con)
    markdown = generate_company_research_markdown(con, company_id)
    folder = ensure_company_folder_for_id(con, company_id) / "00_company_profile"
    folder.mkdir(parents=True, exist_ok=True)
    export_path = folder / f"{date.today().isoformat()}_company_research_report.md"
    export_path.write_text(markdown, encoding="utf-8")
    return export_path


def _company_display_name(company: dict[str, Any]) -> str:
    code = _text(company.get("security_code"))
    name = _text(company.get("company_name") or company.get("short_name"))
    return f"{code} {name}".strip() or "未命名公司"


def _markdown_table(df: pd.DataFrame, columns: list[str], labels: dict[str, str]) -> list[str]:
    present = [column for column in columns if column in df.columns]
    if not present:
        return ["暂无可展示字段。"]
    header = [labels.get(column, column) for column in present]
    lines = [
        "| " + " | ".join(_escape_md(value) for value in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in df[present].to_dict(orient="records"):
        lines.append("| " + " | ".join(_escape_md(_format_cell(row.get(column))) for column in present) + " |")
    return lines


def _format_cell(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return "是" if value else "否"
    text = str(value)
    if len(text) > 120:
        return text[:117] + "..."
    return text


def _md_block(value: Any, fallback: str = "暂无。") -> str:
    text = _text(value)
    return text if text else fallback


def _md_value(value: Any) -> str:
    text = _text(value)
    return text if text else "-"


def _escape_md(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def _research_document_file_name(target_dir: Path, doc_date: date, source_type: str, title: str, file_ext: str) -> str:
    suffix = "." + (_text(file_ext).lower().lstrip(".") or "md")
    stem = sanitize_filename(f"{doc_date.isoformat()}_{source_type}_{title}", max_length=max(1, 120 - len(suffix)))
    candidate = f"{stem}{suffix}"
    if not (target_dir / candidate).exists():
        return candidate
    index = 2
    while True:
        marker = f"_{index}"
        next_stem = stem[: max(1, 120 - len(suffix) - len(marker))].rstrip(" .")
        candidate = f"{next_stem}{marker}{suffix}"
        if not (target_dir / candidate).exists():
            return candidate
        index += 1


def _table_exists(con, table_name: str) -> bool:
    try:
        row = con.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'main' AND table_name = ?
            """,
            [table_name],
        ).fetchone()
        return bool(row and row[0])
    except Exception:
        return False


def _table_columns(con, table_name: str) -> set[str]:
    if not _table_exists(con, table_name):
        return set()
    try:
        return {
            row[0]
            for row in con.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'main' AND table_name = ?
                """,
                [table_name],
            ).fetchall()
        }
    except Exception:
        return set()


class SyncCompaniesResult(int):
    def __new__(cls, changed_count: int, details: dict[str, Any]):
        obj = int.__new__(cls, changed_count)
        obj.details = dict(details)
        return obj

    def __getitem__(self, key: str) -> Any:
        return self.details[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.details.get(key, default)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.details)


def _first_existing_column(columns: set[str], candidates: list[str]) -> str | None:
    for column in candidates:
        if column in columns:
            return column
    return None


def _company_candidates_from_portfolio_tables(con) -> list[dict[str, Any]]:
    candidates: dict[str, dict[str, Any]] = {}
    for table_name in ["holding_snapshots", "trades"]:
        columns = _table_columns(con, table_name)
        code_column = _first_existing_column(columns, ["security_code", "stock_code", "symbol", "code", "证券代码"])
        name_column = _first_existing_column(columns, ["security_name", "stock_name", "company_name", "name", "证券名称"])
        if not code_column and not name_column:
            continue
        code_expr = f'"{code_column}"' if code_column else "NULL"
        name_expr = f'"{name_column}"' if name_column else "NULL"
        date_candidates = ["snapshot_date", "date", "持仓日期"] if table_name == "holding_snapshots" else ["trade_date", "date", "成交日期"]
        date_column = _first_existing_column(columns, date_candidates)
        date_expr = f'MAX("{date_column}")' if date_column else "NULL"
        where_parts = [
            f"COALESCE(TRIM(CAST({code_expr} AS VARCHAR)), '') <> ''",
            f"COALESCE(TRIM(CAST({name_expr} AS VARCHAR)), '') <> ''",
        ]
        if table_name == "holding_snapshots" and date_column:
            where_parts.append(f'"{date_column}" = (SELECT MAX("{date_column}") FROM {table_name})')
        try:
            rows = con.execute(
                f"""
                SELECT
                    NULLIF(TRIM(CAST({code_expr} AS VARCHAR)), '') AS security_code,
                    NULLIF(TRIM(CAST({name_expr} AS VARCHAR)), '') AS company_name,
                    {date_expr} AS last_seen
                FROM {table_name}
                WHERE ({" OR ".join(where_parts[:2])})
                  {"AND " + where_parts[2] if len(where_parts) > 2 else ""}
                GROUP BY 1, 2
                ORDER BY 1, 2
                """
            ).fetchall()
        except Exception:
            continue
        for security_code, company_name, last_seen in rows:
            code = _text(security_code)
            name = _text(company_name)
            if not code and not name:
                continue
            key = code or f"name:{name}"
            existing = candidates.get(key)
            if existing and existing.get("source") == "holding_snapshots":
                continue
            candidates[key] = {
                "security_code": code,
                "company_name": name,
                "source": table_name,
                "last_seen": last_seen,
            }
    return list(candidates.values())


def _find_existing_company_for_sync(con, security_code: str, company_name: str) -> dict[str, Any] | None:
    ensure_research_schema(con)
    if _text(security_code):
        df = con.execute(
            """
            SELECT *
            FROM companies
            WHERE COALESCE(security_code, '') = ?
            LIMIT 1
            """,
            [security_code],
        ).df()
        if not df.empty:
            return _row_to_dict(df.iloc[0].to_dict())
    if _text(company_name):
        df = con.execute(
            """
            SELECT *
            FROM companies
            WHERE company_name = ?
            LIMIT 1
            """,
            [company_name],
        ).df()
        if not df.empty:
            return _row_to_dict(df.iloc[0].to_dict())
    return None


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


def _coerce_date(value: Any) -> date | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        return None
    return pd.to_datetime(text).date()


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
        return value.strip().lower() in {"1", "true", "yes", "y", "是", "changed"}
    return bool(value)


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


def _normalize_rating(value: Any) -> str:
    text = _text(value)
    return text if text in {"strong_buy", "buy", "watch", "neutral", "avoid", "sell"} else "watch"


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
