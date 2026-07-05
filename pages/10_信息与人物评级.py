from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

import streamlit_bootstrap  # noqa: F401
from trade_review import source_rating as source_rating_service
from trade_review.ui import get_connection, setup_page


SOURCE_TYPE_OPTIONS = ["self", "expert", "big_v", "friend", "institution", "media", "ai", "other"]
SOURCE_TYPE_LABELS = {
    "self": "自己",
    "expert": "高手",
    "big_v": "大V",
    "friend": "朋友",
    "institution": "机构",
    "media": "媒体",
    "ai": "AI",
    "other": "其他",
}
SOURCE_DISPLAY_COLUMN_LABELS = {
    "source_name": "名称",
    "source_type": "类型",
    "platform": "平台",
    "handle": "账号 / handle",
    "global_tier": "全局评级",
    "global_score": "全局分数",
    "main_markets": "主要市场",
    "main_styles": "主要风格",
    "main_topics": "主要主题",
    "strengths": "强项",
    "when_to_reference": "适合参考",
    "when_to_ignore": "应该过滤",
    "premarket_visibility": "盘前可见性",
    "attention_policy": "关注策略",
    "mute": "静音",
    "active": "参与评级/提醒",
    "updated_at": "更新时间",
}
VISIBILITY_LABELS = {
    "always": "总是显示",
    "matched_only": "匹配时显示",
    "hidden": "盘前隐藏",
}
ATTENTION_POLICY_LABELS = {
    "must_watch": "必须关注",
    "normal": "正常参考",
    "filter": "默认过滤",
    "mute": "静音",
}
PLATFORM_OPTIONS = ["雪球", "小红书", "公众号", "抖音", "微信", "朋友", "X", "YouTube", "券商", "Codex", "GPT", "其他"]


def _text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value)


def _option_index(options: list[str], value: Any, default: int = 0) -> int:
    text = _text(value)
    return options.index(text) if text in options else default


def _source_type_label(value: Any) -> str:
    text = _text(value)
    return SOURCE_TYPE_LABELS.get(text, text or "其他")


def _visibility_label(value: Any) -> str:
    text = _text(value)
    return VISIBILITY_LABELS.get(text, text or "匹配时显示")


def _attention_policy_label(value: Any) -> str:
    text = _text(value)
    return ATTENTION_POLICY_LABELS.get(text, text or "正常参考")


def _bool_value(value: Any, default: bool = False) -> bool:
    if value is None or pd.isna(value):
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "是"}
    return bool(value)


def _yes_no(value: Any, default: bool = False) -> str:
    return "是" if _bool_value(value, default) else "否"


def _split_values(value: Any, options: list[str]) -> list[str]:
    raw = _text(value)
    if not raw:
        return []
    selected = [part.strip() for part in raw.replace("，", ",").split(",") if part.strip()]
    return [item for item in selected if item in options]


def _display_sources(df: pd.DataFrame) -> pd.DataFrame:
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
        "strengths",
        "when_to_reference",
        "when_to_ignore",
        "premarket_visibility",
        "attention_policy",
        "mute",
        "active",
        "updated_at",
    ]
    if df.empty:
        return pd.DataFrame(columns=[SOURCE_DISPLAY_COLUMN_LABELS.get(column, column) for column in columns])
    view = df.copy()
    for column in columns:
        if column not in view:
            view[column] = None
    view["source_type"] = view["source_type"].map(_source_type_label)
    view["global_tier"] = view["global_tier"].map(source_rating_service.tier_name)
    view["premarket_visibility"] = view["premarket_visibility"].map(_visibility_label)
    view["attention_policy"] = view["attention_policy"].map(_attention_policy_label)
    view["mute"] = view["mute"].map(lambda value: _yes_no(value, False))
    view["active"] = view["active"].map(lambda value: _yes_no(value, True))
    return view[columns].rename(columns=SOURCE_DISPLAY_COLUMN_LABELS)


setup_page("10信息与人物评级")
con = get_connection()
source_rating_service.ensure_source_rating_schema(con)

st.title("10信息与人物评级")
st.caption("用于维护高手、大V、朋友、机构、AI等信息源评级，帮助过滤噪音。当前为轻量版，只维护人物评级，不管理单条信息。")
delete_message = st.session_state.pop("source_rating_delete_message", "")
if delete_message:
    st.success(delete_message)

tabs = st.tabs(["人物评级总表", "新增 / 编辑人物", "雪球作者同步"])

sources = source_rating_service.list_information_sources(
    con,
    active_only=False,
    include_muted=True,
    limit=500,
)

