import sys
import unittest
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trade_review.emotion_cycle import (  # noqa: E402
    build_cycle_stage_score_chart,
    build_momentum_potential_chart,
    ensure_emotion_cycle_schema,
    get_cycle_stage_score,
    get_daily_emotion_cycle,
    get_emotion_cycle_summary_for_premarket,
    get_latest_emotion_cycle,
    list_cycle_stage_mappings,
    MOMENTUM_SCORE_MAX,
    MOMENTUM_SCORE_MIN,
    upsert_daily_emotion_cycle,
)


class EmotionCycleTests(unittest.TestCase):
    def connect(self):
        con = duckdb.connect(":memory:")
        self.addCleanup(con.close)
        return con

    def test_ensure_schema_is_idempotent(self):
        con = self.connect()

        ensure_emotion_cycle_schema(con)
        ensure_emotion_cycle_schema(con)
        ensure_emotion_cycle_schema(con)

        tables = set(con.execute("SHOW TABLES").df()["name"].tolist())
        self.assertIn("cycle_stage_mappings", tables)
        self.assertIn("daily_emotion_cycle", tables)

    def test_stage_mappings_initialize_expected_stages(self):
        con = self.connect()
        ensure_emotion_cycle_schema(con)

        mappings = list_cycle_stage_mappings(con)

        expected = {
            "冰点期",
            "衰退期",
            "龙死亡期",
            "弱启动",
            "正常启动",
            "强启动",
            "转弱期",
            "主升期",
            "主升期延续",
            "半高潮期",
            "高潮期1",
            "高潮期2",
        }
        self.assertEqual(set(mappings["stage_name"].tolist()), expected)

    def test_get_cycle_stage_score(self):
        con = self.connect()
        ensure_emotion_cycle_schema(con)

        self.assertEqual(get_cycle_stage_score(con, "主升期延续"), 6)

    def test_upsert_daily_emotion_cycle_inserts_record(self):
        con = self.connect()

        record_id = upsert_daily_emotion_cycle(
            con,
            {
                "trade_date": date(2026, 1, 5),
                "account_id": "默认账户",
                "momentum_score": 8,
                "potential_score": 7,
                "cycle_stage": "主升期",
            },
        )
        record = get_daily_emotion_cycle(con, date(2026, 1, 5), "默认账户")

        self.assertEqual(record["record_id"], record_id)
        self.assertEqual(record["cycle_stage"], "主升期")
        self.assertEqual(record["cycle_stage_score"], 4)

    def test_upsert_daily_emotion_cycle_updates_same_account_and_date(self):
        con = self.connect()

        first_id = upsert_daily_emotion_cycle(
            con,
            {
                "trade_date": date(2026, 1, 5),
                "account_id": "默认账户",
                "momentum_score": 8,
                "potential_score": 7,
                "cycle_stage": "主升期",
            },
        )
        second_id = upsert_daily_emotion_cycle(
            con,
            {
                "trade_date": date(2026, 1, 5),
                "account_id": "默认账户",
                "momentum_score": 12,
                "potential_score": 10,
                "cycle_stage": "高潮期1",
                "leader_big_loss": True,
            },
        )

        record = get_daily_emotion_cycle(con, date(2026, 1, 5), "默认账户")
        count = con.execute("SELECT COUNT(*) FROM daily_emotion_cycle").fetchone()[0]

        self.assertEqual(first_id, second_id)
        self.assertEqual(count, 1)
        self.assertEqual(record["momentum_score"], 12)
        self.assertEqual(record["cycle_stage"], "高潮期1")
        self.assertEqual(record["cycle_stage_score"], 8)
        self.assertTrue(record["leader_big_loss"])

    def test_upsert_daily_emotion_cycle_accepts_negative_scores(self):
        con = self.connect()

        upsert_daily_emotion_cycle(
            con,
            {
                "trade_date": date(2026, 1, 8),
                "account_id": "默认账户",
                "momentum_score": -12,
                "potential_score": -10,
                "cycle_stage": "衰退期",
            },
        )
        record = get_daily_emotion_cycle(con, date(2026, 1, 8), "默认账户")

        self.assertEqual(record["momentum_score"], -12)
        self.assertEqual(record["potential_score"], -10)
        self.assertEqual(record["cycle_stage_score"], 1)

    def test_score_boundaries_can_be_saved(self):
        cases = [
            ("momentum_score", -12, 0),
            ("momentum_score", 12, 0),
            ("potential_score", 0, -10),
            ("potential_score", 0, 10),
        ]
        for index, (_, momentum, potential) in enumerate(cases, start=1):
            with self.subTest(momentum=momentum, potential=potential):
                con = self.connect()
                trade_date = date(2026, 1, index)
                upsert_daily_emotion_cycle(
                    con,
                    {
                        "trade_date": trade_date,
                        "account_id": "默认账户",
                        "momentum_score": momentum,
                        "potential_score": potential,
                        "cycle_stage": "衰退期",
                    },
                )
                record = get_daily_emotion_cycle(con, trade_date, "默认账户")
                self.assertEqual(record["momentum_score"], momentum)
                self.assertEqual(record["potential_score"], potential)

    def test_negative_scores_are_preserved_after_save(self):
        con = self.connect()

        upsert_daily_emotion_cycle(
            con,
            {
                "trade_date": date(2026, 1, 9),
                "account_id": "默认账户",
                "momentum_score": -5,
                "potential_score": -3,
                "cycle_stage": "衰退期",
            },
        )
        record = get_daily_emotion_cycle(con, date(2026, 1, 9), "默认账户")

        self.assertEqual(record["momentum_score"], -5)
        self.assertEqual(record["potential_score"], -3)

    def test_upsert_daily_emotion_cycle_rejects_out_of_range_scores(self):
        con = self.connect()

        with self.assertRaisesRegex(ValueError, "动能数值必须在 -12 到 12 之间"):
            upsert_daily_emotion_cycle(
                con,
                {
                    "trade_date": date(2026, 1, 8),
                    "account_id": "默认账户",
                    "momentum_score": -12.5,
                    "potential_score": 0,
                    "cycle_stage": "衰退期",
                },
            )

        with self.assertRaisesRegex(ValueError, "动能数值必须在 -12 到 12 之间"):
            upsert_daily_emotion_cycle(
                con,
                {
                    "trade_date": date(2026, 1, 8),
                    "account_id": "默认账户",
                    "momentum_score": 12.5,
                    "potential_score": 0,
                    "cycle_stage": "衰退期",
                },
            )

        with self.assertRaisesRegex(ValueError, "势能数值必须在 -10 到 10 之间"):
            upsert_daily_emotion_cycle(
                con,
                {
                    "trade_date": date(2026, 1, 8),
                    "account_id": "默认账户",
                    "momentum_score": 0,
                    "potential_score": -10.5,
                    "cycle_stage": "衰退期",
                },
            )

        with self.assertRaisesRegex(ValueError, "势能数值必须在 -10 到 10 之间"):
            upsert_daily_emotion_cycle(
                con,
                {
                    "trade_date": date(2026, 1, 8),
                    "account_id": "默认账户",
                    "momentum_score": 0,
                    "potential_score": 10.5,
                    "cycle_stage": "衰退期",
                },
            )

        self.assertEqual(con.execute("SELECT COUNT(*) FROM daily_emotion_cycle").fetchone()[0], 0)

    def test_get_latest_emotion_cycle_returns_latest_record(self):
        con = self.connect()
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 3), "account_id": "默认账户", "cycle_stage": "冰点期"})
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 6), "account_id": "默认账户", "cycle_stage": "正常启动"})

        latest = get_latest_emotion_cycle(con, "默认账户")

        self.assertEqual(pd.to_datetime(latest["trade_date"]).date(), date(2026, 1, 6))
        self.assertEqual(latest["cycle_stage"], "正常启动")

    def test_premarket_summary_uses_previous_available_close_record(self):
        con = self.connect()
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 3), "account_id": "默认账户", "cycle_stage": "冰点期"})
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 5), "account_id": "默认账户", "cycle_stage": "主升期延续"})
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 6), "account_id": "默认账户", "cycle_stage": "高潮期1"})

        summary = get_emotion_cycle_summary_for_premarket(con, date(2026, 1, 6), "默认账户")

        self.assertFalse(summary["is_exact_date"])
        self.assertTrue(summary["is_expected_source_date"])
        self.assertEqual(pd.to_datetime(summary["expected_source_date"]).date(), date(2026, 1, 5))
        self.assertEqual(pd.to_datetime(summary["source_date"]).date(), date(2026, 1, 5))
        self.assertEqual(summary["days_old"], 1)
        self.assertEqual(summary["cycle_stage_score"], 6)

    def test_premarket_summary_skips_weekend_to_latest_available_record(self):
        con = self.connect()
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 7, 3), "account_id": "默认账户", "cycle_stage": "正常启动"})

        summary = get_emotion_cycle_summary_for_premarket(con, date(2026, 7, 6), "默认账户")

        self.assertFalse(summary["is_exact_date"])
        self.assertFalse(summary["is_expected_source_date"])
        self.assertEqual(pd.to_datetime(summary["expected_source_date"]).date(), date(2026, 7, 5))
        self.assertEqual(pd.to_datetime(summary["source_date"]).date(), date(2026, 7, 3))
        self.assertEqual(summary["days_old"], 3)

    def test_build_momentum_potential_chart_returns_figure(self):
        con = self.connect()
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 5), "account_id": "默认账户", "momentum_score": -8, "potential_score": -7, "cycle_stage": "衰退期"})
        df = con.execute("SELECT * FROM daily_emotion_cycle").df()

        fig = build_momentum_potential_chart(df)

        self.assertEqual(len(fig.data), 2)
        self.assertEqual(list(fig.layout.yaxis.range), [MOMENTUM_SCORE_MIN, MOMENTUM_SCORE_MAX])
        self.assertEqual(fig.layout.xaxis.tickmode, "array")
        self.assertEqual(list(fig.layout.xaxis.ticktext), ["2026-01-05"])
        self.assertEqual(list(fig.data[0].x), [0])
        self.assertEqual(fig.data[0].y[0], -8)
        self.assertEqual(fig.data[1].y[0], -7)
        self.assertIn("momentum_score", fig.data[0].hovertemplate)
        self.assertIn("potential_score", fig.data[0].hovertemplate)
        self.assertIn("cycle_stage", fig.data[0].hovertemplate)
        self.assertIn("cycle_stage_score", fig.data[0].hovertemplate)
        self.assertTrue(any(getattr(shape, "y0", None) == 0 and getattr(shape, "y1", None) == 0 for shape in fig.layout.shapes))
        self.assertTrue(any(annotation.text == "中性线" for annotation in fig.layout.annotations))

    def test_build_cycle_stage_score_chart_returns_figure(self):
        con = self.connect()
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 5), "account_id": "默认账户", "momentum_score": 8, "potential_score": 7, "cycle_stage": "主升期"})
        df = con.execute("SELECT * FROM daily_emotion_cycle").df()

        fig = build_cycle_stage_score_chart(df)

        self.assertEqual(len(fig.data), 1)
        self.assertEqual(fig.layout.xaxis.tickmode, "array")
        self.assertEqual(list(fig.layout.xaxis.ticktext), ["2026-01-05"])
        self.assertEqual(list(fig.data[0].x), [0])

    def test_charts_only_use_manually_recorded_dates(self):
        con = self.connect()
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 8), "account_id": "默认账户", "momentum_score": 6, "potential_score": 5, "cycle_stage": "主升期"})
        upsert_daily_emotion_cycle(con, {"trade_date": date(2026, 1, 5), "account_id": "默认账户", "momentum_score": -8, "potential_score": -7, "cycle_stage": "衰退期"})
        df = con.execute("SELECT * FROM daily_emotion_cycle").df()

        momentum_fig = build_momentum_potential_chart(df)
        stage_fig = build_cycle_stage_score_chart(df)

        expected_dates = ["2026-01-05", "2026-01-08"]
        expected_positions = [0, 1]
        self.assertEqual(list(momentum_fig.data[0].x), expected_positions)
        self.assertEqual(list(momentum_fig.data[1].x), expected_positions)
        self.assertEqual(list(momentum_fig.layout.xaxis.tickvals), expected_positions)
        self.assertEqual(list(momentum_fig.layout.xaxis.ticktext), expected_dates)
        self.assertNotIn("03:00", list(momentum_fig.layout.xaxis.ticktext))
        self.assertEqual(list(stage_fig.data[0].x), expected_positions)
        self.assertEqual(list(stage_fig.layout.xaxis.tickvals), expected_positions)
        self.assertEqual(list(stage_fig.layout.xaxis.ticktext), expected_dates)
        self.assertNotIn("03:00", list(stage_fig.layout.xaxis.ticktext))


if __name__ == "__main__":
    unittest.main()
