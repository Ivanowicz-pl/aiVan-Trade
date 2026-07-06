import tempfile
import unittest
from pathlib import Path

from apps.worker.long_run import run_long_paper
from apps.worker.multi_window import build_multi_window_report
from packages.analysis.reports import build_run_report
from packages.market_data.csv_provider import CsvMarketDataProvider


class CsvProviderAndReportsTests(unittest.TestCase):
    def test_csv_provider_replays_timestamp_batches(self):
        provider = CsvMarketDataProvider("data/market_data/sample_crypto.csv", allowlist=["BTC", "ETH"])
        first = provider.get_snapshots()
        second = provider.get_snapshots()
        self.assertEqual([item.asset for item in first], ["BTC", "ETH"])
        self.assertEqual(first[0].previous_price_pln, first[0].price_pln)
        self.assertGreater(second[0].momentum_bps, 0)

    def test_csv_provider_rejects_empty_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "empty.csv"
            path.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError):
                CsvMarketDataProvider(path)

    def test_long_run_returns_report(self):
        result = run_long_paper(
            cycles=2,
            interval_seconds=0,
            mode="paper",
            market_data_provider="simulated",
            starting_cash_pln=10000,
            risk_profile="paper_safe",
        )
        self.assertEqual(result["run"]["metrics"]["cycles"], 2)
        self.assertIn("production_gate", result["run"])

    def test_build_run_report_handles_empty_cycles(self):
        report = build_run_report("empty", [], 10000, 0, "simulated")
        self.assertEqual(report["metrics"]["cycles"], 0)
        self.assertIn("No cycles", report["observations"][0])

    def test_multi_window_aggregates_modes(self):
        report = build_multi_window_report([1, 2], 2, ["heuristic"], 10000, "simulated")
        self.assertIn("heuristic", report["aggregate"])
        self.assertEqual(report["aggregate"]["heuristic"]["windows"], 2)


if __name__ == "__main__":
    unittest.main()
