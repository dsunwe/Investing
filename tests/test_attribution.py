import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trade_review.attribution import calculate_strategy_attribution


class AttributionTests(unittest.TestCase):
    def test_weighted_average_cost_strategy_pnl(self):
        trades = pd.DataFrame(
            [
                {
                    "trade_id": "b1",
                    "trade_date": "2026-01-02",
                    "trade_time": "10:00:00",
                    "security_code": "600000",
                    "security_name": "测试股票",
                    "side": "买入",
                    "price": 10.0,
                    "quantity": 100,
                    "amount": 1000.0,
                    "total_fee": 0.0,
                    "net_cash_flow": -1000.0,
                },
                {
                    "trade_id": "s1",
                    "trade_date": "2026-01-03",
                    "trade_time": "10:00:00",
                    "security_code": "600000",
                    "security_name": "测试股票",
                    "side": "卖出",
                    "price": 12.0,
                    "quantity": 100,
                    "amount": 1200.0,
                    "total_fee": 0.0,
                    "net_cash_flow": 1200.0,
                },
            ]
        )
        annotations = pd.DataFrame(
            [
                {"trade_id": "b1", "strategy_tag": "低吸", "planned": True},
                {"trade_id": "s1", "strategy_tag": "低吸", "planned": True},
            ]
        )
        prices = pd.DataFrame(
            [
                {"price_date": "2026-01-02", "security_code": "600000", "close": 11.0},
                {"price_date": "2026-01-03", "security_code": "600000", "close": 12.0},
            ]
        )
        nav = pd.DataFrame(
            [
                {"nav_date": "2026-01-02", "total_assets": 100000.0},
                {"nav_date": "2026-01-03", "total_assets": 100200.0},
            ]
        )
        result = calculate_strategy_attribution(trades, annotations, prices, nav)
        self.assertAlmostEqual(result.daily_pnl["total_pnl"].sum(), 200.0)
        self.assertAlmostEqual(result.summary.iloc[0]["realized_pnl"], 200.0)
        self.assertAlmostEqual(result.summary.iloc[0]["win_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()

