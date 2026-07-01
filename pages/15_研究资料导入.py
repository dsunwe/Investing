import streamlit_bootstrap  # noqa: F401
import streamlit as st
import pandas as pd

from datetime import date
from typing import Any

from trade_review.research import (
    compute_document_hash,
    create_ai_stub_summary,
    ensure_research_schema,
    find_duplicate_documents,
    get_research_document,
    infer_company_from_text,
    list_companies,
    save_research_document,
    save_research_summary,
    sync_companies_from_holdings_and_trades,
)
from trade_review.ui import get_connection, setup_page


SOURCE_TYPE_OPTIONS = ["announcement", "financial_report", "research_report", "news", "rumor", "meeting_note", "snowball", "my_note", "other"]
MATERIALITY_OPTIONS = ["high", "medium", "low", "unknown"]
RELIABILITY_OPTIONS = ["A", "B", "C", "D", "E", "unknown"]
LANGUAGE_OPTIONS = ["zh", "en", "mixed", "unknown"]


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def _company_label(companies_df: pd.DataFrame, company_id: str) -> str:
    row = companies_df[companies_df["company_id"] == company_id]
    if row.empty:
        return company_id
    item = row.iloc[0]
    code = _text(item.get("security_code"))
    name = _text(item.get("company_name") or item.get("short_name"))
    return f"{code} {name}".strip() or company_id


def _metadata(company_id: str) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "doc_date": doc_date,
        "source_type": source_type,
        "source_name": source_name,
        "source_url": source_url,
        "title": title,
        "is_public": is_public,
        "is_rumor": is_rumor,
        "materiality": materiality,
        "reliability_level": reliability_level,
        "language": language,
        "notes": notes,
    }


setup_page("研究资料导入")
con = get_connection()
ensure_research_schema(con)

st.title("研究资料导入")
st.info("已纳入「05_研究中台」主入口。当前详细页面暂时保留用于资料导入。")
st.caption("支持上传 PDF/TXT/MD 或粘贴文本，并按公司自动归档到本地研究资料库。MVP 阶段不调用 AI、不爬网页。")

companies = list_companies(con)
if companies.empty:
    st.info("暂无公司主数据，请先去「公司研究」页面创建公司，或点击「从持仓/交易同步公司」。")
    if st.button("从持仓/交易同步公司", type="primary"):
        try:
            sync_result = sync_companies_from_holdings_and_trades(con)
            st.success(f"同步完成：新增或更新 {int(sync_result)} 家。")
            companies = list_companies(con)
        except Exception as exc:
            st.error(f"同步失败：{exc}")
    if companies.empty:
        st.stop()

company_ids = companies["company_id"].tolist()
if not company_ids:
    st.stop()

selected_from_state = st.session_state.get("company_research_selected_company_id", "")
selected_index = company_ids.index(selected_from_state) if selected_from_state in company_ids else 0
selected_company_id = st.selectbox(
    "公司",
    company_ids,
    index=selected_index,
    format_func=lambda cid: _company_label(companies, cid),
)
st.session_state["company_research_selected_company_id"] = selected_company_id

col1, col2, col3 = st.columns(3)
with col1:
    doc_date = st.date_input("资料日期", value=date.today())
    source_type = st.selectbox("资料类型", SOURCE_TYPE_OPTIONS, index=2)
with col2:
    source_name = st.text_input("来源")
    source_url = st.text_input("来源链接")
with col3:
    title = st.text_input("标题")
    language = st.selectbox("语言", LANGUAGE_OPTIONS)

col1, col2, col3, col4 = st.columns(4)
with col1:
    is_public = st.checkbox("公开资料")
with col2:
    is_rumor = st.checkbox("传闻资料", value=source_type == "rumor")
with col3:
    materiality = st.selectbox("重要性", MATERIALITY_OPTIONS, index=3)
with col4:
    reliability_level = st.selectbox("可信度", RELIABILITY_OPTIONS, index=5)

notes = st.text_area("备注")

if source_type == "rumor" and reliability_level in ["D", "E", "unknown"]:
    st.warning("低可信传闻已允许归档，但不应直接作为交易依据。")

upload_tab, paste_tab, infer_tab = st.tabs(["上传文件", "粘贴文本", "文本识别公司"])

