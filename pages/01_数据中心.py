import streamlit_bootstrap  # noqa: F401

import uuid

import pandas as pd
import streamlit as st

from trade_review.config import BROKER_DEFAULT, DOCUMENT_TYPES
from trade_review.db import safe_query
from trade_review.importer import (
    import_dataframe,
    load_saved_mapping,
    log_import_error,
    read_clipboard_text,
    read_tabular_file,
    restandardize_batch,
    save_column_mapping,
)
from trade_review.nav import rebuild_daily_nav
from trade_review.reconciliation import cash_reconciliation, position_reconciliation, validation_summary
from trade_review.standardize import STANDARD_FIELDS, apply_mapping, infer_mapping, require_fields, validate_dataframe
from trade_review.ui import get_connection, setup_page


setup_page("数据中心")
con = get_connection()

st.title("数据中心")
st.caption("集中处理数据导入、列名映射、批次追踪、错误行、对账和净值重算。")


def _safe_df(sql: str, params=None) -> pd.DataFrame:
    return safe_query(con, sql, params or [])


def _show_dataframe_or_empty(df: pd.DataFrame, message: str) -> None:
    if df.empty:
        st.info(message)
    else:
        st.dataframe(df, width="stretch", hide_index=True)


tabs = st.tabs(["导入数据", "列名映射", "导入批次", "错误行", "对账", "重算净值"])

