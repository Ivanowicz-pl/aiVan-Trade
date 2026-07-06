from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from packages.domain.models import now_iso
from packages.trader_intel.models import TraderScore, TraderSignalOutcome


class TraderOutcomeTracker:
    def __init__(self, cost_bps: float = 20.0, min_move_bps: float = 15.0) -> None:
        self.cost_bps = cost_bps
        self.min_move_bps = min_move_bps

    def evaluate_due(self, signals: list[dict[str, Any]], prices: dict[str, float], now: str | None = None) -> list[TraderSignalOutcome]:
        now_dt = self._parse_time(now or now_iso())
        outcomes: list[TraderSignalOutcome] = []
        for signal in signals:
            if signal.get("outcome"):
                continue
            if not signal.get("actionable", False):
                continue
            asset = signal.get("asset")
            end_price = prices.get(asset)
            start_price = float(signal.get("observed_price_pln") or 0)
            if not asset or not end_price or start_price <= 0:
                continue
            detected_at = self._parse_time(signal["detected_at"])
            horizon_minutes = int(signal.get("horizon_minutes") or 60)
            age_minutes = (now_dt - detected_at).total_seconds() / 60
            if age_minutes < horizon_minutes:
                continue
            move_bps = ((end_price - start_price) / start_price) * 10000
            direction = signal.get("direction")
            net_move_bps = move_bps - self.cost_bps if direction == "bullish" else -move_bps - self.cost_bps
            correct = net_move_bps > self.min_move_bps
            outcomes.append(
                TraderSignalOutcome(
                    signal_id=signal["signal_id"],
                    trader_id=signal["trader_id"],
                    asset=asset,
                    direction=direction,
                    horizon_minutes=horizon_minutes,
                    start_price_pln=round(start_price, 8),
                    end_price_pln=round(float(end_price), 8),
                    move_bps=round(move_bps, 2),
                    net_move_bps=round(net_move_bps, 2),
                    correct=correct,
                    detected_at=signal["detected_at"],
                    evaluated_at=now or now_iso(),
                )
            )
        return outcomes

    def _parse_time(self, value: str) -> datetime:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)


class TraderScorer:
    def score(self, signals: list[dict[str, Any]], outcomes: list[dict[str, Any]]) -> list[TraderScore]:
        signals_by_trader: dict[str, list[dict[str, Any]]] = defaultdict(list)
        outcomes_by_trader: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for signal in signals:
            signals_by_trader[signal["trader_id"]].append(signal)
        for outcome in outcomes:
            outcomes_by_trader[outcome["trader_id"]].append(outcome)
        scores = []
        for trader_id, trader_signals in signals_by_trader.items():
            trader_outcomes = outcomes_by_trader.get(trader_id, [])
            scores.append(self._score_one(trader_id, trader_signals, trader_outcomes))
        scores.sort(key=lambda item: item.final_score, reverse=True)
        return scores

    def _score_one(self, trader_id: str, signals: list[dict[str, Any]], outcomes: list[dict[str, Any]]) -> TraderScore:
        completed = len(outcomes)
        warnings = []
        if completed < 30:
            warnings.append("sample_too_small")
            sample_quality = "weak"
        elif completed < 100:
            warnings.append("sample_moderate")
            sample_quality = "moderate"
        else:
            sample_quality = "strong"
        actionable_count = sum(1 for signal in signals if signal.get("actionable"))
        if actionable_count < len(signals) * 0.5:
            warnings.append("many_non_actionable_signals")
        if not outcomes:
            return TraderScore(
                trader_id=trader_id,
                signals_count=len(signals),
                completed_count=0,
                directional_accuracy=None,
                avg_net_move_bps=None,
                profit_factor=None,
                sample_quality=sample_quality,
                final_score=0.0,
                warnings=warnings,
            )
        correct = sum(1 for item in outcomes if item.get("correct"))
        accuracy = correct / completed
        net_moves = [float(item.get("net_move_bps") or 0) for item in outcomes]
        gains = sum(move for move in net_moves if move > 0)
        losses = abs(sum(move for move in net_moves if move < 0))
        profit_factor = gains / losses if losses else (gains if gains else 0.0)
        avg_net = sum(net_moves) / completed
        sample_penalty = min(1.0, completed / 50)
        final_score = max(0.0, (accuracy * 0.35 + min(max(avg_net, -50), 100) / 100 * 0.35 + min(profit_factor, 3) / 3 * 0.3) * sample_penalty)
        return TraderScore(
            trader_id=trader_id,
            signals_count=len(signals),
            completed_count=completed,
            directional_accuracy=round(accuracy, 4),
            avg_net_move_bps=round(avg_net, 2),
            profit_factor=round(profit_factor, 4),
            sample_quality=sample_quality,
            final_score=round(final_score, 4),
            warnings=warnings,
        )

