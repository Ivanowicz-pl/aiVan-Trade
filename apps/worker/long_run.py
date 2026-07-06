from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from apps.worker.engine import ArenaEngine
from packages.analysis.reports import build_run_report


def run_long_paper(
    cycles: int,
    interval_seconds: float,
    mode: str,
    market_data_provider: str,
    starting_cash_pln: float,
    risk_profile: str,
) -> dict:
    engine = ArenaEngine(
        starting_cash_pln=starting_cash_pln,
        risk_profile_name=risk_profile,
        market_data_provider=market_data_provider,
    )
    results = []
    for index in range(cycles):
        results.append(engine.run_cycle(mode=mode))
        if index < cycles - 1 and interval_seconds > 0:
            time.sleep(interval_seconds)
    report = build_run_report(
        label=f"{mode}_{market_data_provider}",
        cycles=results,
        starting_cash_pln=starting_cash_pln,
        fees_paid_pln=engine.portfolio.fees_paid_pln,
        market_data_provider=market_data_provider,
    )
    return {"run": report, "cycles": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run long paper/shadow/backtest loops.")
    parser.add_argument("--cycles", type=int, default=96, help="96 cycles equals one day at 15-minute cadence.")
    parser.add_argument("--interval-seconds", type=float, default=900.0)
    parser.add_argument("--mode", default="paper", choices=["backtest", "shadow", "paper"])
    parser.add_argument("--market-data-provider", default="coinbase", choices=["simulated", "coingecko", "coinbase", "csv", "ohlcv_csv"])
    parser.add_argument("--starting-cash", type=float, default=10000.0)
    parser.add_argument("--risk-profile", default="paper_safe")
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    output = run_long_paper(
        cycles=args.cycles,
        interval_seconds=args.interval_seconds,
        mode=args.mode,
        market_data_provider=args.market_data_provider,
        starting_cash_pln=args.starting_cash,
        risk_profile=args.risk_profile,
    )
    encoded = json.dumps(output, ensure_ascii=False, indent=2)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoded, encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
