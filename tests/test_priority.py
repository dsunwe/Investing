import sys
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402

from trade_review.priority import (  # noqa: E402
    calculate_item_priority,
    calculate_manual_source_rating,
    calculate_source_score,
    ensure_priority_schema,
    generate_daily_attention_markdown,
    generate_priority_board_markdown,
    get_daily_attention_board,
    get_premarket_priority_briefing,
    get_information_source,
    list_information_sources,
    list_priority_items,
    list_priority_tiers,
    list_source_manual_ratings,
    list_source_rating_criteria,
    list_source_rating_standards,
    recalculate_source_score_from_feedback,
    save_source_manual_rating,
    save_priority_feedback,
    sync_from_snowball_digest_items,
    tier_to_score,
    tier_from_score,
    upsert_information_source,
    upsert_priority_item,
    upsert_source_manual_rating,
    upsert_source_rating_criterion,
    upsert_source_rating_standard,
)


class PriorityModuleTests(unittest.TestCase):
    def connect(self):
        con = duckdb.connect(":memory:")
        self.addCleanup(con.close)
        return con

    def test_ensure_priority_schema_is_idempotent(self):
        con = self.connect()

        ensure_priority_schema(con)
        ensure_priority_schema(con)
        ensure_priority_schema(con)

        self.assertEqual(con.execute("SELECT COUNT(*) FROM priority_tiers").fetchone()[0], 5)

    def test_priority_tiers_initialize_five_levels(self):
        con = self.connect()
        ensure_priority_schema(con)

        tiers = list_priority_tiers(con)

        self.assertEqual(len(tiers), 5)
        self.assertEqual(tiers["tier_name"].tolist(), ["夯", "顶级", "人上人", "NPC", "拉完了"])

    def test_source_rating_standards_can_be_maintained(self):
        con = self.connect()
        ensure_priority_schema(con)

        standards = list_source_rating_standards(con)
        self.assertEqual(len(standards), 5)
        top = standards[standards["tier_code"] == "top"].iloc[0].to_dict()
        standard_id = upsert_source_rating_standard(
            con,
            {
                **top,
                "criteria": "长期稳定、有明确参考意义",
                "positive_examples": "观点可复盘",
                "negative_examples": "标题党",
                "default_action": "research",
                "active": True,
            },
        )
        updated = list_source_rating_standards(con)
        updated_top = updated[updated["standard_id"] == standard_id].iloc[0]

        self.assertEqual(updated_top["criteria"], "长期稳定、有明确参考意义")
        self.assertEqual(updated_top["positive_examples"], "观点可复盘")

    def test_source_rating_criteria_defaults_and_editing(self):
        con = self.connect()
        ensure_priority_schema(con)

        criteria = list_source_rating_criteria(con)

        self.assertEqual(len(criteria), 7)
        self.assertAlmostEqual(float(criteria["weight"].sum()), 1.0)
        self.assertEqual(
            set(criteria["criterion_code"]),
            {
                "historical_accuracy",
                "information_edge",
                "decision_helpfulness",
                "verifiability",
                "noise_risk",
                "timeliness",
                "discipline_friendliness",
            },
        )

        noise = criteria[criteria["criterion_code"] == "noise_risk"].iloc[0].to_dict()
        criterion_id = upsert_source_rating_criterion(
            con,
            {
                **noise,
                "weight": 0.12,
                "description": "是否制造冲动和无效信息",
                "scoring_guide": "0=安静克制，100=持续制造 FOMO",
            },
        )
        updated = list_source_rating_criteria(con)
        updated_noise = updated[updated["criterion_id"] == criterion_id].iloc[0]

        self.assertEqual(updated_noise["weight"], 0.12)
        self.assertEqual(updated_noise["description"], "是否制造冲动和无效信息")
        self.assertEqual(updated_noise["scoring_guide"], "0=安静克制，100=持续制造 FOMO")

    def test_calculate_manual_source_rating_uses_weighted_criteria(self):
        strong = calculate_manual_source_rating(
            {
                "historical_accuracy_score": 95,
                "information_edge_score": 90,
                "decision_helpfulness_score": 95,
                "verifiability_score": 90,
                "noise_risk_score": 5,
                "timeliness_score": 85,
                "discipline_friendliness_score": 95,
            }
        )
        weak = calculate_manual_source_rating(
            {
                "historical_accuracy_score": 20,
                "information_edge_score": 20,
                "decision_helpfulness_score": 25,
                "verifiability_score": 20,
                "noise_risk_score": 95,
                "timeliness_score": 20,
                "discipline_friendliness_score": 20,
            }
        )

        self.assertIn(strong["manual_tier"], {"夯", "顶级"})
        self.assertIn(weak["manual_tier"], {"NPC", "拉完了"})
        self.assertGreater(strong["manual_score"], weak["manual_score"])

    def test_tier_from_score_mapping(self):
        self.assertEqual(tier_from_score(90), "夯")
        self.assertEqual(tier_from_score(89.99), "顶级")
        self.assertEqual(tier_from_score(75), "顶级")
        self.assertEqual(tier_from_score(60), "人上人")
        self.assertEqual(tier_from_score(35), "NPC")
        self.assertEqual(tier_from_score(34.99), "拉完了")
        self.assertEqual(tier_to_score("夯"), 100)
        self.assertEqual(tier_to_score("顶级"), 80)

    def test_upsert_information_source_creates_and_updates(self):
        con = self.connect()
        ensure_priority_schema(con)

        source_id = upsert_information_source(
            con,
            {
                "source_name": "测试来源",
                "source_type": "big_v",
                "platform": "雪球",
                "handle": "tester",
                "default_tier": "NPC",
                "usefulness_score": 40,
                "verification_score": 40,
                "independence_score": 40,
                "noise_risk_score": 60,
                "active": True,
                "mute": False,
            },
        )
        created = get_information_source(con, source_id)
        self.assertIsNotNone(created)
        self.assertEqual(created["source_name"], "测试来源")

        updated_id = upsert_information_source(
            con,
            {
                "source_name": "测试来源更新",
                "source_type": "big_v",
                "platform": "雪球",
                "handle": "tester",
                "default_tier": "顶级",
                "usefulness_score": 90,
                "verification_score": 80,
                "independence_score": 70,
                "noise_risk_score": 10,
                "active": True,
                "mute": True,
            },
        )
        updated = get_information_source(con, updated_id)

        self.assertEqual(updated_id, source_id)
        self.assertEqual(updated["source_name"], "测试来源更新")
        self.assertTrue(updated["mute"])
        self.assertGreater(updated["current_score"], created["current_score"])

    def test_information_source_schema_migrates_manual_rating_fields(self):
        con = self.connect()
        con.execute(
            """
            CREATE TABLE information_sources (
                source_id VARCHAR PRIMARY KEY,
                source_name VARCHAR,
                source_type VARCHAR,
                platform VARCHAR,
                handle VARCHAR,
                homepage_url TEXT,
                default_tier VARCHAR,
                current_score DOUBLE,
                current_tier VARCHAR,
                main_topics TEXT,
                strengths TEXT,
                weaknesses TEXT,
                noise_risk_score INTEGER,
                usefulness_score INTEGER,
                verification_score INTEGER,
                independence_score INTEGER,
                active BOOLEAN,
                mute BOOLEAN,
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
            """
        )
        con.execute(
            """
            INSERT INTO information_sources (
                source_id, source_name, source_type, platform, handle,
                default_tier, current_score, current_tier, active, mute
            )
            VALUES ('legacy-source', 'Legacy Source', 'blogger', 'Snowball', 'legacy', 'npc', 35, 'npc', TRUE, FALSE)
            """
        )

        ensure_priority_schema(con)

        columns = {
            row[0]
            for row in con.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'main' AND table_name = 'information_sources'
                """
            ).fetchall()
        }
        for column in [
            "manual_score",
            "manual_tier",
            "manual_rating_reason",
            "historical_accuracy_score",
            "information_edge_score",
            "decision_helpfulness_score",
            "verifiability_score",
            "timeliness_score",
            "discipline_friendliness_score",
            "typical_use",
            "avoid_use",
            "premarket_visibility",
            "attention_policy",
            "last_manual_rating_date",
            "next_review_date",
            "rating_updated_at",
        ]:
            self.assertIn(column, columns)

        migrated = get_information_source(con, "legacy-source")
        self.assertEqual(migrated["premarket_visibility"], "only_high_priority")
        self.assertEqual(migrated["attention_policy"], "normal")

    def test_upsert_information_source_saves_manual_rating_fields(self):
        con = self.connect()
        ensure_priority_schema(con)

        source_id = upsert_information_source(
            con,
            {
                "source_name": "Manual Source",
                "source_type": "friend",
                "platform": "manual",
                "handle": "manual-source",
                "default_tier": "npc",
                "manual_score": 88,
                "manual_tier": "top",
                "manual_rating_reason": "high signal",
                "historical_accuracy_score": 90,
                "information_edge_score": 85,
                "decision_helpfulness_score": 80,
                "verifiability_score": 75,
                "noise_risk_score": 10,
                "timeliness_score": 70,
                "discipline_friendliness_score": 95,
                "typical_use": "premarket checklist",
                "avoid_use": "rumor chasing",
                "premarket_visibility": "always",
                "attention_policy": "must_watch",
                "next_review_date": date(2026, 7, 31),
            },
        )

        source = get_information_source(con, source_id)

        self.assertEqual(source["manual_tier"], "top")
        self.assertEqual(source["manual_score"], 88)
        self.assertEqual(source["manual_rating_reason"], "high signal")
        self.assertEqual(source["current_tier"], "top")
        self.assertEqual(source["current_score"], 88)
        self.assertEqual(source["premarket_visibility"], "always")
        self.assertEqual(source["attention_policy"], "must_watch")
        self.assertEqual(source["typical_use"], "premarket checklist")
        self.assertEqual(source["avoid_use"], "rumor chasing")

    def test_source_manual_rating_updates_source(self):
        con = self.connect()
        ensure_priority_schema(con)

        rating_id = upsert_source_manual_rating(
            con,
            {
                "source_name": "某朋友",
                "source_type": "friend",
                "platform": "朋友",
                "tier": "夯",
                "score": 92,
                "reason": "长期提醒有效",
                "noise_risk_score": 5,
                "usefulness_score": 95,
                "verification_score": 85,
                "independence_score": 80,
                "mute": False,
                "active": True,
            },
        )
        ratings = list_source_manual_ratings(con)
        source = list_information_sources(con)
        friend = source[source["source_name"] == "某朋友"].iloc[0]

        self.assertIn(rating_id, set(ratings["rating_id"].astype(str)))
        self.assertEqual(friend["current_tier"], "hang")
        self.assertEqual(friend["current_score"], 92)
        self.assertEqual(friend["manual_tier"], "hang")
        self.assertEqual(friend["manual_score"], 92)

    def test_save_source_manual_rating_inserts_history_and_updates_source(self):
        con = self.connect()
        ensure_priority_schema(con)
        source_id = self.create_source(con)

        rating_id = save_source_manual_rating(
            con,
            source_id,
            {
                "historical_accuracy_score": 95,
                "information_edge_score": 90,
                "decision_helpfulness_score": 95,
                "verifiability_score": 90,
                "noise_risk_score": 5,
                "timeliness_score": 85,
                "discipline_friendliness_score": 95,
                "rating_reason": "consistently useful",
                "typical_use": "premarket focus",
                "avoid_use": "none",
                "premarket_visibility": "always",
                "attention_policy": "must_watch",
            },
        )
        source = get_information_source(con, source_id)
        ratings = list_source_manual_ratings(con, source_id)

        self.assertIn(rating_id, set(ratings["rating_id"].astype(str)))
        self.assertEqual(source["attention_policy"], "must_watch")
        self.assertEqual(source["premarket_visibility"], "always")
        self.assertGreaterEqual(source["manual_score"], 90)
        self.assertEqual(source["manual_tier"], "hang")

    def test_calculate_source_score_noise_penalty(self):
        low_noise = calculate_source_score(
            {
                "default_tier": "顶级",
                "usefulness_score": 70,
                "verification_score": 70,
                "independence_score": 70,
                "noise_risk_score": 10,
            }
        )
        high_noise = calculate_source_score(
            {
                "default_tier": "顶级",
                "usefulness_score": 70,
                "verification_score": 70,
                "independence_score": 70,
                "noise_risk_score": 90,
            }
        )

        self.assertGreater(low_noise["score"], high_noise["score"])

    def test_calculate_item_priority_blocks_low_reliability_rumor(self):
        result = calculate_item_priority(
            {
                "source_tier": "顶级",
                "reliability_level": "D",
                "materiality": "high",
                "urgency": "today",
                "actionability": "actionable",
                "is_rumor": True,
                "is_noise": False,
            }
        )

        self.assertTrue(result["blocked_for_trading"])
        self.assertEqual(result["suggested_action"], "verify")
        self.assertEqual(result["block_reason"], "低可信传闻，不应作为直接交易依据")

    def test_upsert_priority_item_saves_item(self):
        con = self.connect()
        ensure_priority_schema(con)
        source_id = self.create_source(con)

        item_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": source_id,
                "source_name": "测试来源",
                "source_type": "big_v",
                "item_title": "测试信息",
                "summary": "用于保存测试",
                "reliability_level": "B",
                "materiality": "medium",
                "urgency": "today",
                "actionability": "watch",
            },
        )
        items = list_priority_items(con, item_date=date.today())

        self.assertIn(item_id, set(items["item_id"].astype(str)))

        rumor_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": source_id,
                "source_name": "测试来源",
                "source_type": "big_v",
                "item_title": "低可信传闻",
                "summary": "用于阻断测试",
                "item_category": "rumor",
                "reliability_level": "D",
                "materiality": "high",
                "urgency": "today",
                "actionability": "actionable",
                "is_rumor": True,
                "blocked_for_trading": False,
            },
        )
        blocked = con.execute(
            "SELECT blocked_for_trading, suggested_action, block_reason FROM priority_items WHERE item_id = ?",
            [rumor_id],
        ).fetchone()
        self.assertEqual(blocked, (True, "verify", "低可信传闻，不应作为直接交易依据"))

    def test_save_priority_feedback_saves_feedback(self):
        con = self.connect()
        ensure_priority_schema(con)
        source_id = self.create_source(con)
        item_id = self.create_item(con, source_id)

        feedback_id = save_priority_feedback(
            con,
            {
                "item_id": item_id,
                "source_id": source_id,
                "outcome": "correct",
                "helpfulness_score": 85,
                "noise_score": 5,
                "final_tier": "顶级",
                "lesson": "验证有效",
            },
        )
        stored = con.execute(
            "SELECT feedback_id, outcome, helpfulness_score FROM priority_feedback WHERE feedback_id = ?",
            [feedback_id],
        ).fetchone()

        self.assertEqual(stored, (feedback_id, "correct", 85))

    def test_recalculate_source_score_from_feedback_updates_source(self):
        con = self.connect()
        ensure_priority_schema(con)
        source_id = self.create_source(con)
        item_id = self.create_item(con, source_id)
        before = get_information_source(con, source_id)
        save_priority_feedback(
            con,
            {
                "item_id": item_id,
                "source_id": source_id,
                "outcome": "correct",
                "helpfulness_score": 95,
                "noise_score": 0,
                "final_tier": "夯",
            },
        )

        result = recalculate_source_score_from_feedback(con, source_id)
        after = get_information_source(con, source_id)
        snapshots = con.execute(
            "SELECT COUNT(*) FROM source_score_snapshots WHERE source_id = ?",
            [source_id],
        ).fetchone()[0]

        self.assertGreaterEqual(result["feedback_count"], 1)
        self.assertNotEqual(after["current_score"], before["current_score"])
        self.assertGreaterEqual(snapshots, 1)

    def test_sync_from_snowball_digest_items_missing_table_returns_zero(self):
        con = self.connect()
        ensure_priority_schema(con)

        self.assertEqual(sync_from_snowball_digest_items(con), 0)

    def test_generate_priority_board_markdown_has_all_tier_headings(self):
        con = self.connect()
        ensure_priority_schema(con)
        source_id = self.create_source(con)
        self.create_item(con, source_id)

        markdown = generate_priority_board_markdown(con, date.today())

        self.assertIn("## 夯", markdown)
        self.assertIn("## 顶级", markdown)
        self.assertIn("## 人上人", markdown)
        self.assertIn("## NPC", markdown)
        self.assertIn("## 拉完了", markdown)

    def test_premarket_priority_briefing_groups_items(self):
        con = self.connect()
        ensure_priority_schema(con)
        source_id = self.create_source(con)
        muted_source_id = upsert_information_source(
            con,
            {
                "source_name": "静音来源",
                "source_type": "big_v",
                "platform": "雪球",
                "handle": "muted",
                "default_tier": "拉完了",
                "mute": True,
            },
        )
        must_watch_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": source_id,
                "source_name": "测试来源",
                "item_title": "必须关注",
                "item_tier": "夯",
                "reliability_level": "A",
                "materiality": "high",
                "urgency": "today",
                "actionability": "watch",
            },
        )
        verify_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": source_id,
                "source_name": "测试来源",
                "item_title": "只核验",
                "item_category": "rumor",
                "is_rumor": True,
                "reliability_level": "D",
                "materiality": "high",
                "urgency": "today",
                "actionability": "actionable",
            },
        )
        filtered_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": muted_source_id,
                "source_name": "静音来源",
                "item_title": "静音过滤",
                "item_tier": "顶级",
                "reliability_level": "A",
                "materiality": "high",
                "urgency": "today",
                "actionability": "watch",
            },
        )

        briefing = get_premarket_priority_briefing(con, date.today())

        self.assertIn(must_watch_id, set(briefing["must_watch"]["item_id"].astype(str)))
        self.assertIn(verify_id, set(briefing["verify_only"]["item_id"].astype(str)))
        self.assertIn(filtered_id, set(briefing["filtered"]["item_id"].astype(str)))

    def test_premarket_priority_briefing_respects_source_attention_policy(self):
        con = self.connect()
        ensure_priority_schema(con)
        must_watch_source_id = upsert_information_source(
            con,
            {
                "source_name": "Must Watch Source",
                "source_type": "friend",
                "platform": "manual",
                "handle": "must-watch",
                "default_tier": "npc",
                "attention_policy": "must_watch",
                "premarket_visibility": "always",
            },
        )
        filtered_source_id = upsert_information_source(
            con,
            {
                "source_name": "Filtered Source",
                "source_type": "blogger",
                "platform": "manual",
                "handle": "filtered",
                "default_tier": "top",
                "attention_policy": "filter",
                "premarket_visibility": "hidden",
            },
        )
        must_watch_item_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": must_watch_source_id,
                "source_name": "Must Watch Source",
                "item_title": "Normal tier but forced visible",
                "item_tier": "elite",
                "reliability_level": "B",
                "materiality": "medium",
                "urgency": "today",
                "actionability": "watch",
            },
        )
        filtered_item_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": filtered_source_id,
                "source_name": "Filtered Source",
                "item_title": "High tier but hidden",
                "item_tier": "hang",
                "reliability_level": "A",
                "materiality": "high",
                "urgency": "today",
                "actionability": "watch",
            },
        )

        briefing = get_premarket_priority_briefing(con, date.today())

        self.assertIn(must_watch_item_id, set(briefing["must_watch"]["item_id"].astype(str)))
        self.assertIn(filtered_item_id, set(briefing["filtered"]["item_id"].astype(str)))
        self.assertNotIn(filtered_item_id, set(briefing["must_watch"]["item_id"].astype(str)))

    def test_get_daily_attention_board_groups_focus_verify_and_filter(self):
        con = self.connect()
        ensure_priority_schema(con)
        focus_source_id = self.create_source(con)
        muted_source_id = upsert_information_source(
            con,
            {
                "source_name": "Muted Source",
                "source_type": "blogger",
                "platform": "manual",
                "handle": "muted-daily",
                "default_tier": "bad",
                "attention_policy": "mute",
                "premarket_visibility": "muted",
                "mute": True,
            },
        )
        focus_item_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": focus_source_id,
                "source_name": "测试来源",
                "item_title": "High priority item",
                "item_tier": "hang",
                "reliability_level": "A",
                "materiality": "high",
                "urgency": "today",
                "actionability": "watch",
            },
        )
        verify_item_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": focus_source_id,
                "source_name": "测试来源",
                "item_title": "Low reliability rumor",
                "item_category": "rumor",
                "is_rumor": True,
                "reliability_level": "D",
                "materiality": "high",
                "urgency": "today",
                "actionability": "actionable",
            },
        )
        filter_item_id = upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": muted_source_id,
                "source_name": "Muted Source",
                "item_title": "Muted item",
                "item_tier": "top",
                "reliability_level": "A",
                "materiality": "high",
                "urgency": "today",
                "actionability": "watch",
            },
        )

        board = get_daily_attention_board(con, date.today())

        self.assertIn(focus_item_id, set(board["focus"]["item_id"].astype(str)))
        self.assertIn(verify_item_id, set(board["verify_only"]["item_id"].astype(str)))
        self.assertIn(filter_item_id, set(board["filter"]["item_id"].astype(str)))
        self.assertEqual(board["summary"]["focus_count"], len(board["focus"]))

    def test_generate_daily_attention_markdown_has_sections(self):
        con = self.connect()
        ensure_priority_schema(con)

        markdown = generate_daily_attention_markdown(con, date.today())

        self.assertIn("今日必须关注", markdown)
        self.assertIn("今日只核验不交易", markdown)
        self.assertIn("今日过滤 / 静音", markdown)

    def test_premarket_page_has_priority_import_guard(self):
        page_text = (ROOT / "pages" / "02_盘前计划.py").read_text(encoding="utf-8")

        self.assertIn("try:", page_text)
        self.assertIn("get_daily_attention_board", page_text)
        self.assertIn("信息优先级系统尚未启用", page_text)

    def create_source(self, con) -> str:
        return upsert_information_source(
            con,
            {
                "source_name": "测试来源",
                "source_type": "big_v",
                "platform": "雪球",
                "handle": "priority-test",
                "default_tier": "顶级",
                "usefulness_score": 75,
                "verification_score": 70,
                "independence_score": 70,
                "noise_risk_score": 20,
                "active": True,
                "mute": False,
            },
        )

    def create_item(self, con, source_id: str) -> str:
        return upsert_priority_item(
            con,
            {
                "item_date": date.today(),
                "source_id": source_id,
                "source_name": "测试来源",
                "source_type": "big_v",
                "item_title": "测试信息",
                "summary": "用于反馈和报告测试",
                "reliability_level": "B",
                "materiality": "high",
                "urgency": "today",
                "actionability": "watch",
            },
        )


if __name__ == "__main__":
    unittest.main()
