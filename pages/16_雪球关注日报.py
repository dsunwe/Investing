import streamlit_bootstrap  # noqa: F401
import streamlit as st
import pandas as pd

from datetime import date
from pathlib import Path
from typing import Any

from trade_review.snowball_digest import (
    ITEM_TYPE_OPTIONS,
    ACTION_SUGGESTION_OPTIONS,
    empty_digest_items_df,
    ensure_snowball_schema,
    export_snowball_digest_items_csv,
    generate_snowball_digest_markdown,
    get_snowball_digest,
    get_snowball_digest_root,
    get_snowball_output_dirs,
    list_author_sources,
    list_snowball_author_sources,
    list_snowball_digest_items,
    list_snowball_digests,
    list_snowball_result_files,
    load_snowball_config,
    load_snowball_state,
    MATERIALITY_OPTIONS,
    parse_snowball_digest_markdown,
    read_snowball_result_file,
    save_digest_items,
    save_snowball_digest,
    RELIABILITY_OPTIONS,
    SENTIMENT_OPTIONS,
    sync_author_sources_from_config,
)
from trade_review.ui import get_connection, setup_page


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _display_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return df[[column for column in columns if column in df.columns]].copy()


def _editor_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    editor_df = df.copy()
    for column in columns:
        if column not in editor_df.columns:
            editor_df[column] = ""
    return editor_df[columns].copy()


def _digest_label(digest_lookup: dict[str, dict[str, Any]], digest_id: str) -> str:
    row = digest_lookup.get(digest_id, {})
    digest_date = _text(row.get("digest_date"))[:10]
    title = _text(row.get("title")) or digest_id
    return " | ".join(part for part in [digest_date, title] if part)


def _decode_uploaded_text(uploaded_file) -> str:
    if uploaded_file is None:
        return ""
    return uploaded_file.getvalue().decode("utf-8", errors="replace")


