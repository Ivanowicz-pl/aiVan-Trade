from __future__ import annotations

from typing import Any


class LearningJournal:
    def review_cycle(self, result: dict[str, Any]) -> dict[str, Any]:
        proposal = result["proposal"]
        decision = result["risk_decision"]
        portfolio = result["portfolio"]
        benchmark_deltas = result.get("benchmark_deltas", {})
        notes: list[str] = []
        suggestions: list[str] = []
        tags: list[str] = []

        if proposal["action"] == "no_trade":
            notes.append("No trade was selected; this is acceptable when edge is unclear.")
            tags.append("no_trade")
        if decision["decision"] == "rejected":
            notes.append(f"Risk Manager rejected the proposal: {decision['reason']}")
            suggestions.append("Review whether the rejected proposal indicates overtrading or an overly aggressive signal.")
            tags.append("risk_rejected")
        if result["execution_status"] == "filled":
            notes.append(f"Paper trade filled: {proposal['action']} {proposal.get('asset')}.")
            tags.append("filled")
            if portfolio["unrealized_pnl_pln"] < 0:
                suggestions.append("Check whether entry price was hurt by spread/slippage or weak confirmation.")
                tags.append("negative_unrealized")
            if portfolio["max_drawdown_pln"] > 0:
                suggestions.append("Track whether drawdown is caused by entry timing or excessive position size.")
        if benchmark_deltas:
            weak_vs = [name for name, delta in benchmark_deltas.items() if delta < 0]
            if weak_vs:
                suggestions.append(f"Agent underperformed benchmarks: {', '.join(weak_vs)}.")
                tags.append("benchmark_underperformance")
        if any(signal["signal_type"] == "public_research" for signal in result.get("signals", [])):
            suggestions.append("Compare research signal direction with later price movement before increasing its weight.")
            tags.append("research_review")
        if not suggestions:
            suggestions.append("Continue collecting evidence; no immediate rule change recommended.")

        return {
            "cycle_id": result["cycle"]["cycle_id"],
            "asset": proposal.get("asset"),
            "action": proposal["action"],
            "execution_status": result["execution_status"],
            "notes": notes,
            "suggestions": suggestions,
            "tags": sorted(set(tags)),
            "rule_change_allowed": False,
            "reason": "Learning journal is advisory; it cannot modify risk limits or strategy weights automatically.",
        }