with upload_tab:
    uploaded_file = st.file_uploader("上传 PDF / TXT / MD", type=["pdf", "txt", "md"])
    upload_confirm_duplicate = True
    if uploaded_file is not None:
        upload_hash = compute_document_hash(file_bytes=uploaded_file.getvalue())
        upload_duplicates = find_duplicate_documents(con, upload_hash, selected_company_id)
        if not upload_duplicates.empty:
            st.warning(f"检测到 {len(upload_duplicates)} 条可能重复资料。")
            st.dataframe(
                upload_duplicates[
                    [column for column in ["doc_date", "source_type", "title", "source_name", "local_path"] if column in upload_duplicates.columns]
                ],
                width="stretch",
                hide_index=True,
            )
            upload_confirm_duplicate = st.checkbox("确认重复导入", key="upload_confirm_duplicate")
    if st.button("保存资料", type="primary", key="save_uploaded_research_document"):
        if uploaded_file is None:
            st.warning("请先上传文件。")
        elif not upload_confirm_duplicate:
            st.warning("检测到可能重复资料，请确认后再导入。")
        else:
            try:
                payload = _metadata(selected_company_id)
                payload["upstream_type"] = "upload"
                if not title.strip():
                    payload["title"] = uploaded_file.name.rsplit(".", 1)[0]
                result = save_research_document(
                    con,
                    payload,
                    uploaded_file=uploaded_file,
                )
                document_id = result["document_id"]
                st.session_state["last_research_document_id"] = document_id
                st.success("研究资料已保存。")
                st.write(f"document_id：`{result.get('document_id')}`")
                st.write(f"local_path：`{result.get('local_path') or ''}`")
                st.write(f"content_hash：`{result.get('content_hash') or ''}`")
                st.write(f"duplicate：`{bool(result.get('duplicate') or result.get('is_duplicate'))}`")
            except Exception as exc:
                st.error(f"导入失败：{exc}")

with paste_tab:
    pasted_text = st.text_area("粘贴资料正文", height=300)
    paste_confirm_duplicate = True
    if pasted_text.strip():
        paste_hash = compute_document_hash(raw_text=pasted_text)
        paste_duplicates = find_duplicate_documents(con, paste_hash, selected_company_id)
        if not paste_duplicates.empty:
            st.warning(f"检测到 {len(paste_duplicates)} 条可能重复资料。")
            st.dataframe(
                paste_duplicates[
                    [column for column in ["doc_date", "source_type", "title", "source_name", "local_path"] if column in paste_duplicates.columns]
                ],
                width="stretch",
                hide_index=True,
            )
            paste_confirm_duplicate = st.checkbox("确认重复导入", key="paste_confirm_duplicate")
    if st.button("保存粘贴文本", type="primary"):
        if not pasted_text.strip():
            st.warning("请先粘贴文本。")
        elif not title.strip():
            st.warning("标题必填。")
        elif not paste_confirm_duplicate:
            st.warning("检测到可能重复资料，请确认后再导入。")
        else:
            try:
                payload = _metadata(selected_company_id)
                payload["upstream_type"] = "manual"
                result = save_research_document(
                    con,
                    payload,
                    pasted_text=pasted_text,
                )
                document_id = result["document_id"]
                st.session_state["last_research_document_id"] = document_id
                if result.get("is_duplicate"):
                    st.warning(f"检测到可能重复资料，已有 document_id：{result.get('duplicate_document_id')}")
                st.success("粘贴文本已保存。")
                st.write(f"document_id：`{result.get('document_id')}`")
                st.write(f"local_path：`{result.get('local_path') or ''}`")
                st.write(f"content_hash：`{result.get('content_hash') or ''}`")
            except Exception as exc:
                st.error(f"导入失败：{exc}")

with infer_tab:
    st.caption("仅做本地字符串匹配，帮助选择公司；不会自动导入资料。")
    infer_text = st.text_area("粘贴文本以识别可能关联公司", height=260)
    if st.button("识别公司"):
        if not infer_text.strip():
            st.warning("请先粘贴需要识别的文本。")
        else:
            matches = infer_company_from_text(con, infer_text)
            if matches.empty:
                st.info("未识别到已维护公司。")
            else:
                st.dataframe(matches, width="stretch", hide_index=True)

last_document_id = st.session_state.get("last_research_document_id")
if last_document_id:
    document = get_research_document(con, last_document_id)
    if document:
        st.subheader("导入结果")
        st.write(f"document_id：`{document.get('document_id')}`")
        st.write(f"local_path：`{document.get('local_path') or ''}`")
        st.write(f"content_hash：`{document.get('content_hash') or ''}`")
        st.write(f"text_hash：`{document.get('text_hash') or ''}`")
        if st.button("生成 AI Stub 摘要"):
            try:
                summary = create_ai_stub_summary(document)
                summary_id = save_research_summary(con, summary)
                st.success(f"AI Stub 摘要已生成：{summary_id}")
            except Exception as exc:
                st.error(f"生成失败：{exc}")
