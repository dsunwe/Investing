import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402
import pandas as pd  # noqa: E402

from trade_review.snowball_digest import (  # noqa: E402
    build_research_document_payload,
    DuplicateSnowballDigestError,
    ensure_snowball_schema,
    ensure_snowball_digest_dir,
    export_snowball_digest_items_csv,
    generate_snowball_digest_markdown,
    get_default_config_path,
    get_default_state_path,
    get_snowball_digest,
    get_snowball_digest_root,
    get_snowball_home,
    list_author_sources,
    list_snowball_author_sources,
    list_snowball_digest_items,
    list_snowball_digests,
    list_snowball_result_files,
    load_snowball_config,
    load_snowball_state,
    make_homepage_url,
    optional_push_item_to_research_document,
    parse_snowball_digest_markdown,
    read_snowball_result_file,
    save_digest_items,
    save_digest_markdown_file,
    save_snowball_digest,
    save_snowball_digest_items,
    sanitize_filename,
    sha256_text,
    split_digest_markdown,
    summarize_snowball_state,
    sync_author_sources_from_config,
    update_digest_item,
)


class SnowballDigestTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.home = Path(self.tempdir.name) / "snowball_home"
        self.root = Path(self.tempdir.name) / "research_snowball"
        self.output_dir = Path(self.tempdir.name) / "snowball_outputs"
        self.home.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.old_home = os.environ.get("TRADE_REVIEW_SNOWBALL_FOLLOW_HOME")
        self.old_root = os.environ.get("TRADE_REVIEW_SNOWBALL_DIGEST_ROOT")
        self.old_output_dirs = os.environ.get("TRADE_REVIEW_SNOWBALL_OUTPUT_DIRS")
        os.environ["TRADE_REVIEW_SNOWBALL_FOLLOW_HOME"] = str(self.home)
        os.environ["TRADE_REVIEW_SNOWBALL_DIGEST_ROOT"] = str(self.root)
        os.environ["TRADE_REVIEW_SNOWBALL_OUTPUT_DIRS"] = str(self.output_dir)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("TRADE_REVIEW_SNOWBALL_FOLLOW_HOME", None)
        else:
            os.environ["TRADE_REVIEW_SNOWBALL_FOLLOW_HOME"] = self.old_home
        if self.old_root is None:
            os.environ.pop("TRADE_REVIEW_SNOWBALL_DIGEST_ROOT", None)
        else:
            os.environ["TRADE_REVIEW_SNOWBALL_DIGEST_ROOT"] = self.old_root
        if self.old_output_dirs is None:
            os.environ.pop("TRADE_REVIEW_SNOWBALL_OUTPUT_DIRS", None)
        else:
            os.environ["TRADE_REVIEW_SNOWBALL_OUTPUT_DIRS"] = self.old_output_dirs
        self.tempdir.cleanup()

    def test_schema_config_and_result_files(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_snowball_schema(con)
            ensure_snowball_schema(con)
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
            self.assertTrue({"snowball_digests", "snowball_digest_items", "snowball_author_sources"}.issubset(tables))
            item_columns = {
                row[0]
                for row in con.execute(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'main' AND table_name = 'snowball_digest_items'
                    """
                ).fetchall()
            }
            self.assertTrue(
                {
                    "author_tag",
                    "post_url",
                    "post_id",
                    "published_at",
                    "item_title",
                    "raw_text",
                    "materiality",
                    "selected_for_research",
                    "selected_for_premarket",
                    "human_note",
                    "updated_at",
                }.issubset(item_columns)
            )

            config = {
                "sources": [
                    {"name": "直到一万点", "slug": "7845696728", "tag": "科技成长观察"},
                    {"name": "慢就是快", "slug": "slowisquick", "tag": "价值观察"},
                ],
                "lookbackHours": 24,
            }
            (self.home / "config.json").write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(get_snowball_home(), Path.home() / ".snowball-follow")
            self.assertEqual(get_default_config_path(), Path.home() / ".snowball-follow" / "config.json")
            self.assertEqual(get_default_state_path(), Path.home() / ".snowball-follow" / "state.json")
            self.assertEqual(make_homepage_url("7845696728"), "https://xueqiu.com/7845696728")
            info = load_snowball_config(self.home / "config.json")
            self.assertTrue(info["exists"])
            self.assertEqual(info["sources"][0]["name"], "直到一万点")
            self.assertEqual(info["lookbackHours"], 24)
            self.assertEqual(len(info["config_hash"]), 64)
            missing_config = load_snowball_config(self.home / "missing_config.json")
            self.assertFalse(missing_config["exists"])
            self.assertEqual(missing_config["sources"], [])
            self.assertEqual(len(sync_author_sources_from_config(con, info)), 2)
            self.assertEqual(len(sync_author_sources_from_config(con, info)), 2)
            author_sources = list_author_sources(con, active_only=True)
            self.assertEqual(len(author_sources), 2)
            by_slug = {row["author_slug"]: row for row in author_sources.to_dict(orient="records")}
            self.assertEqual(by_slug["7845696728"]["homepage_url"], "https://xueqiu.com/7845696728")
            self.assertEqual(by_slug["slowisquick"]["homepage_url"], "https://xueqiu.com/slowisquick")
            self.assertEqual(by_slug["7845696728"]["source_from"], "config")
            self.assertTrue(bool(by_slug["slowisquick"]["active"]))
            self.assertEqual(len(by_slug["7845696728"]["config_hash"]), 64)

            reduced_config = {"sources": [{"name": "直到一万点", "slug": "7845696728"}]}
            self.assertEqual(len(sync_author_sources_from_config(con, reduced_config)), 1)
            all_sources = list_snowball_author_sources(con)
            self.assertEqual(len(all_sources), 2)
            active_slugs = set(all_sources[all_sources["active"] == True]["author_slug"].tolist())  # noqa: E712
            self.assertEqual(active_slugs, {"7845696728"})

            state_path = self.home / "state.json"
            state_path.write_text(
                json.dumps({"lastRun": "2026-06-27T08:00:00", "seen": {"7845696728": ["1", "2"]}}),
                encoding="utf-8",
            )
            state_before = state_path.read_text(encoding="utf-8")
            state_info = load_snowball_state(state_path)
            self.assertTrue(state_info["exists"])
            self.assertEqual(state_info["lastRun"], "2026-06-27T08:00:00")
            self.assertEqual(state_info["seen_count"], 2)
            self.assertEqual(state_path.read_text(encoding="utf-8"), state_before)
            missing_state = load_snowball_state(self.home / "missing_state.json")
            self.assertFalse(missing_state["exists"])
            self.assertEqual(missing_state["seen_count"], 0)
            state_summary = summarize_snowball_state(state_info)
            self.assertEqual(state_summary["tracked_author_count"], 1)
            self.assertEqual(state_summary["seen_post_count"], 2)

            result_path = self.home / "digest.md"
            result_path.write_text("# 雪球日报\n\n测试内容", encoding="utf-8")
            temp_result_path = self.output_dir / "snowball-digest-20260627.md"
            temp_result_path.write_text("# 雪球日报\n\n/tmp 结果内容", encoding="utf-8")
            files = list_snowball_result_files()
            file_names = set(files["file_name"].tolist())
            self.assertIn("digest.md", file_names)
            self.assertIn("snowball-digest-20260627.md", file_names)
            self.assertIn("测试内容", read_snowball_result_file(result_path))
            self.assertIn("/tmp 结果内容", read_snowball_result_file(temp_result_path))
            self.assertEqual(sanitize_filename('2026/06:27*雪球?"日报.md'), "20260627雪球日报.md")
            self.assertEqual(len(sha256_text("测试内容")), 64)
        finally:
            con.close()

    def test_save_digest_and_manual_items(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_snowball_schema(con)
            state_path = self.home / "state.json"
            state_content = json.dumps({"seen": {"test": ["1"]}, "lastRun": "2026-06-27"}, ensure_ascii=False)
            state_path.write_text(state_content, encoding="utf-8")
            config_path = self.home / "config.json"
            config_content = json.dumps({"sources": [{"name": "直到一万点", "slug": "7845696728"}]}, ensure_ascii=False)
            config_path.write_text(config_content, encoding="utf-8")
            markdown = "# 雪球关注日报\n\n- 管我财：观点摘要"
            digest_dir = ensure_snowball_digest_dir(date(2026, 6, 27))
            self.assertEqual(digest_dir, self.root / "2026" / "06")
            saved_file = save_digest_markdown_file(markdown, date(2026, 6, 27))
            self.assertTrue(saved_file.exists())
            digest_id = save_snowball_digest(
                con,
                markdown=markdown,
                digest_date=date(2026, 6, 27),
                source="snowball-follow-skill",
                title="雪球关注日报",
                notes="测试导入",
            )
            digest = get_snowball_digest(con, digest_id)
            self.assertEqual(digest["title"], "雪球关注日报")
            self.assertEqual(digest["source"], "snowball-follow-skill")
            self.assertEqual(Path(digest["local_path"]).name, "2026-06-27_snowball_digest.md")
            self.assertEqual(Path(digest["local_path"]).parent.name, "06")
            self.assertEqual(Path(digest["local_path"]).parent.parent.name, "2026")
            self.assertTrue(Path(digest["local_path"]).exists())
            self.assertEqual(len(digest["content_hash"]), 64)
            self.assertEqual(digest["config_path"], str(config_path))
            self.assertEqual(len(digest["config_hash"]), 64)
            self.assertEqual(digest["state_path"], str(state_path))
            self.assertEqual(digest["item_count"], 0)
            self.assertEqual(digest["notes"], "测试导入")
            self.assertEqual(get_snowball_digest_root(), self.root)
            self.assertEqual(state_path.read_text(encoding="utf-8"), state_content)
            digests = list_snowball_digests(con)
            self.assertEqual(len(digests), 1)
            duplicate_id = save_snowball_digest(
                con,
                markdown=markdown,
                digest_date=date(2026, 6, 27),
                source="manual",
                title="重复日报",
            )
            self.assertEqual(duplicate_id, digest_id)
            self.assertEqual(len(list_snowball_digests(con)), 1)

            count = save_snowball_digest_items(
                con,
                digest_id,
                pd.DataFrame(
                    [
                        {
                            "author_name": "管我财",
                            "author_slug": "guanwocai",
                            "author_tag": "市场观点",
                            "post_url": "https://xueqiu.com/7845696728/123",
                            "post_id": "123",
                            "published_at": "2026-06-27 08:30:00",
                            "item_title": "关注海外产能",
                            "raw_text": "关注宁德时代海外产能。",
                            "mentioned_companies": "宁德时代",
                            "mentioned_symbols": "300750",
                            "topic_tags": "新能源",
                            "item_type": "opinion",
                            "summary": "关注海外产能。",
                            "sentiment": "positive",
                            "reliability_level": "B",
                            "is_rumor": False,
                            "materiality": "medium",
                            "action_suggestion": "research",
                            "selected_for_research": True,
                            "selected_for_premarket": False,
                            "human_note": "人工备注",
                        },
                        {"author_name": "", "summary": ""},
                    ]
                ),
            )
            self.assertEqual(count, 1)
            items = list_snowball_digest_items(con, digest_id)
            self.assertEqual(len(items), 1)
            self.assertEqual(items.iloc[0]["mentioned_symbols"], "300750")
            self.assertEqual(items.iloc[0]["item_type"], "opinion")
            self.assertEqual(items.iloc[0]["author_tag"], "市场观点")
            self.assertEqual(items.iloc[0]["post_id"], "123")
            self.assertEqual(items.iloc[0]["materiality"], "medium")
            self.assertTrue(bool(items.iloc[0]["selected_for_research"]))
            self.assertEqual(items.iloc[0]["human_note"], "人工备注")
            digest = get_snowball_digest(con, digest_id)
            self.assertEqual(digest["item_count"], 1)
            update_digest_item(con, items.iloc[0]["item_id"], {"summary": "更新摘要", "selected_for_premarket": True})
            updated_items = list_snowball_digest_items(con, digest_id)
            self.assertEqual(updated_items.iloc[0]["summary"], "更新摘要")
            self.assertTrue(bool(updated_items.iloc[0]["selected_for_premarket"]))

            export_markdown = generate_snowball_digest_markdown(con, digest_id)
            self.assertIn("高优先级跟踪", export_markdown)
            self.assertIn("按作者整理", export_markdown)
            self.assertIn("传闻与待验证", export_markdown)
            self.assertIn("300750", export_markdown)
            self.assertIn("股票 / 公司提及", export_markdown)
            csv_path = export_snowball_digest_items_csv(con, digest_id)
            self.assertTrue(csv_path.exists())

            research_payload = build_research_document_payload(con, digest_id, company_id="company-1", company_name="宁德时代")
            self.assertEqual(research_payload["company_id"], "company-1")
            self.assertEqual(research_payload["source_name"], "snowball-follow-skill")
            self.assertEqual(research_payload["snowball_digest_id"], digest_id)
            self.assertIn("管我财", research_payload["pasted_text"])
            self.assertEqual(
                optional_push_item_to_research_document(con, items.iloc[0]["item_id"]),
                {"status": "skipped", "reason": "research_documents table not found"},
            )

            count = save_digest_items(
                con,
                digest_id,
                pd.DataFrame(
                    [
                        {
                            "author_name": "测试作者",
                            "summary": "新的拆分条目。",
                            "reliability_level": "unknown",
                            "is_rumor": True,
                        }
                    ]
                ),
            )
            self.assertEqual(count, 1)
            items = list_snowball_digest_items(con, digest_id)
            self.assertEqual(len(items), 1)
            self.assertEqual(items.iloc[0]["author_name"], "测试作者")
            self.assertTrue(bool(items.iloc[0]["is_rumor"]))
            self.assertEqual(get_snowball_digest(con, digest_id)["item_count"], 1)
        finally:
            con.close()

    def test_digest_root_cannot_be_snowball_follow_home(self):
        os.environ["TRADE_REVIEW_SNOWBALL_DIGEST_ROOT"] = str(self.home / "archives")
        with self.assertRaises(ValueError):
            get_snowball_digest_root()
        os.environ["TRADE_REVIEW_SNOWBALL_DIGEST_ROOT"] = str(self.root)

    def test_split_digest_markdown(self):
        sources = [
            {"name": "陈达美股投资", "slug": "chenda", "tag": "美股投资达人"},
            {"name": "直到一万点", "slug": "7845696728", "tag": "科技成长观察"},
        ]
        markdown = """
# 雪球关注日报

## 陈达美股投资
- 看好英伟达($NVDA) 算力需求继续增长，认为AI服务器仍有机会。

## 直到一万点
- 据说宁德时代(300750) 有新订单，未经证实，需要核验。
- 市场情绪退潮，半导体存储方向出现分歧。
"""
        items = parse_snowball_digest_markdown(markdown, pd.DataFrame(sources))
        self.assertGreaterEqual(len(items), 3)
        self.assertTrue(parse_snowball_digest_markdown("", pd.DataFrame(sources)).empty)
        nvda = items[items["mentioned_symbols"].str.contains("NVDA", na=False)].iloc[0]
        self.assertEqual(nvda["author_slug"], "chenda")
        self.assertEqual(nvda["item_type"], "opinion")
        self.assertEqual(nvda["sentiment"], "positive")
        self.assertEqual(nvda["author_tag"], "美股投资达人")

        rumor = items[items["mentioned_symbols"].str.contains("300750", na=False)].iloc[0]
        self.assertEqual(rumor["author_slug"], "7845696728")
        self.assertEqual(rumor["mentioned_companies"], "宁德时代")
        self.assertEqual(rumor["item_type"], "rumor")
        self.assertTrue(bool(rumor["is_rumor"]))
        self.assertEqual(rumor["action_suggestion"], "verify")
        self.assertEqual(rumor["materiality"], "high")
        self.assertEqual(len(split_digest_markdown("无法拆分的整篇内容", [])), 1)

        fallback_items = parse_snowball_digest_markdown(
            """
- 网传某公司(SH600000) 新订单增长，但存在处罚风险。

- 北交所方向 BJ830799 放量，后续观察。
            """,
            pd.DataFrame(sources),
        )
        first = fallback_items.iloc[0]
        self.assertEqual(first["author_name"], "未识别")
        self.assertEqual(first["author_slug"], "")
        self.assertEqual(first["mentioned_symbols"], "600000")
        self.assertEqual(first["mentioned_companies"], "某公司")
        self.assertEqual(first["item_type"], "rumor")
        self.assertEqual(first["sentiment"], "mixed")
        self.assertEqual(first["materiality"], "high")
        self.assertEqual(first["action_suggestion"], "verify")
        self.assertTrue(fallback_items["mentioned_symbols"].str.contains("830799", na=False).any())

        rumor_keywords = parse_snowball_digest_markdown(
            "- 小作文称某链条有变化，传闻尚未核实。",
            pd.DataFrame(sources),
        )
        self.assertEqual(rumor_keywords.iloc[0]["item_type"], "rumor")
        self.assertTrue(bool(rumor_keywords.iloc[0]["is_rumor"]))

        long_text = "增长" * 130
        long_items = parse_snowball_digest_markdown(f"## 单独标题\n{long_text}", pd.DataFrame(sources))
        self.assertEqual(long_items.iloc[0]["item_title"], "单独标题")
        self.assertLessEqual(len(long_items.iloc[0]["summary"]), 200)


if __name__ == "__main__":
    unittest.main()
