import tempfile
import unittest
from pathlib import Path

from apps.worker.engine import ArenaEngine
from packages.domain.models import Fill
from packages.execution.portfolio import PaperPortfolio
from packages.storage.sqlite_store import SQLiteStateStore


class SQLiteStateStoreTests(unittest.TestCase):
    def test_portfolio_state_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.db"
            store = SQLiteStateStore(path)
            portfolio = PaperPortfolio.create(1000)
            portfolio.apply_fill(Fill("order", "BTC", "buy", 1.0, 100.0, 1.0, 0.5))
            store.save_cycle_result(
                {
                    "cycle": {"cycle_id": "cycle", "mode": "paper", "status": "finished", "started_at": "now", "finished_at": "now"},
                    "mode": "paper",
                    "risk_decision": {"proposal_id": "proposal", "decision": "approved", "reason": "ok"},
                    "order": None,
                    "fill": None,
                    "research_items": [],
                },
                portfolio,
            )
            restored = store.load_latest_portfolio()
            self.assertIsNotNone(restored)
            self.assertIn("BTC", restored.positions)
            self.assertEqual(store.counts()["cycle_results"], 1)

    def test_engine_restores_portfolio_and_cycles_from_state_store(self):
        with tempfile.TemporaryDirectory() as temp:
            state_path = Path(temp) / "state.db"
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", state_path=state_path, market_data_provider="simulated")
            first = engine.run_cycle()
            restored = ArenaEngine(audit_path=Path(temp) / "audit2.jsonl", state_path=state_path, market_data_provider="simulated")
            self.assertGreaterEqual(len(restored.cycles), 1)
            self.assertEqual(restored.cycles[-1]["cycle"]["cycle_id"], first["cycle"]["cycle_id"])
            self.assertAlmostEqual(restored.portfolio.cash_pln, engine.portfolio.cash_pln)

    def test_engine_restores_benchmark_tracker_state(self):
        with tempfile.TemporaryDirectory() as temp:
            state_path = Path(temp) / "state.db"
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", state_path=state_path, market_data_provider="simulated")
            engine.run_cycle()
            original_initial = dict(engine.benchmarks.initial_prices)
            restored = ArenaEngine(audit_path=Path(temp) / "audit2.jsonl", state_path=state_path, market_data_provider="simulated")
            self.assertEqual(restored.benchmarks.initial_prices, original_initial)

    def test_learning_note_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SQLiteStateStore(Path(temp) / "state.db")
            store.save_learning_note(
                {
                    "cycle_id": "cycle",
                    "asset": "BTC",
                    "action": "buy",
                    "execution_status": "filled",
                    "notes": ["note"],
                    "suggestions": ["suggestion"],
                    "tags": ["filled"],
                    "rule_change_allowed": False,
                }
            )
            notes = store.load_recent_learning_notes()
            self.assertEqual(notes[0]["cycle_id"], "cycle")
            self.assertFalse(notes[0]["rule_change_allowed"])
            self.assertEqual(store.counts()["learning_notes"], 1)

    def test_alert_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SQLiteStateStore(Path(temp) / "state.db")
            store.save_alert(
                {
                    "cycle_id": "cycle",
                    "severity": "critical",
                    "code": "data_quality_issue",
                    "message": "bad data",
                    "context": {},
                    "created_at": "now",
                }
            )
            alerts = store.load_recent_alerts()
            self.assertEqual(alerts[0]["code"], "data_quality_issue")
            self.assertEqual(store.counts()["alerts"], 1)


if __name__ == "__main__":
    unittest.main()
