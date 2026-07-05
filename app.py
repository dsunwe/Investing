import streamlit_bootstrap  # noqa: F401

import streamlit as st


pages = [
    st.Page("pages/00_总览Dashboard.py", title="00 总览 Dashboard", default=True),
    st.Page("pages/01_数据中心.py", title="01 数据中心"),
    st.Page("pages/02_盘前计划.py", title="02 盘前计划"),
    st.Page("pages/03_交易工作台.py", title="03 交易工作台"),
    st.Page("pages/04_风控后台.py", title="04 风控后台"),
    st.Page("pages/05_研究中台.py", title="05 研究中台"),
    st.Page("pages/06_报告中心.py", title="06 报告中心"),
    st.Page("pages/08_系统设置.py", title="08 系统设置"),
    st.Page("pages/09_情绪周期面板.py", title="09 情绪周期面板"),
    st.Page("pages/10_信息与人物评级.py", title="10信息与人物评级"),
]

navigation = st.navigation(pages)
navigation.run()
