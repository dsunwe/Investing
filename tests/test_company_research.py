import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402

from trade_review.company_research import (  # noqa: E402
    archive_research_document,
    archive_uploaded_document,
    ensure_company_research_schema,
    list_research_documents,
    load_aliases,
    load_company,
    load_research_document,
    save_aliases,
    update_research_document_metadata,
    upsert_company,
)


class _FakeUpload:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data

    def getvalue(self) -> bytes:
        return self._data


class CompanyResearchTests(unittest.TestCase):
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

    def test_ensure_company_research_schema_is_idempotent(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_company_research_schema(con)
            ensure_company_research_schema(con)
            tables = set(con.execute("SHOW TABLES").df()["name"].tolist())
            self.assertIn("companies", tables)
            self.assertIn("company_aliases", tables)
            self.assertIn("research_documents", tables)
            self.assertIn("research_summaries", tables)
            self.assertIn("research_document_links", tables)
            columns = set(con.execute("PRAGMA table_info('companies')").df()["name"].tolist())
            self.assertTrue(
                {
                    "company_id",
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
                    "created_at",
                    "updated_at",
                }.issubset(columns)
            )
            self.assertNotIn("research_folder", columns)
            document_columns = set(con.execute("PRAGMA table_info('research_documents')").df()["name"].tolist())
            self.assertTrue(
                {
                    "document_id",
                    "company_id",
                    "security_code",
                    "company_name",
                    "doc_date",
                    "imported_at",
                    "source_type",
                    "source_name",
                    "source_url",
                    "upstream_type",
                    "upstream_id",
                    "title",
                    "local_path",
                    "file_name",
                    "file_ext",
                    "content_hash",
                    "text_hash",
                    "raw_text",
                    "language",
                    "is_public",
                    "is_rumor",
                    "materiality",
                    "reliability_level",
                    "processing_status",
                    "notes",
                    "created_at",
                    "updated_at",
                }.issubset(document_columns)
            )
            summary_columns = set(con.execute("PRAGMA table_info('research_summaries')").df()["name"].tolist())
            self.assertTrue(
                {
                    "summary_id",
                    "document_id",
                    "company_id",
                    "one_line_summary",
                    "key_points",
                    "business_impact",
                    "financial_impact",
                    "risk_impact",
                    "catalyst_impact",
                    "sentiment",
                    "impact_score",
                    "confidence_score",
                    "thesis_changed",
                    "change_summary",
                    "questions_to_verify",
                    "created_by",
                    "ai_model",
                    "prompt_version",
                    "created_at",
                    "updated_at",
                }.issubset(summary_columns)
            )
            link_columns = set(con.execute("PRAGMA table_info('research_document_links')").df()["name"].tolist())
            self.assertTrue(
                {
                    "link_id",
                    "document_id",
                    "linked_type",
                    "linked_id",
                    "relation_type",
                    "note",
                    "created_at",
                    "updated_at",
                }.issubset(link_columns)
            )
        finally:
            con.close()

    def test_upsert_company_requires_name_dedupes_and_creates_folder(self):
        con = duckdb.connect(":memory:")
        try:
            with self.assertRaises(ValueError):
                upsert_company(con, {"security_code": "600000"})
            company_id = upsert_company(
                con,
                {
                    "security_code": "600000",
                    "company_name": "浦发银行",
                    "short_name": "浦发",
                    "exchange": "SH",
                    "industry": "银行",
                    "sector": "金融",
                    "theme_tags": "低估值\n高股息",
                    "watch_status": "重点观察",
                    "research_status": "初步研究",
                },
            )
            updated_id = upsert_company(
                con,
                {
                    "security_code": "600000",
                    "company_name": "浦发银行",
                    "industry": "股份制银行",
                },
            )
            self.assertEqual(company_id, updated_id)
            company = load_company(con, company_id)
            self.assertEqual(company["industry"], "股份制银行")
            self.assertEqual(company["sector"], "金融")
            self.assertEqual(company["theme_tags"], "低估值\n高股息")
            self.assertEqual(company["watch_status"], "重点观察")
            self.assertEqual(company["research_status"], "初步研究")
            folder = Path(company["folder_path"])
            self.assertTrue(folder.exists())
            self.assertEqual(folder.name, "600000_浦发银行")
            for subdir in [
                "00_company_profile",
                "01_announcements",
                "02_financial_reports",
                "03_research_reports",
                "04_news",
                "05_rumors",
                "06_meeting_notes",
                "07_snowball",
                "08_my_notes",
                "09_ai_outputs",
            ]:
                self.assertTrue((folder / subdir).exists())

            unknown_id = upsert_company(con, {"company_name": "测试公司"})
            unknown_id_again = upsert_company(con, {"company_name": "测试公司", "industry": "软件"})
            self.assertEqual(unknown_id, unknown_id_again)
            unknown_company = load_company(con, unknown_id)
            self.assertEqual(Path(unknown_company["folder_path"]).name, "UNKNOWN_测试公司")
            self.assertEqual(unknown_company["research_status"], "未研究")
        finally:
            con.close()

    def test_save_and_load_aliases(self):
        con = duckdb.connect(":memory:")
        try:
            company_id = upsert_company(con, {"security_code": "000001", "company_name": "平安银行"})
            count = save_aliases(
                con,
                company_id,
                pd.DataFrame(
                    [
                        {"alias": "平安", "alias_type": "short_name"},
                        {"alias": "平安", "alias_type": "nickname"},
                        {"alias": "", "alias_type": "other"},
                    ]
                ),
            )
            aliases = load_aliases(con, company_id)
            self.assertEqual(count, 1)
            self.assertEqual(len(aliases), 1)
            self.assertEqual(aliases.iloc[0]["alias"], "平安")
            self.assertEqual(aliases.iloc[0]["alias_type"], "short_name")
        finally:
            con.close()

    def test_archive_pasted_research_document_and_update_metadata(self):
        con = duckdb.connect(":memory:")
        try:
            company_id = upsert_company(con, {"security_code": "300750", "company_name": "宁德时代"})
            document_id = archive_research_document(
                con,
                company_id,
                {
                    "document_type": "研报",
                    "document_date": date(2026, 1, 6),
                    "title": "一季度/跟踪:现金流?",
                    "source_name": "个人研究",
                    "one_line_summary": "订单韧性较强",
                    "impact_direction": "positive",
                    "impact_score": 35,
                    "credibility": "B",
                    "changes_investment_thesis": True,
                },
                pasted_text="基本面跟踪：订单韧性较强，现金流改善。",
            )
            document = load_research_document(con, document_id)
            self.assertEqual(document["source_type"], "research_report")
            self.assertIn("订单韧性", document["raw_text"])
            self.assertEqual(document["reliability_level"], "B")
            self.assertEqual(document["upstream_type"], "manual")
            self.assertEqual(document["content_hash"], document["text_hash"])
            stored_path = Path(document["local_path"])
            self.assertTrue(stored_path.exists())
            self.assertEqual(stored_path.parent.name, "03_research_reports")
            self.assertTrue(stored_path.name.startswith("2026-01-06_research_report_一季度跟踪现金流"))
            self.assertLessEqual(len(stored_path.name), 120)
            self.assertFalse(any(char in stored_path.name for char in '/\\:*?"<>|'))

            docs = list_research_documents(con, company_id, "现金流")
            self.assertEqual(len(docs), 1)

            update_research_document_metadata(
                con,
                document_id,
                {
                    "one_line_summary": "现金流改善但估值偏高",
                    "impact_direction": "mixed",
                    "impact_score": 10,
                    "credibility": "A",
                    "changes_investment_thesis": False,
                },
            )
            updated = load_research_document(con, document_id)
            self.assertEqual(updated["reliability_level"], "A")
        finally:
            con.close()

    def test_archive_uploaded_text_document(self):
        con = duckdb.connect(":memory:")
        try:
            company_id = upsert_company(con, {"security_code": "002475", "company_name": "立讯精密"})
            upload = _FakeUpload("调研纪要.txt", "产业链订单边际改善".encode("utf-8"))
            document_id = archive_uploaded_document(
                con,
                company_id,
                uploaded_file=upload,
                metadata={
                    "document_type": "调研纪要",
                    "document_date": date(2026, 2, 3),
                    "title": "供应链调研",
                },
            )
            document = load_research_document(con, document_id)
            self.assertEqual(document["source_type"], "meeting_note")
            self.assertEqual(document["file_ext"], "txt")
            self.assertIn("产业链订单", document["raw_text"])
            self.assertTrue(document["text_hash"])
            self.assertTrue(document["content_hash"])
            self.assertEqual(document["upstream_type"], "upload")
            stored_path = Path(document["local_path"])
            self.assertTrue(stored_path.exists())
            self.assertEqual(stored_path.parent.name, "06_meeting_notes")
            self.assertEqual(stored_path.name, "2026-02-03_meeting_note_供应链调研.txt")
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
