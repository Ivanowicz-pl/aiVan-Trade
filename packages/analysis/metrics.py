from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class RunMetrics:
    agent_mode: str
    cycles: int
    starting_value_pln: float
    final_value_pln: float
    total_return_pln: float
    total_return_pct: float
    max_drawdown_pln: float
    trades: int
    buys: int
    sells: int
    no_trades: int
    risk_rejections: int
    approved: int
    fees_paid_pln: float
    slippage_paid_pln: float
    spread_cost_pln: float
    total_trading_cost_pln: float
    cost_drag_pct: float
    final_positions: int
    benchmarks: dict[str, float]
    benchmark_deltas: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def calculate_run_metrics(agent_mode: str, cycles: list[dict[str, Any]], starting_value_pln: float, fees_paid_pln: float) -> RunMetrics:
    final_portfolio = cycles[-1]["portfolio"] if cycles else {"total_value_pln": starting_value_pln, "max_drawdown_pln": 0}
    final_value = float(final_portfolio["total_value_pln"])
    total_return = final_value - starting_value_pln
    actions = [cycle["proposal"]["action"] for cycle in cycles]
    filled_actions = [cycle["proposal"]["action"] for cycle in cycles if cycle["execution_status"] == "filled"]
    final_positions = len(cycles[-1]["positions"]) if cycles else 0
    benchmarks = cycles[-1].get("benchmarks", {}) if cycles else {}
    benchmark_deltas = cycles[-1].get("benchmark_deltas", {}) if cycles else {}
    slippage_paid = sum(float((cycle.get("execution_costs") or {}).get("slippage_pln", 0.0)) for cycle in cycles)
    spread_cost = sum(float((cycle.get("execution_costs") or {}).get("spread_cost_pln", 0.0)) for cycle in cycles)
    total_cost = fees_paid_pln + slippage_paid + spread_cost
    return RunMetrics(
        agent_mode=agent_mode,
        cycles=len(cycles),
        starting_value_pln=round(starting_value_pln, 2),
        final_value_pln=round(final_value, 2),
        total_return_pln=round(total_return, 2),
        total_return_pct=round((total_return / starting_value_pln) * 100, 4) if starting_value_pln else 0.0,
        max_drawdown_pln=round(float(final_portfolio["max_drawdown_pln"]), 2),
        trades=sum(1 for cycle in cycles if cycle["execution_status"] == "filled"),
        buys=filled_actions.count("buy"),
        sells=filled_actions.count("sell"),
        no_trades=actions.count("no_trade"),
        risk_rejections=sum(
            1
            for cycle in cycles
            if cycle["risk_decision"]["decision"] == "rejected" and cycle["proposal"]["action"] != "no_trade"
        ),
        approved=sum(1 for cycle in cycles if cycle["risk_decision"]["decision"] == "approved"),
        fees_paid_pln=round(fees_paid_pln, 2),
        slippage_paid_pln=round(slippage_paid, 2),
        spread_cost_pln=round(spread_cost, 2),
        total_trading_cost_pln=round(total_cost, 2),
        cost_drag_pct=round((total_cost / starting_value_pln) * 100, 4) if starting_value_pln else 0.0,
        final_positions=final_positions,
        benchmarks=benchmarks,
        benchmark_deltas=benchmark_deltas,
    )


def compare_metrics(rows: list[RunMetrics]) -> dict[str, Any]:
    if not rows:
        return {"winner": None, "reason": "No runs"}
    winner = max(rows, key=lambda item: (item.final_value_pln, -item.max_drawdown_pln))
    return {
        "winner": winner.agent_mode,
        "reason": "Highest final value, drawdown as tie-breaker.",
        "ranked": [row.to_dict() for row in sorted(rows, key=lambda item: item.final_value_pln, reverse=True)],
    }
