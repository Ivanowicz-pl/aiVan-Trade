from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from apps.worker.engine import ArenaEngine
from packages.analysis.metrics import RunMetrics, calculate_run_metrics, compare_metrics


def run_research_variant(
    enabled: bool,
    cycles: int,
    starting_cash_pln: float,
    seed: int,
    market_data_provider: str,
    research_provider: str,
) -> dict:
    previous_enabled = os.environ.get("ENABLE_PUBLIC_WEB_RESEARCH")
    previous_provider = os.environ.get("RESEARCH_PROVIDER")
    os.environ["ENABLE_PUBLIC_WEB_RESEARCH"] = "true" if enabled else "false"
    os.environ["RESEARCH_PROVIDER"] = research_provider
    label = f"research_{'on' if enabled else 'off'}"
    try:
        with tempfile.TemporaryDirectory() as temp:
            engine = ArenaEngine(
                audit_path=Path(temp) / f"audit-{label}.jsonl",
                starting_cash_pln=starting_cash_pln,
                market_seed=seed,
                market_data_provider=market_data_provider,
            )
            results = engine.run_many(cycles, mode="paper")
            metrics = calculate_run_metrics(label, results, starting_cash_pln, engine.portfolio.fees_paid_pln)
            research_signal_count = sum(
                1
                for cycle in results
                for signal in cycle["signals"]
                if signal["signal_type"] in {"public_research", "research_empty", "research_error"}
            )
            return {
                "enabled": enabled,
                "metrics": metrics.to_dict(),
                "research_signal_count": research_signal_count,
                "latest_summary": {
                    "proposal": results[-1]["proposal"] if results else None,
                    "risk_decision": results[-1]["risk_decision"] if results else None,
                    "portfolio": results[-1]["portfolio"] if results else None,
                },
            }
    finally:
        if previous_enabled is None:
            os.environ.pop("ENABLE_PUBLIC_WEB_RESEARCH", None)
        else:
            os.environ["ENABLE_PUBLIC_WEB_RESEARCH"] = previous_enabled
        if previous_provider is None:
            os.environ.pop("RESEARCH_PROVIDER", None)
        else:
            os.environ["RESEARCH_PROVIDER"] = previous_provider


def build_report(cycles: int, starting_cash_pln: float, seed: int, market_data_provider: str, research_provider: str) -> dict:
    runs = [
        run_research_variant(False, cycles, starting_cash_pln, seed, market_data_provider, research_provider),
        run_research_variant(True, cycles, starting_cash_pln, seed, market_data_provider, research_provider),
    ]
    metrics = [RunMetrics(**run["metrics"]) for run in runs]
    return {
        "cycles": cycles,
        "starting_cash_pln": starting_cash_pln,
        "seed": seed,
        "market_data_provider": market_data_provider,
        "research_provider": research_provider,
        "runs": runs,
        "comparison": compare_metrics(metrics),
        "gate": {
            "research_promoted": False,
            "reason": "Research is advisory until it improves multi-window metrics after fees and drawdown.",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare paper trading with public research disabled/enabled.")
    parser.add_argument("--cycles", type=int, default=20)
    parser.add_argument("--starting-cash", type=float, default=10000.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--market-data-provider", default="simulated", choices=["simulated", "coingecko", "coinbase", "csv", "ohlcv_csv"])
    parser.add_argument("--research-provider", default="gdelt", choices=["gdelt", "cryptopanic", "all"])
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    report = build_report(args.cycles, args.starting_cash, args.seed, args.market_data_provider, args.research_provider)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoded, encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
