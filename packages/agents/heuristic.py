from __future__ import annotations

from datetime import datetime, timedelta, timezone

from packages.domain.models import MarketSnapshot, Signal, TradeAction, TradeProposal
from packages.execution.portfolio import PaperPortfolio


class MarketScout:
    name = "Market Scout"

    def run(self, snapshots: list[MarketSnapshot]) -> list[Signal]:
        signals: list[Signal] = []
        for snap in snapshots:
            direction = "neutral"
            strength = min(abs(snap.momentum_bps) / 180, 1.0)
            confidence = max(0.25, min(0.75, 0.35 + strength * 0.35 + snap.volume_score * 0.15))
            evidence = [
                f"momentum_bps={snap.momentum_bps:.2f}",
                f"spread_bps={snap.spread_bps:.2f}",
                f"volume_score={snap.volume_score:.2f}",
            ]
            if snap.momentum_bps > 45 and snap.volume_score > 0.45:
                direction = "bullish"
            elif snap.momentum_bps < -75:
                direction = "bearish"
            signals.append(
                Signal(
                    agent_name=self.name,
                    signal_type="market_momentum",
                    asset=snap.asset,
                    direction=direction,
                    strength=round(strength, 3),
                    confidence=round(confidence, 3),
                    evidence=evidence,
                    uncertainties=[] if snap.is_real_data else ["simulated market data"],
                )
            )
        return signals


class ResearchAgent:
    name = "Research Agent"

    def __init__(self, provider=None, scorer=None) -> None:
        self.provider = provider
        self.scorer = scorer
        self.latest_items = []
        self.latest_summaries = []

    def run(self, snapshots: list[MarketSnapshot]) -> list[Signal]:
        if self.provider and self.scorer:
            try:
                self.latest_items = self.provider.fetch(snapshots)
                self.latest_summaries = self.scorer.summarize(self.latest_items)
                signals = self.scorer.to_signals(self.latest_summaries)
                if signals:
                    return signals
                return [
                    Signal(
                        agent_name=self.name,
                        signal_type="research_empty",
                        asset=None,
                        direction="neutral",
                        strength=0.0,
                        confidence=0.5,
                        evidence=["public research enabled but no matching items were found"],
                        uncertainties=["public research may be rate limited or sparse"],
                        policy_flags=["public_web_research"],
                    )
                ]
            except Exception as exc:
                self.latest_items = []
                self.latest_summaries = []
                return [
                    Signal(
                        agent_name=self.name,
                        signal_type="research_error",
                        asset=None,
                        direction="neutral",
                        strength=0.0,
                        confidence=0.3,
                        evidence=[f"public research failed: {exc}"],
                        uncertainties=["research provider unavailable"],
                        policy_flags=["public_web_research"],
                    )
                ]
        return [
            Signal(
                agent_name=self.name,
                signal_type="research_guard",
                asset=None,
                direction="neutral",
                strength=0.0,
                confidence=0.5,
                evidence=["external research disabled in paper MVP"],
                uncertainties=["no live research source connected"],
            )
        ]


class QuantAgent:
    name = "Quant Agent"

    def run(self, snapshots: list[MarketSnapshot]) -> list[Signal]:
        signals: list[Signal] = []
        for snap in snapshots:
            risk_off_threshold = 900 if snap.is_real_data else 250
            if snap.volatility_bps > risk_off_threshold:
                direction = "risk_off"
                strength = min(snap.volatility_bps / (risk_off_threshold * 2), 1.0)
            else:
                direction = "risk_ok"
                strength = 1 - min(snap.volatility_bps / risk_off_threshold, 1.0)
            signals.append(
                Signal(
                    agent_name=self.name,
                    signal_type="volatility_filter",
                    asset=snap.asset,
                    direction=direction,
                    strength=round(strength, 3),
                    confidence=0.65,
                    evidence=[f"volatility_bps={snap.volatility_bps:.2f}"],
                    uncertainties=[] if snap.is_real_data else ["volatility is simulated"],
                )
            )
        return signals


