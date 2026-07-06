import tempfile
import unittest
from pathlib import Path

from apps.worker.autonomy_runner import RunnerLock, _sleep_with_heartbeat, run_autonomy_loop
from packages.storage.sqlite_store import SQLiteStateStore


class AutonomyRunnerTests(unittest.TestCase):
    def test_runner_completes_and_writes_status(self):
        with tempfile.TemporaryDirectory() as temp:
            state_path = Path(temp) / "state.db"
            result = run_autonomy_loop(
                cycles=1,
                interval_seconds=0,
                mode="paper",
                market_data_provider="simulated",
                state_path=state_path,
                audit_path=Path(temp) / "audit.jsonl",
                lock_path=Path(temp) / "runner.lock",
            )
            status = SQLiteStateStore(state_path).load_runner_status()
            self.assertEqual(result["cycles_completed"], 1)
            self.assertEqual(status["status"], "completed")

    def test_runner_lock_blocks_second_runner(self):
        with tempfile.TemporaryDirectory() as temp:
            lock_path = Path(temp) / "runner.lock"
            with RunnerLock(lock_path):
                with self.assertRaises(RuntimeError):
                    with RunnerLock(lock_path):
                        pass

    def test_sleep_with_heartbeat_writes_waiting_status(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SQLiteStateStore(Path(temp) / "state.db")
            _sleep_with_heartbeat(
                store,
                "runner",
                seconds=0.01,
                payload={"cycles_target": 2, "cycles_completed": 1, "interval_seconds": 0.01, "mode": "paper"},
                heartbeat_seconds=0.01,
            )
            status = store.load_runner_status("runner")
            self.assertEqual(status["status"], "waiting")
            self.assertEqual(status["cycles_completed"], 1)


if __name__ == "__main__":
    unittest.main()
