from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

import streamlit_bootstrap  # noqa: F401
from trade_review.priority import (
    ACTIONABILITY_OPTIONS,
    INFORMATION_SOURCE_TYPE_OPTIONS,
    ITEM_CATEGORY_OPTIONS,
    KNOWLEDGE_CARD_TYPE_OPTIONS,
    KNOWLEDGE_DOMAIN_OPTIONS,
    MATERIALITY_OPTIONS,
    RELIABILITY_LEVEL_OPTIONS,
    TARGET_TYPE_OPTIONS,
    URGENCY_OPTIONS,
    calculate_manual_source_rating,
    ensure_priority_schema,
    generate_daily_attention_markdown,
    generate_priority_board_markdown,
    get_daily_attention_board,
    list_information_sources,
    init_source_rating_criteria,
    list_knowledge_cards,
    list_priority_feedback,
    list_priority_items,
    list_priority_tiers,
    list_source_manual_ratings,
    list_source_rating_criteria,
    list_source_rating_standards,
    recalculate_source_score_from_feedback,
    refresh_source_scores,
    sync_from_research_summaries,
    sync_from_snowball_digest_items,
    upsert_information_source,
    upsert_knowledge_card,
    upsert_priority_item,
    upsert_source_rating_criterion,
    upsert_source_rating_standard,
    save_daily_attention_board,
    save_priority_feedback,
    save_source_manual_rating,
)
from trade_review.ui import get_connection, setup_page


TIER_NAMES = ["夯", "顶级", "人上人", "NPC", "拉完了"]
TIER_CODE_TO_NAME = {
    "hang": "夯",
    "top": "顶级",
    "elite": "人上人",
    "npc": "NPC",
    "bad": "拉完了",
}
TIER_NAME_TO_CODE = {value: key for key, value in TIER_CODE_TO_NAME.items()}
OUTCOME_OPTIONS = ["correct", "partially_correct", "wrong", "unverifiable", "harmful", "useful_but_late"]
DECISION_IMPACT_OPTIONS = ["helped", "hurt", "neutral", "avoided_loss", "caused_trade"]

SOURCE_COLUMNS = [
    "source_id",
    "source_name",
    "source_type",
    "platform",
    "handle",
    "homepage_url",
    "default_tier",
    "current_score",
    "current_tier",
    "manual_score",
    "manual_tier",
    "manual_rating_reason",
    "historical_accuracy_score",
    "information_edge_score",
    "decision_helpfulness_score",
    "verifiability_score",
    "main_topics",
    "strengths",
    "weaknesses",
    "noise_risk_score",
    "timeliness_score",
    "discipline_friendliness_score",
    "usefulness_score",
    "verification_score",
    "independence_score",
    "typical_use",
    "avoid_use",
    "premarket_visibility",
    "attention_policy",
    "last_manual_rating_date",
    "next_review_date",
    "active",
    "mute",
]

ITEM_COLUMNS = [
    "item_id",
    "item_date",
    "source_name",
    "item_title",
    "summary",
    "security_code",
    "company_name",
    "item_tier",
    "priority_score",
    "reliability_level",
    "materiality",
    "urgency",
    "actionability",
    "is_rumor",
    "selected_for_research",
    "selected_for_premarket",
    "blocked_for_trading",
    "human_note",
]

KNOWLEDGE_COLUMNS = [
    "knowledge_id",
    "title",
    "domain",
    "card_type",
    "content",
    "when_to_use",
    "when_not_to_use",
    "examples",
    "counter_examples",
    "tier",
    "evidence",
    "active",
    "last_review_date",
]

SOURCE_RATING_CRITERIA_COLUMNS = [
    "criterion_id",
    "criterion_name",
    "criterion_code",
    "weight",
    "direction",
    "description",
    "scoring_guide",
    "active",
    "sort_order",
]

SOURCE_RATING_STANDARD_COLUMNS = [
    "standard_id",
    "tier_code",
    "tier_name",
    "score",
    "sort_order",
    "criteria",
    "positive_examples",
    "negative_examples",
    "default_action",
    "active",
]

SOURCE_MANUAL_RATING_COLUMNS = [
    "rating_id",
    "source_id",
    "rating_date",
    "manual_tier",
    "manual_score",
    "historical_accuracy_score",
    "information_edge_score",
    "decision_helpfulness_score",
    "verifiability_score",
    "noise_risk_score",
    "timeliness_score",
    "discipline_friendliness_score",
    "rating_reason",
    "typical_use",
    "avoid_use",
    "premarket_visibility",
    "attention_policy",
    "reviewer",
]


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _tier_name(value: Any) -> str:
    text = _text(value)
    return TIER_CODE_TO_NAME.get(text, text if text in TIER_NAMES else "NPC")