with tabs[0]:
    st.subheader("人物评级总表")
    filters = st.columns(3)
    tier_filter = filters[0].selectbox("评级", ["全部"] + source_rating_service.TIER_NAMES)
    platform_filter = filters[1].selectbox("平台", ["全部"] + PLATFORM_OPTIONS)
    market_filter = filters[2].selectbox("市场", ["全部"] + source_rating_service.MARKET_SCOPE_OPTIONS)
    more_filters = st.columns(4)
    style_filter = more_filters[0].selectbox("风格", ["全部"] + source_rating_service.TRADING_STYLE_OPTIONS)
    mute_filter = more_filters[1].selectbox("是否静音", ["全部", "是", "否"])
    active_filter = more_filters[2].selectbox("是否参与评级/提醒", ["全部", "是", "否"], index=2)
    search_text = more_filters[3].text_input("搜索", placeholder="名称 / 平台 / 账号 / 主题")

    filtered = sources.copy()
    if search_text and not filtered.empty:
        search_lower = search_text.strip().lower()
        haystack = (
            filtered["source_name"].fillna("")
            + " "
            + filtered["source_type"].fillna("")
            + " "
            + filtered["platform"].fillna("")
            + " "
            + filtered["handle"].fillna("")
            + " "
            + filtered["main_markets"].fillna("")
            + " "
            + filtered["main_styles"].fillna("")
            + " "
            + filtered["main_topics"].fillna("")
        ).str.lower()
        filtered = filtered[haystack.str.contains(search_lower, regex=False)].copy()
    if tier_filter != "全部" and not filtered.empty:
        filtered = filtered[filtered["global_tier"].map(source_rating_service.tier_name).eq(tier_filter)].copy()
    if platform_filter != "全部" and not filtered.empty:
        filtered = filtered[filtered["platform"].eq(platform_filter)].copy()
    if market_filter != "全部" and not filtered.empty:
        filtered = filtered[filtered["main_markets"].fillna("").str.contains(market_filter, regex=False)].copy()
    if style_filter != "全部" and not filtered.empty:
        filtered = filtered[filtered["main_styles"].fillna("").str.contains(style_filter, regex=False)].copy()
    if mute_filter == "否" and not filtered.empty:
        filtered = filtered[~filtered["mute"].fillna(False).astype(bool)].copy()
    elif mute_filter == "是" and not filtered.empty:
        filtered = filtered[filtered["mute"].fillna(False).astype(bool)].copy()
    if active_filter == "是" and not filtered.empty:
        filtered = filtered[filtered["active"].fillna(True).astype(bool)].copy()
    elif active_filter == "否" and not filtered.empty:
        filtered = filtered[~filtered["active"].fillna(True).astype(bool)].copy()

    tier_names = sources["global_tier"].fillna("").map(source_rating_service.tier_name) if not sources.empty else pd.Series(dtype=str)
    metrics = st.columns(6)
    for index, tier_name in enumerate(source_rating_service.TIER_NAMES):
        metrics[index].metric(f"{tier_name}人数", int(tier_names.eq(tier_name).sum()))
    muted_count = int(sources["mute"].fillna(False).astype(bool).sum()) if not sources.empty else 0
    metrics[5].metric("静音人数", muted_count)

    st.dataframe(_display_sources(filtered), width="stretch", hide_index=True)
    st.caption("默认最多显示 500 条；本页不自动同步雪球作者，需要时请打开「雪球作者同步」tab 手动执行。")