with tabs[0]:
    left, right = st.columns([1, 1])
    with left:
        broker = st.text_input("券商", value=BROKER_DEFAULT, key="dc_import_broker")
    with right:
        document_type = st.selectbox("文档类型", DOCUMENT_TYPES, key="dc_import_document_type")

    with st.expander("每日账户资产手工录入", expanded=True):
        with st.form("dc_manual_account_snapshot"):
            c1, c2, c3 = st.columns(3)
            with c1:
                account_id = st.text_input("账户", value=broker)
                snapshot_date = st.date_input("日期")
                total_assets = st.number_input("总资产", min_value=0.0, value=0.0, step=1000.0)
            with c2:
                cash = st.number_input("现金", min_value=0.0, value=0.0, step=1000.0)
                stock_market_value = st.number_input("股票市值", min_value=0.0, value=0.0, step=1000.0)
                margin_debt = st.number_input("融资负债", min_value=0.0, value=0.0, step=1000.0)
            with c3:
                cash_in = st.number_input("当日转入", min_value=0.0, value=0.0, step=1000.0)
                cash_out = st.number_input("当日转出", min_value=0.0, value=0.0, step=1000.0)
                note = st.text_input("备注")
            save_snapshot = st.form_submit_button("保存账户快照并重算净值", type="primary")

        if save_snapshot:
            try:
                external_flow = float(cash_in) - float(cash_out)
                existing = con.execute(
                    """
                    SELECT snapshot_id
                    FROM account_snapshots
                    WHERE account_id = ? AND snapshot_date = ? AND source = 'manual'
                    LIMIT 1
                    """,
                    [account_id, snapshot_date],
                ).fetchone()
                values = [
                    snapshot_date,
                    float(total_assets),
                    float(cash),
                    float(stock_market_value),
                    float(margin_debt),
                    external_flow,
                    account_id,
                    "manual",
                    note,
                    broker,
                ]
                if existing:
                    con.execute(
                        """
                        UPDATE account_snapshots
                        SET snapshot_date = ?, total_assets = ?, cash = ?, stock_market_value = ?,
                            margin_debt = ?, external_flow = ?, account_id = ?, source = ?,
                            note = ?, broker = ?, updated_at = current_timestamp
                        WHERE snapshot_id = ?
                        """,
                        values + [existing[0]],
                    )
                else:
                    con.execute(
                        """
                        INSERT INTO account_snapshots
                        (snapshot_id, snapshot_date, total_assets, cash, stock_market_value,
                         margin_debt, external_flow, account_id, source, note, broker, batch_id, source_row_hash)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'manual', ?)
                        """,
                        [str(uuid.uuid4())] + values + [f"manual-account-{account_id}-{snapshot_date}"],
                    )
                nav_df = rebuild_daily_nav(con)
                st.success(f"账户快照已保存，并重算 {len(nav_df)} 条净值记录。")
            except Exception as exc:
                st.error(f"账户快照保存失败：{exc}")

    uploaded = st.file_uploader("Excel / CSV", type=["csv", "xlsx", "xls"], key="dc_import_file")
    clipboard_text = st.text_area("剪贴板表格", height=160, key="dc_import_clipboard")

    df = pd.DataFrame()
    source_name = ""
    try:
        if uploaded is not None:
            uploaded.seek(0)
            df = read_tabular_file(uploaded, uploaded.name)
            source_name = uploaded.name
        elif clipboard_text.strip():
            df = read_clipboard_text(clipboard_text)
            source_name = "clipboard"
    except Exception as exc:
        source_name = uploaded.name if uploaded is not None else "clipboard"
        batch_id = log_import_error(con, broker, document_type, source_name, str(exc))
        st.error(f"读取失败：{exc}")
        st.caption(f"已记录失败导入批次：{batch_id}")

    if df.empty:
        st.info("等待上传文件或粘贴表格。")
    else:
        st.subheader("预览")
        st.dataframe(df.head(30), width="stretch", hide_index=True)

        saved = {
            source: target
            for source, target in _safe_df(
                """
                SELECT source_column, standard_field
                FROM column_mappings
                WHERE broker = ? AND document_type = ? AND active = TRUE
                """,
                [broker, document_type],
            ).itertuples(index=False, name=None)
        }
        mapping = saved or infer_mapping(df.columns, document_type)

        records = []
        for col in df.columns:
            sample = next((str(v) for v in df[col].head(5).tolist() if pd.notna(v)), "")
            records.append({"source_column": col, "sample": sample, "standard_field": mapping.get(str(col), "")})

        edited = st.data_editor(
            pd.DataFrame(records),
            width="stretch",
            hide_index=True,
            column_config={
                "source_column": st.column_config.TextColumn("原始列名", disabled=True),
                "sample": st.column_config.TextColumn("样例", disabled=True),
                "standard_field": st.column_config.SelectboxColumn("标准字段", options=[""] + list(STANDARD_FIELDS.keys())),
            },
        )
        final_mapping = {
            str(row["source_column"]): str(row["standard_field"])
            for row in edited.to_dict(orient="records")
            if str(row.get("standard_field") or "")
        }
        targets = [value for value in final_mapping.values() if value]
        duplicated_targets = sorted({value for value in targets if targets.count(value) > 1})
        if duplicated_targets:
            st.error("以下标准字段被多个原始列重复映射：" + ", ".join(duplicated_targets))

        mapped_full_columns = apply_mapping(df.head(1), final_mapping)
        missing = require_fields(mapped_full_columns, document_type)
        validation_errors = validate_dataframe(df, final_mapping, document_type) if not duplicated_targets else pd.DataFrame()
        if missing:
            st.warning("缺少必要字段：" + ", ".join(missing))
        elif not validation_errors.empty:
            st.warning(f"发现 {len(validation_errors)} 个行级质量问题，导入前请检查。")
            st.dataframe(validation_errors.head(100), width="stretch", hide_index=True)
        else:
            st.success("必要字段已匹配。")

        with st.expander("标准字段字典", expanded=False):
            st.dataframe(
                pd.DataFrame([{"standard_field": k, "中文名": v} for k, v in STANDARD_FIELDS.items()]),
                width="stretch",
                hide_index=True,
            )

        disabled = bool(missing) or bool(duplicated_targets) or not validation_errors.empty
        if st.button("导入并标准化", type="primary", disabled=disabled):
            result = import_dataframe(
                con,
                df,
                broker=broker,
                document_type=document_type,
                source_name=source_name,
                mapping=final_mapping,
                save_mapping_rule=True,
            )
            if result.status == "standardized":
                if document_type in {"账户快照", "资金流水"}:
                    rebuild_daily_nav(con)
                st.success(result.message)
            elif result.status == "duplicated":
                st.info(result.message)
            else:
                st.error(result.message)
            st.write(
                {
                    "batch_id": result.batch_id,
                    "row_count": result.row_count,
                    "inserted_rows": result.inserted_rows,
                    "duplicate_rows": result.duplicate_rows,
                    "error_rows": result.error_rows,
                    "status": result.status,
                }
            )

