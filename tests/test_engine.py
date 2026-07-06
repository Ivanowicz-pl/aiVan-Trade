import tempfile
import unittest
import json
import sqlite3
import gc
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from apps.worker.engine import ArenaEngine
from packages.domain.models import MarketSnapshot
from packages.storage.sqlite_store import SQLiteStateStore


class EngineTests(unittest.TestCase):
    def test_cycle_records_audit_and_portfolio(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            audit_path = Path(temp) / "audit.jsonl"
            engine = ArenaEngine(audit_path=audit_path, market_data_provider="simulated")
            result = engine.run_cycle()
            self.assertIn(result["proposal"]["action"], {"buy", "sell", "no_trade"})
            self.assertTrue(audit_path.exists())
            self.assertTrue(engine.audit.verify_chain())
            self.assertIn("total_value_pln", result["portfolio"])
            self.assertIn("research_items", result)

    def test_shadow_does_not_execute(self):
        with tempfile.TemporaryDirectory() as temp:
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", market_data_provider="simulated")
            result = engine.run_cycle(mode="shadow")
            self.assertEqual(result["execution_status"], "shadow_no_execution")
            self.assertIsNone(result["order"])

    def test_llm_mode_falls_back_to_no_trade_without_api_key(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict("os.environ", {"TRADER_AGENT_MODE": "llm"}, clear=False):
                engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", market_data_provider="simulated")
                result = engine.run_cycle(mode="paper")
                self.assertEqual(result["proposal"]["action"], "no_trade")
                self.assertEqual(result["execution_status"], "no_trade")
                self.assertEqual(engine.state()["trader_agent_mode"], "llm")

    def test_market_data_error_finishes_as_no_trade(self):
        class BrokenProvider:
            def get_snapshots(self):
                raise RuntimeError("rate limited")

        with tempfile.TemporaryDirectory() as temp:
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", market_data_provider="simulated")
            engine.market_data = BrokenProvider()
            result = engine.run_cycle(mode="paper")
            self.assertEqual(result["proposal"]["action"], "no_trade")
            self.assertEqual(result["execution_status"], "market_data_unavailable_no_trade")
            self.assertTrue(engine.audit.verify_chain())

    def test_data_quality_blocks_bad_market_data(self):
        class BadProvider:
            def get_snapshots(self):
                return [MarketSnapshot("BTC", 100.0, 100.0, 999.0, 0.8, 70.0)]

        with tempfile.TemporaryDirectory() as temp:
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", market_data_provider="simulated")
            engine.market_data = BadProvider()
            result = engine.run_cycle(mode="paper")
            self.assertEqual(result["proposal"]["action"], "no_trade")
            self.assertEqual(result["execution_status"], "data_quality_blocked_no_trade")
            self.assertEqual(result["data_quality"]["status"], "blocked")
            self.assertTrue(engine.audit.verify_chain())

    def test_engine_normalizes_real_provider_momentum_to_previous_cycle(self):
        class DailyOpenProvider:
            def __init__(self):
                self.prices = [100.0, 101.0]
                self.index = 0

            def get_snapshots(self):
                price = self.prices[self.index]
                self.index += 1
                return [
                    MarketSnapshot(
                        "BTC",
                        price,
                        90.0,
                        1.0,
                        1.0,
                        100.0,
                        source="fake:daily-open",
                        is_real_data=True,
                    )
                ]

        with tempfile.TemporaryDirectory() as temp:
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", market_data_provider="simulated")
            engine.market_data = DailyOpenProvider()
            first = engine.run_cycle(mode="paper")
            second = engine.run_cycle(mode="paper")
            self.assertEqual(first["snapshots"][0]["previous_price_pln"], 100.0)
            self.assertEqual(first["snapshots"][0]["momentum_bps"], 0.0)
            self.assertEqual(second["snapshots"][0]["previous_price_pln"], 100.0)
            self.assertAlmostEqual(second["snapshots"][0]["momentum_bps"], 100.0)

    def test_state_marks_stale_runner_status(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            state_path = Path(temp) / "state.db"
            store = SQLiteStateStore(state_path)
            old_heartbeat = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
            store.save_runner_status(
                "runner",
                "running",
                {
                    "cycles_target": 96,
                    "cycles_completed": 4,
                    "interval_seconds": 60,
                    "mode": "paper",
                    "heartbeat_at": old_heartbeat,
                },
            )
            payload = store.load_runner_status("runner")
            payload["heartbeat_at"] = old_heartbeat
            with sqlite3.connect(state_path) as connection:
                connection.execute(
                    "update runner_status set heartbeat_at = ?, payload_json = ? where runner_id = ?",
                    (old_heartbeat, json.dumps(payload), "runner"),
                )
            engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", state_path=state_path, market_data_provider="simulated")
            runner = engine.state()["runner"]
            self.assertEqual(runner["status"], "stale")
            self.assertIn("heartbeat", runner["reason"])
            del engine
            del store
            gc.collect()


if __name__ == "__main__":
    unittest.main()
