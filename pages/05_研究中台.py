import streamlit_bootstrap  # noqa: F401

import pandas as pd
import streamlit as st

from trade_review.priority import (
    ensure_priority_schema,
    generate_daily_attention_markdown,
    get_daily_attention_board,
    list_information_sources,
    sync_from_snowball_digest_items,
)
from trade_review.research import ensure_research_schema, list_companies, list_research_documents, list_research_summaries
from trade_review.snowball_digest import ensure_snowball_schema, list_snowball_digest_items, list_snowball_digests
from trade_review.ui import get_connection, setup_page


setup_page("研究中台")
con = get_connection()
ensure_research_schema(con)
ensure_snowball_schema(con)
ensure_priority_schema(con)

st.title("研究中台")
st.caption("统一查看公司研究、研究资料、摘要影响判断和雪球关注日报归档。MVP 阶段不调用 AI、不爬网页。")


def _safe_call(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception:
        return pd.DataFrame()


tabs = st.tabs(["公司池", "研究资料", "摘要与假设", "雪球日报", "信息优先级", "入口说明"])

with tabs[0]:
    st.subheader("公司池")
    companies = _safe_call(list_companies, con)
    if companies.empty:
        st.info("暂无公司。可以在「14_公司研究」创建公司，或从持仓/交易流水同步。")
    else:
        cols = [
            "security_code",
            "company_name",
            "short_name",
            "industry",
            "sector",
            "theme_tags",
            "watch_status",
            "research_status",
            "folder_path",
            "updated_at",
        ]
        st.dataframe(companies[[col for col in cols if col in companies.columns]], width="stretch", hide_index=True)

with tabs[1]:
    st.subheader("研究资料")
    companies = _safe_call(list_companies, con)
    if companies.empty:
        st.info("暂无公司。")
    else:
        options = ["全部"] + companies["company_id"].tolist()
        label_map = {
            row["company_id"]: f"{row.get('security_code') or ''} {row.get('company_name') or ''}".strip()
            for row in companies.to_dict(orient="records")
        }
        selected = st.selectbox("公司", options, format_func=lambda cid: "全部" if cid == "全部" else label_map.get(cid, cid))
        source_type = st.selectbox(
            "资料类型",
            ["全部", "announcement", "financial_report", "research_report", "news", "rumor", "meeting_note", "snowball", "my_note", "other"],
        )
        docs = _safe_call(
            list_research_documents,
            con,
            company_id=None if selected == "全部" else selected,
            source_type=None if source_type == "全部" else source_type,
            limit=300,
        )
        if docs.empty:
            st.info("暂无研究资料。")
        else:
            cols = [
                "doc_date",
                "company_name",
                "source_type",
                "title",
                "source_name",
                "reliability_level",
                "materiality",
                "is_rumor",
                "processing_status",
                "local_path",
                "imported_at",
            ]
            st.dataframe(docs[[col for col in cols if col in docs.columns]], width="stretch", hide_index=True)

with tabs[2]:
    st.subheader("摘要与影响判断")
    companies = _safe_call(list_companies, con)
    if companies.empty:
        st.info("暂无公司。")
    else:
        options = companies["company_id"].tolist()
        label_map = {
            row["company_id"]: f"{row.get('security_code') or ''} {row.get('company_name') or ''}".strip()
            for row in companies.to_dict(orient="records")
        }
        selected = st.selectbox("公司", options, format_func=lambda cid: label_map.get(cid, cid), key="research_hub_summary_company")
        summaries = _safe_call(list_research_summaries, con, selected)
        if summaries.empty:
            st.info("暂无摘要。可以在「14_公司研究」的资料摘要页维护。")
        else:
            st.dataframe(summaries.head(200), width="stretch", hide_index=True)

with tabs[3]:
    st.subheader("雪球关注日报")
    digests = _safe_call(list_snowball_digests, con, limit=100)
    if digests.empty:
        st.info("暂无雪球日报。可以在「16_雪球关注日报」粘贴或上传 Codex 生成的日报。")
    else:
        st.dataframe(digests, width="stretch", hide_index=True)
        digest_id = st.selectbox("日报", digests["digest_id"].tolist(), format_func=lambda did: digests[digests["digest_id"] == did].iloc[0]["title"])
        items = _safe_call(list_snowball_digest_items, con, digest_id)
        if items.empty:
            st.info("当前日报暂无拆分条目。")
        else:
            cols = [
                "digest_date",
                "author_name",
                "item_title",
                "summary",
                "mentioned_companies",
                "mentioned_symbols",
                "item_type",
                "sentiment",
                "reliability_level",
                "is_rumor",
                "materiality",
                "selected_for_research",
                "selected_for_premarket",
            ]
            st.dataframe(items[[col for col in cols if col in items.columns]], width="stretch", hide_index=True)

with tabs[4]:
    st.subheader("信息优先级")
    today = pd.Timestamp.today().date()
    board = _safe_call(get_daily_attention_board, con, today)
    sources = _safe_call(list_information_sources, con)

    focus = board.get("focus", pd.DataFrame()) if isinstance(board, dict) else pd.DataFrame()
    verify_only = board.get("verify_only", pd.DataFrame()) if isinstance(board, dict) else pd.DataFrame()
    filtered = board.get("filter", pd.DataFrame()) if isinstance(board, dict) else pd.DataFrame()
    high_sources = pd.DataFrame()
    low_sources = pd.DataFrame()
    if not sources.empty:
        tier_series = sources["current_tier"].fillna("").astype(str)
        high_sources = sources[tier_series.isin(["hang", "top"])].copy()
        low_sources = sources[
            tier_series.isin(["npc", "bad"])
            | sources["mute"].fillna(False).astype(bool)
            | sources["attention_policy"].fillna("").isin(["filter", "mute"])
        ].copy()

    metrics = st.columns(3)
    metrics[0].metric("今日必须关注", len(focus))
    metrics[1].metric("只核验不交易", len(verify_only))
    metrics[2].metric("今日过滤", len(filtered))

    board_cols = [
        "source_name",
        "current_tier",
        "item_tier",
        "item_title",
        "summary",
        "security_code",
        "company_name",
        "suggested_action",
    ]
    st.markdown("#### 今日必须关注")
    if focus.empty:
        st.info("今日暂无必须关注信息。")
    else:
        st.dataframe(focus[[col for col in board_cols if col in focus.columns]], width="stretch", hide_index=True)

    st.markdown("#### 只核验不交易")
    if verify_only.empty:
        st.info("今日暂无只核验不交易信息。")
    else:
        st.warning("这些条目不应作为直接交易依据。")
        st.dataframe(verify_only[[col for col in board_cols if col in verify_only.columns]], width="stretch", hide_index=True)

    source_cols = [
        "source_name",
        "source_type",
        "platform",
        "handle",
        "current_tier",
        "current_score",
        "attention_policy",
        "premarket_visibility",
        "mute",
    ]
    st.markdown("#### 夯 / 顶级来源")
    if high_sources.empty:
        st.info("暂无夯 / 顶级来源。")
    else:
        st.dataframe(high_sources[[col for col in source_cols if col in high_sources.columns]], width="stretch", hide_index=True)

    st.markdown("#### 拉完了 / NPC 过滤来源")
    if low_sources.empty:
        st.info("暂无默认过滤来源。")
    else:
        st.dataframe(low_sources[[col for col in source_cols if col in low_sources.columns]], width="stretch", hide_index=True)

    action_cols = st.columns(3)
    if action_cols[0].button("从雪球同步到优先级系统", type="primary"):
        count = sync_from_snowball_digest_items(con)
        st.success(f"已同步 {count} 条雪球日报信息。")
    markdown = generate_daily_attention_markdown(con, today)
    if action_cols[1].button("生成今日盘前提醒 Markdown", type="secondary"):
        st.text_area("今日盘前提醒 Markdown", value=markdown, height=360)
    action_cols[2].download_button(
        "下载 Markdown",
        data=markdown,
        file_name=f"{today.isoformat()}_daily_attention.md",
        mime="text/markdown",
    )

    st.info("详细维护请打开「17_信息优先级」。本入口只做研究中台的简版查看。")
    if hasattr(st, "page_link"):
        st.page_link("pages/17_信息优先级.py", label="打开详细维护页：17_信息优先级")

with tabs[5]:
    st.info("详细维护仍保留在「14_公司研究」「15_研究资料导入」「16_雪球关注日报」。本页是第一阶段研究入口聚合，不调用 AI、不运行爬虫、不操作 Chrome。")
    st.markdown(
        """
        - 公司研究：维护公司主数据、别名、资料摘要和投资假设。
        - 资料导入：上传 PDF/TXT/MD 或粘贴文本，按公司归档。
        - 雪球日报：导入 Codex 生成的 Markdown，拆分为可标注条目。
        - 信息优先级：统一维护来源评级、单条信息评级、知识卡片和事后反馈。
        - 后续联动：研究条目、传闻和盘前计划会通过显式字段连接，本阶段不自动生成交易候选。
        """
    )
