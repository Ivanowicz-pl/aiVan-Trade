from __future__ import annotations

import argparse
import time
from pathlib import Path

from apps.worker.engine import ArenaEngine
from packages.storage.sqlite_store import SQLiteStateStore


class RunnerLock:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.acquired = False

    def __enter__(self):
        if self.path.exists():
            raise RuntimeError(f"Runner lock already exists: {self.path}")
        self.path.write_text(str(time.time()), encoding="utf-8")
        self.acquired = True
        return self

    def __exit__(self, exc_type, exc, traceback):
        if self.acquired and self.path.exists():
            self.path.unlink()
        return False


def _sleep_with_heartbeat(
    store: SQLiteStateStore,
    runner_id: str,
    seconds: float,
    payload: dict,
    heartbeat_seconds: float = 60.0,
) -> None:
    remaining = max(0.0, seconds)
    while remaining > 0:
        store.save_runner_status(runner_id, "waiting", {**payload, "sleep_remaining_seconds": round(remaining, 2)})
        step = min(heartbeat_seconds, remaining)
        time.sleep(step)
        remaining -= step


def run_autonomy_loop(
    cycles: int,
    interval_seconds: float,
    mode: str,
    market_data_provider: str,
    state_path: str | Path,
    audit_path: str | Path,
    lock_path: str | Path,
    runner_id: str = "default",
    starting_cash_pln: float = 10000.0,
    risk_profile_name: str = "paper_safe",
) -> dict:
    store = SQLiteStateStore(state_path)
    results = []
    with RunnerLock(lock_path):
        store.save_runner_status(
            runner_id,
            "running",
            {"cycles_target": cycles, "cycles_completed": 0, "interval_seconds": interval_seconds, "mode": mode},
        )
        engine = ArenaEngine(
            audit_path=audit_path,
            state_path=state_path,
            market_data_provider=market_data_provider,
            starting_cash_pln=starting_cash_pln,
            risk_profile_name=risk_profile_name,
        )
        try:
            for index in range(cycles):
                result = engine.run_cycle(mode=mode)
                results.append(result)
                store.save_runner_status(
                    runner_id,
                    "running",
                    {
                        "cycles_target": cycles,
                        "cycles_completed": index + 1,
                        "last_cycle_id": result["cycle"]["cycle_id"],
                        "last_execution_status": result["execution_status"],
                        "interval_seconds": interval_seconds,
                        "mode": mode,
                    },
                )
                if index < cycles - 1 and interval_seconds > 0:
                    _sleep_with_heartbeat(
                        store,
                        runner_id,
                        interval_seconds,
                        {
                            "cycles_target": cycles,
                            "cycles_completed": index + 1,
                            "last_cycle_id": result["cycle"]["cycle_id"],
                            "last_execution_status": result["execution_status"],
                            "interval_seconds": interval_seconds,
                            "mode": mode,
                        },
                    )
            store.save_runner_status(
                runner_id,
                "completed",
                {"cycles_target": cycles, "cycles_completed": len(results), "interval_seconds": interval_seconds, "mode": mode},
            )
        except Exception as exc:
            store.save_runner_status(
                runner_id,
                "failed",
                {"cycles_target": cycles, "cycles_completed": len(results), "error": str(exc), "interval_seconds": interval_seconds, "mode": mode},
            )
            raise
    return {"runner_id": runner_id, "cycles_completed": len(results), "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run controlled autonomous paper cycles.")
    parser.add_argument("--cycles", type=int, default=96)
    parser.add_argument("--interval-seconds", type=float, default=900.0)
    parser.add_argument("--mode", default="paper", choices=["paper", "shadow", "backtest"])
    parser.add_argument("--market-data-provider", default="coinbase", choices=["simulated", "coingecko", "coinbase", "csv", "ohlcv_csv"])
    parser.add_argument("--state-path", default="data/state.db")
    parser.add_argument("--audit-path", default="data/audit.jsonl")
    parser.add_argument("--lock-path", default="data/runtime/autonomy_runner.lock")
    parser.add_argument("--runner-id", default="default")
    parser.add_argument("--starting-cash-pln", type=float, default=10000.0)
    parser.add_argument("--risk-profile-name", default="paper_safe")
    args = parser.parse_args()
    result = run_autonomy_loop(
        cycles=args.cycles,
        interval_seconds=args.interval_seconds,
        mode=args.mode,
        market_data_provider=args.market_data_provider,
        state_path=args.state_path,
        audit_path=args.audit_path,
        lock_path=args.lock_path,
        runner_id=args.runner_id,
        starting_cash_pln=args.starting_cash_pln,
        risk_profile_name=args.risk_profile_name,
    )
    print(result)


if __name__ == "__main__":
    main()