class TraderAgent:
    name = "Trader Agent"

    def __init__(self, risk_style: str = "balanced") -> None:
        self.risk_style = risk_style

    def run(
        self,
        cycle_id: str,
        signals: list[Signal],
        snapshots: list[MarketSnapshot],
        max_position_pln: float,
        portfolio: PaperPortfolio | None = None,
        prices: dict[str, float] | None = None,
    ) -> TradeProposal:
        by_asset: dict[str, list[Signal]] = {}
        for signal in signals:
            if signal.asset:
                by_asset.setdefault(signal.asset, []).append(signal)
        exit_proposal = self._maybe_exit_position(cycle_id, by_asset, max_position_pln, portfolio, prices or {})
        if exit_proposal:
            return exit_proposal
        if self._is_fully_exposed(portfolio, prices or {}):
            return self._no_trade(cycle_id, "Portfolio is already near max paper exposure.")
        candidates: list[tuple[float, str, MarketSnapshot, list[Signal]]] = []
        snapshot_by_asset = {snapshot.asset: snapshot for snapshot in snapshots}
        risk_on = self._market_regime_ok(snapshots)
        for asset, asset_signals in by_asset.items():
            market = next((s for s in asset_signals if s.signal_type == "market_momentum"), None)
            quant = next((s for s in asset_signals if s.signal_type == "volatility_filter"), None)
            research = next((s for s in asset_signals if s.signal_type == "public_research"), None)
            if not market or not quant:
                continue
            if self._research_blocks_entry(research):
                continue
            if self.risk_style == "high_risk" and asset not in {"BTC", "ETH"} and not risk_on:
                continue
            if market.direction == "bullish" and quant.direction == "risk_ok":
                score = market.confidence * 0.65 + quant.confidence * 0.35 + market.strength * 0.2
                if research and research.direction == "bullish" and research.confidence >= 0.58:
                    score += min(research.confidence * 0.08, 0.07)
                candidates.append((score, asset, snapshot_by_asset[asset], asset_signals))
        if not candidates:
            return self._no_trade(cycle_id, "No asset met Strategy Book conditions.")
        candidates.sort(reverse=True, key=lambda row: row[0])
        score, asset, snapshot, asset_signals = candidates[0]
        confidence = min(score, 0.82)
        min_entry_confidence = 0.50 if self.risk_style == "high_risk" else 0.52
        if confidence < min_entry_confidence:
            return self._no_trade(cycle_id, "Best candidate confidence below threshold.")
        if not self._expected_move_covers_cost(snapshot, asset_signals):
            return self._no_trade(cycle_id, "Best candidate expected move did not clear estimated costs.")
        amount = self._position_size(max_position_pln, confidence, portfolio, asset, prices or {})
        valid_until = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        data_context = "read-only market data" if snapshot.is_real_data else "paper simulation"
        return TradeProposal(
            cycle_id=cycle_id,
            asset=asset,
            action=TradeAction.BUY.value,
            quote_amount_pln=round(amount, 2),
            strategy="momentum_volume_filter",
            thesis=f"{asset} shows positive momentum with acceptable volatility using {data_context}.",
            evidence=[item for signal in asset_signals for item in signal.evidence],
            uncertainties=["paper-only execution", "no live order book", "no external research"],
            exit_rule="Exit when momentum turns bearish or risk profile blocks further exposure.",
            confidence=round(confidence, 3),
            max_slippage_bps=self._max_slippage_bps(),
            valid_until=valid_until,
        )

    def _position_size(
        self,
        max_position_pln: float,
        confidence: float,
        portfolio: PaperPortfolio | None = None,
        asset: str | None = None,
        prices: dict[str, float] | None = None,
    ) -> float:
        if self.risk_style == "high_risk":
            existing_value = 0.0
            if portfolio and asset and prices and asset in portfolio.positions and asset in prices:
                existing_value = portfolio.positions[asset].market_value(prices[asset])
            if existing_value <= 0:
                tranche = 0.5 if confidence >= 0.70 else 0.35
            else:
                tranche = 0.35 if confidence >= 0.70 else 0.2
            return max_position_pln * tranche
        return min(max_position_pln, 250 + confidence * 400)

    def _max_slippage_bps(self) -> float:
        if self.risk_style == "high_risk":
            return 35
        return 50

    def _expected_move_covers_cost(self, snapshot: MarketSnapshot, asset_signals: list[Signal]) -> bool:
        market = next((s for s in asset_signals if s.signal_type == "market_momentum"), None)
        expected_move_bps = max(0.0, snapshot.momentum_bps) * 0.35
        if market:
            expected_move_bps += market.strength * 85
        expected_move_bps += snapshot.volume_score * 45
        estimated_cost_bps = 10 + snapshot.spread_bps / 2 + self._max_slippage_bps()
        required_ratio = 2.0 if self.risk_style == "high_risk" else 1.35
        return expected_move_bps >= estimated_cost_bps * required_ratio

    def _is_fully_exposed(self, portfolio: PaperPortfolio | None, prices: dict[str, float]) -> bool:
        if not portfolio:
            return False
        total_value = portfolio.snapshot(prices).total_value_pln
        if total_value <= 0:
            return False
        exposure = portfolio.exposure_pln(prices)
        threshold = 0.88 if self.risk_style == "high_risk" else 0.75
        return exposure / total_value >= threshold

    def _market_regime_ok(self, snapshots: list[MarketSnapshot]) -> bool:
        if self.risk_style != "high_risk":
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

    def _maybe_exit_position(
        self,
        cycle_id: str,
        by_asset: dict[str, list[Signal]],
        max_position_pln: float,
        portfolio: PaperPortfolio | None,
        prices: dict[str, float],
    ) -> TradeProposal | None:
        if not portfolio:
            return None
        for asset, position in portfolio.positions.items():
            if position.quantity <= 0:
                continue
            price = prices.get(asset)
            if not price:
                continue
            market_value = position.market_value(price)
            pnl_pct = ((price - position.average_entry_pln) / position.average_entry_pln) if position.average_entry_pln else 0.0
            asset_signals = by_asset.get(asset, [])
            market = next((s for s in asset_signals if s.signal_type == "market_momentum"), None)
            research = next((s for s in asset_signals if s.signal_type == "public_research"), None)
            should_exit = False
            reason = ""
            profit_take = 0.055 if self.risk_style == "high_risk" else 0.018
            stop_loss = -0.028 if self.risk_style == "high_risk" else -0.018
            if market and market.direction == "bearish":
                should_exit = True
                reason = "Momentum turned bearish for an open paper position."
            elif self._research_blocks_entry(research):
                should_exit = True
                reason = "Public research raised a bearish or manipulation risk for an open paper position."
            elif pnl_pct >= profit_take:
                should_exit = True
                reason = "Paper position reached profit-taking threshold."
            elif pnl_pct <= stop_loss:
                should_exit = True
                reason = "Paper position reached risk-reduction threshold."
            if not should_exit:
                continue
            valid_until = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
            return TradeProposal(
                cycle_id=cycle_id,
                asset=asset,
                action=TradeAction.SELL.value,
                quote_amount_pln=round(min(max_position_pln, market_value), 2),
                strategy="exit_risk_reduction",
                thesis=reason,
                evidence=[f"pnl_pct={pnl_pct:.4f}", *(item for signal in asset_signals for item in signal.evidence)],
                uncertainties=["paper-only simulation", "exit thresholds are heuristic"],
                exit_rule="Close or reduce the paper position when exit trigger appears.",
                confidence=0.72,
                max_slippage_bps=self._max_slippage_bps(),
                valid_until=valid_until,
            )

    def _research_blocks_entry(self, research: Signal | None) -> bool:
        if not research:
            return False
        if "manipulation_terms_detected" in research.policy_flags and research.confidence >= 0.45:
            return True
        if "high_impact_negative_event" in research.policy_flags and research.confidence >= 0.55:
            return True
        return research.direction == "bearish" and research.confidence >= 0.62

    def _no_trade(self, cycle_id: str, thesis: str) -> TradeProposal:
        return TradeProposal(
            cycle_id=cycle_id,
            asset=None,
            action=TradeAction.NO_TRADE.value,
            quote_amount_pln=0.0,
            strategy="no_trade",
            thesis=thesis,
            evidence=[],
            uncertainties=["no qualifying opportunity"],
            exit_rule="No position opened.",
            confidence=0.7,
            max_slippage_bps=0,
            valid_until=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        )
