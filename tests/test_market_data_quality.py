import unittest
from datetime import datetime, timedelta, timezone

from packages.domain.models import MarketSnapshot
from packages.market_data.quality import MarketDataQualityChecker


class MarketDataQualityCheckerTests(unittest.TestCase):
    def snapshot(self, **overrides):
        data = {
            "asset": "BTC",
            "price_pln": 100.0,
            "previous_price_pln": 99.0,
            "spread_bps": 20.0,
            "volume_score": 0.8,
            "volatility_bps": 70.0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        data.update(overrides)
        return MarketSnapshot(**data)

    def test_ok_snapshot_passes(self):
        report = MarketDataQualityChecker().check([self.snapshot()])
        self.assertEqual(report.status, "ok")
        self.assertFalse(report.blocks_trading)

    def test_empty_snapshots_block_trading(self):
        report = MarketDataQualityChecker().check([])
        self.assertEqual(report.status, "blocked")
        self.assertTrue(report.blocks_trading)
        self.assertEqual(report.issues[0].code, "no_snapshots")

    def test_stale_snapshot_blocks_trading(self):
        stale = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        report = MarketDataQualityChecker(max_snapshot_age_seconds=60).check([self.snapshot(timestamp=stale)])
        self.assertEqual(report.status, "blocked")
        self.assertEqual(report.issues[0].code, "stale_data")

    def test_stale_single_asset_warns_and_filters_only_that_asset(self):
        stale = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        checker = MarketDataQualityChecker(max_snapshot_age_seconds=60)
        snapshots = [
            self.snapshot(asset="BTC"),
            self.snapshot(asset="ETC", timestamp=stale),
        ]
        report = checker.check(snapshots)
        usable = checker.filter_usable(snapshots, report)
        self.assertEqual(report.status, "warn")
        self.assertFalse(report.blocks_trading)
        self.assertEqual(report.blocked_assets, ["ETC"])
        self.assertEqual([snapshot.asset for snapshot in usable], ["BTC"])

    def test_extreme_jump_blocks_trading(self):
        report = MarketDataQualityChecker(max_abs_momentum_bps=1000).check(
            [self.snapshot(price_pln=200.0, previous_price_pln=100.0)]
        )
        self.assertEqual(report.status, "blocked")
        self.assertEqual(report.issues[0].code, "extreme_jump")

    def test_unparseable_timestamp_warns_without_blocking(self):
        report = MarketDataQualityChecker().check([self.snapshot(timestamp="not-a-date")])
        self.assertEqual(report.status, "warn")
        self.assertFalse(report.blocks_trading)
        self.assertEqual(report.issues[0].code, "unparseable_timestamp")


if __name__ == "__main__":
    unittest.main()