def _tier_code(value: Any) -> str:
    text = _text(value)
    return TIER_NAME_TO_CODE.get(text, text if text in TIER_CODE_TO_NAME else "npc")


def _display(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    out = df.copy()
    for column in columns:
        if column not in out.columns:
            out[column] = None
    return out[columns].copy()


def _source_label(row: dict[str, Any]) -> str:
    name = _text(row.get("source_name")) or "未命名来源"
    platform = _text(row.get("platform"))
    tier = _tier_name(row.get("current_tier") or row.get("default_tier"))
    return " | ".join(part for part in [name, platform, tier] if part)


def _item_label(row: dict[str, Any]) -> str:
    day = _text(row.get("item_date"))
    source = _text(row.get("source_name"))
    title = _text(row.get("item_title") or row.get("title") or row.get("summary"))
    return " | ".join(part for part in [day, source, title[:60]] if part)


def _prepare_sources(df: pd.DataFrame) -> pd.DataFrame:
    out = _display(df, SOURCE_COLUMNS)
    if out.empty:
        return out
    out["default_tier"] = out["default_tier"].map(_tier_name)
    out["current_tier"] = out["current_tier"].map(_tier_name)
    manual_is_empty = out["manual_rating_reason"].map(_text).eq("") & out["last_manual_rating_date"].map(_text).eq("")
    out.loc[manual_is_empty, "manual_score"] = None
    out.loc[manual_is_empty, "manual_tier"] = ""
    out.loc[~manual_is_empty, "manual_tier"] = out.loc[~manual_is_empty, "manual_tier"].map(_tier_name)
    return out


def _prepare_items(df: pd.DataFrame) -> pd.DataFrame:
    out = _display(df, ITEM_COLUMNS)
    if out.empty:
        return out
    out["item_tier"] = out["item_tier"].map(_tier_name)
    return out


def _prepare_knowledge(df: pd.DataFrame) -> pd.DataFrame:
    out = _display(df, KNOWLEDGE_COLUMNS)
    if out.empty:
        return out
    out["tier"] = out["tier"].map(_tier_name)
    return out


setup_page("信息优先级")
con = get_connection()
ensure_priority_schema(con)

st.title("信息优先级")
st.caption("本页只做本地信息评级、优先级维护、反馈验证和导入联动；不调用外部 AI，不爬网页，不自动生成交易候选。")

tabs = st.tabs([
    "评级字典",
    "人物评级标准",
    "人物评级",
    "每日信息队列",
    "知识卡片",
    "反馈验证",
    "今日关注过滤",
    "同步入口",
    "优先级报告",
])

with tabs[0]:
    st.subheader("评级字典")
    tiers = list_priority_tiers(con)
    edited_tiers = st.data_editor(
        tiers,
        width="stretch",
        hide_index=True,
        disabled=["tier_code", "tier_name", "score", "sort_order", "created_at", "updated_at"],
        column_config={
            "description": st.column_config.TextColumn("description", width="large"),
            "default_action": st.column_config.SelectboxColumn(
                "default_action",
                options=["ignore", "monitor", "verify", "research", "pre_market_watch", "block", "archive"],
            ),
        },
        key="priority_tiers_editor",
    )
    if st.button("保存评级字典", type="primary"):
        for record in edited_tiers.to_dict(orient="records"):
            con.execute(
                """
                UPDATE priority_tiers
                SET description = ?, default_action = ?, updated_at = current_timestamp
                WHERE tier_code = ?
                """,
                [record.get("description"), record.get("default_action"), record.get("tier_code")],
            )
        st.success("评级字典已保存。")
        st.rerun()

with tabs[2]:
    st.subheader("信息源评级")
    with st.form("new_source_form", clear_on_submit=True):
        cols = st.columns(4)
        source_name = cols[0].text_input("source_name")
        source_type = cols[1].selectbox("source_type", INFORMATION_SOURCE_TYPE_OPTIONS, index=1)
        platform = cols[2].text_input("platform", value="雪球")
        default_tier = cols[3].selectbox("default_tier", TIER_NAMES, index=3)
        handle = st.text_input("handle")
        homepage_url = st.text_input("homepage_url")
        main_topics = st.text_input("main_topics")
        strengths = st.text_area("strengths", height=70)
        weaknesses = st.text_area("weaknesses", height=70)
        score_cols = st.columns(4)
        noise_risk_score = score_cols[0].number_input("noise_risk_score", 0, 100, 50)
        usefulness_score = score_cols[1].number_input("usefulness_score", 0, 100, 50)
        verification_score = score_cols[2].number_input("verification_score", 0, 100, 50)
        independence_score = score_cols[3].number_input("independence_score", 0, 100, 50)
        criteria_cols = st.columns(6)
        historical_accuracy_score = criteria_cols[0].number_input("historical_accuracy_score", 0, 100, 50)
        information_edge_score = criteria_cols[1].number_input("information_edge_score", 0, 100, 50)
        decision_helpfulness_score = criteria_cols[2].number_input("decision_helpfulness_score", 0, 100, 50)
        verifiability_score = criteria_cols[3].number_input("verifiability_score", 0, 100, 50)
        timeliness_score = criteria_cols[4].number_input("timeliness_score", 0, 100, 50)
        discipline_friendliness_score = criteria_cols[5].number_input("discipline_friendliness_score", 0, 100, 50)
        policy_cols = st.columns(2)
        premarket_visibility = policy_cols[0].selectbox("premarket_visibility", ["always", "only_high_priority", "hidden", "muted"], index=1)
        attention_policy = policy_cols[1].selectbox("attention_policy", ["must_watch", "normal", "filter", "mute"], index=1)
        typical_use = st.text_area("typical_use", height=60)
        avoid_use = st.text_area("avoid_use", height=60)
        flags = st.columns(2)
        active = flags[0].checkbox("active", value=True)
        mute = flags[1].checkbox("mute", value=False)
        if st.form_submit_button("新增信息源", type="primary"):
            if not _text(source_name):
                st.warning("source_name 必填。")
            else:
                upsert_information_source(
                    con,
                    {
                        "source_name": source_name,
                        "source_type": source_type,
                        "platform": platform,
                        "handle": handle,
                        "homepage_url": homepage_url,
                        "default_tier": default_tier,
                        "main_topics": main_topics,
                        "strengths": strengths,
                        "weaknesses": weaknesses,
                        "noise_risk_score": noise_risk_score,
                        "usefulness_score": usefulness_score,
                        "verification_score": verification_score,
                        "independence_score": independence_score,
                        "historical_accuracy_score": historical_accuracy_score,
                        "information_edge_score": information_edge_score,
                        "decision_helpfulness_score": decision_helpfulness_score,
                        "verifiability_score": verifiability_score,
                        "timeliness_score": timeliness_score,
                        "discipline_friendliness_score": discipline_friendliness_score,
                        "typical_use": typical_use,
                        "avoid_use": avoid_use,
                        "premarket_visibility": premarket_visibility,
                        "attention_policy": attention_policy,
                        "active": active,
                        "mute": mute,
                    },
                )
                st.success("信息源已新增。")
                st.rerun()

    sources = _prepare_sources(list_information_sources(con))
    edited_sources = st.data_editor(
        sources,
        width="stretch",
        hide_index=True,
        disabled=["source_id", "current_score", "current_tier"],
        column_config={
            "source_type": st.column_config.SelectboxColumn("source_type", options=INFORMATION_SOURCE_TYPE_OPTIONS),
            "default_tier": st.column_config.SelectboxColumn("default_tier", options=TIER_NAMES),
            "manual_tier": st.column_config.SelectboxColumn("manual_tier", options=[""] + TIER_NAMES),
            "manual_score": st.column_config.NumberColumn("manual_score", min_value=0, max_value=100),
            "historical_accuracy_score": st.column_config.NumberColumn("historical_accuracy_score", min_value=0, max_value=100),
            "information_edge_score": st.column_config.NumberColumn("information_edge_score", min_value=0, max_value=100),
            "decision_helpfulness_score": st.column_config.NumberColumn("decision_helpfulness_score", min_value=0, max_value=100),
            "verifiability_score": st.column_config.NumberColumn("verifiability_score", min_value=0, max_value=100),
            "noise_risk_score": st.column_config.NumberColumn("noise_risk_score", min_value=0, max_value=100),
            "timeliness_score": st.column_config.NumberColumn("timeliness_score", min_value=0, max_value=100),
            "discipline_friendliness_score": st.column_config.NumberColumn("discipline_friendliness_score", min_value=0, max_value=100),
            "usefulness_score": st.column_config.NumberColumn("usefulness_score", min_value=0, max_value=100),
            "verification_score": st.column_config.NumberColumn("verification_score", min_value=0, max_value=100),
            "independence_score": st.column_config.NumberColumn("independence_score", min_value=0, max_value=100),
            "premarket_visibility": st.column_config.SelectboxColumn("premarket_visibility", options=["always", "only_high_priority", "hidden", "muted"]),
            "attention_policy": st.column_config.SelectboxColumn("attention_policy", options=["must_watch", "normal", "filter", "mute"]),
            "active": st.column_config.CheckboxColumn("active"),
            "mute": st.column_config.CheckboxColumn("mute"),
        },
        key="sources_editor",
    )
    if st.button("保存信息源修改", type="primary"):
        for record in edited_sources.to_dict(orient="records"):
            if _text(record.get("source_name")):
                upsert_information_source(con, record)
        st.success("信息源已保存，current_score/current_tier 已自动重算。")
        st.rerun()

with tabs[3]:
    st.subheader("每日信息队列")
    source_records = sources.to_dict(orient="records") if not sources.empty else []
    source_ids = [_text(row.get("source_id")) for row in source_records]
    source_lookup = {source_id: row for source_id, row in zip(source_ids, source_records)}
    source_options = source_ids or [""]
    with st.expander("新增信息条目"):
        if not source_ids:
            st.info("请先在「信息源评级」新增来源。")
        with st.form("new_priority_item_form", clear_on_submit=True):
            cols = st.columns(4)
            new_item_date = cols[0].date_input("item_date", value=date.today(), key="new_item_date")
            selected_source_id = cols[1].selectbox(
                "source",
                source_options,
                format_func=lambda source_id: "请先新增来源" if not source_id else _source_label(source_lookup.get(source_id, {})),
                key="new_item_source",
                disabled=not source_ids,
            )
            item_category = cols[2].selectbox("item_category", ITEM_CATEGORY_OPTIONS, index=1)
            item_tier = cols[3].selectbox("item_tier", TIER_NAMES, index=2)
            item_title = st.text_input("item_title")
            summary = st.text_area("summary", height=80)
            raw_text = st.text_area("raw_text", height=100)
            target_cols = st.columns(4)
            target_type = target_cols[0].selectbox("target_type", TARGET_TYPE_OPTIONS, index=2)
            security_code = target_cols[1].text_input("security_code")
            company_name = target_cols[2].text_input("company_name")
            topic_tags = target_cols[3].text_input("topic_tags")
            score_cols = st.columns(5)
            priority_score = score_cols[0].number_input("priority_score", 0.0, 100.0, 60.0)
            reliability_level = score_cols[1].selectbox("reliability_level", RELIABILITY_LEVEL_OPTIONS, index=1)
            materiality = score_cols[2].selectbox("materiality", MATERIALITY_OPTIONS, index=1)
            urgency = score_cols[3].selectbox("urgency", URGENCY_OPTIONS, index=0)
            actionability = score_cols[4].selectbox("actionability", ACTIONABILITY_OPTIONS, index=1)
            flags = st.columns(5)
            is_rumor = flags[0].checkbox("is_rumor", value=item_category == "rumor")
            is_noise = flags[1].checkbox("is_noise")
            selected_for_research = flags[2].checkbox("selected_for_research")
            selected_for_premarket = flags[3].checkbox("selected_for_premarket")
            blocked_for_trading = flags[4].checkbox("blocked_for_trading")
            human_note = st.text_area("human_note", height=80)
            if st.form_submit_button("新增信息条目", type="primary"):
                if not selected_source_id:
                    st.warning("请先选择来源。")
                elif not _text(item_title):
                    st.warning("item_title 必填。")
                else:
                    source = source_lookup.get(selected_source_id, {})
                    upsert_priority_item(
                        con,
                        {
                            "item_date": new_item_date,
                            "source_id": selected_source_id,
                            "source_name": source.get("source_name"),
                            "source_type": source.get("source_type"),
                            "item_category": item_category,
                            "target_type": target_type,
                            "item_title": item_title,
                            "summary": summary,
                            "raw_text": raw_text,
                            "security_code": security_code,
                            "company_name": company_name,
                            "topic_tags": topic_tags,
                            "item_tier": _tier_code(item_tier),
                            "priority_score": priority_score,
                            "reliability_level": reliability_level,
                            "materiality": materiality,
                            "urgency": urgency,
                            "actionability": actionability,
                            "is_rumor": is_rumor,
                            "is_noise": is_noise,
                            "selected_for_research": selected_for_research,
                            "selected_for_premarket": selected_for_premarket,
                            "blocked_for_trading": blocked_for_trading,
                            "human_note": human_note,
                        },
                    )
                    st.success("信息条目已新增。")
                    st.rerun()

    queue_date = st.date_input("日期", value=date.today(), key="queue_date")
    items = list_priority_items(con, item_date=queue_date, limit=2000)
    prepared_items = _prepare_items(items)
    if prepared_items.empty:
        st.info("该日期暂无信息条目。")
    else:
        for tier_name in TIER_NAMES:
            group = prepared_items[prepared_items["item_tier"] == tier_name].copy()
            with st.expander(f"{tier_name} ({len(group)})", expanded=tier_name in {"夯", "顶级"}):
                if group.empty:
                    st.caption("暂无")
                    continue
                risky = group[
                    (group["is_rumor"].fillna(False).astype(bool))
                    & (group["reliability_level"].fillna("unknown").isin(["D", "E", "unknown"]))
                ]
                for row in risky.to_dict(orient="records"):
                    st.warning(f"低可信传闻：{_item_label(row)}")
                edited_group = st.data_editor(
                    group,
                    width="stretch",
                    hide_index=True,
                    disabled=["item_id", "item_date", "source_name", "item_title", "summary", "security_code", "company_name", "is_rumor"],
                    column_config={
                        "item_tier": st.column_config.SelectboxColumn("item_tier", options=TIER_NAMES),
                        "priority_score": st.column_config.NumberColumn("priority_score", min_value=0, max_value=100),
                        "reliability_level": st.column_config.SelectboxColumn("reliability_level", options=RELIABILITY_LEVEL_OPTIONS),
                        "materiality": st.column_config.SelectboxColumn("materiality", options=MATERIALITY_OPTIONS),
                        "urgency": st.column_config.SelectboxColumn("urgency", options=URGENCY_OPTIONS),
                        "actionability": st.column_config.SelectboxColumn("actionability", options=ACTIONABILITY_OPTIONS),
                        "selected_for_research": st.column_config.CheckboxColumn("selected_for_research"),
                        "selected_for_premarket": st.column_config.CheckboxColumn("selected_for_premarket"),
                        "blocked_for_trading": st.column_config.CheckboxColumn("blocked_for_trading"),
                        "human_note": st.column_config.TextColumn("human_note", width="large"),
                    },
                    key=f"items_editor_{_tier_code(tier_name)}",
                )
                if st.button(f"保存 {tier_name} 修改", key=f"save_items_{_tier_code(tier_name)}"):
                    for record in edited_group.to_dict(orient="records"):
                        existing = items[items["item_id"] == record.get("item_id")]
                        base = existing.iloc[0].to_dict() if not existing.empty else {}
                        upsert_priority_item(con, {**base, **record, "item_tier": _tier_code(record.get("item_tier"))})
                    st.success(f"{tier_name} 信息队列已保存。")
                    st.rerun()

with tabs[4]:
    st.subheader("知识卡片")
    with st.form("new_knowledge_card_form", clear_on_submit=True):
        cols = st.columns(4)
        title = cols[0].text_input("title")
        domain = cols[1].selectbox("domain", KNOWLEDGE_DOMAIN_OPTIONS)
        card_type = cols[2].selectbox("card_type", KNOWLEDGE_CARD_TYPE_OPTIONS)
        tier = cols[3].selectbox("tier", TIER_NAMES, index=2)
        content = st.text_area("content", height=100)
        when_to_use = st.text_area("when_to_use", height=80)
        when_not_to_use = st.text_area("when_not_to_use", height=80)
        examples = st.text_area("examples", height=80)
        counter_examples = st.text_area("counter_examples", height=80)
        evidence = st.text_area("evidence", height=80)
        cols2 = st.columns(2)
        active = cols2[0].checkbox("active", value=True, key="new_card_active")
        last_review_date = cols2[1].date_input("last_review_date", value=date.today())
        if st.form_submit_button("新增知识卡片", type="primary"):
            if not _text(title):
                st.warning("title 必填。")
            else:
                upsert_knowledge_card(
                    con,
                    {
                        "title": title,
                        "domain": domain,
                        "card_type": card_type,
                        "content": content,
                        "when_to_use": when_to_use,
                        "when_not_to_use": when_not_to_use,
                        "examples": examples,
                        "counter_examples": counter_examples,
                        "tier": tier,
                        "evidence": evidence,
                        "active": active,
                        "last_review_date": last_review_date,
                    },
                )
                st.success("知识卡片已新增。")
                st.rerun()

    cards = _prepare_knowledge(list_knowledge_cards(con, active_only=False, limit=2000))
    edited_cards = st.data_editor(
        cards,
        width="stretch",
        hide_index=True,
        disabled=["knowledge_id"],
        column_config={
            "domain": st.column_config.SelectboxColumn("domain", options=KNOWLEDGE_DOMAIN_OPTIONS),
            "card_type": st.column_config.SelectboxColumn("card_type", options=KNOWLEDGE_CARD_TYPE_OPTIONS),
            "tier": st.column_config.SelectboxColumn("tier", options=TIER_NAMES),
            "active": st.column_config.CheckboxColumn("active"),
            "last_review_date": st.column_config.DateColumn("last_review_date"),
        },
        key="knowledge_cards_editor",
    )
    if st.button("保存知识卡片修改", type="primary"):
        for record in edited_cards.to_dict(orient="records"):
            if _text(record.get("title")):
                upsert_knowledge_card(con, {**record, "tier": _tier_code(record.get("tier"))})
        st.success("知识卡片已保存。")
        st.rerun()

with tabs[5]:
    st.subheader("反馈验证")
    feedback_items = list_priority_items(con, limit=2000)
    item_records = feedback_items.to_dict(orient="records") if not feedback_items.empty else []
    item_ids = [_text(row.get("item_id")) for row in item_records]
    item_lookup = {item_id: row for item_id, row in zip(item_ids, item_records)}
    selected_item_id = st.selectbox(
        "选择 priority_item",
        [""] + item_ids,
        format_func=lambda item_id: "请选择" if not item_id else _item_label(item_lookup.get(item_id, {})),
    )
    selected_item = item_lookup.get(selected_item_id, {})
    if not selected_item_id:
        st.info("请选择一条信息后记录反馈。")
    else:
        st.dataframe(_display(pd.DataFrame([selected_item]), ITEM_COLUMNS), width="stretch", hide_index=True)
        with st.form("feedback_form", clear_on_submit=True):
            cols = st.columns(4)
            outcome = cols[0].selectbox("outcome", OUTCOME_OPTIONS)
            helpfulness_score = cols[1].number_input("helpfulness_score", 0, 100, 50)
            noise_score = cols[2].number_input("noise_score", 0, 100, 50)
            final_tier = cols[3].selectbox("final_tier", TIER_NAMES, index=2)
            pnl_impact = st.number_input("pnl_impact", value=0.0)
            decision_impact = st.selectbox("decision_impact", DECISION_IMPACT_OPTIONS, index=2)
            flags = st.columns(3)
            used_in_research = flags[0].checkbox("used_in_research")
            used_in_premarket = flags[1].checkbox("used_in_premarket")
            used_in_trade = flags[2].checkbox("used_in_trade")
            lesson = st.text_area("lesson", height=100)
            if st.form_submit_button("保存反馈", type="primary"):
                save_priority_feedback(
                    con,
                    {
                        "item_id": selected_item_id,
                        "source_id": selected_item.get("source_id"),
                        "outcome": outcome,
                        "helpfulness_score": helpfulness_score,
                        "noise_score": noise_score,
                        "pnl_impact": pnl_impact,
                        "decision_impact": decision_impact,
                        "used_in_research": used_in_research,
                        "used_in_premarket": used_in_premarket,
                        "used_in_trade": used_in_trade,
                        "final_tier": final_tier,
                        "lesson": lesson,
                    },
                )
                st.success("反馈已保存。")
                st.rerun()
        if st.button("重算来源评分", type="secondary"):
            result = recalculate_source_score_from_feedback(con, selected_item.get("source_id"))
            st.success(f"来源评分已重算：{result.get('score')} / {result.get('tier')}")
        feedback = list_priority_feedback(con, item_id=selected_item_id)
        if not feedback.empty:
            st.dataframe(feedback, width="stretch", hide_index=True)

with tabs[7]:
    st.subheader("同步入口")
    col1, col2, col3 = st.columns(3)
    if col1.button("从雪球日报同步", type="primary"):
        count = sync_from_snowball_digest_items(con)
        st.success(f"已同步 {count} 条雪球日报信息。")
    if col2.button("从公司研究摘要同步", type="primary"):
        count = sync_from_research_summaries(con)
        st.success(f"已同步 {count} 条公司研究摘要。")
    if col3.button("重算所有来源评分", type="secondary"):
        refresh_source_scores(con)
        st.success("所有来源评分已重算。")

with tabs[8]:
    st.subheader("优先级报告")
    report_date = st.date_input("报告日期", value=date.today(), key="priority_report_date")
    markdown = generate_priority_board_markdown(con, report_date)
    st.text_area("Markdown", value=markdown, height=520)
    st.download_button(
        "下载 Markdown",
        data=markdown,
        file_name=f"{report_date.isoformat()}_priority_board.md",
        mime="text/markdown",
    )

with tabs[1]:
    st.subheader("人物评级标准")
    st.markdown("### 评分维度")
    criteria = _display(list_source_rating_criteria(con), SOURCE_RATING_CRITERIA_COLUMNS)
    weight_sum = float(criteria["weight"].fillna(0).sum()) if not criteria.empty and "weight" in criteria else 0.0
    if abs(weight_sum - 1.0) > 0.0001:
        st.warning(f"当前启用/展示标准权重总和为 {weight_sum:.2f}，建议调整为 1.00。")
    else:
        st.success("当前标准权重总和为 1.00。")
    edited_criteria = st.data_editor(
        criteria,
        width="stretch",
        hide_index=True,
        disabled=["criterion_id", "criterion_code"],
        column_config={
            "criterion_name": st.column_config.TextColumn("criterion_name"),
            "weight": st.column_config.NumberColumn("weight", min_value=0.0, max_value=1.0, step=0.01),
            "direction": st.column_config.SelectboxColumn("direction", options=["positive", "negative"]),
            "description": st.column_config.TextColumn("description", width="large"),
            "scoring_guide": st.column_config.TextColumn("scoring_guide", width="large"),
            "active": st.column_config.CheckboxColumn("active"),
            "sort_order": st.column_config.NumberColumn("sort_order", min_value=1, step=1),
        },
        key="source_rating_criteria_editor",
    )
    criteria_actions = st.columns(2)
    if criteria_actions[0].button("保存评分维度标准", type="primary"):
        for record in edited_criteria.to_dict(orient="records"):
            upsert_source_rating_criterion(con, record)
        st.success("评分维度标准已保存。")
        st.rerun()
    if criteria_actions[1].button("恢复默认标准", type="secondary"):
        con.execute("DELETE FROM source_rating_criteria")
        init_source_rating_criteria(con)
        st.success("人物评级标准已恢复默认。")
        st.rerun()

    st.markdown("### 5 档档位标准")
    standards = _display(list_source_rating_standards(con), SOURCE_RATING_STANDARD_COLUMNS)
    standards["tier_name"] = standards["tier_name"].map(_tier_name)
    edited_standards = st.data_editor(
        standards,
        width="stretch",
        hide_index=True,
        disabled=["standard_id", "tier_code", "tier_name", "score", "sort_order"],
        column_config={
            "criteria": st.column_config.TextColumn("criteria", width="large"),
            "positive_examples": st.column_config.TextColumn("positive_examples", width="large"),
            "negative_examples": st.column_config.TextColumn("negative_examples", width="large"),
            "default_action": st.column_config.SelectboxColumn(
                "default_action",
                options=["ignore", "monitor", "verify", "research", "pre_market_watch", "block", "archive"],
            ),
            "active": st.column_config.CheckboxColumn("active"),
        },
        key="source_rating_standards_editor",
    )
    if st.button("保存人物评级标准", type="primary"):
        for record in edited_standards.to_dict(orient="records"):
            upsert_source_rating_standard(con, record)
        st.success("人物评级标准已保存。")
        st.rerun()

with tabs[2]:
    st.subheader("人物评级")
    rating_sources = _prepare_sources(list_information_sources(con))
    source_records_for_rating = rating_sources.to_dict(orient="records") if not rating_sources.empty else []
    manual_source_ids = [_text(row.get("source_id")) for row in source_records_for_rating]
    manual_source_lookup = {source_id: row for source_id, row in zip(manual_source_ids, source_records_for_rating)}
    with st.form("source_manual_rating_form", clear_on_submit=True):
        cols = st.columns(3)
        selected_manual_source_id = cols[0].selectbox(
            "已有来源",
            [""] + manual_source_ids,
            format_func=lambda source_id: "新人物 / 新来源" if not source_id else _source_label(manual_source_lookup.get(source_id, {})),
        )
        manual_source_name = cols[1].text_input("source_name")
        manual_source_type = cols[2].selectbox("source_type", INFORMATION_SOURCE_TYPE_OPTIONS, index=1)
        manual_platform = st.text_input("platform", value="")
        manual_handle = st.text_input("handle", value="")
        manual_homepage_url = st.text_input("homepage_url", value="")
        manual_reason = st.text_area("reason", height=80)
        manual_strengths = st.text_area("strengths", height=70)
        manual_weaknesses = st.text_area("weaknesses", height=70)
        criteria_cols = st.columns(4)
        manual_historical_accuracy = criteria_cols[0].slider("历史准确性", 0, 100, 50, key="manual_historical_accuracy")
        manual_information_edge = criteria_cols[1].slider("信息增量", 0, 100, 50, key="manual_information_edge")
        manual_decision_helpfulness = criteria_cols[2].slider("交易研究帮助", 0, 100, 50, key="manual_decision_helpfulness")
        manual_verifiability = criteria_cols[3].slider("可验证性", 0, 100, 50, key="manual_verifiability")
        criteria_cols2 = st.columns(3)
        manual_noise = criteria_cols2[0].slider("噪音风险", 0, 100, 50, key="manual_noise")
        manual_timeliness = criteria_cols2[1].slider("及时性", 0, 100, 50, key="manual_timeliness")
        manual_discipline = criteria_cols2[2].slider("纪律友好度", 0, 100, 50, key="manual_discipline")
        policy_cols = st.columns(3)
        manual_premarket_visibility = policy_cols[0].selectbox(
            "premarket_visibility",
            ["always", "only_high_priority", "hidden", "muted"],
            index=1,
            key="manual_premarket_visibility",
        )
        manual_attention_policy = policy_cols[1].selectbox(
            "attention_policy",
            ["must_watch", "normal", "filter", "mute"],
            index=1,
            key="manual_attention_policy",
        )
        manual_next_review_date = policy_cols[2].text_input("next_review_date", value="", key="manual_next_review_date")
        manual_typical_use = st.text_area("typical_use", height=60, key="manual_typical_use")
        manual_avoid_use = st.text_area("avoid_use", height=60, key="manual_avoid_use")
        flag_cols = st.columns(2)
        manual_mute = flag_cols[0].checkbox("mute", value=False, key="manual_mute")
        manual_active = flag_cols[1].checkbox("active", value=True, key="manual_active")
        if st.form_submit_button("保存人物评级", type="primary"):
            selected_source = manual_source_lookup.get(selected_manual_source_id, {})
            source_name_to_save = manual_source_name or selected_source.get("source_name")
            if not _text(source_name_to_save):
                st.warning("请选择已有来源，或填写 source_name。")
            else:
                manual_payload = {
                        "source_id": selected_manual_source_id,
                        "source_name": source_name_to_save,
                        "source_type": manual_source_type or selected_source.get("source_type"),
                        "platform": manual_platform or selected_source.get("platform"),
                        "handle": manual_handle or selected_source.get("handle"),
                        "homepage_url": manual_homepage_url or selected_source.get("homepage_url"),
                        "rating_reason": manual_reason,
                        "strengths": manual_strengths or selected_source.get("strengths"),
                        "weaknesses": manual_weaknesses or selected_source.get("weaknesses"),
                        "noise_risk_score": manual_noise,
                        "historical_accuracy_score": manual_historical_accuracy,
                        "information_edge_score": manual_information_edge,
                        "decision_helpfulness_score": manual_decision_helpfulness,
                        "verifiability_score": manual_verifiability,
                        "timeliness_score": manual_timeliness,
                        "discipline_friendliness_score": manual_discipline,
                        "typical_use": manual_typical_use,
                        "avoid_use": manual_avoid_use,
                        "premarket_visibility": manual_premarket_visibility,
                        "attention_policy": manual_attention_policy,
                        "next_review_date": manual_next_review_date,
                        "mute": manual_mute,
                        "active": manual_active,
                    }
                rating_result = calculate_manual_source_rating(manual_payload, list_source_rating_criteria(con))
                save_source_manual_rating(con, selected_manual_source_id, manual_payload)
                st.success(f"人物评级已保存：{rating_result['manual_score']} / {rating_result['manual_tier']}，并已更新来源当前评分。")
                st.rerun()

    manual_ratings = _display(list_source_manual_ratings(con, limit=200), SOURCE_MANUAL_RATING_COLUMNS)
    if manual_ratings.empty:
        st.info("暂无人物评级记录。")
    else:
        manual_ratings["manual_tier"] = manual_ratings["manual_tier"].map(_tier_name)
        st.dataframe(manual_ratings, width="stretch", hide_index=True)

with tabs[6]:
    st.subheader("今日关注过滤")
    filter_date = st.date_input("日期", value=date.today(), key="today_priority_filter_date")
    briefing = get_daily_attention_board(con, filter_date)
    briefing_columns = [
        "source_name",
        "current_tier",
        "item_tier",
        "item_title",
        "summary",
        "security_code",
        "company_name",
        "reliability_level",
        "suggested_action",
        "block_reason",
        "filter_reason",
        "attention_policy",
        "premarket_visibility",
    ]
    col1, col2, col3 = st.columns(3)
    col1.metric("今日必须关注", len(briefing["focus"]))
    col2.metric("今日只核验不交易", len(briefing["verify_only"]))
    col3.metric("今日过滤 / 静音", len(briefing["filter"]))

    st.markdown("#### 今日必须关注")
    st.dataframe(_display(briefing["focus"], briefing_columns), width="stretch", hide_index=True)
    st.markdown("#### 今日只核验不交易")
    st.dataframe(_display(briefing["verify_only"], briefing_columns), width="stretch", hide_index=True)
    st.markdown("#### 今日过滤 / 静音")
    st.dataframe(_display(briefing["filter"], briefing_columns), width="stretch", hide_index=True)
    note_cols = st.columns(3)
    focus_note = note_cols[0].text_area("今日重点看什么", height=90)
    filter_note = note_cols[1].text_area("今日不看什么", height=90)
    ban_note = note_cols[2].text_area("今日禁止被谁影响", height=90)
    markdown = generate_daily_attention_markdown(con, filter_date)
    action_cols = st.columns(3)
    if action_cols[0].button("保存今日提醒板", type="primary"):
        save_daily_attention_board(
            con,
            filter_date,
            {
                "focus": briefing["focus"],
                "verify_only": briefing["verify_only"],
                "filter": briefing["filter"],
                "generated_from": "manual",
                "human_note": "\n".join(
                    part
                    for part in [
                        f"今日重点看什么：{focus_note}" if _text(focus_note) else "",
                        f"今日不看什么：{filter_note}" if _text(filter_note) else "",
                        f"今日禁止被谁影响：{ban_note}" if _text(ban_note) else "",
                    ]
                    if part
                ),
            },
        )
        st.success("今日提醒板已保存。")
    if action_cols[1].button("生成 Markdown", type="secondary"):
        st.text_area("盘前信息优先级提醒 Markdown", value=markdown, height=420)
    action_cols[2].download_button(
        "下载 Markdown",
        data=markdown,
        file_name=f"{filter_date.isoformat()}_daily_attention.md",
        mime="text/markdown",
    )
