import sys
import unittest
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trade_review.pre_market import (
    compute_personal_state_score,
    create_or_update_plan,
    ensure_pre_market_schema,
    generate_pre_market_markdown,
    get_latest_holdings,
    get_latest_nav_snapshot,
    infer_risk_level,
    latest_holding_template,
    latest_nav,
    lock_plan,
    recommend_go_no_go,
    save_candidates,
)


class PreMarketMvpTests(unittest.TestCase):
    def test_compute_personal_state_score_levels(self):
        high = compute_personal_state_score(
            {
                "sleep_hours": 8,
                "energy_score": 100,
                "focus_score": 100,
                "emotional_stability_score": 100,
                "anxiety_score": 0,
                "impulsiveness_score": 0,
                "fomo_score": 0,
                "revenge_trading_risk_score": 0,
                "time_available_score": 100,
            }
        )
        self.assertEqual(high["level"], "good")
        self.assertEqual(high["trading_permission"], "full")

        medium = compute_personal_state_score(
            {
                "sleep_hours": 6,
                "energy_score": 60,
                "focus_score": 60,
                "emotional_stability_score": 60,
                "anxiety_score": 40,
                "impulsiveness_score": 40,
                "fomo_score": 40,
                "revenge_trading_risk_score": 40,
                "time_available_score": 60,
            }
        )
        self.assertEqual(medium["level"], "normal")
        self.assertEqual(medium["trading_permission"], "reduced")

        low = compute_personal_state_score(
            {
                "sleep_hours": 0,
                "energy_score": 0,
                "focus_score": 0,
                "emotional_stability_score": 0,
                "anxiety_score": 100,
                "impulsiveness_score": 100,
                "fomo_score": 100,
                "revenge_trading_risk_score": 100,
                "time_available_score": 0,
            }
        )
        self.assertEqual(low["level"], "no_trade")
        self.assertEqual(low["trading_permission"], "no_trade")

    def test_infer_risk_level(self):
        self.assertEqual(infer_risk_level(80), "green")
        self.assertEqual(infer_risk_level(60), "yellow")
        self.assertEqual(infer_risk_level(40), "red")
        self.assertEqual(infer_risk_level(10), "black")

    def test_recommend_go_no_go(self):
        self.assertEqual(recommend_go_no_go(19, 80, None)["go_no_go"], "no_trade")
        self.assertEqual(recommend_go_no_go(80, 19, None)["go_no_go"], "no_trade")
        self.assertIn(recommend_go_no_go(80, 80, -0.09)["go_no_go"], {"sell_only", "no_trade"})
        self.assertIn(recommend_go_no_go(75, 80, None)["go_no_go"], {"go", "cautious"})

    def test_ensure_pre_market_schema_is_idempotent(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_pre_market_schema(con)
            ensure_pre_market_schema(con)

            for table in [
                "pre_market_plans",
                "personal_state_checkins",
                "daily_risk_controls",
                "pre_trade_candidates",
                "position_action_plans",
            ]:
                columns = con.execute(f"PRAGMA table_info('{table}')").df()
                self.assertFalse(columns.empty, table)
        finally:
            con.close()

    def test_generate_pre_market_markdown_with_candidate(self):
        con = duckdb.connect(":memory:")
        try:
            ensure_pre_market_schema(con)
            plan_id = create_or_update_plan(
                con,
                {
                    "account_id": "default",
                    "plan_date": date(2026, 1, 7),
                    "market_state": "震荡",
                    "market_score": 60,
                    "personal_state_score": 80,
                    "final_plan_summary": "只做计划内候选。",
                },
            )
            inserted = save_candidates(
                con,
                plan_id,
                pd.DataFrame(
                    [
                        {
                            "priority": "A",
                            "security_code": "600000",
                            "security_name": "候选交易",
                            "strategy_tag": "低吸",
                            "setup_type": "买入",
                            "trade_direction": "buy",
                            "thesis": "主线核心回踩",
                            "trigger_condition": "放量企稳",
                            "max_position_ratio": 0.1,
                        }
                    ]
                ),
            )
            self.assertEqual(inserted, 1)

            markdown = generate_pre_market_markdown(con, plan_id)
            self.assertIn("今日交易授权", markdown)
            self.assertIn("候选交易池", markdown)
            self.assertIn("候选交易", markdown)
        finally:
            con.close()

    def test_locked_plan_can_generate_markdown(self):
        con = duckdb.connect(":memory:")
        try:
            plan_id = create_or_update_plan(
                con,
                {
                    "account_id": "default",
                    "plan_date": date(2026, 1, 8),
                    "market_score": 70,
                    "personal_state_score": 80,
                    "final_plan_summary": "锁定后仍可生成报告。",
                },
            )
            lock_plan(con, plan_id)

            markdown = generate_pre_market_markdown(con, plan_id)
            self.assertIn("盘前交易授权书", markdown)
            self.assertIn("今日交易授权", markdown)
            self.assertIn("locked", markdown)
        finally:
            con.close()

    def test_strategy_rules_are_saved_to_plan(self):
        con = duckdb.connect(":memory:")
        try:
            plan_id = create_or_update_plan(
                con,
                {
                    "account_id": "default",
                    "plan_date": date(2026, 1, 9),
                    "market_score": 60,
                    "personal_state_score": 70,
                    "allowed_strategies": "低吸\n趋势",
                    "banned_strategies": "追高\n临盘冲动",
                    "no_trade_rules": "不买计划外\n亏损后不加仓",
                },
            )
            row = con.execute(
                """
                SELECT allowed_strategies, banned_strategies, no_trade_rules
                FROM pre_market_plans
                WHERE plan_id = ?
                """,
                [plan_id],
            ).fetchone()
            self.assertEqual(row[0], "低吸\n趋势")
            self.assertEqual(row[1], "追高\n临盘冲动")
            self.assertEqual(row[2], "不买计划外\n亏损后不加仓")
        finally:
            con.close()

    def test_low_personal_state_downgrades_go_no_go(self):
        con = duckdb.connect(":memory:")
        try:
            plan_id = create_or_update_plan(
                con,
                {
                    "account_id": "default",
                    "plan_date": date(2026, 1, 10),
                    "market_score": 85,
                    "personal_state_score": 30,
                },
            )
            go_no_go = con.execute(
                "SELECT go_no_go FROM pre_market_plans WHERE plan_id = ?",
                [plan_id],
            ).fetchone()[0]
            self.assertNotEqual(go_no_go, "go")
            self.assertIn(go_no_go, {"sell_only", "no_trade"})
        finally:
            con.close()

    def test_empty_database_safe_readers_do_not_raise(self):
        con = duckdb.connect(":memory:")
        try:
            nav = get_latest_nav_snapshot(con)
            self.assertIsNone(nav["nav_date"])
            self.assertEqual(nav["total_assets"], 0.0)
            self.assertIsNone(latest_nav(con))
            self.assertTrue(get_latest_holdings(con).empty)
            self.assertTrue(latest_holding_template(con).empty)
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
