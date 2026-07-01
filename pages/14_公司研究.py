import streamlit_bootstrap  # noqa: F401
import streamlit as st
import pandas as pd

from datetime import date, datetime
from typing import Any

from trade_review.research import (
    create_ai_stub_summary,
    create_or_update_company,
    ensure_research_schema,
    export_company_research_markdown,
    generate_company_research_markdown,
    get_company,
    get_latest_investment_thesis,
    get_research_document,
    list_investment_theses,
    list_companies,
    list_company_aliases,
    list_research_documents,
    list_research_summaries,
    save_company_alias,
    save_investment_thesis,
    save_research_summary,
    sync_companies_from_holdings_and_trades,
)
from trade_review.ui import get_connection, setup_page


WATCH_STATUS_OPTIONS = ["持仓", "重点观察", "普通观察", "已剔除"]
RESEARCH_STATUS_OPTIONS = ["未研究", "初步研究", "深度研究", "暂停跟踪"]
ALIAS_TYPE_OPTIONS = ["official", "short_name", "ticker", "nickname", "product", "brand", "snowball", "other"]
SOURCE_TYPE_OPTIONS = ["announcement", "financial_report", "research_report", "news", "rumor", "meeting_note", "snowball", "my_note", "other"]
SENTIMENT_OPTIONS = ["positive", "negative", "neutral", "mixed", "uncertain"]
RATING_OPTIONS = ["strong_buy", "buy", "watch", "neutral", "avoid", "sell"]
TIME_HORIZON_OPTIONS = ["短线", "波段", "中线", "长线"]


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _select_index(options: list[str], value: Any, default: int = 0) -> int:
    text = _text(value)
    return options.index(text) if text in options else default


def _date_text(value: Any) -> str:
    if value is None:
        return "-"
    try:
        if pd.isna(value):
            return "-"
    except (TypeError, ValueError):
        pass
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = _text(value)
    return text[:10] if text else "-"


def _company_label(companies_df: pd.DataFrame, company_id: str) -> str:
    if not company_id:
        return "新建公司"
    row = companies_df[companies_df["company_id"] == company_id]
    if row.empty:
        return company_id
    item = row.iloc[0]
    code = _text(item.get("security_code"))
    name = _text(item.get("company_name") or item.get("short_name"))
    watch_status = _text(item.get("watch_status"))
    return " ".join(part for part in [code, name, watch_status] if part) or company_id


def _document_label(doc_lookup: dict[str, dict[str, Any]], document_id: str) -> str:
    row = doc_lookup.get(document_id, {})
    parts = [
        _date_text(row.get("doc_date")),
        _text(row.get("source_type")),
        _text(row.get("title")) or document_id,
    ]
    return " | ".join(part for part in parts if part and part != "-")


def _select_company(companies_df: pd.DataFrame, key: str) -> str:
    if companies_df.empty:
        st.info("暂无公司主数据，请先在「公司列表」新增公司。")
        return ""
    company_ids = companies_df["company_id"].tolist()
    selected_from_state = st.session_state.get("company_research_selected_company_id", "")
    selected_index = company_ids.index(selected_from_state) if selected_from_state in company_ids else 0
    selected_company_id = st.selectbox(
        "选择公司",
        company_ids,
        index=selected_index,
        key=key,
        format_func=lambda cid: _company_label(companies_df, cid),
    )
    st.session_state["company_research_selected_company_id"] = selected_company_id
    return selected_company_id


def _show_company_profile(company: dict[str, Any]) -> None:
    profile = pd.DataFrame(
        [
            {"字段": "代码", "值": _text(company.get("security_code"))},
            {"字段": "名称", "值": _text(company.get("company_name"))},
            {"字段": "行业", "值": _text(company.get("industry"))},
            {"字段": "题材", "值": _text(company.get("theme_tags"))},
            {"字段": "观察状态", "值": _text(company.get("watch_status"))},
            {"字段": "研究状态", "值": _text(company.get("research_status"))},
            {"字段": "folder_path", "值": _text(company.get("folder_path"))},
        ]
    )
    st.dataframe(profile, width="stretch", hide_index=True)