AUTHOR_LIST_COLUMNS = ["author_name", "author_slug", "homepage_url", "tag", "active", "updated_at"]
DIGEST_ITEM_EDITOR_COLUMNS = [
    "author_name",
    "author_slug",
    "item_title",
    "summary",
    "raw_text",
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


def _yes_no(value: Any) -> str:
    return "是" if bool(value) else "否"


def _delivery_method(config_info: dict[str, Any]) -> str:
    delivery = config_info.get("delivery")
    if isinstance(delivery, dict):
        return _text(delivery.get("method"))
    return _text(delivery)


setup_page("雪球关注日报")
con = get_connection()
ensure_snowball_schema(con)

st.title("雪球关注日报")
st.info("已纳入「05_研究中台」主入口。当前详细页面暂时保留用于雪球日报导入和标注。")
st.caption("将 Snowball-Follow-Skill 生成的雪球日报导入本地 Dashboard，作为公司研究、传闻池和盘前计划的信息源。MVP 阶段不自动抓取，不修改正式 state.json。")

config_info = load_snowball_config()
state_info = load_snowball_state()
author_sources = list_snowball_author_sources(con)
top_col1, top_col2, top_col3 = st.columns([1.4, 1.4, 1])
top_col1.metric("config.json", "已找到" if config_info["exists"] else "未找到")
top_col2.metric("state.json", "已找到" if state_info["exists"] else "未找到")
with top_col3:
    if st.button("同步作者配置", type="primary", key="snowball_sync_authors_top"):
        try:
            synced_sources = sync_author_sources_from_config(con, config_info)
            author_sources = list_snowball_author_sources(con)
            st.success(f"已同步 {len(synced_sources)} 位 active 作者。")
        except Exception as exc:
            st.error(f"同步失败：{exc}")

if not config_info["exists"]:
    st.warning("未找到 ~/.snowball-follow/config.json。可以先配置 snowball-follow skill，或直接在「导入日报」粘贴 Markdown。")
elif config_info.get("error"):
    st.error(f"config.json 读取失败：{config_info['error']}")

if not state_info["exists"]:
    st.info("未找到 ~/.snowball-follow/state.json。本页仍可导入手工 Markdown。")
elif state_info.get("error"):
    st.error(f"state.json 读取失败：{state_info['error']}")

if not author_sources.empty:
    st.dataframe(_display_columns(author_sources, AUTHOR_LIST_COLUMNS), width="stretch", hide_index=True)
else:
    st.info("暂无已同步作者。")

config_tab, import_tab, items_tab, history_tab, export_tab = st.tabs(["配置状态", "导入日报", "日报拆分与标注", "历史日报", "导出与后续联动"])

with config_tab:
    st.subheader("配置状态")
    st.info("本页面不会修改 ~/.snowball-follow/state.json。")
    st.caption("如果要生成新日报，请在 Codex 里输入「生成雪球日报」，然后把输出粘贴到本页面。")

    config_status = pd.DataFrame(
        [
            {"字段": "config 是否存在", "值": _yes_no(config_info.get("exists"))},
            {"字段": "config path", "值": _text(config_info.get("path"))},
            {"字段": "language", "值": _text(config_info.get("language")) or "-"},
            {"字段": "timezone", "值": _text(config_info.get("timezone")) or "-"},
            {"字段": "delivery.method", "值": _delivery_method(config_info) or "-"},
            {"字段": "lookbackHours", "值": _text(config_info.get("lookbackHours")) or "-"},
            {"字段": "maxPostsPerAuthor", "值": _text(config_info.get("maxPostsPerAuthor")) or "-"},
            {"字段": "sources 数量", "值": str(len(config_info.get("sources") or []))},
        ]
    )
    state_status = pd.DataFrame(
        [
            {"字段": "state 是否存在", "值": _yes_no(state_info.get("exists"))},
            {"字段": "state path", "值": _text(state_info.get("path"))},
            {"字段": "state.lastRun", "值": _text(state_info.get("lastRun")) or "-"},
            {"字段": "state.seen_count", "值": str(state_info.get("seen_count", 0))},
        ]
    )
    col1, col2 = st.columns(2)
    with col1:
        st.caption("config.json")
        st.dataframe(config_status, width="stretch", hide_index=True)
    with col2:
        st.caption("state.json")
        st.dataframe(state_status, width="stretch", hide_index=True)

    if config_info.get("error"):
        st.error(f"配置读取失败：{config_info['error']}")
    if state_info.get("error"):
        st.error(f"状态读取失败：{state_info['error']}")

    if st.button("同步作者配置", type="primary", key="snowball_sync_authors_config_tab"):
        try:
            fresh_config = load_snowball_config()
            synced_sources = sync_author_sources_from_config(con, fresh_config)
            author_sources = list_snowball_author_sources(con)
            st.success(f"已同步 {len(synced_sources)} 位 active 作者。")
        except Exception as exc:
            st.error(f"同步失败：{exc}")

    st.subheader("作者列表")
    if author_sources.empty:
        st.info("暂无已同步作者。")
    else:
        st.dataframe(_display_columns(author_sources, AUTHOR_LIST_COLUMNS), width="stretch", hide_index=True)

    with st.expander("config.json 原文", expanded=False):
        if config_info.get("data"):
            st.json(config_info.get("data"))
        else:
            st.info("暂无 config.json 内容。")

    with st.expander("state.json 原文", expanded=False):
        if state_info.get("data"):
            st.json(state_info.get("data"))
        else:
            st.info("暂无 state.json 内容。")

    st.subheader("本地运行结果文件")
    st.caption("读取范围包括 ~/.snowball-follow 下的结果文件，以及 /tmp/snowball-digest-*.md 这类 Snowball 临时日报文件。")
    with st.expander("结果搜索目录", expanded=False):
        for output_dir in get_snowball_output_dirs():
            st.write(f"`{output_dir}`")
    result_files = list_snowball_result_files()
    if result_files.empty:
        st.info("当前没有可读取的 Snowball 本地运行结果文件。也可以在「导入日报」直接粘贴 Markdown。")
    else:
        st.dataframe(result_files, width="stretch", hide_index=True)
        result_lookup = {row["path"]: row for row in result_files.to_dict(orient="records")}
        selected_result_path = st.selectbox(
            "选择运行结果文件",
            result_files["path"].tolist(),
            format_func=lambda path: (
                f"{result_lookup.get(path, {}).get('file_name', path)}"
                f" · {result_lookup.get(path, {}).get('source_location', '')}"
            ),
        )
        preview = read_snowball_result_file(selected_result_path, max_chars=4000)
        st.text_area("文件预览", value=preview, height=260, disabled=True)
        if st.button("载入到导入页"):
            st.session_state["snowball_digest_markdown_input"] = read_snowball_result_file(selected_result_path)
            st.success("已载入到「导入日报」文本框。")

with import_tab:
    st.subheader("导入 Snowball Markdown")
    st.write(f"保存根目录：`{get_snowball_digest_root()}`")
    st.caption("保存后会归档到 data/research/snowball/YYYY/MM/YYYY-MM-DD_snowball_digest.md。")
    digest_date = st.date_input("日报日期", value=date.today(), key="snowball_digest_date")
    title = st.text_input("标题", value=f"{digest_date} 雪球关注日报", key="snowball_digest_title")
    source = st.selectbox(
        "来源",
        ["snowball-follow-skill", "manual", "upload"],
        key="snowball_digest_source",
    )
    notes = st.text_area("备注", value="", key="snowball_digest_notes")

    st.caption("粘贴区有内容时优先使用粘贴内容；否则读取上传文件。")
    pasted_markdown = st.text_area(
        "粘贴 Snowball-Follow-Skill 生成的 Markdown",
        key="snowball_digest_markdown_input",
        height=360,
        placeholder="# 雪球投资日报\n\n粘贴 snowball-follow skill 输出的 Markdown...",
    )
    uploaded_file = st.file_uploader("上传 Markdown / TXT", type=["md", "txt"])
    uploaded_markdown = _decode_uploaded_text(uploaded_file)
    if uploaded_markdown and not _text(pasted_markdown):
        st.text_area("上传文件预览", value=uploaded_markdown[:8000], height=240, disabled=True)

    markdown = pasted_markdown if _text(pasted_markdown) else uploaded_markdown
    if st.button("保存日报", type="primary"):
        try:
            digest_id = save_snowball_digest(
                con,
                markdown=markdown,
                digest_date=digest_date,
                title=title,
                source=source,
                notes=notes,
            )
            digest = get_snowball_digest(con, digest_id) or {}
            st.session_state["latest_snowball_digest_id"] = digest_id
            st.session_state["snowball_selected_digest_id"] = digest_id
            st.success(f"雪球日报已保存：digest_id={digest_id}，local_path={digest.get('local_path') or ''}")
        except Exception as exc:
            st.error(f"保存失败：{exc}")

with items_tab:
    st.subheader("日报拆分与标注")
    digests = list_snowball_digests(con)
    if digests.empty:
        st.info("请先保存一份雪球日报。")
    else:
        digest_lookup = {row["digest_id"]: row for row in digests.to_dict(orient="records")}
        digest_ids = digests["digest_id"].tolist()
        selected_from_state = (
            st.session_state.get("latest_snowball_digest_id")
            or st.session_state.get("snowball_selected_digest_id", "")
        )
        selected_index = digest_ids.index(selected_from_state) if selected_from_state in digest_ids else 0
        selected_digest_id = st.selectbox(
            "选择 digest",
            digest_ids,
            index=selected_index,
            format_func=lambda digest_id: _digest_label(digest_lookup, digest_id),
            key="snowball_items_digest",
        )
        st.session_state["snowball_selected_digest_id"] = selected_digest_id
        digest = get_snowball_digest(con, selected_digest_id) or {}
        with st.expander("日报 Markdown 原文", expanded=False):
            st.markdown(_text(digest.get("markdown")) or "暂无 Markdown。")

        auto_key = f"snowball_auto_items_{selected_digest_id}"
        if st.button("自动拆分条目"):
            author_sources = list_author_sources(con, active_only=True)
            generated_items = parse_snowball_digest_markdown(_text(digest.get("markdown")), author_sources)
            if generated_items.empty:
                st.warning("未能拆分出有效条目，可以手工录入。")
            else:
                st.session_state[auto_key] = _editor_columns(generated_items, DIGEST_ITEM_EDITOR_COLUMNS)
                st.success(f"已生成 {len(generated_items)} 条待确认条目。")

        existing_items = list_snowball_digest_items(con, selected_digest_id)
        if auto_key in st.session_state:
            editor_df = _editor_columns(st.session_state[auto_key], DIGEST_ITEM_EDITOR_COLUMNS)
        elif not existing_items.empty:
            editor_df = _editor_columns(existing_items, DIGEST_ITEM_EDITOR_COLUMNS)
        else:
            editor_df = _editor_columns(empty_digest_items_df(), DIGEST_ITEM_EDITOR_COLUMNS)
        edited_items = st.data_editor(
            editor_df,
            width="stretch",
            hide_index=True,
            num_rows="dynamic",
            column_config={
                "item_type": st.column_config.SelectboxColumn("item_type", options=ITEM_TYPE_OPTIONS),
                "sentiment": st.column_config.SelectboxColumn("sentiment", options=SENTIMENT_OPTIONS),
                "reliability_level": st.column_config.SelectboxColumn("reliability_level", options=RELIABILITY_OPTIONS),
                "materiality": st.column_config.SelectboxColumn("materiality", options=MATERIALITY_OPTIONS),
                "is_rumor": st.column_config.CheckboxColumn("is_rumor"),
                "selected_for_research": st.column_config.CheckboxColumn("selected_for_research"),
                "selected_for_premarket": st.column_config.CheckboxColumn("selected_for_premarket"),
                "action_suggestion": st.column_config.SelectboxColumn("action_suggestion", options=ACTION_SUGGESTION_OPTIONS),
            },
            key=f"snowball_items_editor_{selected_digest_id}",
        )
        risky_rumor_mask = (
            edited_items["is_rumor"].fillna(False).astype(bool)
            & edited_items["reliability_level"].fillna("unknown").astype(str).isin(["D", "E", "unknown"])
        )
        risky_premarket_mask = (
            risky_rumor_mask
            & edited_items["selected_for_premarket"].fillna(False).astype(bool)
        )
        if risky_rumor_mask.any():
            st.warning("未验证传闻只进入观察和核验，不应直接作为交易依据。")
        if risky_premarket_mask.any():
            st.warning("低可信传闻不建议进入盘前候选交易。")

        if st.button("保存条目", type="primary"):
            try:
                count = save_digest_items(con, selected_digest_id, edited_items)
                st.session_state.pop(auto_key, None)
                st.success(f"已保存 {count} 条日报条目。")
                st.rerun()
            except Exception as exc:
                st.error(f"保存条目失败：{exc}")

        st.caption("后续阶段可用 AI 对 Markdown 做结构化拆分，并联动 research_documents、company_rumors、investment_theses；MVP 只做人工录入。")

with history_tab:
    st.subheader("历史雪球日报")
    digests = list_snowball_digests(con)
    if digests.empty:
        st.info("暂无雪球日报。")
    else:
        st.dataframe(
            _display_columns(
                digests,
                ["digest_date", "title", "source", "item_count", "processing_status", "imported_at", "local_path", "notes"],
            ),
            width="stretch",
            hide_index=True,
        )
        digest_lookup = {row["digest_id"]: row for row in digests.to_dict(orient="records")}
        selected_digest_id = st.selectbox(
            "查看日报",
            digests["digest_id"].tolist(),
            format_func=lambda digest_id: _digest_label(digest_lookup, digest_id),
            key="snowball_history_digest",
        )
        digest = get_snowball_digest(con, selected_digest_id) or {}
        st.write(f"local_path：`{digest.get('local_path') or ''}`")
        with st.expander("原始 Markdown", expanded=False):
            st.markdown(_text(digest.get("markdown")) or "暂无 Markdown。")
        st.caption("删除日报：MVP 暂不实现。")
        st.subheader("已拆分 items")
        items = list_snowball_digest_items(con, selected_digest_id)
        if items.empty:
            st.info("该日报暂无手工拆分条目。")
        else:
            st.dataframe(items, width="stretch", hide_index=True)

with export_tab:
    st.subheader("导出与后续联动")
    digests = list_snowball_digests(con)
    if digests.empty:
        st.info("暂无可导出的雪球日报。")
    else:
        digest_lookup = {row["digest_id"]: row for row in digests.to_dict(orient="records")}
        selected_digest_id = st.selectbox(
            "选择日报",
            digests["digest_id"].tolist(),
            format_func=lambda digest_id: _digest_label(digest_lookup, digest_id),
            key="snowball_export_digest",
        )
        digest = get_snowball_digest(con, selected_digest_id) or {}

        markdown_state_key = f"snowball_export_markdown_{selected_digest_id}"
        if st.button("生成整理版 Markdown"):
            try:
                st.session_state[markdown_state_key] = generate_snowball_digest_markdown(con, selected_digest_id)
                st.success("整理版 Markdown 已生成。")
            except Exception as exc:
                st.error(f"生成失败：{exc}")

        export_markdown = st.session_state.get(markdown_state_key, "")
        if export_markdown:
            st.markdown(export_markdown)
            st.download_button(
                "下载整理版 Markdown",
                data=export_markdown,
                file_name=f"{_text(digest.get('digest_date'))[:10] or 'snowball'}_snowball_digest_archive.md",
                mime="text/markdown",
            )
        else:
            st.info("点击「生成整理版 Markdown」后可预览并下载。")

        csv_state_key = f"snowball_export_csv_path_{selected_digest_id}"
        if st.button("导出条目 CSV"):
            try:
                csv_path = export_snowball_digest_items_csv(con, selected_digest_id)
                st.session_state[csv_state_key] = str(csv_path)
                st.success(f"已导出：{csv_path}")
            except Exception as exc:
                st.error(f"CSV 导出失败：{exc}")
        csv_path_text = st.session_state.get(csv_state_key, "")
        if csv_path_text:
            csv_path = Path(csv_path_text)
            try:
                csv_data = csv_path.read_bytes()
                st.download_button(
                    "下载条目 CSV",
                    data=csv_data,
                    file_name=csv_path.name,
                    mime="text/csv",
                )
            except Exception as exc:
                st.error(f"读取 CSV 失败：{exc}")

        items = list_snowball_digest_items(con, selected_digest_id)
        linked_items = items[
            (items["selected_for_research"].fillna(False).astype(bool))
            | (items["selected_for_premarket"].fillna(False).astype(bool))
            | (items["is_rumor"].fillna(False).astype(bool))
        ] if not items.empty else pd.DataFrame()
        st.markdown(
            """
后续联动说明：
- `selected_for_research=True` 的条目，后续可推送到公司研究模块。
- `is_rumor=True` 的条目，后续可进入传闻池。
- `selected_for_premarket=True` 的条目，后续可作为盘前计划观察项，但不直接生成交易。
- 当前 MVP 不自动创建交易候选，不自动修改盘前计划。
            """
        )
        if linked_items.empty:
            st.info("暂无可用于后续联动观察的条目。")
        else:
            st.dataframe(linked_items, width="stretch", hide_index=True)
