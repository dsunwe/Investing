import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trade_review.db import connect
from trade_review.pre_market import (
    compute_personal_state_score,
    create_or_update_plan,
    ensure_pre_market_schema,
    evaluate_pre_market_plan,
    generate_pre_market_markdown,
    get_latest_holdings,
    get_latest_nav_snapshot,
    get_pre_market_plan,
    infer_risk_level,
    list_accounts,
    load_pre_market_candidates,
    load_pre_market_daily_risk_control,
    load_pre_market_personal_state_checkin,
    load_pre_market_position_action_plans,
    load_plan_by_date,
    load_pre_trade_candidates,
    lock_plan,
    lock_pre_market_plan,
    recommend_go_no_go,
    save_candidates,
    save_personal_checkin,
    save_pre_market_plan,
    save_position_actions,
    save_risk_controls,
)


class PremarketTests(unittest.TestCase):
    def _connect_temp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        return connect(Path(self.temp_dir.name) / "test.duckdb")

    def tearDown(self):
        temp_dir = getattr(self, "temp_dir", None)
        if temp_dir is not None:
            temp_dir.cleanup()

    def test_empty_database_markdown_does_not_crash(self):
        con = self._connect_temp()
        try:
            ensure_pre_market_schema(con)
            columns = con.execute("PRAGMA table_info('pre_market_plans')").df()["name"].tolist()
            self.assertIn("status", columns)
            self.assertIn("market_state", columns)
            self.assertIn("trading_permission", columns)
            self.assertIn("go_no_go", columns)
            checkin_columns = con.execute("PRAGMA table_info('personal_state_checkins')").df()["name"].tolist()
            self.assertIn("sleep_hours", checkin_columns)
            self.assertIn("energy_score", checkin_columns)
            self.assertIn("revenge_trading_risk_score", checkin_columns)
            risk_columns = con.execute("PRAGMA table_info('daily_risk_controls')").df()["name"].tolist()
            self.assertIn("daily_loss_limit_pct", risk_columns)
            self.assertIn("max_allowed_drawdown", risk_columns)
            self.assertIn("force_cash_condition", risk_columns)
            candidate_columns = con.execute("PRAGMA table_info('pre_trade_candidates')").df()["name"].tolist()
            self.assertIn("priority", candidate_columns)
            self.assertIn("information_reliability", candidate_columns)
            self.assertIn("expected_risk_amount", candidate_columns)
            action_columns = con.execute("PRAGMA table_info('position_action_plans')").df()["name"].tolist()
            self.assertIn("action_priority", action_columns)
            self.assertIn("thesis_status", action_columns)
            self.assertIn("risk_note", action_columns)
            self.assertEqual(list_accounts(con), ["默认账户"])
            markdown = generate_pre_market_markdown(con, date(2026, 1, 5), "默认账户")
            self.assertIn("状态: 未保存", markdown)
            self.assertIn("暂无净值记录", markdown)
        finally:
            con.close()

    def test_save_load_markdown_and_lock(self):
        con = self._connect_temp()
        plan_date = date(2026, 1, 5)
        try:
            plan_id = save_pre_market_plan(
                con,
                plan_date,
                "测试账户",
                {
                    "market_environment": "震荡",
                    "market_summary": "只做计划内交易",
                    "index_view": "缩量震荡",
                    "themes_to_watch": "AI\n半导体",
                    "risk_level": "中",
                    "risk_notes": "不追高",
                    "max_total_position": 0.5,
                    "max_single_position": 0.1,
                    "max_theme_ratio": 0.25,
                    "max_trades": 3,
                    "max_daily_loss": 0.02,
                    "weekly_loss_limit_pct": 0.05,
                    "max_allowed_drawdown": 0.12,
                    "stop_trading_condition": "当日亏损触及 2%",
                    "reduce_position_condition": "指数跌破关键位",
                    "force_cash_condition": "系统性风险释放",
                    "allowed_strategies": "低吸\n首板",
                    "forbidden_strategies": "临盘冲动追高",
                    "personal_energy": 7,
                    "personal_focus": 8,
                    "personal_emotion": "冷静",
                    "sleep_hours": 7.5,
                    "anxiety_score": 20,
                    "impulsiveness_score": 15,
                    "fomo_score": 10,
                    "revenge_trading_risk_score": 5,
                    "time_available_score": 80,
                    "personal_state_notes": "睡眠正常",
                    "plan_notes": "不到触发条件不动手",
                },
                candidates=[
                    {
                        "security_code": "600000",
                        "security_name": "测试股票",
                        "priority": "A",
                        "theme": "AI",
                        "strategy": "低吸",
                        "planned_action": "买入",
                        "information_source": "技术",
                        "information_reliability": "B",
                        "thesis": "回踩主线核心标的",
                        "trigger_condition": "回踩均线企稳",
                        "entry_zone_low": 10.2,
                        "entry_zone_high": 10.8,
                        "invalidation_condition": "跌破昨日低点",
                        "stop_loss_price": 9.8,
                        "target_price": 12.0,
                        "max_position": 0.1,
                        "planned_amount": 10000.0,
                        "expected_risk_amount": 500.0,
                        "notes": "只低吸",
                    }
                ],
                holding_plans=[
                    {
                        "security_code": "000001",
                        "security_name": "持仓股票",
                        "source_snapshot_date": plan_date,
                        "current_quantity": 1000,
                        "current_market_value": 12000,
                        "current_position_ratio": 0.12,
                        "plan_action": "持有",
                        "action_priority": "high",
                        "trigger_condition": "放量跌破支撑减仓",
                        "stop_loss_price": 11.5,
                        "take_profit_price": 13.2,
                        "thesis_status": "intact",
                        "risk_note": "跌破支撑先降仓",
                        "notes": "不加仓",
                    }
                ],
            )
            self.assertTrue(plan_id)
            stored = con.execute(
                "SELECT status, risk_level, market_state FROM pre_market_plans WHERE plan_id = ?",
                [plan_id],
            ).fetchone()
            self.assertEqual(stored, ("draft", "yellow", "震荡"))
            checkin = load_pre_market_personal_state_checkin(con, plan_id=plan_id)
            self.assertTrue(checkin["exists"])
            self.assertEqual(checkin["energy_score"], 70)
            self.assertEqual(checkin["focus_score"], 80)
            self.assertEqual(checkin["sleep_hours"], 7.5)
            risk_control = load_pre_market_daily_risk_control(con, plan_id=plan_id)
            self.assertTrue(risk_control["exists"])
            self.assertEqual(risk_control["daily_loss_limit_pct"], 0.02)
            self.assertEqual(risk_control["weekly_loss_limit_pct"], 0.05)
            self.assertEqual(risk_control["max_position_ratio"], 0.5)
            self.assertEqual(risk_control["max_single_stock_ratio"], 0.1)
            self.assertEqual(risk_control["max_theme_ratio"], 0.25)
            self.assertEqual(risk_control["max_new_trades"], 3)
            canonical_candidates = load_pre_trade_candidates(con, plan_id=plan_id)
            self.assertEqual(len(canonical_candidates), 1)
            self.assertEqual(canonical_candidates.iloc[0]["priority"], "A")
            self.assertEqual(canonical_candidates.iloc[0]["strategy_tag"], "低吸")
            self.assertEqual(canonical_candidates.iloc[0]["trade_direction"], "buy")
            self.assertEqual(canonical_candidates.iloc[0]["information_reliability"], "B")
            self.assertAlmostEqual(float(canonical_candidates.iloc[0]["planned_amount"]), 10000.0)
            compatible_candidates = load_pre_market_candidates(con, plan_id)
            self.assertEqual(compatible_candidates.iloc[0]["strategy"], "低吸")
            self.assertEqual(compatible_candidates.iloc[0]["planned_action"], "买入")
            action_plans = load_pre_market_position_action_plans(con, plan_id=plan_id)
            self.assertEqual(len(action_plans), 1)
            self.assertEqual(action_plans.iloc[0]["action"], "hold")
            self.assertEqual(action_plans.iloc[0]["action_priority"], "high")
            self.assertEqual(action_plans.iloc[0]["thesis_status"], "intact")
            self.assertEqual(action_plans.iloc[0]["risk_note"], "跌破支撑先降仓")

            plan = get_pre_market_plan(con, plan_date, "测试账户")
            self.assertTrue(plan["exists"])
            self.assertEqual(plan["market_environment"], "震荡")
            self.assertFalse(plan["is_locked"])
            self.assertEqual(plan["personal_energy"], 7)
            self.assertEqual(plan["personal_focus"], 8)

            evaluation = evaluate_pre_market_plan(con, plan_date, "测试账户")
            self.assertGreaterEqual(evaluation["score"]["total_score"], 70)

            markdown = generate_pre_market_markdown(con, plan_date, "测试账户")
            self.assertIn("只做计划内交易", markdown)
            self.assertIn("规则评分与建议", markdown)
            self.assertIn("每日风控授权", markdown)
            self.assertIn("测试股票", markdown)
            self.assertIn("持仓股票", markdown)

            lock_pre_market_plan(con, plan_date, "测试账户")
            locked_plan = get_pre_market_plan(con, plan_date, "测试账户")
            self.assertTrue(locked_plan["is_locked"])
            self.assertEqual(locked_plan["status"], "locked")

            with self.assertRaises(ValueError):
                save_pre_market_plan(con, plan_date, "测试账户", {"market_environment": "强势"})
        finally:
            con.close()

    def test_public_pre_market_api(self):
        con = self._connect_temp()
        try:
            self.assertEqual(get_latest_nav_snapshot(con)["total_assets"], 0.0)
            self.assertTrue(get_latest_holdings(con).empty)

            state = compute_personal_state_score(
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
            self.assertEqual(state, {"score": 100, "level": "good", "trading_permission": "full"})
            self.assertEqual(infer_risk_level(70), "green")
            self.assertEqual(infer_risk_level(49), "red")
            self.assertEqual(recommend_go_no_go(65, 70, -0.02)["go_no_go"], "cautious")
            self.assertEqual(recommend_go_no_go(80, 80, -0.13)["go_no_go"], "no_trade")

            plan_id = create_or_update_plan(
                con,
                {
                    "account_id": "default",
                    "plan_date": date(2026, 1, 6),
                    "market_state": "强势",
                    "market_score": 82,
                    "index_environment": "指数放量突破",
                    "current_direction": "主升",
                    "main_themes": "AI",
                    "key_risks": "高位分歧",
                    "key_opportunities": "核心回踩",
                    "allowed_strategies": "低吸",
                    "banned_strategies": "追高",
                    "no_trade_rules": "不买计划外",
                    "personal_state_score": 85,
                    "final_plan_summary": "只做核心",
                    "human_note": "轻仓试错",
                },
            )
            self.assertTrue(plan_id)
            self.assertEqual(load_plan_by_date(con, date(2026, 1, 6), "default")["plan_id"], plan_id)

            checkin_id = save_personal_checkin(
                con,
                plan_id,
                {
                    "sleep_hours": 7,
                    "energy_score": 80,
                    "focus_score": 75,
                    "emotional_stability_score": 85,
                    "anxiety_score": 20,
                    "impulsiveness_score": 10,
                    "fomo_score": 15,
                    "revenge_trading_risk_score": 5,
                    "time_available_score": 70,
                    "note": "状态稳定",
                },
            )
            self.assertTrue(checkin_id)
            risk_control_id = save_risk_controls(
                con,
                plan_id,
                {
                    "daily_loss_limit_pct": 0.02,
                    "weekly_loss_limit_pct": 0.05,
                    "max_allowed_drawdown": 0.1,
                    "max_position_ratio": 0.7,
                    "max_single_stock_ratio": 0.15,
                    "max_new_trades": 2,
                    "max_buy_trades": 2,
                },
            )
            self.assertTrue(risk_control_id)

            inserted_candidates = save_candidates(
                con,
                plan_id,
                pd.DataFrame(
                    [
                        {
                            "security_code": "600001",
                            "security_name": "候选股票",
                            "priority": "A",
                            "strategy_tag": "低吸",
                            "setup_type": "买入",
                            "trigger_condition": "回踩",
                        },
                        {"security_code": "", "security_name": ""},
                    ]
                ),
            )
            self.assertEqual(inserted_candidates, 1)
            inserted_actions = save_position_actions(
                con,
                plan_id,
                pd.DataFrame(
                    [
                        {
                            "security_code": "000002",
                            "security_name": "持仓股票",
                            "current_quantity": 100,
                            "current_market_value": 1000,
                            "action": "hold",
                            "action_priority": "medium",
                        }
                    ]
                ),
            )
            self.assertEqual(inserted_actions, 1)

            markdown = generate_pre_market_markdown(con, plan_id)
            self.assertIn("# 2026-01-06 盘前交易授权书", markdown)
            self.assertIn("## 6. 今日候选交易池", markdown)
            self.assertIn("候选股票", markdown)

            lock_plan(con, plan_id)
            with self.assertRaises(ValueError):
                create_or_update_plan(
                    con,
                    {"account_id": "default", "plan_date": date(2026, 1, 6), "market_state": "弱势"},
                )
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
