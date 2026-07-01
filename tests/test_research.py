import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402

from trade_review.research import (  # noqa: E402
    compute_document_hash,
    create_ai_stub_summary,
    create_or_update_company,
    create_alias,
    create_company,
    build_pre_market_research_link_payload,
    build_snowball_research_document_data,
    build_trade_review_research_link_payload,
    decode_text_bytes,
    ensure_company_folder,
    ensure_research_dirs,
    ensure_research_schema,
    evaluate_rumor_research_policy,
    export_company_research_markdown,
    find_company_by_code_or_name,
    find_duplicate_documents,
    generate_ai_stub_summary,
    generate_company_research_markdown,
    get_company,
    get_latest_investment_thesis,
    get_research_document,
    get_research_summary,
    get_research_root,
    get_source_subfolder,
    infer_company_from_text,
    import_research_document,
    load_aliases,
    load_research_document,
    load_research_summary,
    list_companies,
    list_company_aliases,
    list_investment_theses,
    list_research_documents,
    list_research_summaries,
    make_company_folder_name,
    query_company_documents,
    sanitize_filename,
    sha256_bytes,
    sha256_text,
    save_company_alias,
    save_document_summary,
    save_investment_thesis,
    save_research_document,
    save_research_summary,
    sync_companies_from_holdings_and_trades,
    update_alias,
    update_company,
)


class _FakeUpload:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data

    def getvalue(self) -> bytes:
        return self._data


class ResearchModuleTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.old_root = os.environ.get("TRADE_REVIEW_RESEARCH_ROOT")
        os.environ["TRADE_REVIEW_RESEARCH_ROOT"] = self.tempdir.name

    def tearDown(self):
        if self.old_root is None:
            os.environ.pop("TRADE_REVIEW_RESEARCH_ROOT", None)
        else:
            os.environ["TRADE_REVIEW_RESEARCH_ROOT"] = self.old_root
        self.tempdir.cleanup()

    def test_schema_and_company_alias_crud(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_research_schema(con)
            ensure_research_schema(con)
            tables = {
                row[0]
                for row in con.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'main'
                    """
                ).fetchall()
            }
            self.assertTrue(
                {
                    "companies",
                    "company_aliases",
                    "research_documents",
                    "research_summaries",
                    "investment_theses",
                    "research_document_links",
                }.issubset(tables)
            )
            self.assertEqual(sanitize_filename('A/B:C*D?"E<F>G|'), "ABCDEFG")
            self.assertEqual(make_company_folder_name("", "测试公司"), "UNKNOWN_测试公司")
            self.assertEqual(sha256_text("abc"), sha256_bytes(b"abc"))
            self.assertEqual(decode_text_bytes("中文资料".encode("gbk")), "中文资料")
            self.assertEqual(get_source_subfolder("announcement"), "01_announcements")
            self.assertEqual(get_source_subfolder("snowball"), "07_snowball")
            self.assertEqual(get_source_subfolder("other"), "08_my_notes")
            self.assertEqual(get_research_root(), Path(self.tempdir.name))
            self.assertTrue(ensure_research_dirs().exists())
            self.assertEqual(sanitize_filename(" abc. ", max_length=3), "abc")
            self.assertEqual(sanitize_filename("   "), "untitled")
            self.assertEqual(len(sanitize_filename("A" * 200, max_length=120)), 120)

            company_id = create_or_update_company(con, {"security_code": "688001", "company_name": "华兴源创", "short_name": "华源"})
            update_company(con, company_id, {"industry": "半导体设备"})
            company_id_again = create_company(con, {"security_code": "688001", "company_name": "华兴源创新名"})
            self.assertEqual(company_id, company_id_again)
            company = get_company(con, company_id)
            self.assertEqual(company["security_code"], "688001")
            self.assertTrue(company["folder_path"])
            self.assertTrue(Path(company["folder_path"]).exists())
            companies = list_companies(con)
            self.assertEqual(len(companies), 1)
            company_folder = ensure_company_folder({"security_code": "688001", "company_name": "华兴源创"})
            self.assertTrue((company_folder / "03_research_reports").exists())
            relative_folder = ensure_company_folder({"folder_path": "LOCAL_测试", "company_name": "测试"})
            self.assertEqual(relative_folder.parent, Path(self.tempdir.name))
            self.assertEqual(find_company_by_code_or_name(con, "688001")["company_id"], company_id)
            self.assertEqual(find_company_by_code_or_name(con, "华兴源创新名")["company_id"], company_id)

            alias_id = save_company_alias(con, company_id, "华兴", "short_name")
            duplicate_id = create_alias(con, company_id, "华兴", "nickname")
            self.assertEqual(alias_id, duplicate_id)
            aliases = load_aliases(con, company_id)
            self.assertIn("华兴源创", aliases["alias"].tolist())
            self.assertIn("华兴源创新名", aliases["alias"].tolist())
            self.assertIn("688001", aliases["alias"].tolist())
            self.assertIn("华源", aliases["alias"].tolist())
            huaxing_alias = aliases[aliases["alias"] == "华兴"].iloc[0]
            self.assertEqual(huaxing_alias["alias_id"], alias_id)
            self.assertEqual(huaxing_alias["alias_type"], "nickname")
            create_alias(con, company_id, "华兴源创", "official")
            snowball_alias_id = save_company_alias(con, company_id, "华兴雪球号", "snowball")
            duplicate_snowball_alias_id = save_company_alias(con, company_id, "华兴雪球号", "雪球昵称")
            self.assertEqual(snowball_alias_id, duplicate_snowball_alias_id)
            alias_list = list_company_aliases(con, company_id)
            self.assertGreaterEqual(len(alias_list), 5)
            snowball_alias = alias_list[alias_list["alias"] == "华兴雪球号"].iloc[0]
            self.assertEqual(snowball_alias["alias_type"], "snowball")
            self.assertEqual(find_company_by_code_or_name(con, "华兴雪球号")["company_id"], company_id)
            inferred = infer_company_from_text(con, "今天研究华兴源创和华兴雪球号的订单变化")
            self.assertFalse(inferred.empty)
            self.assertEqual(inferred.iloc[0]["company_id"], company_id)
            self.assertIn(inferred.iloc[0]["match_type"], {"company_name", "short_name", "security_code", "alias:official", "alias:snowball"})
            inferred_by_code = infer_company_from_text(con, "688001 今日发布订单更新")
            self.assertFalse(inferred_by_code.empty)
            self.assertEqual(inferred_by_code.iloc[0]["company_id"], company_id)
            self.assertEqual(inferred_by_code.iloc[0]["match_type"], "security_code")
            with self.assertRaises(ValueError):
                update_alias(con, alias_id, {"alias": "华兴源创"})
        finally:
            con.close()

    def test_reserved_integration_payloads_do_not_mutate_downstream_tables(self):
        snowball_payload = build_snowball_research_document_data(
            {
                "item_id": "snowball-item-1",
                "digest_date": date(2026, 6, 28),
                "item_title": "某作者观点",
                "post_url": "https://xueqiu.com/123/456",
                "is_rumor": True,
                "materiality": "high",
                "reliability_level": "unknown",
                "human_note": "待核验",
            },
            "company-1",
        )
        self.assertEqual(snowball_payload["source_type"], "snowball")
        self.assertEqual(snowball_payload["upstream_type"], "snowball_digest_item")
        self.assertEqual(snowball_payload["upstream_id"], "snowball-item-1")

        rumor_policy = evaluate_rumor_research_policy({"source_type": "rumor", "reliability_level": "D"})
        self.assertTrue(rumor_policy["low_reliability"])
        self.assertFalse(rumor_policy["can_be_trade_basis"])
        self.assertEqual(rumor_policy["future_table"], "company_rumors")

        premarket_payload = build_pre_market_research_link_payload("doc-1", "thesis-1", "rumor-1")
        self.assertEqual(premarket_payload["target_table"], "pre_trade_candidates")
        self.assertEqual(premarket_payload["status"], "reserved_only")

        trade_payload = build_trade_review_research_link_payload("doc-1", "thesis-1")
        self.assertEqual(trade_payload["target_table"], "trade_annotations")
        self.assertEqual(trade_payload["status"], "reserved_only")

    def test_formal_document_summary_functions(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_research_schema(con)
            company_id = create_or_update_company(
                con,
                {"company_name": "无代码公司", "watch_status": "重点观察"},
            )
            save_result = save_research_document(
                con,
                {
                    "company_id": company_id,
                    "doc_date": date(2026, 4, 5),
                    "source_type": "news",
                    "source_name": "个人记录",
                    "source_url": "https://example.invalid/news",
                    "title": "订单跟踪",
                    "is_public": True,
                    "is_rumor": False,
                    "materiality": "medium",
                    "reliability_level": "B",
                    "language": "zh",
                },
                pasted_text="新增订单释放积极信号。",
            )
            document_id = save_result["document_id"]
            self.assertFalse(save_result["duplicate"])
            self.assertFalse(save_result["is_duplicate"])
            self.assertIsNone(save_result["existing_document_id"])
            self.assertTrue(save_result["content_hash"])

            document = get_research_document(con, document_id)
            self.assertEqual(document["source_type"], "news")
            self.assertEqual(document["raw_text"], "新增订单释放积极信号。")
            self.assertEqual(document["file_name"], "2026-04-05_news_订单跟踪.md")
            self.assertEqual(document["file_ext"], "md")
            self.assertEqual(document["upstream_type"], "manual")
            self.assertEqual(document["content_hash"], document["text_hash"])
            self.assertEqual(Path(document["local_path"]).parent.name, "04_news")
            self.assertTrue(Path(document["local_path"]).exists())
            stored_count = con.execute(
                "SELECT COUNT(*) FROM research_documents WHERE document_id = ?",
                [document_id],
            ).fetchone()[0]
            self.assertEqual(stored_count, 1)

            all_docs = list_research_documents(con, company_id=company_id)
            news_docs = list_research_documents(con, company_id=company_id, source_type="news")
            report_docs = list_research_documents(con, company_id=company_id, source_type="research_report")
            self.assertEqual(len(all_docs), 1)
            self.assertEqual(len(news_docs), 1)
            self.assertEqual(len(report_docs), 0)

            duplicate_result = save_research_document(
                con,
                {
                    "company_id": company_id,
                    "doc_date": date(2026, 4, 6),
                    "source_type": "news",
                    "source_name": "个人记录",
                    "title": "订单跟踪重复导入",
                    "is_public": True,
                    "is_rumor": False,
                    "materiality": "medium",
                    "reliability_level": "B",
                    "language": "zh",
                },
                pasted_text="新增订单释放积极信号。",
            )
            self.assertTrue(duplicate_result["duplicate"])
            self.assertTrue(duplicate_result["is_duplicate"])
            self.assertEqual(duplicate_result["existing_document_id"], document_id)
            self.assertEqual(duplicate_result["duplicate_document_id"], document_id)
            deduped_count = con.execute("SELECT COUNT(*) FROM research_documents WHERE content_hash = ?", [save_result["content_hash"]]).fetchone()[0]
            self.assertEqual(deduped_count, 1)

            upload_result = save_research_document(
                con,
                {
                    "company_id": company_id,
                    "doc_date": date(2026, 4, 7),
                    "source_type": "meeting_note",
                    "title": "GBK调研",
                    "language": "zh",
                },
                uploaded_file=_FakeUpload("GBK调研.txt", "产业链订单改善".encode("gbk")),
            )
            upload_document = get_research_document(con, upload_result["document_id"])
            self.assertEqual(upload_document["source_name"], "manual")
            self.assertEqual(upload_document["file_ext"], "txt")
            self.assertEqual(upload_document["raw_text"], "产业链订单改善")

            snowball_result = save_research_document(
                con,
                {
                    "company_id": company_id,
                    "doc_date": date(2026, 6, 28),
                    "source_type": "snowball",
                    "source_name": "雪球",
                    "title": "某作者观点摘录",
                    "is_public": True,
                    "is_rumor": False,
                    "materiality": "unknown",
                    "reliability_level": "unknown",
                    "language": "zh",
                },
                pasted_text="雪球观点摘录。",
            )
            snowball_document_id = snowball_result["document_id"]
            snowball_document = get_research_document(con, snowball_document_id)
            self.assertEqual(snowball_document["file_name"], "2026-06-28_snowball_某作者观点摘录.md")
            self.assertEqual(Path(snowball_document["local_path"]).parent.name, "07_snowball")

            summary_id = save_research_summary(
                con,
                {
                    "document_id": document_id,
                    "one_line_summary": "订单积极",
                    "key_points": "订单释放积极信号",
                    "sentiment": "positive",
                    "impact_score": 2,
                    "confidence_score": 60,
                    "thesis_changed": False,
                    "questions_to_verify": "订单是否可持续？",
                    "created_by": "human",
                },
            )
            summary_id_again = save_research_summary(
                con,
                {
                    "document_id": document_id,
                    "one_line_summary": "订单积极但需验证",
                    "sentiment": "mixed",
                    "impact_score": 1,
                    "confidence_score": 55,
                    "created_by": "human",
                },
            )
            summaries = list_research_summaries(con, company_id)
            self.assertEqual(summary_id_again, summary_id)
            self.assertEqual(len(summaries), 1)
            self.assertEqual(summaries.iloc[0]["one_line_summary"], "订单积极但需验证")
            self.assertEqual(get_research_summary(con, document_id)["summary_id"], summary_id)
            summarized_document = get_research_document(con, document_id)
            self.assertEqual(summarized_document["processing_status"], "summarized")

            stub_summary_id = save_research_summary(
                con,
                {
                    "document_id": document_id,
                    "one_line_summary": "本地模板摘要",
                    "created_by": "ai_stub",
                    "sentiment": "uncertain",
                    "impact_score": 0,
                    "confidence_score": 0,
                },
            )
            summaries_after_stub = list_research_summaries(con, company_id)
            self.assertEqual(stub_summary_id, summary_id)
            self.assertEqual(len(summaries_after_stub), 1)
            self.assertEqual(summaries_after_stub.iloc[0]["created_by"], "ai_stub")
            self.assertEqual(create_ai_stub_summary(document)["key_points"], "待人工补充。")
            self.assertEqual(create_ai_stub_summary(document)["questions_to_verify"], "待人工核验。")
        finally:
            con.close()

    def test_sync_companies_from_holdings_and_trades(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_research_schema(con)
            empty_result = sync_companies_from_holdings_and_trades(con)
            self.assertEqual(empty_result, 0)
            self.assertEqual(empty_result["candidate_count"], 0)
            self.assertEqual(len(list_companies(con)), 0)

            con.execute(
                """
                CREATE TABLE holding_snapshots (
                    snapshot_date DATE,
                    security_code VARCHAR,
                    security_name VARCHAR
                )
                """
            )
            con.execute(
                """
                CREATE TABLE trades (
                    trade_date DATE,
                    security_code VARCHAR,
                    security_name VARCHAR
                )
                """
            )
            con.execute(
                """
                INSERT INTO holding_snapshots VALUES
                    ('2026-06-01', '300750', '宁德时代'),
                    ('2026-06-02', '600519', '贵州茅台')
                """
            )
            con.execute(
                """
                INSERT INTO trades VALUES
                    ('2026-05-01', '300750', '宁德时代'),
                    ('2026-05-02', '688981', '中芯国际')
                """
            )

            result = sync_companies_from_holdings_and_trades(con)
            self.assertEqual(result, 3)
            self.assertEqual(result["candidate_count"], 3)
            self.assertEqual(result["created"], 3)
            companies = list_companies(con)
            self.assertEqual(len(companies), 3)
            by_code = {row["security_code"]: row for row in companies.to_dict(orient="records")}
            self.assertEqual(by_code["300750"]["company_name"], "宁德时代")
            self.assertEqual(by_code["300750"]["watch_status"], "普通观察")
            self.assertEqual(by_code["600519"]["watch_status"], "持仓")
            self.assertEqual(by_code["688981"]["watch_status"], "普通观察")
            self.assertTrue(Path(by_code["300750"]["folder_path"]).exists())
            self.assertEqual(len(list_companies(con, watch_status="持仓")), 1)

            repeat_result = sync_companies_from_holdings_and_trades(con)
            self.assertEqual(repeat_result, 0)
            self.assertEqual(repeat_result["created"], 0)
            self.assertEqual(repeat_result["updated"], 0)
            self.assertEqual(len(list_companies(con)), 3)
        finally:
            con.close()

    def test_import_summary_query_and_markdown(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_research_schema(con)
            company_id = create_company(con, {"security_code": "600519", "company_name": "贵州茅台", "industry": "白酒"})
            document_id = import_research_document(
                con,
                company_id,
                pasted_text="渠道库存下降，批价保持稳定。",
                metadata={
                    "document_type": "调研纪要",
                    "document_date": date(2026, 3, 1),
                    "title": "渠道调研",
                    "source_name": "个人调研",
                },
            )
            save_document_summary(
                con,
                document_id,
                {
                    "one_line_summary": "库存下降，价格稳定",
                    "key_points": "渠道库存下降\n批价保持稳定",
                    "business_impact": "渠道健康度改善",
                    "financial_impact": "短期收入确认仍需观察",
                    "risk_impact": "需验证终端动销",
                    "catalyst_impact": "批价稳定可能改善估值预期",
                    "sentiment": "positive",
                    "impact_score": 3,
                    "confidence_score": 70,
                    "thesis_changed": True,
                    "change_summary": "提高对渠道韧性的信心",
                    "questions_to_verify": "批价是否连续稳定？",
                    "materiality": "high",
                    "reliability_level": "B",
                    "processing_status": "reviewed",
                },
            )
            human_summary = load_research_summary(con, document_id, "human")
            self.assertEqual(human_summary["one_line_summary"], "库存下降，价格稳定")
            self.assertEqual(human_summary["sentiment"], "positive")
            self.assertEqual(human_summary["impact_score"], 3)
            self.assertTrue(human_summary["thesis_changed"])
            self.assertEqual(load_research_document(con, document_id)["processing_status"], "reviewed")

            stub_payload = generate_ai_stub_summary(con, document_id, {"impact_score": -1})
            stub_id = save_research_summary(con, document_id, stub_payload)
            stub_summary = load_research_summary(con, document_id, "ai_stub")
            self.assertEqual(stub_summary["summary_id"], stub_id)
            self.assertEqual(stub_summary["created_by"], "ai_stub")
            self.assertEqual(stub_summary["ai_model"], "local_template")

            document = load_research_document(con, document_id)
            template_summary = create_ai_stub_summary(document)
            self.assertEqual(template_summary["sentiment"], "uncertain")
            self.assertEqual(template_summary["confidence_score"], 0)
            self.assertEqual(document["materiality"], "high")
            self.assertEqual(document["reliability_level"], "B")
            self.assertEqual(document["processing_status"], "summarized")
            stored_path = Path(document["local_path"])
            self.assertTrue(stored_path.exists())
            self.assertEqual(stored_path.parent.name, "06_meeting_notes")
            self.assertEqual(stored_path.name, "2026-03-01_meeting_note_渠道调研.md")

            docs = query_company_documents(con, company_id, "批价")
            self.assertEqual(len(docs), 1)
            duplicate_hash = compute_document_hash(raw_text="渠道库存下降，批价保持稳定。")
            duplicates = find_duplicate_documents(con, duplicate_hash, company_id)
            self.assertEqual(len(duplicates), 1)

            thesis_id = save_investment_thesis(
                con,
                {
                    "company_id": company_id,
                    "thesis_date": date(2026, 3, 2),
                    "bull_case": "高端酒需求韧性强",
                    "base_case": "渠道库存下降后稳态增长",
                    "bear_case": "批价下行压制估值",
                    "key_assumptions": "批价稳定",
                    "key_risks": "需求走弱",
                    "key_catalysts": "业绩超预期",
                    "valuation_view": "估值处于合理区间",
                    "rating": "buy",
                    "conviction_score": 75,
                    "time_horizon": "中线",
                },
            )
            self.assertTrue(thesis_id)
            second_thesis_id = save_investment_thesis(con, {"company_id": company_id, "rating": "watch"})
            latest_thesis = get_latest_investment_thesis(con, company_id)
            self.assertEqual(latest_thesis["thesis_id"], second_thesis_id)
            self.assertEqual(latest_thesis["thesis_version"], 2)
            self.assertEqual(len(list_investment_theses(con, company_id)), 2)
            thesis_rows = con.execute(
                """
                SELECT thesis_id, thesis_version
                FROM investment_theses
                WHERE company_id = ?
                ORDER BY thesis_version
                """,
                [company_id],
            ).fetchall()
            self.assertEqual(thesis_rows, [(thesis_id, 1), (second_thesis_id, 2)])

            another_company_id = create_company(con, {"security_code": "000858", "company_name": "五粮液"})
            another_thesis_id = save_investment_thesis(con, {"company_id": another_company_id, "rating": "neutral"})
            another_latest = get_latest_investment_thesis(con, another_company_id)
            self.assertEqual(another_latest["thesis_id"], another_thesis_id)
            self.assertEqual(another_latest["thesis_version"], 1)

            markdown = generate_company_research_markdown(con, company_id)
            self.assertIn("贵州茅台", markdown)
            self.assertIn("公司研究档案 - 贵州茅台", markdown)
            self.assertIn("最新投资假设", markdown)
            self.assertIn("最近研究资料", markdown)
            self.assertIn("渠道调研", markdown)
            self.assertIn("最近摘要与影响判断", markdown)
            self.assertIn("未验证传闻", markdown)
            self.assertIn("待核验问题", markdown)
            self.assertIn("high", markdown)
            export_path = export_company_research_markdown(con, company_id)
            self.assertTrue(export_path.exists())
            self.assertEqual(export_path.parent.name, "00_company_profile")
            self.assertIn("公司研究档案 - 贵州茅台", export_path.read_text(encoding="utf-8"))
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