with tabs[1]:
    broker_map = st.text_input("券商", value=BROKER_DEFAULT, key="dc_mapping_broker")
    document_type_map = st.selectbox("文档类型", DOCUMENT_TYPES, key="dc_mapping_document_type")
    current = load_saved_mapping(con, broker_map, document_type_map)
    mapping_df = pd.DataFrame([{"source_column": source, "standard_field": field} for source, field in current.items()])
    if mapping_df.empty:
        mapping_df = pd.DataFrame([{"source_column": "", "standard_field": ""}])

    edited_map = st.data_editor(
        mapping_df,
        num_rows="dynamic",
        width="stretch",
        hide_index=True,
        column_config={
            "source_column": st.column_config.TextColumn("原始列名"),
            "standard_field": st.column_config.SelectboxColumn("标准字段", options=[""] + list(STANDARD_FIELDS.keys())),
        },
    )
    if st.button("保存映射", type="primary"):
        mapping = {
            str(row["source_column"]).strip(): str(row["standard_field"]).strip()
            for row in edited_map.to_dict(orient="records")
            if str(row.get("source_column") or "").strip() and str(row.get("standard_field") or "").strip()
        }
        count = save_column_mapping(con, broker_map, document_type_map, mapping)
        st.success(f"已保存 {count} 条映射。")

    st.subheader("重新标准化批次")
    batches_for_mapping = _safe_df(
        """
        SELECT batch_id, imported_at, broker, document_type, source_name, row_count, status
        FROM import_batches
        WHERE broker = ? AND document_type = ?
        ORDER BY imported_at DESC
        """,
        [broker_map, document_type_map],
    )
    _show_dataframe_or_empty(batches_for_mapping, "暂无可重新标准化的导入批次。")
    if not batches_for_mapping.empty:
        selected_batch = st.selectbox("批次", batches_for_mapping["batch_id"].tolist())
        if st.button("使用当前映射重新标准化"):
            result = restandardize_batch(con, selected_batch)
            if result.status == "standardized":
                if document_type_map in {"账户快照", "资金流水"}:
                    rebuild_daily_nav(con)
                st.success(result.message)
            else:
                st.error(result.message)

with tabs[2]:
    batches = _safe_df(
        """
        SELECT batch_id, imported_at, broker, document_type, source_name, row_count,
               inserted_rows, duplicate_rows, error_rows, status
        FROM import_batches
        ORDER BY imported_at DESC
        LIMIT 300
        """
    )
    _show_dataframe_or_empty(batches, "暂无导入批次。")

with tabs[3]:
    errors = _safe_df(
        """
        SELECT b.imported_at, b.broker, b.document_type, b.source_name,
               r.row_number, r.error_message, r.row_json
        FROM raw_import_rows r
        JOIN import_batches b ON r.batch_id = b.batch_id
        WHERE r.standardization_status = 'error'
        ORDER BY b.imported_at DESC, r.row_number
        LIMIT 300
        """
    )
    _show_dataframe_or_empty(errors, "暂无错误行。")

with tabs[4]:
    st.subheader("导入与标准化")
    try:
        st.dataframe(validation_summary(con), width="stretch", hide_index=True)
    except Exception as exc:
        st.info(f"暂无可校验数据：{exc}")

    left, right = st.columns(2)
    with left:
        st.subheader("现金对账")
        try:
            st.dataframe(cash_reconciliation(con), width="stretch", hide_index=True)
        except Exception as exc:
            st.info(f"现金对账暂不可用：{exc}")
    with right:
        st.subheader("持仓对账")
        try:
            st.dataframe(position_reconciliation(con), width="stretch", hide_index=True)
        except Exception as exc:
            st.info(f"持仓对账暂不可用：{exc}")

with tabs[5]:
    st.write("重新根据账户快照、资金流水和持仓快照生成每日净值。")
    if st.button("重算每日净值", type="primary"):
        try:
            nav_df = rebuild_daily_nav(con)
            st.success(f"已生成 {len(nav_df)} 条净值记录。")
        except Exception as exc:
            st.error(f"重算失败：{exc}")
