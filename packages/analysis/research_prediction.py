from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.domain.models import Signal


@dataclass
class PendingResearchPrediction:
    asset: str
    direction: str
    confidence: float
    start_price_pln: float
    created_cycle_index: int
    horizon_cycles: int


class ResearchPredictionTracker:
    def __init__(self, horizon_cycles: int = 4, min_move_bps: float = 20.0) -> None:
        self.horizon_cycles = horizon_cycles
        self.min_move_bps = min_move_bps
        self.pending: list[PendingResearchPrediction] = []
        self.completed: list[dict[str, Any]] = []
        self.cycle_index = 0

    def observe_cycle(self, signals: list[Signal], prices: dict[str, float]) -> None:
        self._settle(prices)
        for signal in signals:
            if signal.signal_type != "public_research" or not signal.asset:
                continue
            if signal.direction not in {"bullish", "bearish"}:
                continue
            price = prices.get(signal.asset)
            if not price:
                continue
            self.pending.append(
                PendingResearchPrediction(
                    asset=signal.asset,
                    direction=signal.direction,
                    confidence=signal.confidence,
                    start_price_pln=price,
                    created_cycle_index=self.cycle_index,
                    horizon_cycles=self.horizon_cycles,
                )
            )
        self.cycle_index += 1

    def _settle(self, prices: dict[str, float]) -> None:
        remaining: list[PendingResearchPrediction] = []
        for prediction in self.pending:
            age = self.cycle_index - prediction.created_cycle_index
            if age < prediction.horizon_cycles:
                remaining.append(prediction)
                continue
            end_price = prices.get(prediction.asset)
            if not end_price or prediction.start_price_pln <= 0:
                continue
            move_bps = ((end_price - prediction.start_price_pln) / prediction.start_price_pln) * 10000
            if abs(move_bps) < self.min_move_bps:
                correct = False
            elif prediction.direction == "bullish":
                correct = move_bps > 0
            else:
                correct = move_bps < 0
            self.completed.append(
                {
                    "asset": prediction.asset,
                    "direction": prediction.direction,
                    "confidence": prediction.confidence,
                    "start_price_pln": round(prediction.start_price_pln, 8),
                    "end_price_pln": round(end_price, 8),
                    "move_bps": round(move_bps, 2),
                    "correct": correct,
                    "horizon_cycles": prediction.horizon_cycles,
                }
            )
        self.pending = remaining

    def summary(self) -> dict[str, Any]:
        total = len(self.completed)
        correct = sum(1 for item in self.completed if item["correct"])
        return {
            "horizon_cycles": self.horizon_cycles,
            "min_move_bps": self.min_move_bps,
            "pending": len(self.pending),
            "completed": total,
            "correct": correct,
            "accuracy": round(correct / total, 4) if total else None,
            "recent": self.completed[-20:],
        }
