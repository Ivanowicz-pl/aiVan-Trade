import unittest

from packages.learning.journal import LearningJournal


class LearningJournalTests(unittest.TestCase):
    def test_learning_note_for_filled_negative_trade(self):
        result = {
            "cycle": {"cycle_id": "cycle"},
            "proposal": {"action": "buy", "asset": "BTC"},
            "risk_decision": {"decision": "approved", "reason": "ok"},
            "execution_status": "filled",
            "portfolio": {"unrealized_pnl_pln": -5, "max_drawdown_pln": 5},
            "benchmark_deltas": {"hold_cash": -5},
            "signals": [],
        }
        note = LearningJournal().review_cycle(result)
        self.assertIn("negative_unrealized", note["tags"])
        self.assertFalse(note["rule_change_allowed"])

    def test_learning_note_for_risk_rejection(self):
        result = {
            "cycle": {"cycle_id": "cycle"},
            "proposal": {"action": "buy", "asset": "BTC"},
            "risk_decision": {"decision": "rejected", "reason": "cooldown"},
            "execution_status": "risk_rejected",
            "portfolio": {"unrealized_pnl_pln": 0, "max_drawdown_pln": 0},
            "benchmark_deltas": {},
            "signals": [],
        }
        note = LearningJournal().review_cycle(result)
        self.assertIn("risk_rejected", note["tags"])


if __name__ == "__main__":
    unittest.main()
