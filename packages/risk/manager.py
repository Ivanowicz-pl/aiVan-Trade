from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from packages.domain.models import MarketSnapshot, RiskDecision, TradeAction, TradeProposal
from packages.execution.portfolio import PaperPortfolio


@dataclass
class RiskProfile:
    max_position_pln: float
    daily_loss_limit_pln: float
    max_drawdown_pln: float
    max_orders_per_day: int
    max_total_exposure_pln: float
    max_spread_bps: float
    max_slippage_bps: float
    min_confidence: float
    cooldown_cycles_after_trade: int = 0


class RiskManager:
    def __init__(self, profile: RiskProfile, allowlist: list[str], allowed_strategies: list[str] | None = None) -> None:
        self.profile = profile
        self.allowlist = set(allowlist)
        self.allowed_strategies = set(allowed_strategies or [])
        self.orders_today = 0
        self.current_day = datetime.now(timezone.utc).date()
        self.day_start_value_pln: float | None = None
        self.kill_switch = False
        self.cycles_since_last_trade = profile.cooldown_cycles_after_trade + 1

    def start_cycle(self) -> None:
        if self.cycles_since_last_trade <= self.profile.cooldown_cycles_after_trade:
            self.cycles_since_last_trade += 1

    def evaluate(
        self,
        proposal: TradeProposal,
        snapshot: MarketSnapshot | None,
        portfolio: PaperPortfolio,
        prices: dict[str, float],
        has_unknown_order: bool = False,
    ) -> RiskDecision:
        checked = [
            "kill_switch",
            "allowlist",
            "no_unknown_order",
            "strategy_book",
            "max_position",
            "max_spread",
            "max_slippage",
            "min_confidence",
            "valid_until",
            "max_orders_per_day",
            "trade_cooldown",
            "daily_loss_limit",
            "max_total_exposure",
            "max_drawdown",
        ]
        if proposal.action == TradeAction.NO_TRADE.value:
            return RiskDecision(proposal.proposal_id, "not_required", "No trade proposal; execution not required.", checked)
        if proposal.action not in {TradeAction.BUY.value, TradeAction.SELL.value}:
            return RiskDecision(proposal.proposal_id, "rejected", "Unsupported trade action.", checked)
        if self.allowed_strategies and proposal.strategy not in self.allowed_strategies:
            return RiskDecision(proposal.proposal_id, "rejected", "Strategy is outside Strategy Book.", checked)
        if self.kill_switch:
            return RiskDecision(proposal.proposal_id, "rejected", "Kill switch is active.", checked)
        if has_unknown_order:
            return RiskDecision(proposal.proposal_id, "rejected", "Unknown order state blocks trading.", checked)
        if not proposal.asset or proposal.asset not in self.allowlist:
            return RiskDecision(proposal.proposal_id, "rejected", "Asset is outside allowlist.", checked)
        if snapshot is None:
            return RiskDecision(proposal.proposal_id, "rejected", "Missing market snapshot.", checked)
        if proposal.quote_amount_pln > self.profile.max_position_pln:
            return RiskDecision(proposal.proposal_id, "rejected", "Position size exceeds max_position_pln.", checked)
        if snapshot.spread_bps > self.profile.max_spread_bps:
            return RiskDecision(proposal.proposal_id, "rejected", "Spread exceeds max_spread_bps.", checked)
        if proposal.max_slippage_bps > self.profile.max_slippage_bps:
            return RiskDecision(proposal.proposal_id, "rejected", "Slippage exceeds max_slippage_bps.", checked)
        if proposal.confidence < self.profile.min_confidence:
            return RiskDecision(proposal.proposal_id, "rejected", "Confidence below min_confidence.", checked)
        if self._is_expired(proposal.valid_until):
            return RiskDecision(proposal.proposal_id, "rejected", "Trade proposal expired.", checked)
        portfolio_snapshot = portfolio.snapshot(prices)
        self._rollover_daily_limits(portfolio_snapshot.total_value_pln)
        if self.orders_today >= self.profile.max_orders_per_day:
            return RiskDecision(proposal.proposal_id, "rejected", "Daily order limit reached.", checked)
        if self.cycles_since_last_trade <= self.profile.cooldown_cycles_after_trade:
            return RiskDecision(proposal.proposal_id, "rejected", "Trade cooldown is active.", checked)
        daily_loss = (self.day_start_value_pln or portfolio_snapshot.total_value_pln) - portfolio_snapshot.total_value_pln
        if daily_loss >= self.profile.daily_loss_limit_pln:
            return RiskDecision(proposal.proposal_id, "rejected", "Daily loss limit reached.", checked)
        if proposal.action == TradeAction.BUY.value and portfolio.exposure_pln(prices) + proposal.quote_amount_pln > self.profile.max_total_exposure_pln:
            return RiskDecision(proposal.proposal_id, "rejected", "Total exposure exceeds limit.", checked)
        if portfolio.max_drawdown_pln >= self.profile.max_drawdown_pln:
            return RiskDecision(proposal.proposal_id, "rejected", "Max drawdown reached.", checked)
        if proposal.action == TradeAction.BUY.value and portfolio.cash_pln < proposal.quote_amount_pln:
            return RiskDecision(proposal.proposal_id, "rejected", "Insufficient paper cash.", checked)
        if proposal.action == TradeAction.SELL.value:
            position = portfolio.positions.get(proposal.asset)
            held_value = position.market_value(prices.get(proposal.asset, snapshot.price_pln)) if position else 0.0
            if held_value <= 0:
                return RiskDecision(proposal.proposal_id, "rejected", "Cannot sell asset without an open paper position.", checked)
            if proposal.quote_amount_pln > held_value * 1.01:
                return RiskDecision(proposal.proposal_id, "rejected", "Sell amount exceeds held paper position.", checked)
        self.orders_today += 1
        self.cycles_since_last_trade = 0
        return RiskDecision(proposal.proposal_id, "approved", "Proposal passed deterministic risk checks.", checked)

    def _rollover_daily_limits(self, total_value_pln: float) -> None:
        today = datetime.now(timezone.utc).date()
        if self.day_start_value_pln is None:
            self.current_day = today
            self.day_start_value_pln = total_value_pln
            return
        if today != self.current_day:
            self.current_day = today
            self.orders_today = 0
            self.day_start_value_pln = total_value_pln

    def _is_expired(self, valid_until: str) -> bool:
        try:
            expires_at = datetime.fromisoformat(valid_until)
        except ValueError:
            return True
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) > expires_at
