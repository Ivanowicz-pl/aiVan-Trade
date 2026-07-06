import tempfile
import unittest
from pathlib import Path

from packages.domain.models import now_iso
from packages.storage.sqlite_store import SQLiteStateStore
from packages.trader_intel.models import TraderSignal
from packages.trader_intel.normalizer import TraderSignalNormalizer
from packages.trader_intel.scoring import TraderOutcomeTracker, TraderScorer


class TraderIntelTests(unittest.TestCase):
    def test_ambiguous_text_is_not_actionable(self):
        normalizer = TraderSignalNormalizer(["BTC", "ETH"])
        result = normalizer.normalize("I would not short BTC here, but I would not long it either")
        self.assertEqual(result.asset, "BTC")
        self.assertFalse(result.actionable)
        self.assertGreater(result.ambiguity_score, 0.5)

    def test_outcome_uses_detected_price_and_costs(self):
        signal = TraderSignal(
            signal_id="sig",
            trader_id="trader",
            source="manual",
            asset="BTC",
            direction="bullish",
            raw_text="BTC long",
            published_at="2026-07-05T08:00:00+00:00",
            detected_at="2026-07-05T08:10:00+00:00",
            observed_price_pln=100.0,
            horizon_minutes=15,
            actionable=True,
        ).to_dict()
        tracker = TraderOutcomeTracker(cost_bps=20, min_move_bps=15)
        early = tracker.evaluate_due([signal], {"BTC": 103.0}, now="2026-07-05T08:20:00+00:00")
        due = tracker.evaluate_due([signal], {"BTC": 103.0}, now="2026-07-05T08:30:00+00:00")
        self.assertEqual(early, [])
        self.assertEqual(due[0].move_bps, 300.0)
        self.assertEqual(due[0].net_move_bps, 280.0)
        self.assertTrue(due[0].correct)

    def test_scorer_penalizes_small_sample(self):
        signal = TraderSignal(
            signal_id="sig",
            trader_id="trader",
            source="manual",
            asset="BTC",
            direction="bullish",
            raw_text="BTC long",
            published_at=now_iso(),
            detected_at=now_iso(),
            observed_price_pln=100.0,
            actionable=True,
        ).to_dict()
        score = TraderScorer().score(
            [signal],
            [
                {
                    "signal_id": "sig",
                    "trader_id": "trader",
                    "asset": "BTC",
                    "correct": True,
                    "net_move_bps": 100,
                }
            ],
        )[0]
        self.assertEqual(score.sample_quality, "weak")
        self.assertIn("sample_too_small", score.warnings)
        self.assertLess(score.final_score, 0.1)

    def test_sqlite_trader_intel_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SQLiteStateStore(Path(temp) / "state.db")
            signal = TraderSignal(
                signal_id="sig",
                trader_id="trader",
                source="manual",
                asset="BTC",
                direction="bullish",
                raw_text="BTC long",
                published_at=now_iso(),
                detected_at=now_iso(),
                observed_price_pln=100.0,
                actionable=True,
            ).to_dict()
            store.save_trader_signal(signal)
            outcome = {
                "signal_id": "sig",
                "trader_id": "trader",
                "asset": "BTC",
                "evaluated_at": now_iso(),
                "correct": True,
                "net_move_bps": 80,
            }
            store.save_trader_signal_outcome(outcome)
            store.save_trader_scores([{"trader_id": "trader", "final_score": 0.2}])
            summary = store.trader_intel_summary()
            self.assertEqual(summary["counts"]["signals"], 1)
            self.assertEqual(summary["counts"]["outcomes"], 1)
            self.assertEqual(summary["scores"][0]["trader_id"], "trader")


if __name__ == "__main__":
    unittest.main()
