from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from apps.worker.compare_agents import build_report


def build_multi_window_report(
    seeds: list[int],
    cycles: int,
    modes: list[str],
    starting_cash_pln: float,
    market_data_provider: str,
) -> dict:
    windows = [build_report(cycles, starting_cash_pln, seed, modes, market_data_provider) for seed in seeds]
    agent_rows: dict[str, list[dict]] = {mode: [] for mode in modes}
    for window in windows:
        for run in window["runs"]:
            agent_rows.setdefault(run["metrics"]["agent_mode"], []).append(run["metrics"])
    aggregate = {}
    for agent_mode, rows in agent_rows.items():
        if not rows:
            continue
        aggregate[agent_mode] = {
            "windows": len(rows),
            "avg_final_value_pln": round(mean(row["final_value_pln"] for row in rows), 2),
            "avg_total_return_pct": round(mean(row["total_return_pct"] for row in rows), 4),
            "avg_max_drawdown_pln": round(mean(row["max_drawdown_pln"] for row in rows), 2),
            "avg_trades": round(mean(row["trades"] for row in rows), 2),
            "positive_windows": sum(1 for row in rows if row["total_return_pln"] > 0),
        }
    winner = None
    if aggregate:
        winner = max(aggregate.items(), key=lambda item: (item[1]["avg_final_value_pln"], -item[1]["avg_max_drawdown_pln"]))[0]
    return {
        "cycles_per_window": cycles,
        "seeds": seeds,
        "market_data_provider": market_data_provider,
        "windows": windows,
        "aggregate": aggregate,
        "comparison": {
            "winner": winner,
            "reason": "Highest average final value, average drawdown as tie-breaker.",
        },
        "notes": [
            "Use simulated or CSV data for repeatable multi-window testing.",
            "Coinbase/CoinGecko are live read-only snapshots, so seed values do not create independent market windows.",
            "Passing this report is not permission for live trading.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run multi-window paper evaluation.")
    parser.add_argument("--seeds", nargs="+", type=int, default=[11, 22, 33, 44, 55])
    parser.add_argument("--cycles", type=int, default=100)
    parser.add_argument("--modes", nargs="+", default=["heuristic", "llm"])
    parser.add_argument("--starting-cash", type=float, default=10000.0)
    parser.add_argument("--market-data-provider", default="simulated", choices=["simulated", "coingecko", "coinbase", "csv", "ohlcv_csv"])
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    report = build_multi_window_report(args.seeds, args.cycles, args.modes, args.starting_cash, args.market_data_provider)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoded, encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