with tabs[1]:
    st.subheader("新增 / 编辑人物")
    people = sources
    rows = people.to_dict(orient="records") if not people.empty else []
    ids = [_text(row.get("source_id") or row.get("person_id")) for row in rows]
    lookup = {source_id: row for source_id, row in zip(ids, rows)}

    selected_id = st.selectbox(
        "选择编辑对象",
        [""] + ids,
        format_func=lambda source_id: "新增人物" if not source_id else " | ".join(
            part
            for part in [
                _text(lookup.get(source_id, {}).get("source_name")),
                _text(lookup.get(source_id, {}).get("platform")),
                source_rating_service.tier_name(lookup.get(source_id, {}).get("global_tier")),
            ]
            if part
        ),
    )
    selected = source_rating_service.get_information_source(con, selected_id) if selected_id else {}
    selected_name = _text(selected.get("source_name"))

    with st.form("source_rating_light_form"):
        base_cols = st.columns(4)
        source_name = base_cols[0].text_input("名称", value=_text(selected.get("source_name")))
        source_type = base_cols[1].selectbox(
            "类型",
            SOURCE_TYPE_OPTIONS,
            index=_option_index(SOURCE_TYPE_OPTIONS, selected.get("source_type"), 1),
            format_func=_source_type_label,
        )
        platform = base_cols[2].selectbox(
            "平台",
            PLATFORM_OPTIONS,
            index=_option_index(PLATFORM_OPTIONS, selected.get("platform") or "雪球", 0),
        )
        handle = base_cols[3].text_input("账号 / handle", value=_text(selected.get("handle")))

        homepage_url = st.text_input("主页 URL", value=_text(selected.get("homepage_url")))
        rating_cols = st.columns(2)
        current_tier = source_rating_service.tier_name(selected.get("global_tier"))
        global_tier = rating_cols[0].selectbox(
            "全局评级",
            source_rating_service.TIER_NAMES,
            index=_option_index(source_rating_service.TIER_NAMES, current_tier, 2),
        )
        rating_cols[1].metric("全局分数", source_rating_service.tier_to_score(global_tier))

        main_markets = st.multiselect(
            "主要市场",
            source_rating_service.MARKET_SCOPE_OPTIONS,
            default=_split_values(selected.get("main_markets"), source_rating_service.MARKET_SCOPE_OPTIONS),
        )
        main_styles = st.multiselect(
            "主要风格",
            source_rating_service.TRADING_STYLE_OPTIONS,
            default=_split_values(selected.get("main_styles"), source_rating_service.TRADING_STYLE_OPTIONS),
        )
        main_topics = st.text_area("主要主题", value=_text(selected.get("main_topics")), height=70)

        note_cols = st.columns(2)
        strengths = note_cols[0].text_area("强项", value=_text(selected.get("strengths")), height=90)
        weaknesses = note_cols[1].text_area("弱项", value=_text(selected.get("weaknesses")), height=90)
        reference_cols = st.columns(2)
        when_to_reference = reference_cols[0].text_area("哪些观点应该参考", value=_text(selected.get("when_to_reference")), height=90)
        when_to_ignore = reference_cols[1].text_area("哪些观点应该过滤", value=_text(selected.get("when_to_ignore")), height=90)
        manual_note = st.text_area("备注 / 案例", value=_text(selected.get("manual_note")), height=110)

        control_cols = st.columns(4)
        premarket_visibility = control_cols[0].selectbox(
            "盘前可见性",
            source_rating_service.VISIBILITY_OPTIONS,
            index=_option_index(source_rating_service.VISIBILITY_OPTIONS, selected.get("premarket_visibility"), 1),
            format_func=_visibility_label,
        )
        attention_policy = control_cols[1].selectbox(
            "关注策略",
            source_rating_service.ATTENTION_POLICY_OPTIONS,
            index=_option_index(source_rating_service.ATTENTION_POLICY_OPTIONS, selected.get("attention_policy"), 1),
            format_func=_attention_policy_label,
        )
        mute = control_cols[2].checkbox("静音", value=_bool_value(selected.get("mute"), False))
        active = control_cols[3].checkbox("参与评级 / 盘前提醒", value=_bool_value(selected.get("active"), True))
        st.caption("取消「参与评级 / 盘前提醒」后，人物资料仍保留，但默认不参与评级筛选和盘前提醒。")

        action_cols = st.columns(2)
        save_clicked = action_cols[0].form_submit_button("保存人物", type="primary")
        disable_clicked = action_cols[1].form_submit_button("停用人物", type="secondary")

    if save_clicked:
        if not _text(source_name):
            st.warning("名称必填。")
        else:
            source_rating_service.upsert_information_source(
                con,
                {
                    "source_id": selected_id,
                    "source_name": source_name,
                    "source_type": source_type,
                    "platform": platform,
                    "handle": handle,
                    "homepage_url": homepage_url,
                    "global_tier": global_tier,
                    "main_markets": ", ".join(main_markets),
                    "main_styles": ", ".join(main_styles),
                    "main_topics": main_topics,
                    "strengths": strengths,
                    "weaknesses": weaknesses,
                    "when_to_reference": when_to_reference,
                    "when_to_ignore": when_to_ignore,
                    "premarket_visibility": premarket_visibility,
                    "attention_policy": attention_policy,
                    "mute": mute,
                    "active": active,
                    "manual_note": manual_note,
                },
            )
            st.success("已保存到 information_sources。")
            st.rerun()

    if disable_clicked:
        if not selected_id:
            st.warning("请先选择已有的人物。")
        else:
            source_rating_service.soft_delete_information_source(con, selected_id)
            st.success("已停用该人物。")
            st.rerun()

    if selected_id:
        with st.expander("删除人物全部信息", expanded=False):
            st.warning("删除后会移除此人物资料，以及本模块里用 source_id / person_id 关联的评级记录。此操作不会删除雪球作者源表、盘前计划或交易数据。")
            st.caption(f"当前选择：{selected_name or selected_id}")
            delete_confirm = st.text_input(
                "输入人物名称确认删除",
                key=f"source_rating_delete_confirm_{selected_id}",
            )
            delete_clicked = st.button(
                "删除人物全部信息",
                type="secondary",
                disabled=delete_confirm.strip() != selected_name,
                key=f"source_rating_delete_{selected_id}",
            )
            if delete_clicked:
                deleted = source_rating_service.hard_delete_information_source(con, selected_id)
                deleted_total = sum(deleted.values())
                st.session_state["source_rating_delete_message"] = (
                    f"已删除「{selected_name or selected_id}」的全部人物评级信息，共 {deleted_total} 条记录。"
                )
                st.rerun()

with tabs[2]:
    st.subheader("雪球作者同步")
    st.caption("仅在点击按钮时同步；不会自动抓取网页，也不会调用 Snowball-Follow-Skill。")
    st.info("同步来源为本地数据库表 snowball_author_sources；如果表不存在，会返回 0。")
    if st.button("同步雪球作者", type="primary"):
        count = source_rating_service.sync_sources_from_snowball_authors(con)
        st.success(f"已同步 {count} 个雪球作者到 information_sources。")
        st.rerun()