def _display_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return df[[column for column in columns if column in df.columns]].copy()


def _summary_for_document(summaries: pd.DataFrame, document_id: str) -> dict[str, Any]:
    if summaries.empty or "document_id" not in summaries.columns:
        return {}
    matched = summaries[summaries["document_id"] == document_id]
    if matched.empty:
        return {}
    return matched.iloc[0].to_dict()


setup_page("公司研究")
con = get_connection()
ensure_research_schema(con)

st.title("公司研究")
st.info("已纳入「05_研究中台」主入口。当前详细页面暂时保留用于公司资料维护。")
st.caption("本模块用于沉淀公司基本面资料、研究摘要和投资假设。MVP 阶段不调用 AI、不爬网页、不自动生成交易。")

companies = list_companies(con)
company_ids = companies["company_id"].tolist() if not companies.empty else []

tabs = st.tabs(["公司列表", "公司档案", "研究资料", "资料摘要", "投资假设", "公司研究报告"])

with tabs[0]:
    st.subheader("公司列表")
    if st.button("从持仓/交易同步公司", type="secondary"):
        try:
            sync_result = sync_companies_from_holdings_and_trades(con)
            companies = list_companies(con)
            company_ids = companies["company_id"].tolist() if not companies.empty else []
            if isinstance(sync_result, dict):
                st.success(
                    f"同步完成：新增或更新 {sync_result.get('synced', sync_result.get('created', 0) + sync_result.get('updated', 0))} 家；"
                    f"候选 {sync_result.get('candidate_count', 0)}，"
                    f"新增 {sync_result.get('created', 0)}，"
                    f"更新 {sync_result.get('updated', 0)}，"
                    f"跳过 {sync_result.get('skipped', 0)}。"
                )
                st.caption(
                    f"来自持仓 {sync_result.get('holding_candidates', 0)} 条，"
                    f"来自交易流水 {sync_result.get('trade_candidates', 0)} 条。"
                )
            else:
                st.success(f"同步完成：新增或更新 {int(sync_result or 0)} 家。")
        except Exception as exc:
            st.error(f"同步失败：{exc}")

    if companies.empty:
        st.info("暂无公司主数据，请先新增一家研究对象。")
    else:
        st.dataframe(
            _display_columns(
                companies,
                [
                    "security_code",
                    "company_name",
                    "short_name",
                    "exchange",
                    "industry",
                    "sector",
                    "theme_tags",
                    "watch_status",
                    "research_status",
                    "folder_path",
                    "updated_at",
                ],
            ),
            width="stretch",
            hide_index=True,
        )

    edit_options = [""] + company_ids
    selected_from_state = st.session_state.get("company_research_selected_company_id", "")
    edit_index = edit_options.index(selected_from_state) if selected_from_state in edit_options else 0
    edit_company_id = st.selectbox(
        "新增 / 编辑公司",
        edit_options,
        index=edit_index,
        format_func=lambda cid: _company_label(companies, cid),
        key="company_list_edit_company",
    )
    edit_company = get_company(con, edit_company_id) if edit_company_id else {}

    with st.form("company_list_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            security_code = st.text_input("证券代码", value=_text(edit_company.get("security_code")))
            company_name = st.text_input("公司名称", value=_text(edit_company.get("company_name")))
        with col2:
            short_name = st.text_input("简称", value=_text(edit_company.get("short_name")))
            exchange = st.text_input("交易所", value=_text(edit_company.get("exchange")))
        with col3:
            industry = st.text_input("行业", value=_text(edit_company.get("industry")))
            sector = st.text_input("板块", value=_text(edit_company.get("sector")))
        theme_tags = st.text_area("主题标签", value=_text(edit_company.get("theme_tags")), height=80)
        watch_status = st.selectbox(
            "关注状态",
            WATCH_STATUS_OPTIONS,
            index=_select_index(WATCH_STATUS_OPTIONS, edit_company.get("watch_status"), 2),
        )
        research_status = st.selectbox(
            "研究状态",
            RESEARCH_STATUS_OPTIONS,
            index=_select_index(RESEARCH_STATUS_OPTIONS, edit_company.get("research_status"), 0),
        )
        save_company = st.form_submit_button("保存公司", type="primary")

    if save_company:
        if not company_name.strip():
            st.warning("公司名称必填。")
        else:
            try:
                company_id = create_or_update_company(
                    con,
                    {
                        "company_id": edit_company_id,
                        "security_code": security_code,
                        "company_name": company_name,
                        "short_name": short_name,
                        "exchange": exchange,
                        "industry": industry,
                        "sector": sector,
                        "theme_tags": theme_tags,
                        "watch_status": watch_status,
                        "research_status": research_status,
                    },
                )
                saved_company = get_company(con, company_id) or {}
                st.session_state["company_research_selected_company_id"] = company_id
                st.success(f"公司已保存：{company_id}")
                st.write(f"folder_path：`{saved_company.get('folder_path') or ''}`")
            except Exception as exc:
                st.error(f"保存失败：{exc}")

    if edit_company:
        st.write(f"folder_path：`{edit_company.get('folder_path') or ''}`")

with tabs[1]:
    st.subheader("公司档案")
    selected_company_id = _select_company(companies, "profile_company")
    if selected_company_id:
        company = get_company(con, selected_company_id) or {}
        _show_company_profile(company)

        st.subheader("别名列表")
        aliases = list_company_aliases(con, selected_company_id)
        if aliases.empty:
            st.info("暂无别名。")
        else:
            st.dataframe(
                _display_columns(aliases, ["alias", "alias_type", "updated_at"]),
                width="stretch",
                hide_index=True,
            )

        with st.form("add_company_alias_form"):
            col1, col2 = st.columns([2, 1])
            with col1:
                alias = st.text_input("新增别名")
            with col2:
                alias_type = st.selectbox("别名类型", ALIAS_TYPE_OPTIONS, index=len(ALIAS_TYPE_OPTIONS) - 1)
            save_alias = st.form_submit_button("保存别名", type="primary")

        if save_alias:
            if not alias.strip():
                st.warning("别名不能为空。")
            else:
                try:
                    save_company_alias(con, selected_company_id, alias, alias_type)
                    st.success("别名已保存。")
                    st.rerun()
                except Exception as exc:
                    st.error(f"保存别名失败：{exc}")

with tabs[2]:
    st.subheader("研究资料")
    selected_company_id = _select_company(companies, "documents_company")
    if selected_company_id:
        col1, col2 = st.columns(2)
        with col1:
            source_filter = st.selectbox("source_type", ["全部"] + SOURCE_TYPE_OPTIONS, key="documents_source_filter")
        with col2:
            rumor_filter = st.selectbox("is_rumor", ["全部", "是", "否"], key="documents_rumor_filter")
        source_type = None if source_filter == "全部" else source_filter
        is_rumor = None if rumor_filter == "全部" else rumor_filter == "是"
        docs = list_research_documents(con, company_id=selected_company_id, source_type=source_type, is_rumor=is_rumor)
        if docs.empty:
            st.info("当前公司暂无研究资料，请到「15_研究资料导入」归档资料。")
        else:
            st.dataframe(
                _display_columns(
                    docs,
                    [
                        "doc_date",
                        "source_type",
                        "title",
                        "source_name",
                        "reliability_level",
                        "materiality",
                        "is_rumor",
                        "processing_status",
                        "local_path",
                        "imported_at",
                    ],
                ),
                width="stretch",
                hide_index=True,
            )

            doc_lookup = {row["document_id"]: row for row in docs.to_dict(orient="records")}
            selected_document_id = st.selectbox(
                "选择 document_id 查看详情",
                docs["document_id"].tolist(),
                format_func=lambda doc_id: _document_label(doc_lookup, doc_id),
                key="documents_selected_document",
            )
            document = get_research_document(con, selected_document_id) or {}

            st.subheader("资料详情")
            detail = pd.DataFrame(
                [
                    {"字段": "document_id", "值": _text(document.get("document_id"))},
                    {"字段": "title", "值": _text(document.get("title"))},
                    {"字段": "doc_date", "值": _date_text(document.get("doc_date"))},
                    {"字段": "source_type", "值": _text(document.get("source_type"))},
                    {"字段": "source_name", "值": _text(document.get("source_name"))},
                    {"字段": "source_url", "值": _text(document.get("source_url"))},
                    {"字段": "upstream_type", "值": _text(document.get("upstream_type"))},
                    {"字段": "upstream_id", "值": _text(document.get("upstream_id"))},
                    {"字段": "local_path", "值": _text(document.get("local_path"))},
                    {"字段": "content_hash", "值": _text(document.get("content_hash"))},
                    {"字段": "notes", "值": _text(document.get("notes"))},
                ]
            )
            st.dataframe(detail, width="stretch", hide_index=True)
            raw_text = _text(document.get("raw_text"))
            if raw_text:
                st.text_area("raw_text 前 3000 字", value=raw_text[:3000], height=320, disabled=True)
            else:
                st.info("该资料暂无可预览 raw_text；PDF 原文件已按 local_path 归档。")

with tabs[3]:
    st.subheader("资料摘要")
    selected_company_id = _select_company(companies, "summaries_company")
    if selected_company_id:
        summaries = list_research_summaries(con, selected_company_id)
        if summaries.empty:
            st.info("当前公司暂无资料摘要。")
        else:
            st.dataframe(
                _display_columns(
                    summaries,
                    [
                        "document_id",
                        "doc_date",
                        "source_type",
                        "title",
                        "one_line_summary",
                        "sentiment",
                        "impact_score",
                        "confidence_score",
                        "thesis_changed",
                        "questions_to_verify",
                        "updated_at",
                    ],
                ),
                width="stretch",
                hide_index=True,
            )

        docs = list_research_documents(con, company_id=selected_company_id)
        if docs.empty:
            st.info("请先在「研究资料导入」页面导入资料，再填写摘要。")
        else:
            doc_lookup = {row["document_id"]: row for row in docs.to_dict(orient="records")}
            selected_document_id = st.selectbox(
                "选择 document_id 填写摘要",
                docs["document_id"].tolist(),
                format_func=lambda doc_id: _document_label(doc_lookup, doc_id),
                key="summary_selected_document",
            )
            document = get_research_document(con, selected_document_id) or {}
            st.subheader("文档详情")
            st.dataframe(
                pd.DataFrame(
                    [
                        {"字段": "document_id", "值": _text(document.get("document_id"))},
                        {"字段": "title", "值": _text(document.get("title"))},
                        {"字段": "doc_date", "值": _date_text(document.get("doc_date"))},
                        {"字段": "source_type", "值": _text(document.get("source_type"))},
                        {"字段": "source_name", "值": _text(document.get("source_name"))},
                        {"字段": "local_path", "值": _text(document.get("local_path"))},
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
            summary = _summary_for_document(summaries, selected_document_id)
            stub_key = f"research_summary_stub_{selected_document_id}"
            if st.button("生成 AI Stub 摘要", key="generate_summary_stub"):
                st.session_state[stub_key] = create_ai_stub_summary(document)
                st.success("AI Stub 摘要已生成，可继续手工编辑后保存。")
            draft_summary = dict(summary)
            draft_summary.update(st.session_state.get(stub_key, {}))

            with st.form("research_summary_form"):
                one_line_summary = st.text_input("one_line_summary", value=_text(draft_summary.get("one_line_summary")))
                key_points = st.text_area("key_points", value=_text(draft_summary.get("key_points")), height=110)
                col1, col2 = st.columns(2)
                with col1:
                    business_impact = st.text_area("business_impact", value=_text(draft_summary.get("business_impact")), height=90)
                    financial_impact = st.text_area("financial_impact", value=_text(draft_summary.get("financial_impact")), height=90)
                    risk_impact = st.text_area("risk_impact", value=_text(draft_summary.get("risk_impact")), height=90)
                with col2:
                    catalyst_impact = st.text_area("catalyst_impact", value=_text(draft_summary.get("catalyst_impact")), height=90)
                    change_summary = st.text_area("change_summary", value=_text(draft_summary.get("change_summary")), height=90)
                    questions_to_verify = st.text_area("questions_to_verify", value=_text(draft_summary.get("questions_to_verify")), height=90)
                col1, col2, col3 = st.columns(3)
                with col1:
                    sentiment = st.selectbox(
                        "sentiment",
                        SENTIMENT_OPTIONS,
                        index=_select_index(SENTIMENT_OPTIONS, draft_summary.get("sentiment"), 4),
                    )
                with col2:
                    impact_score = st.slider("impact_score", -5, 5, int(draft_summary.get("impact_score") or 0))
                with col3:
                    confidence_score = st.slider("confidence_score", 0, 100, int(draft_summary.get("confidence_score") or 50))
                thesis_changed = st.checkbox("thesis_changed", value=bool(draft_summary.get("thesis_changed")))
                save_summary = st.form_submit_button("保存资料摘要", type="primary")

            if save_summary:
                try:
                    save_research_summary(
                        con,
                        {
                            "document_id": selected_document_id,
                            "one_line_summary": one_line_summary,
                            "key_points": key_points,
                            "business_impact": business_impact,
                            "financial_impact": financial_impact,
                            "risk_impact": risk_impact,
                            "catalyst_impact": catalyst_impact,
                            "sentiment": sentiment,
                            "impact_score": impact_score,
                            "confidence_score": confidence_score,
                            "thesis_changed": thesis_changed,
                            "change_summary": change_summary,
                            "questions_to_verify": questions_to_verify,
                            "created_by": "human",
                        },
                    )
                    st.session_state.pop(stub_key, None)
                    st.success("资料摘要已保存。")
                    st.rerun()
                except Exception as exc:
                    st.error(f"保存资料摘要失败：{exc}")

with tabs[4]:
    st.subheader("投资假设")
    selected_company_id = _select_company(companies, "thesis_company")
    if selected_company_id:
        latest_thesis = get_latest_investment_thesis(con, selected_company_id)
        if latest_thesis:
            st.write(f"最新版本：`v{latest_thesis.get('thesis_version')}`")
            st.write(f"日期：`{_date_text(latest_thesis.get('thesis_date'))}`")
            st.write(f"评级：`{_text(latest_thesis.get('rating'))}`")
            st.write(f"信心分：`{_text(latest_thesis.get('conviction_score'))}`")
            st.write(f"周期：`{_text(latest_thesis.get('time_horizon'))}`")
            st.markdown("**bull_case**")
            st.write(_text(latest_thesis.get("bull_case")) or "-")
            st.markdown("**base_case**")
            st.write(_text(latest_thesis.get("base_case")) or "-")
            st.markdown("**bear_case**")
            st.write(_text(latest_thesis.get("bear_case")) or "-")
            st.markdown("**key_assumptions**")
            st.write(_text(latest_thesis.get("key_assumptions")) or "-")
            st.markdown("**key_risks**")
            st.write(_text(latest_thesis.get("key_risks")) or "-")
            st.markdown("**key_catalysts**")
            st.write(_text(latest_thesis.get("key_catalysts")) or "-")
            st.markdown("**valuation_view**")
            st.write(_text(latest_thesis.get("valuation_view")) or "-")
            if _text(latest_thesis.get("change_reason")):
                st.markdown("**change_reason**")
                st.write(_text(latest_thesis.get("change_reason")))
        else:
            st.info("暂无投资假设。")

        thesis_history = list_investment_theses(con, selected_company_id)
        if not thesis_history.empty:
            st.subheader("历史版本")
            st.dataframe(
                _display_columns(
                    thesis_history,
                    [
                        "thesis_version",
                        "thesis_date",
                        "rating",
                        "conviction_score",
                        "time_horizon",
                        "changed_from_previous",
                        "change_reason",
                        "source_document_ids",
                        "created_at",
                    ],
                ),
                width="stretch",
                hide_index=True,
            )

        with st.form("investment_thesis_form"):
            thesis_date = st.date_input("thesis_date", value=date.today())
            bull_case = st.text_area("bull_case", height=90)
            base_case = st.text_area("base_case", height=90)
            bear_case = st.text_area("bear_case", height=90)
            key_assumptions = st.text_area("key_assumptions", height=90)
            key_risks = st.text_area("key_risks", height=90)
            key_catalysts = st.text_area("key_catalysts", height=90)
            valuation_view = st.text_area("valuation_view", height=90)
            col1, col2, col3 = st.columns(3)
            with col1:
                rating = st.selectbox("rating", RATING_OPTIONS, index=2)
            with col2:
                conviction_score = st.slider("conviction_score", 0, 100, 50)
            with col3:
                time_horizon = st.selectbox("time_horizon", TIME_HORIZON_OPTIONS, index=2)
            changed_from_previous = st.checkbox("changed_from_previous")
            change_reason = st.text_area("change_reason", height=80)
            source_document_ids = st.text_input("source_document_ids")
            save_thesis = st.form_submit_button("保存为新版本", type="primary")

        if save_thesis:
            try:
                thesis_id = save_investment_thesis(
                    con,
                    {
                        "company_id": selected_company_id,
                        "thesis_date": thesis_date,
                        "bull_case": bull_case,
                        "base_case": base_case,
                        "bear_case": bear_case,
                        "key_assumptions": key_assumptions,
                        "key_risks": key_risks,
                        "key_catalysts": key_catalysts,
                        "valuation_view": valuation_view,
                        "rating": rating,
                        "conviction_score": conviction_score,
                        "time_horizon": time_horizon,
                        "changed_from_previous": changed_from_previous,
                        "change_reason": change_reason,
                        "source_document_ids": source_document_ids,
                    },
                )
                st.success(f"投资假设新版本已保存：{thesis_id}")
                st.rerun()
            except Exception as exc:
                st.error(f"保存投资假设失败：{exc}")

with tabs[5]:
    st.subheader("公司研究报告")
    selected_company_id = _select_company(companies, "report_company")
    if selected_company_id:
        report_key = f"company_research_markdown_{selected_company_id}"
        col1, col2 = st.columns(2)
        with col1:
            generate_report = st.button("生成报告", type="primary")
        with col2:
            save_report = st.button("保存到公司文件夹")

        if generate_report:
            try:
                st.session_state[report_key] = generate_company_research_markdown(con, selected_company_id)
            except Exception as exc:
                st.error(f"生成公司研究报告失败：{exc}")

        if save_report:
            try:
                export_path = export_company_research_markdown(con, selected_company_id)
                st.success(f"公司研究报告已保存：{export_path}")
                st.session_state[report_key] = export_path.read_text(encoding="utf-8")
            except Exception as exc:
                st.error(f"保存公司研究报告失败：{exc}")

        markdown = st.session_state.get(report_key, "")
        if markdown:
            st.markdown(markdown)
            file_prefix = _company_label(companies, selected_company_id).replace(" ", "_") or "company_research"
            st.download_button(
                "下载 Markdown",
                data=markdown.encode("utf-8"),
                file_name=f"{file_prefix}_research.md",
                mime="text/markdown",
            )
        else:
            st.info("点击「生成报告」预览公司研究 Markdown。")
