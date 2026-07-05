import streamlit_bootstrap  # noqa: F401

import pandas as pd
import streamlit as st

from trade_review import source_rating as source_rating_service
from trade_review.research import ensure_research_schema, list_companies, list_research_documents, list_research_summaries
from trade_review.snowball_digest import ensure_snowball_schema, list_snowball_digest_items, list_snowball_digests
from trade_review.ui import get_connection, setup_page


def _safe_call(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception:
        return pd.DataFrame()


def _tier_names(df: pd.DataFrame) -> pd.Series:
    if df.empty or "global_tier" not in df:
        return pd.Series(dtype=str)
    return df["global_tier"].fillna("").map(source_rating_service.tier_name)


def _source_rating_view(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "source_name",
        "source_type",
        "platform",
        "handle",
        "global_tier",
        "global_score",
        "main_markets",
        "main_styles",
        "main_topics",
        "attention_policy",
        "mute",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)
    view = df.copy()
    for column in columns:
        if column not in view:
            view[column] = None
    view["global_tier"] = view["global_tier"].map(source_rating_service.tier_name)
    return view[columns]


setup_page("研究中台")
con = get_connection()
ensure_research_schema(con)
ensure_snowball_schema(con)
source_rating_service.ensure_source_rating_schema(con)

st.title("研究中台")
st.caption("统一查看公司研究、研究资料、摘要判断、雪球日报和信息源评级。轻量版不加载旧信息队列、反馈验证或今日关注过滤。")

tabs = st.tabs(["公司池", "研究资料", "摘要与假设", "雪球日报", "信息源评级", "入口说明"])

with tabs[0]:
    st.subheader("公司池")
    companies = _safe_call(list_companies, con)
    if companies.empty:
        st.info("暂无公司。可以在「14 公司研究」创建公司，或从持仓/交易流水同步。")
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
    st.subheader("摘要与假设")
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
            st.info("暂无摘要。可以在「14 公司研究」的资料摘要页维护。")
        else:
            st.dataframe(summaries.head(200), width="stretch", hide_index=True)

with tabs[3]:
    st.subheader("雪球关注日报")
    digests = _safe_call(list_snowball_digests, con, limit=100)
    if digests.empty:
        st.info("暂无雪球日报。可以在「16 雪球关注日报」粘贴或上传 Codex 生成的日报。")
    else:
        st.dataframe(digests, width="stretch", hide_index=True)
        digest_id = st.selectbox(
            "日报",
            digests["digest_id"].tolist(),
            format_func=lambda did: digests[digests["digest_id"] == did].iloc[0]["title"],
        )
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
    st.subheader("信息源评级")
    source_people = _safe_call(source_rating_service.list_information_sources, con, False, True, 500)
    if source_people.empty:
        st.info("暂无信息源评级。详细维护请进入「10 信息与人物评级」。")
    else:
        tier_series = _tier_names(source_people)
        high_people = source_people[tier_series.isin(["夯爆了", "顶级"])].copy()
        low_people = source_people[
            tier_series.isin(["NPC", "拉完了"])
            | source_people["attention_policy"].fillna("").isin(["filter", "mute"])
            | source_people["mute"].fillna(False).astype(bool)
        ].copy()
        muted_count = int(source_people["mute"].fillna(False).astype(bool).sum())

        metric_cols = st.columns(3)
        metric_cols[0].metric("夯爆了 / 顶级", len(high_people))
        metric_cols[1].metric("NPC / 拉完了过滤", len(low_people))
        metric_cols[2].metric("静音人数", muted_count)

        st.markdown("#### 夯爆了 / 顶级人物")
        if high_people.empty:
            st.info("暂无夯爆了 / 顶级人物。")
        else:
            st.dataframe(_source_rating_view(high_people), width="stretch", hide_index=True)

        st.markdown("#### NPC / 拉完了 / 静音人物")
        if low_people.empty:
            st.info("暂无默认过滤人物。")
        else:
            st.dataframe(_source_rating_view(low_people), width="stretch", hide_index=True)

    if st.button("从雪球作者同步", type="secondary"):
        count = source_rating_service.sync_sources_from_snowball_authors(con)
        st.success(f"已同步 {count} 个雪球作者到信息源评级。")
        st.rerun()

    st.info("新增、编辑、停用人物请进入「10 信息与人物评级」。本页只做研究中台摘要，不加载旧信息队列。")

with tabs[5]:
    st.subheader("入口说明")
    st.markdown(
        """
        - 「14 公司研究」：维护公司资料、研究文档、投资假设。
        - 「16 雪球关注日报」：导入和拆分雪球日报 Markdown。
        - 「10 信息与人物评级」：维护高手、大 V、朋友、机构、AI 的人物评级库。
        - 本页是轻量聚合入口，不再加载分领域评级、反馈验证、每日信息队列或优先级报告。
        """
    )
