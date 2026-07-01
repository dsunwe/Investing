import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trade_review.limit_up import add_next_day_returns, identify_limit_up_trades


class LimitUpTests(unittest.TestCase):
    def test_daily_limit_up_identification_and_next_day_returns(self):
        trades = pd.DataFrame(
            [
                {"trade_id": "t1", "trade_date": "2026-01-02", "security_code": "600000", "side": "买入", "price": 11.0},
            ]
        )
        annotations = pd.DataFrame([{"trade_id": "t1", "is_limit_up": False, "market_state": "强势", "strategy_tag": "打板", "sub_strategy_tag": "首封", "theme": "金融"}])
        prices = pd.DataFrame(
            [
                {"price_date": "2026-01-02", "security_code": "600000", "open": 10.5, "high": 11.0, "close": 11.0, "up_limit": 11.0},
                {"price_date": "2026-01-03", "security_code": "600000", "open": 11.2, "high": 11.5, "close": 11.1, "up_limit": 12.1},
            ]
        )
        limit_trades = identify_limit_up_trades(trades, annotations, prices)
        self.assertEqual(len(limit_trades), 1)
        enriched = add_next_day_returns(limit_trades, prices)
        self.assertAlmostEqual(enriched.iloc[0]["next_open_return"], 11.2 / 11.0 - 1)


if __name__ == "__main__":
    unittest.main()

