import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trade_review.nav import calculate_daily_nav


class NavTests(unittest.TestCase):
    def test_fund_share_method_handles_external_flow(self):
        snapshots = pd.DataFrame(
            [
                {"snapshot_date": "2026-01-01", "total_assets": 100000, "cash": 100000, "stock_market_value": 0, "margin_debt": 0, "external_flow": 0},
                {"snapshot_date": "2026-01-02", "total_assets": 110000, "cash": 20000, "stock_market_value": 90000, "margin_debt": 0, "external_flow": 0},
                {"snapshot_date": "2026-01-03", "total_assets": 165000, "cash": 70000, "stock_market_value": 95000, "margin_debt": 0, "external_flow": 55000},
            ]
        )
        nav = calculate_daily_nav(snapshots)
        self.assertAlmostEqual(nav.iloc[0]["unit_nav"], 1.0)
        self.assertAlmostEqual(nav.iloc[1]["unit_nav"], 1.1)
        self.assertAlmostEqual(nav.iloc[2]["shares"], 150000.0)
        self.assertAlmostEqual(nav.iloc[2]["unit_nav"], 1.1)

    def test_multiple_accounts_have_independent_fund_units(self):
        snapshots = pd.DataFrame(
            [
                {"account_id": "A", "snapshot_date": "2026-01-01", "total_assets": 100000, "cash": 100000, "stock_market_value": 0, "margin_debt": 0, "external_flow": 0},
                {"account_id": "A", "snapshot_date": "2026-01-02", "total_assets": 110000, "cash": 110000, "stock_market_value": 0, "margin_debt": 0, "external_flow": 0},
                {"account_id": "B", "snapshot_date": "2026-01-01", "total_assets": 50000, "cash": 50000, "stock_market_value": 0, "margin_debt": 0, "external_flow": 0},
                {"account_id": "B", "snapshot_date": "2026-01-02", "total_assets": 55000, "cash": 55000, "stock_market_value": 0, "margin_debt": 0, "external_flow": 0},
            ]
        )
        nav = calculate_daily_nav(snapshots)
        latest = nav.sort_values(["account_id", "nav_date"]).groupby("account_id").tail(1)
        self.assertEqual(set(latest["account_id"]), {"A", "B"})
        self.assertAlmostEqual(latest[latest["account_id"].eq("A")].iloc[0]["fund_units"], 100000.0)
        self.assertAlmostEqual(latest[latest["account_id"].eq("B")].iloc[0]["fund_units"], 50000.0)


if __name__ == "__main__":
    unittest.main()
