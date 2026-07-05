import importlib
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class ProjectStructureTests(unittest.TestCase):
    def test_backend_package_is_present(self):
        package_dir = ROOT / "src" / "trade_review"
        self.assertTrue(package_dir.exists(), "src/trade_review 后端包目录缺失")
        self.assertTrue((package_dir / "__init__.py").exists(), "src/trade_review/__init__.py 缺失")

    def test_required_backend_modules_import(self):
        modules = [
            "trade_review.backtest",
            "trade_review.attribution",
            "trade_review.company_research",
            "trade_review.config",
            "trade_review.db",
            "trade_review.importer",
            "trade_review.limit_up",
            "trade_review.maintenance",
            "trade_review.nav",
            "trade_review.performance",
            "trade_review.pre_market",
            "trade_review.premarket",
            "trade_review.reconciliation",
            "trade_review.research",
            "trade_review.reports",
            "trade_review.risk_control",
            "trade_review.sample_data",
            "trade_review.schema",
            "trade_review.standardize",
            "trade_review.ui",
        ]
        for module in modules:
            with self.subTest(module=module):
                importlib.import_module(module)


if __name__ == "__main__":
    unittest.main()
