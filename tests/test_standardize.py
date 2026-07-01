import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trade_review.standardize import apply_mapping, infer_mapping, standardize_trades, validate_dataframe


class StandardizeTests(unittest.TestCase):
    def test_infer_mapping_for_chinese_trade_columns(self):
        df = pd.DataFrame(
            {
                "成交日期": ["2026-01-02"],
                "证券代码": ["600000"],
                "买卖标志": ["买入"],
                "成交价": [10.0],
                "成交数量": [100],
            }
        )
        mapping = infer_mapping(df.columns, "成交明细")
        self.assertEqual(mapping["成交日期"], "date")
        self.assertEqual(mapping["成交价"], "price")

    def test_standardize_trade_net_cash_flow(self):
        df = pd.DataFrame(
            {
                "成交日期": ["2026-01-02"],
                "证券代码": ["600000"],
                "买卖标志": ["买入"],
                "成交价": [10.0],
                "成交数量": [100],
                "佣金": [5],
            }
        )
        mapping = infer_mapping(df.columns, "成交明细")
        mapped = apply_mapping(df, mapping)
        out = standardize_trades(mapped, "银河证券", "batch", ["hash"])
        self.assertEqual(out.iloc[0]["side"], "买入")
        self.assertAlmostEqual(out.iloc[0]["amount"], 1000.0)
        self.assertAlmostEqual(out.iloc[0]["net_cash_flow"], -1005.0)
        self.assertAlmostEqual(out.iloc[0]["net_amount"], -1005.0)

    def test_validate_dataframe_reports_bad_trade_rows(self):
        df = pd.DataFrame(
            {
                "成交日期": ["bad-date"],
                "证券代码": ["600000"],
                "买卖标志": ["未知"],
                "成交价": ["abc"],
                "成交数量": [100],
            }
        )
        mapping = infer_mapping(df.columns, "成交明细")
        errors = validate_dataframe(df, mapping, "成交明细")
        self.assertGreaterEqual(len(errors), 3)


if __name__ == "__main__":
    unittest.main()
