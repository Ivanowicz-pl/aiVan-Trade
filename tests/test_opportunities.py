import tempfile
import unittest
from pathlib import Path

from packages.analysis.opportunities import OpportunityRecorder
from packages.domain.models import MarketSnapshot, Signal
from packages.storage.sqlite_store import SQLiteStateStore


class OpportunityRecorderTests(unittest.TestCase):
    def test_records_candidate_blockers_and_cost_ratio(self):
        recorder = OpportunityRecorder(horizon_cycles=2)
        snapshots = [MarketSnapshot("BTC", 101.0, 100.0, 120.0, 0.05, 100.0, is_real_data=True)]
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bullish", 0.5, 0.6, ["momentum_bps=100"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.8, 0.65, ["volatility_bps=100"]),
        ]
        candidates = recorder.build_candidates("cycle", 0, signals, snapshots, "high_risk", 35)
        self.assertEqual(candidates[0]["asset"], "BTC")
        self.assertIn("expected_move_below_cost", candidates[0]["blockers"])
        self.assertFalse(candidates[0]["would_trade"])

    def test_evaluates_missed_opportunity_after_horizon(self):
        recorder = OpportunityRecorder(horizon_cycles=2, min_net_move_bps=25)
        candidate = {
            "cycle_id": "cycle",
            "asset": "BTC",
            "created_cycle_index": 0,
            "horizon_cycles": 2,
            "observed_price_pln": 100.0,
            "estimated_cost_bps": 45.0,
            "selected": False,
            "would_trade": False,
            "blockers": ["confidence_below_threshold"],
        }
        early = recorder.evaluate_due([candidate], {"BTC": 103.0}, 1)
        due = recorder.evaluate_due([candidate], {"BTC": 103.0}, 2)
        self.assertEqual(early, [])
        self.assertEqual(due[0]["net_move_bps"], 255.0)
        self.assertTrue(due[0]["missed_opportunity"])

    def test_sqlite_opportunity_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SQLiteStateStore(Path(temp) / "state.db")
            candidate = {
                "cycle_id": "cycle",
                "asset": "BTC",
                "created_cycle_index": 0,
                "selected": False,
                "would_trade": False,
                "blockers": ["confidence_below_threshold"],
            }
            outcome = {
                "cycle_id": "cycle",
                "asset": "BTC",
                "evaluated_cycle_index": 4,
                "missed_opportunity": True,
            }
            store.save_opportunity_candidates([candidate])
            store.save_opportunity_outcomes([outcome])
            summary = store.opportunity_summary()
            self.assertEqual(summary["counts"]["candidates"], 1)
            self.assertEqual(summary["counts"]["outcomes"], 1)
            self.assertEqual(summary["counts"]["missed_opportunities"], 1)


if __name__ == "__main__":
    unittest.main()
