import streamlit_bootstrap  # noqa: F401

import streamlit as st


pages = [
    st.Page("pages/00_总览Dashboard.py", title="00 总览 Dashboard", default=True),
    st.Page("pages/01_数据中心.py", title="01 数据中心"),
    st.Page("pages/02_盘前计划.py", title="02 盘前计划"),
    st.Page("pages/03_交易工作台.py", title="03 交易工作台"),
    st.Page("pages/04_组合与风控.py", title="04 组合与风控"),
    st.Page("pages/05_研究中台.py", title="05 研究中台"),
    st.Page("pages/06_报告中心.py", title="06 报告中心"),
    st.Page("pages/07_实验室.py", title="07 实验室"),
    st.Page("pages/08_系统设置.py", title="08 系统设置"),
]

navigation = st.navigation(pages)
navigation.run()
