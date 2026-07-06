import unittest

from packages.analysis.benchmarks import BenchmarkTracker, benchmark_deltas
from packages.domain.models import MarketSnapshot


class BenchmarkTests(unittest.TestCase):
    def test_benchmark_tracker_values(self):
        tracker = BenchmarkTracker(1000, ["BTC", "ETH"])
        tracker.update([
            MarketSnapshot("BTC", 100, 100, 10, 0.8, 20),
            MarketSnapshot("ETH", 50, 50, 10, 0.8, 20),
        ])
        values = tracker.update([
            MarketSnapshot("BTC", 110, 100, 10, 0.8, 20),
            MarketSnapshot("ETH", 40, 50, 10, 0.8, 20),
        ])
        self.assertEqual(values["hold_cash"], 1000)
        self.assertEqual(values["buy_and_hold_btc"], 1100)
        self.assertEqual(values["buy_and_hold_eth"], 800)
        self.assertEqual(values["equal_weight_top20"], 950)

    def test_benchmark_deltas(self):
        deltas = benchmark_deltas(1010, {"hold_cash": 1000, "buy_and_hold_btc": 1030})
        self.assertEqual(deltas["hold_cash"], 10)
        self.assertEqual(deltas["buy_and_hold_btc"], -20)


if __name__ == "__main__":
    unittest.main()
