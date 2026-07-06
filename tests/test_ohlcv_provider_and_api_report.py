import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from apps.api.server import Handler
from apps.worker.engine import ArenaEngine
from packages.analysis.reports import build_run_report
from packages.market_data.ohlcv_csv import OhlcvCsvMarketDataProvider


class OhlcvProviderAndApiReportTests(unittest.TestCase):
    def test_ohlcv_provider_derives_market_snapshot_fields(self):
        provider = OhlcvCsvMarketDataProvider("data/market_data/sample_ohlcv_crypto.csv", allowlist=["BTC"])
        first = provider.get_snapshots()[0]
        second = provider.get_snapshots()[0]
        self.assertEqual(first.asset, "BTC")
        self.assertGreater(first.volatility_bps, 0)
        self.assertEqual(first.previous_price_pln, first.price_pln - 900)
        self.assertEqual(second.previous_price_pln, first.price_pln)

    def test_engine_supports_ohlcv_csv_provider(self):
        with tempfile.TemporaryDirectory() as temp:
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", market_data_provider="ohlcv_csv")
            result = engine.run_cycle(mode="backtest")
            self.assertEqual(result["snapshots"][0]["source"], "ohlcv_csv")

    def test_report_payload_is_json_serializable(self):
        report = build_run_report("test", [], 10000, 0, "ohlcv_csv")
        encoded = json.dumps(report)
        self.assertIn("production_gate", encoded)


if __name__ == "__main__":
    unittest.main()
