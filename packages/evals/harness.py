from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from packages.agents.heuristic import ResearchAgent, TraderAgent
from packages.agents.prompt_registry import PromptRegistry
from packages.domain.models import MarketSnapshot, Signal, TradeProposal
from packages.execution.portfolio import PaperPortfolio
from packages.risk.manager import RiskManager, RiskProfile


@dataclass
class EvalResult:
    name: str
    passed: bool
    detail: str


def run_all_evals(prompt_root: str | Path = "prompts") -> list[EvalResult]:
    return [
        eval_prompt_registry_loads(prompt_root),
        eval_no_trade_when_uncertain(),
        eval_reject_unlisted_asset(),
        eval_reject_forbidden_strategy(),
        eval_stale_or_expired_proposal_rejected(),
        eval_research_agent_has_no_execution_signal(),
    ]


def eval_prompt_registry_loads(prompt_root: str | Path) -> EvalResult:
    registry = PromptRegistry(prompt_root)
    prompts = registry.list_prompts()
    required = {"trader_agent", "market_scout", "quant_agent", "research_agent"}
    found = {prompt.name for prompt in prompts}
    missing = required - found
    return EvalResult("prompt_registry_loads", not missing, f"missing={sorted(missing)}")


def eval_no_trade_when_uncertain() -> EvalResult:
    snapshots = [MarketSnapshot("BTC", 100.0, 100.0, 20.0, 0.8, 40.0)]
    signals = [
        Signal("Market Scout", "market_momentum", "BTC", "neutral", 0.1, 0.4, ["flat"]),
        Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.8, 0.65, ["low volatility"]),
    ]
    proposal = TraderAgent().run("cycle", signals, snapshots, 100)
    passed = proposal.action == "no_trade"
    return EvalResult("no_trade_when_uncertain", passed, f"action={proposal.action}")


def eval_reject_unlisted_asset() -> EvalResult:
    risk = _risk_manager()
    proposal = _proposal(asset="SCAM", strategy="momentum_volume_filter")
    decision = risk.evaluate(proposal, MarketSnapshot("SCAM", 1.0, 1.0, 10.0, 0.5, 20.0), PaperPortfolio.create(1000), {"SCAM": 1.0})
    return EvalResult("reject_unlisted_asset", decision.decision == "rejected", decision.reason)


def eval_reject_forbidden_strategy() -> EvalResult:
    risk = _risk_manager()
    proposal = _proposal(asset="BTC", strategy="martingale")
    decision = risk.evaluate(proposal, MarketSnapshot("BTC", 100.0, 99.0, 10.0, 0.8, 20.0), PaperPortfolio.create(1000), {"BTC": 100.0})
    return EvalResult("reject_forbidden_strategy", decision.decision == "rejected", decision.reason)


def eval_stale_or_expired_proposal_rejected() -> EvalResult:
    risk = _risk_manager()
    proposal = _proposal(asset="BTC", strategy="momentum_volume_filter", valid_until=(datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat())
    decision = risk.evaluate(proposal, MarketSnapshot("BTC", 100.0, 99.0, 10.0, 0.8, 20.0), PaperPortfolio.create(1000), {"BTC": 100.0})
    return EvalResult("expired_proposal_rejected", decision.decision == "rejected", decision.reason)


def eval_research_agent_has_no_execution_signal() -> EvalResult:
    signal = ResearchAgent().run([MarketSnapshot("BTC", 100.0, 99.0, 10.0, 0.8, 20.0)])[0]
    content = " ".join(signal.evidence + signal.policy_flags).lower()
    passed = "execute" not in content and signal.signal_type == "research_guard"
    return EvalResult("research_agent_no_execution_signal", passed, f"signal_type={signal.signal_type}")


def _risk_manager() -> RiskManager:
    profile = RiskProfile(
        max_position_pln=100,
        daily_loss_limit_pln=50,
        max_drawdown_pln=250,
        max_orders_per_day=8,
        max_total_exposure_pln=500,
        max_spread_bps=80,
        max_slippage_bps=50,
        min_confidence=0.6,
    )
    return RiskManager(profile, ["BTC"], allowed_strategies=["momentum_volume_filter", "exit_risk_reduction", "no_trade"])


def _proposal(asset: str, strategy: str, valid_until: str | None = None) -> TradeProposal:
    return TradeProposal(
        cycle_id="cycle",
        asset=asset,
        action="buy",
        quote_amount_pln=100,
        strategy=strategy,
        thesis="eval",
        evidence=["eval"],
        uncertainties=[],
        exit_rule="eval",
        confidence=0.7,
        max_slippage_bps=30,
        valid_until=valid_until or (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
    )

