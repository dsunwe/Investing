import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402

from trade_review.source_rating import (  # noqa: E402
    ensure_source_rating_schema,
    get_information_source,
    hard_delete_information_source,
    list_information_sources,
    list_source_rating_tiers,
    soft_delete_information_source,
    sync_sources_from_snowball_authors,
    tier_to_score,
    upsert_information_source,
)


REQUIRED_SOURCE_COLUMNS = {
    "source_id",
    "source_name",
    "source_type",
    "platform",
    "handle",
    "homepage_url",
    "global_tier",
    "global_score",
    "main_markets",
    "main_styles",
    "main_topics",
    "strengths",
    "weaknesses",
    "when_to_reference",
    "when_to_ignore",
    "premarket_visibility",
    "attention_policy",
    "mute",
    "active",
    "manual_note",
    "created_at",
    "updated_at",
}


class SourceRatingCoreTests(unittest.TestCase):
    def connect(self):
        con = duckdb.connect(":memory:")
        self.addCleanup(con.close)
        return con

    def test_ensure_source_rating_schema_is_idempotent(self):
        con = self.connect()

        ensure_source_rating_schema(con)
        ensure_source_rating_schema(con)
        ensure_source_rating_schema(con)

        self.assertEqual(con.execute("SELECT COUNT(*) FROM source_rating_tiers").fetchone()[0], 5)

    def test_core_schema_does_not_create_legacy_heavy_tables(self):
        con = self.connect()

        ensure_source_rating_schema(con)
        tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}

        self.assertIn("information_sources", tables)
        self.assertNotIn("source_domain_ratings", tables)
        self.assertNotIn("source_rating_history", tables)

    def test_information_sources_schema_has_required_columns(self):
        con = self.connect()

        ensure_source_rating_schema(con)
        columns = {row[1] for row in con.execute("PRAGMA table_info('information_sources')").fetchall()}

        self.assertTrue(REQUIRED_SOURCE_COLUMNS.issubset(columns))

    def test_source_rating_schema_does_not_seed_test_people(self):
        con = self.connect()

        ensure_source_rating_schema(con)
        sources = list_information_sources(con, active_only=False, include_muted=True)

        self.assertNotIn("自己", sources["source_name"].tolist())
        self.assertNotIn("Codex", sources["source_name"].tolist())
        self.assertNotIn("GPT", sources["source_name"].tolist())

    def test_information_sources_schema_adds_missing_columns(self):
        con = self.connect()
        con.execute(
            """
            CREATE TABLE information_sources (
                source_id VARCHAR PRIMARY KEY,
                source_name VARCHAR
            )
            """
        )

        ensure_source_rating_schema(con)
        columns = {row[1] for row in con.execute("PRAGMA table_info('information_sources')").fetchall()}

        self.assertTrue(REQUIRED_SOURCE_COLUMNS.issubset(columns))

    def test_source_rating_tiers_initialize_five_levels(self):
        con = self.connect()
        ensure_source_rating_schema(con)

        tiers = list_source_rating_tiers(con)

        self.assertEqual(len(tiers), 5)
        self.assertEqual(tiers["tier_name"].tolist(), ["夯爆了", "顶级", "人上人", "NPC", "拉完了"])

    def test_tier_score_mapping(self):
        self.assertEqual(tier_to_score("夯爆了"), 100)
        self.assertEqual(tier_to_score("顶级"), 80)
        self.assertEqual(tier_to_score("人上人"), 60)
        self.assertEqual(tier_to_score("NPC"), 35)
        self.assertEqual(tier_to_score("拉完了"), 10)

    def test_upsert_information_source_creates_source(self):
        con = self.connect()
        ensure_source_rating_schema(con)

        source_id = upsert_information_source(
            con,
            {
                "source_name": "测试高手",
                "source_type": "expert",
                "platform": "雪球",
                "handle": "test-handle",
                "global_tier": "顶级",
                "main_markets": "A股",
                "main_styles": "短线交易",
                "main_topics": "题材,情绪",
                "premarket_visibility": "always",
                "attention_policy": "must_watch",
                "mute": False,
                "active": True,
            },
        )

        source = get_information_source(con, source_id)

        self.assertIsNotNone(source)
        self.assertEqual(source["source_name"], "测试高手")
        self.assertEqual(source["global_score"], 80)

    def test_same_platform_and_handle_upsert_updates_source(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        source_id = upsert_information_source(
            con,
            {
                "source_name": "测试高手",
                "source_type": "expert",
                "platform": "雪球",
                "handle": "same-handle",
                "global_tier": "人上人",
                "active": True,
                "mute": False,
            },
        )

        updated_id = upsert_information_source(
            con,
            {
                "source_name": "测试高手改名",
                "source_type": "big_v",
                "platform": "雪球",
                "handle": "same-handle",
                "global_tier": "夯爆了",
                "strengths": "盘前线索质量高",
                "active": True,
                "mute": False,
            },
        )
        source = get_information_source(con, source_id)

        self.assertEqual(updated_id, source_id)
        self.assertEqual(source["source_name"], "测试高手改名")
        self.assertEqual(source["source_type"], "big_v")
        self.assertEqual(source["global_score"], 100)
        self.assertEqual(source["strengths"], "盘前线索质量高")

    def test_list_information_sources_filters_active_and_muted(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        active_id = upsert_information_source(
            con,
            {
                "source_name": "活跃来源",
                "source_type": "expert",
                "platform": "雪球",
                "handle": "active-source",
                "global_tier": "顶级",
                "active": True,
                "mute": False,
            },
        )
        muted_id = upsert_information_source(
            con,
            {
                "source_name": "静音来源",
                "source_type": "expert",
                "platform": "雪球",
                "handle": "muted-source",
                "global_tier": "顶级",
                "active": True,
                "mute": True,
            },
        )
        soft_delete_information_source(con, active_id)

        active_only = list_information_sources(con, active_only=True, include_muted=True)
        visible_only = list_information_sources(con, active_only=True, include_muted=False)

        self.assertNotIn(active_id, active_only["source_id"].tolist())
        self.assertIn(muted_id, active_only["source_id"].tolist())
        self.assertNotIn(muted_id, visible_only["source_id"].tolist())

    def test_list_information_sources_defaults_to_limit_500(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        for index in range(510):
            upsert_information_source(
                con,
                {
                    "source_name": f"批量来源{index:03d}",
                    "source_type": "expert",
                    "platform": "雪球",
                    "handle": f"bulk-{index:03d}",
                    "global_tier": "人上人",
                    "active": True,
                    "mute": False,
                },
            )

        rows = list_information_sources(con, active_only=False, include_muted=True)

        self.assertEqual(len(rows), 500)

    def test_list_information_sources_is_lightweight_but_get_returns_full_detail(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        long_note = "full detail " * 80
        source_id = upsert_information_source(
            con,
            {
                "source_name": "详情来源",
                "source_type": "expert",
                "platform": "雪球",
                "handle": "detail-source",
                "global_tier": "顶级",
                "strengths": long_note,
                "manual_note": long_note,
                "active": True,
                "mute": False,
            },
        )

        listed = list_information_sources(con, active_only=False, include_muted=True, limit=20)
        listed_row = listed[listed["source_id"] == source_id].iloc[0].to_dict()
        detail = get_information_source(con, source_id)

        self.assertLessEqual(len(listed_row["strengths"]), 240)
        self.assertIsNone(listed_row["manual_note"])
        self.assertEqual(detail["manual_note"], long_note.strip())

    def test_soft_delete_information_source_sets_inactive(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        source_id = upsert_information_source(
            con,
            {
                "source_name": "待删除高手",
                "source_type": "friend",
                "platform": "朋友",
                "global_tier": "NPC",
                "active": True,
                "mute": False,
            },
        )

        soft_delete_information_source(con, source_id)
        source = get_information_source(con, source_id)

        self.assertFalse(bool(source["active"]))

    def test_hard_delete_information_source_removes_source_and_related_rows(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        source_id = upsert_information_source(
            con,
            {
                "source_name": "Delete Me",
                "source_type": "expert",
                "platform": "test",
                "handle": "delete-me",
                "global_tier": "top",
                "active": True,
                "mute": False,
            },
        )
        other_id = upsert_information_source(
            con,
            {
                "source_name": "Keep Me",
                "source_type": "expert",
                "platform": "test",
                "handle": "keep-me",
                "global_tier": "top",
                "active": True,
                "mute": False,
            },
        )
        con.execute("CREATE TABLE source_domain_ratings (domain_rating_id VARCHAR, source_id VARCHAR, note TEXT)")
        con.execute("CREATE TABLE source_rating_history (history_id VARCHAR, person_id VARCHAR, note TEXT)")
        con.execute("INSERT INTO source_domain_ratings VALUES ('domain-delete', ?, 'delete')", [source_id])
        con.execute("INSERT INTO source_domain_ratings VALUES ('domain-keep', ?, 'keep')", [other_id])
        con.execute("INSERT INTO source_rating_history VALUES ('history-delete', ?, 'delete')", [source_id])
        con.execute("INSERT INTO source_rating_history VALUES ('history-keep', ?, 'keep')", [other_id])

        deleted = hard_delete_information_source(con, source_id)

        self.assertEqual(deleted["information_sources"], 1)
        self.assertEqual(deleted["source_domain_ratings"], 1)
        self.assertEqual(deleted["source_rating_history"], 1)
        self.assertIsNone(get_information_source(con, source_id))
        self.assertIsNotNone(get_information_source(con, other_id))
        self.assertEqual(con.execute("SELECT COUNT(*) FROM source_domain_ratings").fetchone()[0], 1)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM source_rating_history").fetchone()[0], 1)

    def test_sync_sources_from_snowball_authors_missing_table_returns_zero(self):
        con = self.connect()
        ensure_source_rating_schema(con)

        self.assertEqual(sync_sources_from_snowball_authors(con), 0)

    def test_sync_sources_from_snowball_authors_defaults_new_author(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        con.execute(
            """
            CREATE TABLE snowball_author_sources (
                author_name VARCHAR,
                author_slug VARCHAR,
                homepage_url TEXT,
                tag TEXT
            )
            """
        )
        con.execute(
            "INSERT INTO snowball_author_sources VALUES ('雪球作者A', '12345', 'https://xueqiu.com/12345', '投资观察')"
        )

        self.assertEqual(sync_sources_from_snowball_authors(con), 1)
        sources = list_information_sources(con, active_only=False, include_muted=True)
        author = sources[sources["handle"] == "12345"].iloc[0].to_dict()

        self.assertEqual(author["source_name"], "雪球作者A")
        self.assertEqual(author["source_type"], "big_v")
        self.assertEqual(author["platform"], "雪球")
        self.assertEqual(author["global_tier"], "elite")
        self.assertEqual(author["global_score"], 60)
        self.assertEqual(author["attention_policy"], "normal")
        self.assertEqual(author["premarket_visibility"], "matched_only")
        self.assertTrue(bool(author["active"]))
        self.assertFalse(bool(author["mute"]))

    def test_sync_sources_from_snowball_authors_keeps_existing_global_tier(self):
        con = self.connect()
        ensure_source_rating_schema(con)
        source_id = upsert_information_source(
            con,
            {
                "source_name": "已有雪球作者",
                "source_type": "big_v",
                "platform": "雪球",
                "handle": "99999",
                "global_tier": "夯爆了",
                "active": True,
                "mute": False,
            },
        )
        con.execute(
            """
            CREATE TABLE snowball_author_sources (
                author_name VARCHAR,
                author_slug VARCHAR,
                homepage_url TEXT,
                tag TEXT
            )
            """
        )
        con.execute(
            "INSERT INTO snowball_author_sources VALUES ('已有雪球作者', '99999', 'https://xueqiu.com/99999', '投资观察')"
        )

        self.assertEqual(sync_sources_from_snowball_authors(con), 1)
        source = get_information_source(con, source_id)

        self.assertEqual(source["global_tier"], "hang")
        self.assertEqual(source["global_score"], 100)


if __name__ == "__main__":
    unittest.main()
