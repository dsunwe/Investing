import streamlit_bootstrap  # noqa: F401

from datetime import date

import streamlit as st

from trade_review.reports import export_report, generate_report_markdown
from trade_review.ui import get_connection, setup_page


setup_page("报告中心")
con = get_connection()

st.title("报告中心")
st.caption("集中生成日报、周报、月报，并预留盘前计划报告和公司研究报告入口。")

tabs = st.tabs(["日报周报月报", "盘前计划报告", "研究报告"])

with tabs[0]:
    col1, col2, col3 = st.columns(3)
    with col1:
        period = st.selectbox("周期", ["日报", "周报", "月报"])
    with col2:
        anchor = st.date_input("锚定日期", value=date.today())
    with col3:
        export_fmt = st.selectbox("导出格式", ["Markdown", "HTML", "CSV"])

    try:
        markdown = generate_report_markdown(con, period, anchor)
        st.markdown(markdown)
    except Exception as exc:
        markdown = ""
        st.info(f"当前暂无可生成报告的数据：{exc}")

    if st.button("导出报告", type="primary", disabled=not bool(markdown)):
        try:
            path = export_report(con, period, export_fmt, anchor)
            st.success(f"已导出：{path}")
            data = path.read_bytes()
            mime = "text/markdown" if export_fmt == "Markdown" else "text/html" if export_fmt == "HTML" else "text/csv"
            st.download_button("下载", data, file_name=path.name, mime=mime)
        except Exception as exc:
            st.error(f"导出失败：{exc}")

with tabs[1]:
    st.info("盘前计划报告已在「02_盘前计划」中生成和下载。本中心后续会聚合历史盘前计划报告。")

with tabs[2]:
    st.info("公司研究报告已在「14_公司研究」中生成和下载。本中心后续会聚合研究报告历史。")
