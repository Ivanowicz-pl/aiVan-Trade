from __future__ import annotations

from typing import Any

from packages.analysis.metrics import calculate_run_metrics


def build_run_report(
    label: str,
    cycles: list[dict[str, Any]],
    starting_cash_pln: float,
    fees_paid_pln: float,
    market_data_provider: str,
) -> dict[str, Any]:
    metrics = calculate_run_metrics(label, cycles, starting_cash_pln, fees_paid_pln)
    latest = cycles[-1] if cycles else None
    risk_rejections = [cycle for cycle in cycles if cycle["risk_decision"]["decision"] == "rejected"]
    filled = [cycle for cycle in cycles if cycle["execution_status"] == "filled"]
    no_trades = [cycle for cycle in cycles if cycle["proposal"]["action"] == "no_trade"]
    observations = []
    if not cycles:
        observations.append("No cycles were executed.")
    if metrics.trades == 0:
        observations.append("No filled trades; verify whether signals are too strict or market data is unavailable.")
    if metrics.trades > max(1, metrics.cycles // 2):
        observations.append("High trade frequency; costs and overfitting risk should be reviewed.")
    if metrics.total_trading_cost_pln > 0:
        observations.append(f"Trading costs consumed {metrics.total_trading_cost_pln} PLN ({metrics.cost_drag_pct}% of starting capital).")
    if metrics.total_return_pln < 0:
        observations.append("Run ended below starting value; strategy requires review before any larger test.")
    if risk_rejections:
        observations.append(f"Risk Manager rejected {len(risk_rejections)} proposals.")
    return {
        "label": label,
        "market_data_provider": market_data_provider,
        "metrics": metrics.to_dict(),
        "latest_cycle": {
            "action": latest["proposal"]["action"],
            "asset": latest["proposal"]["asset"],
            "risk_decision": latest["risk_decision"]["decision"],
            "execution_status": latest["execution_status"],
            "portfolio": latest["portfolio"],
            "benchmarks": latest.get("benchmarks", {}),
            "benchmark_deltas": latest.get("benchmark_deltas", {}),
        }
        if latest
        else None,
        "counts": {
            "cycles": len(cycles),
            "filled_trades": len(filled),
            "risk_rejections": len(risk_rejections),
            "no_trades": len(no_trades),
        },
        "observations": observations,
        "production_gate": {
            "paper_only": True,
            "live_trading_allowed": False,
            "required_before_live": [
                "positive multi-window paper results",
                "manual review of audit log",
                "kill switch test",
                "secrets and broker adapter security review",
            ],
        },
    }
