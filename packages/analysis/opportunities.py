from __future__ import annotations

from typing import Any

from packages.domain.models import MarketSnapshot, Signal, now_iso


class OpportunityRecorder:
    def __init__(
        self,
        horizon_cycles: int = 4,
        min_net_move_bps: float = 25.0,
        min_reward_cost_ratio: float = 2.0,
        fee_bps: float = 10.0,
    ) -> None:
        self.horizon_cycles = horizon_cycles
        self.min_net_move_bps = min_net_move_bps
        self.min_reward_cost_ratio = min_reward_cost_ratio
        self.fee_bps = fee_bps

    def build_candidates(
        self,
        cycle_id: str,
        cycle_index: int,
        signals: list[Signal],
        snapshots: list[MarketSnapshot],
        risk_style: str,
        max_slippage_bps: float,
        selected_asset: str | None = None,
        selected_action: str = "no_trade",
    ) -> list[dict[str, Any]]:
        by_asset: dict[str, list[Signal]] = {}
        for signal in signals:
            if signal.asset:
                by_asset.setdefault(signal.asset, []).append(signal)
        risk_on = self._market_regime_ok(snapshots, risk_style)
        candidates = []
        for snapshot in snapshots:
            asset_signals = by_asset.get(snapshot.asset, [])
            market = next((s for s in asset_signals if s.signal_type == "market_momentum"), None)
            quant = next((s for s in asset_signals if s.signal_type == "volatility_filter"), None)
            research = next((s for s in asset_signals if s.signal_type == "public_research"), None)
            blockers = []
            if not market:
                blockers.append("missing_market_signal")
            if not quant:
                blockers.append("missing_quant_signal")
            score = 0.0
            confidence = 0.0
            if market and quant:
                score = market.confidence * 0.65 + quant.confidence * 0.35 + market.strength * 0.2
                if research and research.direction == "bullish" and research.confidence >= 0.58:
                    score += min(research.confidence * 0.08, 0.07)
                confidence = min(score, 0.82)
                if market.direction != "bullish":
                    blockers.append("momentum_not_bullish")
                if quant.direction != "risk_ok":
                    blockers.append("volatility_risk_off")
                if self._research_blocks(research):
                    blockers.append("research_blocks_entry")
                if risk_style == "high_risk" and snapshot.asset not in {"BTC", "ETH"} and not risk_on:
                    blockers.append("weak_market_regime_for_alt")
                min_confidence = 0.50 if risk_style == "high_risk" else 0.52
                if confidence < min_confidence:
                    blockers.append("confidence_below_threshold")
            expected_move_bps = self._expected_move_bps(snapshot, market)
            cost_bps = self._estimated_cost_bps(snapshot.spread_bps, max_slippage_bps)
            if expected_move_bps < cost_bps * self.min_reward_cost_ratio:
                blockers.append("expected_move_below_cost")
            candidates.append(
                {
                    "cycle_id": cycle_id,
                    "created_cycle_index": cycle_index,
                    "asset": snapshot.asset,
                    "observed_price_pln": round(snapshot.price_pln, 8),
                    "momentum_bps": round(snapshot.momentum_bps, 2),
                    "spread_bps": round(snapshot.spread_bps, 2),
                    "volume_score": round(snapshot.volume_score, 3),
                    "volatility_bps": round(snapshot.volatility_bps, 2),
                    "score": round(score, 4),
                    "confidence": round(confidence, 4),
                    "expected_move_bps": round(expected_move_bps, 2),
                    "estimated_cost_bps": round(cost_bps, 2),
                    "reward_cost_ratio": round(expected_move_bps / cost_bps, 3) if cost_bps > 0 else None,
                    "blockers": sorted(set(blockers)),
                    "would_trade": len(blockers) == 0,
                    "selected": selected_action == "buy" and selected_asset == snapshot.asset,
                    "horizon_cycles": self.horizon_cycles,
                    "created_at": now_iso(),
                }
            )
        candidates.sort(key=lambda item: (item["would_trade"], item["score"], item["expected_move_bps"]), reverse=True)
        return candidates[:8]

    def evaluate_due(
        self,
        candidates: list[dict[str, Any]],
        prices: dict[str, float],
        current_cycle_index: int,
    ) -> list[dict[str, Any]]:
        outcomes = []
        for candidate in candidates:
            age = current_cycle_index - int(candidate.get("created_cycle_index", 0))
            horizon = int(candidate.get("horizon_cycles") or self.horizon_cycles)
            if age < horizon:
                continue
            asset = candidate.get("asset")
            end_price = prices.get(asset)
            start_price = float(candidate.get("observed_price_pln") or 0)
            if not asset or not end_price or start_price <= 0:
                continue
            move_bps = ((float(end_price) - start_price) / start_price) * 10000
            net_move_bps = move_bps - float(candidate.get("estimated_cost_bps") or 0)
            missed = not candidate.get("selected") and net_move_bps >= self.min_net_move_bps
            outcomes.append(
                {
                    "cycle_id": candidate["cycle_id"],
                    "asset": asset,
                    "created_cycle_index": candidate.get("created_cycle_index"),
                    "evaluated_cycle_index": current_cycle_index,
                    "start_price_pln": round(start_price, 8),
                    "end_price_pln": round(float(end_price), 8),
                    "move_bps": round(move_bps, 2),
                    "net_move_bps": round(net_move_bps, 2),
                    "missed_opportunity": bool(missed),
                    "selected": bool(candidate.get("selected")),
                    "would_trade": bool(candidate.get("would_trade")),
                    "blockers": candidate.get("blockers", []),
                    "evaluated_at": now_iso(),
                }
            )
        return outcomes

    def summarize(self, candidates: list[dict[str, Any]], outcomes: list[dict[str, Any]]) -> dict[str, Any]:
        missed = [item for item in outcomes if item.get("missed_opportunity")]
        selected = [item for item in outcomes if item.get("selected")]
        blockers: dict[str, int] = {}
        for candidate in candidates:
            for blocker in candidate.get("blockers", []):
                blockers[blocker] = blockers.get(blocker, 0) + 1
        return {
            "candidates": candidates[:20],
            "outcomes": outcomes[:20],
            "counts": {
                "candidates": len(candidates),
                "outcomes": len(outcomes),
                "missed_opportunities": len(missed),
                "selected_evaluated": len(selected),
            },
            "top_blockers": sorted(blockers.items(), key=lambda row: row[1], reverse=True)[:10],
        }

    def _estimated_cost_bps(self, spread_bps: float, max_slippage_bps: float) -> float:
        return self.fee_bps + max(0.0, spread_bps / 2) + max(0.0, max_slippage_bps)

    def _expected_move_bps(self, snapshot: MarketSnapshot, market: Signal | None) -> float:
        strength_component = (market.strength * 85) if market else 0
        momentum_component = max(0.0, snapshot.momentum_bps) * 0.35
        volume_component = snapshot.volume_score * 45
        return max(0.0, strength_component + momentum_component + volume_component)

    def _market_regime_ok(self, snapshots: list[MarketSnapshot], risk_style: str) -> bool:
        if risk_style != "high_risk":
            return True
        btc = next((snapshot for snapshot in snapshots if snapshot.asset == "BTC"), None)
        eth = next((snapshot for snapshot in snapshots if snapshot.asset == "ETH"), None)
        majors_ok = True
        if btc and btc.momentum_bps < -40:
            majors_ok = False
        if eth and eth.momentum_bps < -55:
            majors_ok = False
        positive = sum(1 for snapshot in snapshots if snapshot.momentum_bps > 35)
        liquid_positive = sum(1 for snapshot in snapshots if snapshot.momentum_bps > 35 and snapshot.volume_score >= 0.25)
        return majors_ok and positive >= 4 and liquid_positive >= 2

    def _research_blocks(self, research: Signal | None) -> bool:
        if not research:
            return False
        if "manipulation_terms_detected" in research.policy_flags and research.confidence >= 0.45:
            return True
        if "high_impact_negative_event" in research.policy_flags and research.confidence >= 0.55:
            return True
        return research.direction == "bearish" and research.confidence >= 0.62
