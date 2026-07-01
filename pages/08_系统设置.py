import streamlit_bootstrap  # noqa: F401

import re
from pathlib import Path

import pandas as pd
import streamlit as st

from trade_review.config import DATA_DIR, DEFAULT_DB_PATH
from trade_review.db import init_schema, list_tables, quote_identifier
from trade_review.maintenance import backup_database, export_all_tables_csv
from trade_review.nav import rebuild_daily_nav
from trade_review.portable import create_migration_bundle, export_runtime_manifest
from trade_review.sample_data import reset_database, seed_sample_data
from trade_review.ui import get_connection, setup_page


setup_page("系统设置")
con = get_connection()

st.title("系统设置")
st.caption("数据库备份、示例数据、表状态和维护操作。危险操作会先自动备份，并需要二次确认。")
manifest = export_runtime_manifest(con)
info_cols = st.columns(3)
info_cols[0].metric("Git commit", manifest.get("git_commit") or "-")
info_cols[1].write(f"DB path：`{DEFAULT_DB_PATH}`")
info_cols[2].write(f"DATA_DIR：`{DATA_DIR}`")

SAFE_TABLE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _safe_table_names() -> list[str]:
    try:
        tables = list_tables(con)
    except Exception:
        return []
    names = tables["name"].tolist() if "name" in tables.columns else tables.iloc[:, 0].tolist()
    return [str(name) for name in names if SAFE_TABLE_RE.match(str(name))]


def _checkpoint_and_backup():
    con.execute("CHECKPOINT")
    return backup_database()


col1, col2, col3 = st.columns(3)
with col1:
    if st.button("加载示例数据", type="primary"):
        try:
            created = seed_sample_data(con, force=False)
            st.success("示例数据已加载。" if created else "数据库已有数据，未重复加载。")
        except Exception as exc:
            st.error(f"加载失败：{exc}")
with col2:
    if st.button("备份数据库"):
        try:
            path = _checkpoint_and_backup()
            st.success(f"数据库已备份：{path}")
        except Exception as exc:
            st.error(f"备份失败：{exc}")
with col3:
    if st.button("重算净值"):
        try:
            nav_df = rebuild_daily_nav(con)
            st.success(f"已生成 {len(nav_df)} 条净值记录。")
        except Exception as exc:
            st.error(f"重算失败：{exc}")

st.subheader("表状态")
rows = []
for table in _safe_table_names():
    try:
        count = con.execute(f"SELECT COUNT(*) FROM {quote_identifier(table)}").fetchone()[0]
        rows.append({"table": table, "rows": int(count)})
    except Exception as exc:
        rows.append({"table": table, "rows": f"读取失败：{exc}"})
if rows:
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
else:
    st.info("暂无可读取的表状态。")

st.subheader("危险操作")
if st.button("导出所有表 CSV"):
    try:
        con.execute("CHECKPOINT")
        path = export_all_tables_csv(con)
        st.success(f"所有表已导出到：{path}")
    except Exception as exc:
        st.error(f"导出失败：{exc}")

st.subheader("跨机器迁移")
st.caption("迁移包只包含 checkpoint 后的 DuckDB 副本、manifest、table counts、requirements 和示例配置；不会自动提交到 GitHub。")
if st.button("生成迁移包", type="secondary"):
    try:
        bundle_path = create_migration_bundle(con)
        st.session_state["latest_migration_bundle_path"] = str(bundle_path)
        st.success(f"迁移包已生成：{bundle_path}")
    except Exception as exc:
        st.error(f"迁移包生成失败：{exc}")

bundle_path_value = st.session_state.get("latest_migration_bundle_path")
if bundle_path_value:
    bundle_path = Path(bundle_path_value)
    if bundle_path.exists():
        st.download_button(
            "下载迁移包",
            bundle_path.read_bytes(),
            file_name=bundle_path.name,
            mime="application/zip",
        )
    else:
        st.warning("上次生成的迁移包文件已不存在，请重新生成。")

demo_confirm = st.text_input("输入 DEMO 确认重建示例数据", key="settings_demo_confirm")
demo_checkbox = st.checkbox("我确认重建示例数据，并同意操作前自动备份数据库。", key="settings_demo_checkbox")
if st.button("重建示例数据", disabled=demo_confirm != "DEMO" or not demo_checkbox):
    try:
        backup_path = _checkpoint_and_backup()
        seed_sample_data(con, force=True)
        st.success(f"示例数据已重建，原数据库已备份到：{backup_path}")
    except Exception as exc:
        st.error(f"重建失败：{exc}")

migration_confirm = st.text_input("输入 MIGRATE 确认运行 Schema Migration", key="settings_migration_confirm")
migration_checkbox = st.checkbox("我确认运行 schema migration，并同意操作前自动备份数据库。", key="settings_migration_checkbox")
if st.button("备份并运行 Schema Migration", disabled=migration_confirm != "MIGRATE" or not migration_checkbox):
    try:
        backup_path = _checkpoint_and_backup()
        init_schema(con)
        st.success(f"Schema migration 已完成，原数据库已备份到：{backup_path}")
    except Exception as exc:
        st.error(f"Schema migration 失败：{exc}")

clear_confirm = st.text_input("输入 CLEAR 确认清空本地数据库", key="settings_clear_confirm")
clear_checkbox = st.checkbox("我确认清空数据库，并同意操作前自动备份数据库。", key="settings_clear_checkbox")
if st.button("清空数据库", disabled=clear_confirm != "CLEAR" or not clear_checkbox):
    try:
        backup_path = _checkpoint_and_backup()
        reset_database(con)
        st.success(f"数据库已清空，已自动备份到：{backup_path}")
    except Exception as exc:
        st.error(f"清空失败：{exc}")
