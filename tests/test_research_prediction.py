import unittest

from packages.analysis.research_prediction import ResearchPredictionTracker
from packages.domain.models import Signal


class ResearchPredictionTrackerTests(unittest.TestCase):
    def test_tracks_bullish_prediction_accuracy(self):
        tracker = ResearchPredictionTracker(horizon_cycles=1, min_move_bps=10)
        tracker.observe_cycle([Signal("Public Research Agent", "public_research", "BTC", "bullish", 1.0, 0.7, ["x"])], {"BTC": 100})
        tracker.observe_cycle([], {"BTC": 102})
        summary = tracker.summary()
        self.assertEqual(summary["completed"], 1)
        self.assertEqual(summary["correct"], 1)

    def test_tracks_bearish_prediction_miss(self):
        tracker = ResearchPredictionTracker(horizon_cycles=1, min_move_bps=10)
        tracker.observe_cycle([Signal("Public Research Agent", "public_research", "ETH", "bearish", 1.0, 0.7, ["x"])], {"ETH": 100})
        tracker.observe_cycle([], {"ETH": 103})
        summary = tracker.summary()
        self.assertEqual(summary["completed"], 1)
        self.assertEqual(summary["correct"], 0)


if __name__ == "__main__":
    unittest.main()
