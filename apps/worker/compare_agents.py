from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from apps.worker.engine import ArenaEngine
from packages.analysis.metrics import calculate_run_metrics, compare_metrics


def run_agent(agent_mode: str, cycles: int, starting_cash_pln: float, seed: int, market_data_provider: str) -> dict:
    previous_mode = os.environ.get("TRADER_AGENT_MODE")
    os.environ["TRADER_AGENT_MODE"] = agent_mode
    try:
        with tempfile.TemporaryDirectory() as temp:
            engine = ArenaEngine(
                audit_path=Path(temp) / f"audit-{agent_mode}.jsonl",
                starting_cash_pln=starting_cash_pln,
                market_seed=seed,
                market_data_provider=market_data_provider,
            )
            results = engine.run_many(cycles, mode="paper")
            metrics = calculate_run_metrics(agent_mode, results, starting_cash_pln, engine.portfolio.fees_paid_pln)
            latest = results[-1] if results else None
            latest_summary = None
            if latest:
                latest_summary = {
                    "action": latest["proposal"]["action"],
                    "asset": latest["proposal"]["asset"],
                    "strategy": latest["proposal"]["strategy"],
                    "risk_decision": latest["risk_decision"]["decision"],
                    "execution_status": latest["execution_status"],
                    "portfolio": latest["portfolio"],
                }
            return {"metrics": metrics.to_dict(), "latest_summary": latest_summary}
    finally:
        if previous_mode is None:
            os.environ.pop("TRADER_AGENT_MODE", None)
        else:
            os.environ["TRADER_AGENT_MODE"] = previous_mode


def build_report(cycles: int, starting_cash_pln: float, seed: int, modes: list[str], market_data_provider: str = "simulated") -> dict:
    runs = [run_agent(mode, cycles, starting_cash_pln, seed, market_data_provider) for mode in modes]
    # Rehydrate only the metric dataclass fields needed for compare without rerunning.
    from packages.analysis.metrics import RunMetrics

    metrics = [RunMetrics(**run["metrics"]) for run in runs]
    return {
        "cycles": cycles,
        "starting_cash_pln": starting_cash_pln,
        "seed": seed,
        "market_data_provider": market_data_provider,
        "runs": runs,
        "comparison": compare_metrics(metrics),
        "notes": [
            "LLM mode without OPENAI_API_KEY should mostly return no_trade.",
            "Same market seed is used for each run to make comparison fairer.",
            "This is paper-only and does not imply live trading performance.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare paper-trading agents.")
    parser.add_argument("--cycles", type=int, default=100)
    parser.add_argument("--starting-cash", type=float, default=10000.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--modes", nargs="+", default=["heuristic", "llm"])
    parser.add_argument("--output", default="")
    parser.add_argument("--market-data-provider", default="simulated", choices=["simulated", "coingecko", "coinbase", "csv", "ohlcv_csv"])
    args = parser.parse_args()
    report = build_report(args.cycles, args.starting_cash, args.seed, args.modes, args.market_data_provider)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoded, encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
