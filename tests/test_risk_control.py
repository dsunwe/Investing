import sys
import unittest
from datetime import date
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trade_review.risk_control import (  # noqa: E402
    calculate_drawdown_gear,
    calculate_final_risk_gear,
    calculate_current_drawdown,
    calculate_personal_risk_score,
    calculate_sleep_score,
    drawdown_gear,
    ensure_risk_control_schema,
    get_daily_drawdown_gear,
    get_daily_final_risk_control,
    get_daily_market_gear,
    get_daily_risk_assessment,
    get_risk_control_for_date,
    list_risk_table_records,
    list_risk_assessments,
    market_gear,
    personal_gear,
    personal_risk_gear,
    resolve_daily_drawdown_gear,
    risk_actions_by_gear,
    save_daily_risk_review,
    sleep_score_from_hours,
    upsert_daily_drawdown_gear,
    upsert_daily_final_risk_control,
    upsert_daily_market_gear,
    upsert_daily_personal_risk_checkin,
    upsert_daily_risk_assessment,
    upsert_drawdown_gear,
    upsert_final_risk_control,
    upsert_market_gear,
    upsert_personal_risk_checkin,
)


class RiskControlTests(unittest.TestCase):
    def connect(self):
        con = duckdb.connect(":memory:")
        self.addCleanup(con.close)
        return con

    def test_schema_is_idempotent(self):
        con = self.connect()

        ensure_risk_control_schema(con)
        ensure_risk_control_schema(con)

        tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
        self.assertIn("daily_personal_risk_checkins", tables)
        self.assertIn("daily_drawdown_gears", tables)
        self.assertIn("daily_market_gears", tables)
        self.assertIn("daily_final_risk_controls", tables)
        self.assertIn("daily_risk_reviews", tables)

        personal_columns = set(con.execute("PRAGMA table_info('daily_personal_risk_checkins')").df()["name"])
        drawdown_columns = set(con.execute("PRAGMA table_info('daily_drawdown_gears')").df()["name"])
        market_columns = set(con.execute("PRAGMA table_info('daily_market_gears')").df()["name"])
        final_columns = set(con.execute("PRAGMA table_info('daily_final_risk_controls')").df()["name"])
        expected_personal_columns = {
            "checkin_date",
            "account_id",
            "sleep_hours",
            "sleep_score",
            "energy_score",
            "emotion_score",
            "event_score",
            "fomo_score",
            "money_pressure_score",
            "plan_clarity_score",
            "noise_score",
            "discipline_score",
            "no_trade_acceptance_score",
            "personal_risk_score",
            "personal_gear",
            "veto_sleep_lt4",
            "veto_prev_loss_5",
            "veto_prev_loss_8",
            "veto_two_days_off_plan",
            "veto_major_event_recent",
            "veto_revenge_trading",
            "veto_uncontrollable_urge",
            "veto_min_gear",
            "veto_reasons",
            "notes",
        }
        self.assertTrue(expected_personal_columns.issubset(personal_columns))
        self.assertTrue(
            {
                "gear_date",
                "account_id",
                "equity",
                "high_watermark",
                "current_drawdown",
                "drawdown_gear",
                "source",
            }.issubset(drawdown_columns)
        )
        self.assertTrue(
            {
                "extreme_selloff",
                "liquidity_crisis",
                "major_range_break_warning",
                "extreme_market_risk",
                "extreme_risk_note",
            }.issubset(market_columns)
        )
        self.assertTrue(
            {
                "status",
                "normal_position_limit",
                "max_position_limit",
                "allow_new_position",
                "banned_actions",
                "required_actions",
                "fixed_reminder",
            }.issubset(final_columns)
        )

    def test_basic_gears(self):
        self.assertEqual(drawdown_gear(-0.02), 0)
        self.assertEqual(drawdown_gear(-0.07), 1)
        self.assertEqual(drawdown_gear(-0.13), 2)
        self.assertEqual(drawdown_gear(-0.19), 3)
        self.assertEqual(drawdown_gear(-0.24), 4)
        self.assertEqual(drawdown_gear(-0.30), 4)
        self.assertEqual(market_gear(95), 0)
        self.assertEqual(market_gear(80), 1)
        self.assertEqual(market_gear(55), 2)
        self.assertEqual(market_gear(35), 3)
        self.assertEqual(market_gear(20), 4)
        self.assertEqual(market_gear(None, market_gear_value=0), 0)
        self.assertEqual(market_gear(None, market_gear_value=3), 3)
        self.assertEqual(personal_gear(85), 1)
        self.assertEqual(personal_gear(65), 2)
        self.assertEqual(personal_gear(45), 3)
        self.assertEqual(personal_gear(20), 4)
        self.assertEqual(personal_risk_gear(0), 0)
        self.assertEqual(personal_risk_gear(20), 0)
        self.assertEqual(personal_risk_gear(21), 1)
        self.assertEqual(personal_risk_gear(36), 2)
        self.assertEqual(personal_risk_gear(51), 3)
        self.assertEqual(personal_risk_gear(66), 4)

    def test_personal_risk_score_rubric(self):
        self.assertEqual(sleep_score_from_hours(7), 0)
        self.assertEqual(sleep_score_from_hours(6.5), 5)
        self.assertEqual(sleep_score_from_hours(5.5), 10)
        self.assertEqual(sleep_score_from_hours(4.5), 15)

        result = calculate_personal_risk_score(
            {
                "sleep_hours": 5.5,
                "energy_status": "疲惫/头晕/反应慢",
                "emotion_status": "轻微焦虑/烦躁",
                "major_event_status": "有但已处理",
                "fomo_status": "明显想赚回来",
                "money_pressure_status": "有一点",
                "plan_clarity_status": "大概清楚",
                "noise_exposure_status": "看了一点",
                "yesterday_discipline_status": "轻微违规",
                "no_trade_acceptance_status": "有点难",
            }
        )

        self.assertEqual(result["sleep_score"], 10)
        self.assertEqual(result["energy_score"], 8)
        self.assertEqual(result["personal_risk_score"], 60)
        self.assertEqual(result["personal_state_score"], 40)
        self.assertEqual(result["personal_gear"], 3)

    def test_personal_veto_rules_raise_minimum_gear(self):
        result = calculate_personal_risk_score(
            {
                "personal_risk_score": 5,
                "sleep_hours": 3.5,
                "veto_prev_loss_8": True,
            }
        )
        self.assertEqual(result["personal_gear"], 3)
        self.assertEqual(result["veto_min_gear"], 3)
        self.assertIn("睡眠低于4小时", result["veto_reasons"])
        self.assertIn("前一日单日亏损超过-8%", result["veto_reasons"])

        uncontrollable = calculate_personal_risk_score({"fomo_status": "控制不住想出手"})
        self.assertEqual(uncontrollable["personal_gear"], 4)
        self.assertIn("控制不住想交易", uncontrollable["veto_reasons"])

    def test_drawdown_can_be_resolved_from_manual_equity(self):
        con = self.connect()
        ensure_risk_control_schema(con)

        values = resolve_daily_drawdown_gear(
            con,
            "A",
            date(2026, 1, 5),
            {"equity": 82000, "high_watermark": 100000},
        )

        self.assertAlmostEqual(calculate_current_drawdown(82000, 100000), -0.18)
        self.assertAlmostEqual(values["current_drawdown"], -0.18)
        self.assertEqual(values["drawdown_gear"], 3)
        self.assertEqual(values["source"], "manual")

    def test_drawdown_prefers_daily_nav_when_available(self):
        con = self.connect()
        ensure_risk_control_schema(con)
        con.execute(
            """
            CREATE TABLE daily_nav (
                nav_date DATE,
                account_id VARCHAR,
                total_assets DOUBLE
            )
            """
        )
        con.executemany(
            "INSERT INTO daily_nav VALUES (?, ?, ?)",
            [
                (date(2026, 1, 1), "A", 100000),
                (date(2026, 1, 2), "A", 120000),
                (date(2026, 1, 5), "A", 90000),
            ],
        )

        values = resolve_daily_drawdown_gear(
            con,
            "A",
            date(2026, 1, 5),
            {"equity": 1000, "high_watermark": 1000},
        )

        self.assertEqual(values["equity"], 90000)
        self.assertEqual(values["high_watermark"], 120000)
        self.assertAlmostEqual(values["current_drawdown"], -0.25)
        self.assertEqual(values["drawdown_gear"], 4)
        self.assertEqual(values["source"], "daily_nav")

    def test_final_gear_uses_max_of_three_gears(self):
        result = calculate_final_risk_gear(
            {
                "current_drawdown": -0.19,
                "market_score": 80,
                "personal_state_score": 85,
            }
        )

        self.assertEqual(result["drawdown_gear"], 3)
        self.assertEqual(result["market_gear"], 1)
        self.assertEqual(result["personal_gear"], 1)
        self.assertEqual(result["final_gear"], 3)
        self.assertEqual(result["risk_level"], "red")
        self.assertEqual(result["go_no_go"], "no_new_buy")

    def test_market_veto_forces_black_gear(self):
        result = calculate_final_risk_gear(
            {
                "current_drawdown": -0.01,
                "market_gear": 0,
                "personal_state_score": 90,
                "liquidity_crisis": True,
            }
        )

        self.assertEqual(result["market_gear"], 4)
        self.assertEqual(result["final_gear"], 4)
        self.assertEqual(result["risk_level"], "black")
        self.assertEqual(result["recommended_max_position_ratio"], 0.1)
        self.assertTrue(result["market_veto_triggered"])
        self.assertIn("流动性危机", result["market_veto_reasons"])

        range_break = calculate_final_risk_gear(
            {
                "current_drawdown": -0.01,
                "market_gear": 0,
                "personal_risk_score": 0,
                "major_range_break_warning": True,
                "extreme_risk_note": "指数中枢破位",
            }
        )
        self.assertEqual(range_break["market_gear"], 4)
        self.assertEqual(range_break["final_gear"], 4)
        self.assertTrue(range_break["extreme_market_risk"])
        self.assertEqual(range_break["extreme_risk_note"], "指数中枢破位")
        self.assertIn("大中枢破位预兆初期", range_break["market_veto_reasons"])

    def test_zero_final_gear_when_all_dimensions_are_normal(self):
        result = calculate_final_risk_gear(
            {
                "current_drawdown": -0.01,
                "market_gear": 0,
                "personal_risk_score": 0,
            }
        )
        self.assertEqual(result["drawdown_gear"], 0)
        self.assertEqual(result["market_gear"], 0)
        self.assertEqual(result["personal_gear"], 0)
        self.assertEqual(result["final_gear"], 0)
        self.assertEqual(result["risk_level"], "normal")
        self.assertEqual(result["status"], "正常")
        self.assertTrue(result["allow_new_position"])
        self.assertEqual(result["banned_actions"], "无计划外、无随意追高")
        self.assertEqual(result["required_actions"], "按计划交易")

    def test_final_gear_action_table_uses_normal_position_limit(self):
        first = calculate_final_risk_gear(
            {
                "current_drawdown": -0.07,
                "market_gear": 0,
                "personal_risk_score": 0,
                "normal_position_limit": 0.80,
            }
        )
        self.assertEqual(first["final_gear"], 1)
        self.assertEqual(first["status"], "第一次风控")
        self.assertAlmostEqual(first["max_position_limit"], 0.56)
        self.assertTrue(first["allow_new_position"])
        self.assertEqual(first["required_actions"], "降低进攻")

        second = calculate_final_risk_gear(
            {
                "current_drawdown": -0.13,
                "market_gear": 0,
                "personal_risk_score": 0,
                "normal_position_limit": 0.80,
            }
        )
        self.assertEqual(second["final_gear"], 2)
        self.assertAlmostEqual(second["max_position_limit"], 0.40)
        self.assertEqual(second["required_actions"], "只做核心模式")

        strict = calculate_final_risk_gear(
            {
                "current_drawdown": -0.19,
                "market_gear": 0,
                "personal_risk_score": 0,
                "normal_position_limit": 0.80,
            }
        )
        self.assertEqual(strict["final_gear"], 3)
        self.assertAlmostEqual(strict["max_position_limit"], 0.24)
        self.assertFalse(strict["allow_new_position"])
        self.assertEqual(strict["required_actions"], "只处理持仓，极少数A+机会小仓")

        black = calculate_final_risk_gear(
            {
                "current_drawdown": -0.30,
                "market_gear": 0,
                "personal_risk_score": 0,
                "normal_position_limit": 0.80,
            }
        )
        self.assertEqual(black["final_gear"], 4)
        self.assertAlmostEqual(black["max_position_limit"], 0.10)
        self.assertFalse(black["allow_new_position"])
        self.assertIn("补亏交易", black["banned_actions"])
        self.assertEqual(black["fixed_reminder"], "今天不是问我想不想交易，而是问我有没有资格交易。")

    def test_personal_checkin_upserts_by_account_and_date(self):
        con = self.connect()
        ensure_risk_control_schema(con)

        checkin_id = upsert_daily_personal_risk_checkin(
            con,
            {
                "account_id": "A",
                "checkin_date": date(2026, 1, 5),
                "sleep_hours": 3.5,
                "sleep_score": 15,
                "energy_score": 8,
                "emotion_score": 12,
                "event_score": 10,
                "fomo_score": 15,
                "money_pressure_score": 10,
                "plan_clarity_score": 10,
                "noise_score": 5,
                "discipline_score": 10,
                "no_trade_acceptance_score": 5,
                "veto_min_gear": 3,
                "notes": "睡眠不足，降低风险",
            },
        )
        same_id = upsert_daily_personal_risk_checkin(
            con,
            {
                "account_id": "A",
                "checkin_date": date(2026, 1, 5),
                "sleep_hours": 6,
                "personal_risk_score": 85,
                "veto_min_gear": 2,
                "notes": "更新",
            },
        )

        self.assertEqual(checkin_id, same_id)
        count = con.execute("SELECT COUNT(*) FROM daily_personal_risk_checkins").fetchone()[0]
        self.assertEqual(count, 1)
        row = con.execute(
            """
            SELECT sleep_hours, personal_risk_score, personal_state_score, personal_gear,
                   veto_sleep_lt4, veto_min_gear, veto_reasons, notes
            FROM daily_personal_risk_checkins
            """
        ).fetchone()
        self.assertEqual(row[0], 6)
        self.assertEqual(row[1], 85)
        self.assertEqual(row[2], 15)
        self.assertEqual(row[3], 4)
        self.assertFalse(row[4])
        self.assertEqual(row[5], 2)
        self.assertIn("手动最低个人风控", row[6])
        self.assertEqual(row[7], "更新")

    def test_upsert_and_list_assessment(self):
        con = self.connect()
        ensure_risk_control_schema(con)

        assessment_id = upsert_daily_risk_assessment(
            con,
            {
                "account_id": "A",
                "assessment_date": date(2026, 1, 5),
                "current_drawdown": -0.02,
                "normal_position_limit": 0.80,
                "market_score": 75,
                "sleep_hours": 3.5,
                "veto_min_gear": 3,
                "human_note": "按规则轻仓",
            },
        )
        self.assertTrue(assessment_id)

        row = get_daily_risk_assessment(con, date(2026, 1, 5), "A")
        self.assertIsNotNone(row)
        self.assertEqual(row["personal_risk_score"], 15)
        self.assertEqual(row["personal_state_score"], 85)
        self.assertEqual(row["personal_gear"], 3)
        self.assertEqual(row["final_gear"], 3)
        self.assertEqual(row["status"], "最严格风控")
        self.assertAlmostEqual(row["normal_position_limit"], 0.80)
        self.assertAlmostEqual(row["max_position_limit"], 0.24)
        self.assertFalse(row["allow_new_position"])
        self.assertEqual(row["required_actions"], "只处理持仓，极少数A+机会小仓")
        self.assertTrue(row["veto_sleep_lt4"])
        self.assertEqual(row["veto_min_gear"], 3)
        self.assertIn("睡眠低于4小时", row["personal_veto_reasons"])

        same_id = upsert_daily_risk_assessment(
            con,
            {
                "account_id": "A",
                "assessment_date": date(2026, 1, 5),
                "current_drawdown": -0.30,
                "market_score": 75,
                "personal_state_score": 70,
            },
        )
        self.assertEqual(same_id, assessment_id)
        updated = get_daily_risk_assessment(con, date(2026, 1, 5), "A")
        self.assertEqual(updated["final_gear"], 4)

        history = list_risk_assessments(con, "A")
        self.assertEqual(len(history), 1)

        for table_name in [
            "daily_personal_risk_checkins",
            "daily_drawdown_gears",
            "daily_market_gears",
            "daily_final_risk_controls",
        ]:
            count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            self.assertEqual(count, 1, table_name)

    def test_daily_risk_review_upserts_by_account_and_date(self):
        con = self.connect()
        ensure_risk_control_schema(con)

        review_id = save_daily_risk_review(
            con,
            {
                "account_id": "A",
                "review_date": date(2026, 1, 5),
                "final_gear": 3,
                "daily_return": -0.012,
                "max_intraday_drawdown": -0.025,
                "had_off_plan_trade": True,
                "violated_risk_gear": False,
                "influenced_by_external_info": True,
                "worst_mistake": "盘中受外部观点影响",
                "tomorrow_suggestion": "只按计划执行",
                "notes": "按风控复盘",
                "actual_risk_taken": True,
                "violated_control": False,
                "review_note": "按风控执行",
            },
        )
        same_id = save_daily_risk_review(
            con,
            {
                "account_id": "A",
                "review_date": date(2026, 1, 5),
                "final_gear": 4,
                "daily_return": -0.005,
                "max_intraday_drawdown": -0.010,
                "had_off_plan_trade": False,
                "violated_risk_gear": True,
                "influenced_by_external_info": False,
                "worst_mistake": "没有严格执行授权",
                "tomorrow_suggestion": "降到黑色风控",
                "notes": "复盘更新",
                "actual_risk_taken": False,
                "violated_control": False,
                "review_note": "复盘更新",
            },
        )

        self.assertEqual(review_id, same_id)
        count = con.execute("SELECT COUNT(*) FROM daily_risk_reviews").fetchone()[0]
        self.assertEqual(count, 1)
        row = con.execute(
            """
            SELECT final_gear, daily_return, max_intraday_drawdown, violated_risk_gear,
                   worst_mistake, tomorrow_suggestion, notes, review_note
            FROM daily_risk_reviews
            """
        ).fetchone()
        self.assertEqual(row[0], 4)
        self.assertAlmostEqual(row[1], -0.005)
        self.assertAlmostEqual(row[2], -0.010)
        self.assertTrue(row[3])
        self.assertEqual(row[4], "没有严格执行授权")
        self.assertEqual(row[5], "降到黑色风控")
        self.assertEqual(row[6], "复盘更新")
        self.assertEqual(row[7], "复盘更新")

        review_history = list_risk_table_records(con, "daily_risk_reviews", "A")
        self.assertEqual(len(review_history), 1)

    def test_component_tabs_can_save_separately(self):
        con = self.connect()
        ensure_risk_control_schema(con)

        drawdown_id = upsert_daily_drawdown_gear(
            con,
            {
                "account_id": "A",
                "gear_date": date(2026, 1, 5),
                "equity": 76000,
                "high_watermark": 100000,
                "force_manual": True,
            },
        )
        market_id = upsert_daily_market_gear(
            con,
            {
                "account_id": "A",
                "market_date": date(2026, 1, 5),
                "market_gear": 0,
                "extreme_selloff": True,
            },
        )
        upsert_daily_personal_risk_checkin(
            con,
            {
                "account_id": "A",
                "checkin_date": date(2026, 1, 5),
                "sleep_hours": 7,
                "personal_risk_score": 0,
            },
        )
        final_id = upsert_daily_final_risk_control(
            con,
            {
                "account_id": "A",
                "control_date": date(2026, 1, 5),
                "normal_position_limit": 0.8,
            },
        )

        self.assertTrue(drawdown_id)
        self.assertTrue(market_id)
        self.assertTrue(final_id)
        self.assertEqual(get_daily_drawdown_gear(con, date(2026, 1, 5), "A")["drawdown_gear"], 4)
        self.assertEqual(get_daily_market_gear(con, date(2026, 1, 5), "A")["market_gear"], 4)
        final_row = get_daily_final_risk_control(con, date(2026, 1, 5), "A")
        self.assertEqual(final_row["final_gear"], 4)
        self.assertAlmostEqual(final_row["max_position_limit"], 0.10)
        card_row = get_risk_control_for_date(con, date(2026, 1, 5), "A")
        self.assertEqual(card_row["final_gear"], 4)
        self.assertEqual(card_row["status"], "黑色风控")

    def test_01_calculate_sleep_score(self):
        self.assertEqual(calculate_sleep_score(7.0), 0)
        self.assertEqual(calculate_sleep_score(6.5), 5)
        self.assertEqual(calculate_sleep_score(5.5), 10)
        self.assertEqual(calculate_sleep_score(4.5), 15)

    def test_02_calculate_personal_risk_score(self):
        result = calculate_personal_risk_score(
            {
                "sleep_hours": 5.5,
                "energy_score": 8,
                "emotion_score": 6,
                "event_score": 5,
                "fomo_score": 10,
                "money_pressure_score": 5,
                "plan_clarity_score": 5,
                "noise_score": 3,
                "discipline_score": 5,
                "no_trade_acceptance_score": 3,
            }
        )
        self.assertEqual(result["personal_risk_score"], 60)
        self.assertEqual(result["personal_state_score"], 40)
        self.assertEqual(result["personal_gear"], 3)

    def test_03_personal_risk_score_to_personal_gear_mapping(self):
        self.assertEqual(personal_risk_gear(0), 0)
        self.assertEqual(personal_risk_gear(20), 0)
        self.assertEqual(personal_risk_gear(21), 1)
        self.assertEqual(personal_risk_gear(35), 1)
        self.assertEqual(personal_risk_gear(36), 2)
        self.assertEqual(personal_risk_gear(50), 2)
        self.assertEqual(personal_risk_gear(51), 3)
        self.assertEqual(personal_risk_gear(65), 3)
        self.assertEqual(personal_risk_gear(66), 4)

    def test_04_personal_veto_rules(self):
        sleep_veto = calculate_personal_risk_score({"sleep_hours": 3.5, "personal_risk_score": 0})
        self.assertEqual(sleep_veto["personal_gear"], 2)
        self.assertIn("睡眠低于4小时", sleep_veto["veto_reasons"])

        loss_veto = calculate_personal_risk_score({"personal_risk_score": 0, "veto_prev_loss_8": True})
        self.assertEqual(loss_veto["personal_gear"], 3)
        self.assertIn("前一日单日亏损超过-8%", loss_veto["veto_reasons"])

        urge_veto = calculate_personal_risk_score({"fomo_score": 15})
        self.assertEqual(urge_veto["personal_gear"], 4)
        self.assertIn("自己承认控制不住想交易", urge_veto["veto_reasons"])

    def test_05_calculate_drawdown_gear(self):
        self.assertEqual(calculate_drawdown_gear(-0.02), 0)
        self.assertEqual(calculate_drawdown_gear(-0.07), 1)
        self.assertEqual(calculate_drawdown_gear(-0.13), 2)
        self.assertEqual(calculate_drawdown_gear(-0.19), 3)
        self.assertEqual(calculate_drawdown_gear(-0.24), 4)

    def test_06_extreme_market_risk_sets_market_gear_4(self):
        self.assertEqual(market_gear(None, market_gear_value=0, extreme_selloff=True), 4)
        self.assertEqual(market_gear(None, market_gear_value=0, liquidity_crisis=True), 4)
        self.assertEqual(market_gear(None, market_gear_value=0, major_range_break_warning=True), 4)

    def test_07_final_gear_is_max_of_component_gears(self):
        result = calculate_final_risk_gear(
            {
                "current_drawdown": -0.13,
                "market_gear": 1,
                "personal_risk_score": 51,
            }
        )
        self.assertEqual(result["drawdown_gear"], 2)
        self.assertEqual(result["market_gear"], 1)
        self.assertEqual(result["personal_gear"], 3)
        self.assertEqual(result["final_gear"], 3)

    def test_08_risk_actions_by_gear(self):
        first = risk_actions_by_gear(1, {"normal_position_limit": 0.8})
        self.assertEqual(first["status"], "第一次风控")
        self.assertAlmostEqual(first["max_position_limit"], 0.56)
        self.assertTrue(first["allow_new_position"])

        black = risk_actions_by_gear(4, {"normal_position_limit": 0.8})
        self.assertEqual(black["status"], "黑色风控")
        self.assertAlmostEqual(black["max_position_limit"], 0.10)
        self.assertFalse(black["allow_new_position"])
        self.assertIn("新开仓", black["banned_actions"])

    def test_09_upsert_personal_risk_checkin(self):
        con = self.connect()
        ensure_risk_control_schema(con)
        record_id = upsert_personal_risk_checkin(
            con,
            {
                "account_id": "A",
                "checkin_date": date(2026, 1, 5),
                "sleep_hours": 5.5,
                "energy_score": 8,
                "fomo_score": 10,
            },
        )
        self.assertTrue(record_id)
        row = con.execute("SELECT personal_risk_score, personal_gear FROM daily_personal_risk_checkins").fetchone()
        self.assertEqual(row[0], 28)
        self.assertEqual(row[1], 2)

    def test_10_upsert_drawdown_gear(self):
        con = self.connect()
        ensure_risk_control_schema(con)
        record_id = upsert_drawdown_gear(
            con,
            {
                "account_id": "A",
                "gear_date": date(2026, 1, 5),
                "equity": 82000,
                "high_watermark": 100000,
                "force_manual": True,
            },
        )
        self.assertTrue(record_id)
        self.assertEqual(get_daily_drawdown_gear(con, date(2026, 1, 5), "A")["drawdown_gear"], 3)

    def test_11_upsert_market_gear(self):
        con = self.connect()
        ensure_risk_control_schema(con)
        record_id = upsert_market_gear(
            con,
            {
                "account_id": "A",
                "market_date": date(2026, 1, 5),
                "market_gear": 0,
                "liquidity_crisis": True,
            },
        )
        self.assertTrue(record_id)
        row = get_daily_market_gear(con, date(2026, 1, 5), "A")
        self.assertEqual(row["market_gear"], 4)
        self.assertTrue(row["market_veto_triggered"])

    def test_12_upsert_final_risk_control(self):
        con = self.connect()
        ensure_risk_control_schema(con)
        upsert_drawdown_gear(
            con,
            {
                "account_id": "A",
                "gear_date": date(2026, 1, 5),
                "current_drawdown": -0.13,
                "force_manual": True,
            },
        )
        upsert_market_gear(con, {"account_id": "A", "market_date": date(2026, 1, 5), "market_gear": 1})
        upsert_personal_risk_checkin(
            con,
            {
                "account_id": "A",
                "checkin_date": date(2026, 1, 5),
                "personal_risk_score": 51,
            },
        )
        record_id = upsert_final_risk_control(
            con,
            {
                "account_id": "A",
                "control_date": date(2026, 1, 5),
                "normal_position_limit": 0.8,
            },
        )
        self.assertTrue(record_id)
        row = get_risk_control_for_date(con, date(2026, 1, 5), "A")
        self.assertEqual(row["final_gear"], 3)
        self.assertAlmostEqual(row["max_position_limit"], 0.24)

    def test_13_get_risk_control_for_date_empty_db_does_not_crash(self):
        con = self.connect()
        self.assertIsNone(get_risk_control_for_date(con, date(2026, 1, 5), "A"))


if __name__ == "__main__":
    unittest.main()
