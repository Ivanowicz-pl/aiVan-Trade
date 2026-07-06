from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from packages.agents.heuristic import MarketScout, QuantAgent, ResearchAgent, TraderAgent
from packages.agents.llm_trader import LLMTraderAgent
from packages.analysis.benchmarks import BenchmarkTracker, benchmark_deltas
from packages.analysis.opportunities import OpportunityRecorder
from packages.analysis.research_prediction import ResearchPredictionTracker
from packages.audit.log import AuditLog
from packages.autonomy.policy import AutonomyPolicy
from packages.domain.models import DecisionCycle, TradeAction, TradeProposal, now_iso
from packages.execution.paper import PaperExecutor
from packages.execution.portfolio import PaperPortfolio
from packages.learning.journal import LearningJournal
from packages.market_data.coinbase import CoinbaseMarketDataProvider
from packages.market_data.coingecko import CoinGeckoMarketDataProvider
from packages.market_data.csv_provider import CsvMarketDataProvider
from packages.market_data.ohlcv_csv import OhlcvCsvMarketDataProvider
from packages.market_data.quality import DataQualityReport, MarketDataQualityChecker
from packages.market_data.simulator import SimulatedMarketDataProvider
from packages.research.gdelt import GdeltResearchProvider
from packages.research.cryptopanic import CryptoPanicResearchProvider
from packages.research.composite import CompositeResearchProvider
from packages.research.scoring import ResearchScorer
from packages.risk.manager import RiskManager, RiskProfile
from packages.storage.sqlite_store import SQLiteStateStore
from packages.trader_intel.manual_provider import ManualTraderSignalProvider
from packages.trader_intel.scoring import TraderOutcomeTracker, TraderScorer
from packages.trader_intel.source_registry import TraderSourceRegistry


class ArenaEngine:
    def __init__(
        self,
        config_dir: str | Path = "config",
        audit_path: str | Path = "data/audit.jsonl",
        starting_cash_pln: float = 10000.0,
        risk_profile_name: str = "paper_safe",
        market_seed: int = 42,
        market_data_provider: str | None = None,
        state_path: str | Path | None = None,
    ) -> None:
        self.config_dir = Path(config_dir)
        self.allowlist = self._load_json("asset_allowlist.json")["assets"]
        self.strategy_book = self._load_json("strategy_book.json")
        self.autonomy_policy = AutonomyPolicy(self.config_dir / "autonomy_policy.json")
        self.coingecko_config = self._load_json("coingecko_assets.json")
        self.coinbase_config = self._load_json("coinbase_products.json")
        self.research_config = self._load_json("research_assets.json")
        self.risk_profile_name = risk_profile_name
        profile_data = self._load_json("risk_profiles.json")[risk_profile_name]
        self.trader_agent_mode = os.environ.get("TRADER_AGENT_MODE", "heuristic").lower()
        self.trader_risk_style = os.environ.get(
            "TRADER_RISK_STYLE",
            "high_risk" if risk_profile_name in {"paper_high_risk", "paper_high_risk_v2"} else "balanced",
        ).lower()
        self.market_data_provider_name = (market_data_provider or os.environ.get("MARKET_DATA_PROVIDER", "coinbase")).lower()
        self.public_web_research_enabled = os.environ.get("ENABLE_PUBLIC_WEB_RESEARCH", "false").lower() == "true"
        self.trader_intel_enabled = os.environ.get("ENABLE_TRADER_INTEL", "true").lower() == "true"
        self.profile = RiskProfile(**profile_data)
        self.state_store = SQLiteStateStore(state_path) if state_path else None
        restored_portfolio = self.state_store.load_latest_portfolio() if self.state_store else None
        self.portfolio = restored_portfolio or PaperPortfolio.create(starting_cash_pln)
        self.benchmarks = BenchmarkTracker(starting_cash_pln, self.allowlist)
        self.research_prediction_tracker = ResearchPredictionTracker(
            horizon_cycles=int(os.environ.get("RESEARCH_PREDICTION_HORIZON_CYCLES", "4")),
            min_move_bps=float(os.environ.get("RESEARCH_PREDICTION_MIN_MOVE_BPS", "20")),
        )
        self.opportunity_recorder = OpportunityRecorder(
            horizon_cycles=int(os.environ.get("OPPORTUNITY_HORIZON_CYCLES", "4")),
            min_net_move_bps=float(os.environ.get("OPPORTUNITY_MIN_NET_MOVE_BPS", "25")),
            min_reward_cost_ratio=float(os.environ.get("OPPORTUNITY_MIN_REWARD_COST_RATIO", "2")),
            fee_bps=float(os.environ.get("OPPORTUNITY_FEE_BPS", "10")),
        )
        self.market_data = self._build_market_data_provider(market_seed)
        self.data_quality = MarketDataQualityChecker(
            max_spread_bps=float(profile_data.get("max_data_quality_spread_bps", 250.0)),
        )
        self.audit = AuditLog(audit_path)
        self.executor = PaperExecutor(self.portfolio)
        self.learning_journal = LearningJournal()
        self.trader_source_registry = TraderSourceRegistry(self.config_dir / "trader_sources.json")
        self.trader_signal_provider = ManualTraderSignalProvider(
            path=os.environ.get("TRADER_SIGNAL_IMPORT_PATH", "data/trader_intel/manual_signals.json"),
            allowlist=self.allowlist,
            default_horizon_minutes=int(os.environ.get("TRADER_SIGNAL_HORIZON_MINUTES", "60")),
        )
        self.trader_outcome_tracker = TraderOutcomeTracker(
            cost_bps=float(os.environ.get("TRADER_SIGNAL_COST_BPS", "20")),
            min_move_bps=float(os.environ.get("TRADER_SIGNAL_MIN_MOVE_BPS", "15")),
        )
        self.trader_scorer = TraderScorer()
        self.risk = RiskManager(self.profile, self.allowlist, allowed_strategies=self.strategy_book["allowed_strategies"])
        self.market_scout = MarketScout()
        self.research_agent = self._build_research_agent()
        self.quant_agent = QuantAgent()
        if self.trader_agent_mode == "llm":
            self.trader_agent = LLMTraderAgent(
                allowed_assets=self.allowlist,
                allowed_strategies=self.strategy_book["allowed_strategies"],
            )
        else:
            self.trader_agent = TraderAgent(risk_style=self.trader_risk_style)
        self.cycles: list[dict[str, Any]] = self.state_store.load_recent_cycles() if self.state_store else []
        if self.cycles and self.cycles[-1].get("benchmark_state"):
            self.benchmarks = BenchmarkTracker.from_state(self.cycles[-1]["benchmark_state"])
        self.latest_prices: dict[str, float] = {}
        self.price_history: dict[str, list[float]] = self._restore_price_history(self.cycles)
        self.alerts: list[dict[str, Any]] = []

    def _build_research_agent(self) -> ResearchAgent:
        if not self.public_web_research_enabled:
            return ResearchAgent()
        provider_name = os.environ.get("RESEARCH_PROVIDER", "gdelt").lower()
        providers = []
        if provider_name in {"gdelt", "all"}:
            providers.append(GdeltResearchProvider(
            asset_keywords=self.research_config["assets"],
            timespan_minutes=int(os.environ.get("GDELT_TIMESPAN_MINUTES", "240")),
            max_records_per_asset=int(os.environ.get("GDELT_MAX_RECORDS_PER_ASSET", "5")),
            timeout_seconds=float(os.environ.get("GDELT_TIMEOUT_SECONDS", "3")),
            max_assets_per_cycle=int(os.environ.get("GDELT_MAX_ASSETS_PER_CYCLE", "4")),
            ))
        if provider_name in {"cryptopanic", "all"}:
            providers.append(CryptoPanicResearchProvider(
                api_key=os.environ.get("CRYPTOPANIC_API_KEY", ""),
                asset_keywords=self.research_config["assets"],
                timeout_seconds=float(os.environ.get("CRYPTOPANIC_TIMEOUT_SECONDS", "3")),
                max_assets_per_cycle=int(os.environ.get("CRYPTOPANIC_MAX_ASSETS_PER_CYCLE", "4")),
            ))
        if not providers:
            return ResearchAgent()
        provider = providers[0] if len(providers) == 1 else CompositeResearchProvider(providers)
        scorer = ResearchScorer(
            positive_terms=self.research_config["positive_terms"],
            negative_terms=self.research_config["negative_terms"],
            manipulation_terms=self.research_config["manipulation_terms"],
            high_impact_positive_terms=self.research_config.get("high_impact_positive_terms", []),
            high_impact_negative_terms=self.research_config.get("high_impact_negative_terms", []),
            trusted_domains=self.research_config.get("trusted_domains", {}),
            low_quality_domains=self.research_config.get("low_quality_domains", {}),
        )
        return ResearchAgent(provider=provider, scorer=scorer)

    def _load_json(self, filename: str) -> dict[str, Any]:
        with (self.config_dir / filename).open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _build_market_data_provider(self, market_seed: int):
        if self.market_data_provider_name == "simulated":
            return SimulatedMarketDataProvider(self.allowlist, seed=market_seed)
        if self.market_data_provider_name == "coingecko":
            return CoinGeckoMarketDataProvider(
                symbol_to_id={symbol: self.coingecko_config["assets"][symbol] for symbol in self.allowlist if symbol in self.coingecko_config["assets"]},
                vs_currency=self.coingecko_config.get("vs_currency", "pln"),
            )
        if self.market_data_provider_name == "coinbase":
            return CoinbaseMarketDataProvider(
                symbol_to_product={symbol: self.coinbase_config["products"][symbol] for symbol in self.allowlist if symbol in self.coinbase_config["products"]},
                target_currency=self.coinbase_config.get("target_currency", "PLN"),
            )
        if self.market_data_provider_name == "csv":
            return CsvMarketDataProvider(
                path=os.environ.get("CSV_MARKET_DATA_PATH", "data/market_data/sample_crypto.csv"),
                allowlist=self.allowlist,
            )
        if self.market_data_provider_name == "ohlcv_csv":
            return OhlcvCsvMarketDataProvider(
                path=os.environ.get("OHLCV_CSV_MARKET_DATA_PATH", "data/market_data/sample_ohlcv_crypto.csv"),
                allowlist=self.allowlist,
            )
        raise ValueError(f"Unsupported market data provider: {self.market_data_provider_name}")

    def run_cycle(self, mode: str = "paper") -> dict[str, Any]:
        if mode not in {"backtest", "shadow", "paper"}:
            raise ValueError("Live and read-only live modes are disabled in this MVP")
        cycle = DecisionCycle(mode=mode)
        self.risk.start_cycle()
        self.audit.append("cycle_started", cycle.to_dict(), cycle.cycle_id)
        try:
            snapshots = self.market_data.get_snapshots()
        except Exception as exc:
            return self._finish_market_data_error_cycle(cycle, str(exc))
        raw_snapshots = [snapshot.to_dict() for snapshot in snapshots]
        snapshots = self._normalize_snapshot_momentum(snapshots)
        data_quality_report = self.data_quality.check(snapshots)
        self.audit.append("data_quality_report", data_quality_report.to_dict(), cycle.cycle_id)
        if data_quality_report.status != "ok":
            self._record_alert(
                cycle.cycle_id,
                "critical" if data_quality_report.blocks_trading else "warning",
                "data_quality_issue",
                "Market data quality issues detected.",
                {"data_quality": data_quality_report.to_dict()},
            )
        if data_quality_report.blocks_trading:
            return self._finish_data_quality_blocked_cycle(cycle, snapshots, data_quality_report)
        original_snapshots = snapshots
        snapshots = self.data_quality.filter_usable(snapshots, data_quality_report)
        self.latest_prices = {snapshot.asset: snapshot.price_pln for snapshot in snapshots}
        trader_intel_update = self._update_trader_intel(cycle.cycle_id)
        if trader_intel_update:
            self.audit.append("trader_intel_update", trader_intel_update, cycle.cycle_id)
        benchmark_values = self.benchmarks.update(snapshots)
        self.audit.append(
            "market_snapshots",
            {
                "snapshots": [s.to_dict() for s in snapshots],
                "raw_snapshots": raw_snapshots,
                "excluded_assets": data_quality_report.blocked_assets,
                "raw_count": len(original_snapshots),
            },
            cycle.cycle_id,
        )
        market_signals = self.market_scout.run(snapshots)
        research_signals = self.research_agent.run(snapshots)
        if getattr(self.research_agent, "latest_items", []):
            self.audit.append(
                "research_items",
                {"items": [item.to_dict() for item in self.research_agent.latest_items]},
                cycle.cycle_id,
            )
        if getattr(self.research_agent, "latest_summaries", []):
            self.audit.append(
                "research_summaries",
                {"summaries": [summary.to_dict() for summary in self.research_agent.latest_summaries]},
                cycle.cycle_id,
            )
        quant_signals = self.quant_agent.run(snapshots)
        signals = market_signals + research_signals + quant_signals
        self.research_prediction_tracker.observe_cycle(research_signals, self.latest_prices)
        self.audit.append("agent_signals", {"signals": [s.to_dict() for s in signals]}, cycle.cycle_id)
        cycle_index = len(self.cycles)
        opportunity_outcomes = self._settle_opportunities(cycle_index)
        proposal = self.trader_agent.run(
            cycle.cycle_id,
            signals,
            snapshots,
            self.profile.max_position_pln,
            portfolio=self.portfolio,
            prices=self.latest_prices,
        )
        self.audit.append("trade_proposal", proposal.to_dict(), cycle.cycle_id)
        opportunity_candidates = self.opportunity_recorder.build_candidates(
            cycle.cycle_id,
            cycle_index,
            signals,
            snapshots,
            self.trader_risk_style,
            self.trader_agent._max_slippage_bps() if hasattr(self.trader_agent, "_max_slippage_bps") else self.profile.max_slippage_bps,
            selected_asset=proposal.asset,
            selected_action=proposal.action,
        )
        self.audit.append(
            "opportunity_candidates",
            {"candidates": opportunity_candidates, "new_outcomes": opportunity_outcomes},
            cycle.cycle_id,
        )
        snapshot = next((item for item in snapshots if item.asset == proposal.asset), None)
        decision = self.risk.evaluate(proposal, snapshot, self.portfolio, self.latest_prices)
        self.audit.append("risk_decision", decision.to_dict(), cycle.cycle_id)
        order = None
        fill = None
        reconciliation_ok = True
        if mode == "shadow":
            execution_status = "shadow_no_execution"
            execution_costs = self._empty_execution_costs()
        elif proposal.action == TradeAction.NO_TRADE.value:
            execution_status = "no_trade"
            execution_costs = self._empty_execution_costs()
        elif decision.decision != "approved":
            execution_status = "risk_rejected"
            execution_costs = self._empty_execution_costs()
            self._record_alert(
                cycle.cycle_id,
                "info",
                "risk_rejected",
                decision.reason,
                {"proposal_id": decision.proposal_id, "asset": proposal.asset, "action": proposal.action},
            )
        else:
            order = self.executor.build_order(proposal)
            order, fill = self.executor.execute(order, snapshot.price_pln, snapshot.spread_bps, proposal.max_slippage_bps)
            reconciliation_ok = self.executor.reconcile()
            execution_status = order.state
            execution_costs = self._execution_costs(proposal.quote_amount_pln, snapshot.spread_bps, fill.fee_pln, fill.slippage_pln)
            self.audit.append("paper_execution", {"order": order.to_dict(), "fill": fill.to_dict()}, cycle.cycle_id)
        portfolio_snapshot = self.portfolio.snapshot(self.latest_prices)
        benchmark_values = self.benchmarks.values()
        benchmark_delta_values = benchmark_deltas(portfolio_snapshot.total_value_pln, benchmark_values)
        self.audit.append("portfolio_snapshot", portfolio_snapshot.to_dict(), cycle.cycle_id)
        cycle.status = "finished"
        cycle.finished_at = now_iso()
        result = {
            "cycle": cycle.to_dict(),
            "mode": mode,
            "snapshots": [s.to_dict() for s in snapshots[:8]],
            "data_quality": data_quality_report.to_dict(),
            "signals": [s.to_dict() for s in signals],
            "proposal": proposal.to_dict(),
            "risk_decision": decision.to_dict(),
            "execution_status": execution_status,
            "execution_costs": execution_costs,
            "order": order.to_dict() if order else None,
            "fill": fill.to_dict() if fill else None,
            "reconciliation_ok": reconciliation_ok,
            "portfolio": portfolio_snapshot.to_dict(),
            "benchmarks": benchmark_values,
            "benchmark_state": self.benchmarks.to_state(),
            "benchmark_deltas": benchmark_delta_values,
            "positions": self.portfolio.positions_dict(self.latest_prices),
            "research_items": [item.to_dict() for item in getattr(self.research_agent, "latest_items", [])],
            "research_summaries": [summary.to_dict() for summary in getattr(self.research_agent, "latest_summaries", [])],
            "trader_intel": trader_intel_update,
            "opportunity_candidates": opportunity_candidates,
            "opportunity_outcomes": opportunity_outcomes,
        }
        self.cycles.append(result)
        learning_note = self.learning_journal.review_cycle(result)
        result["learning_note"] = learning_note
        self.audit.append("learning_note", learning_note, cycle.cycle_id)
        if self.state_store:
            self.state_store.save_opportunity_candidates(opportunity_candidates)
            self.state_store.save_cycle_result(result, self.portfolio)
            self.state_store.save_learning_note(learning_note)
        self.audit.append("cycle_finished", {"cycle_id": cycle.cycle_id, "status": cycle.status}, cycle.cycle_id)
        return result

    def _finish_market_data_error_cycle(self, cycle: DecisionCycle, error: str) -> dict[str, Any]:
        proposal = TradeProposal(
            cycle_id=cycle.cycle_id,
            asset=None,
            action=TradeAction.NO_TRADE.value,
            quote_amount_pln=0.0,
            strategy="no_trade",
            thesis=f"Market data unavailable: {error}",
            evidence=[],
            uncertainties=["market data provider failed"],
            exit_rule="No position opened.",
            confidence=1.0,
            max_slippage_bps=0,
            valid_until=now_iso(),
        )
        decision = self.risk.evaluate(proposal, None, self.portfolio, self.latest_prices)
        portfolio_snapshot = self.portfolio.snapshot(self.latest_prices)
        benchmark_values = self.benchmarks.values()
        benchmark_delta_values = benchmark_deltas(portfolio_snapshot.total_value_pln, benchmark_values)
        self.audit.append("market_data_error", {"error": error}, cycle.cycle_id)
        self._record_alert(cycle.cycle_id, "critical", "market_data_unavailable", error, {"mode": cycle.mode})
        self.audit.append("trade_proposal", proposal.to_dict(), cycle.cycle_id)
        self.audit.append("risk_decision", decision.to_dict(), cycle.cycle_id)
        self.audit.append("portfolio_snapshot", portfolio_snapshot.to_dict(), cycle.cycle_id)
        cycle.status = "finished"
        cycle.finished_at = now_iso()
        result = {
            "cycle": cycle.to_dict(),
            "mode": cycle.mode,
            "snapshots": [],
            "data_quality": {
                "status": "blocked",
                "checked_assets": 0,
                "issues": [{"severity": "critical", "code": "provider_error", "message": error, "asset": None}],
                "blocks_trading": True,
            },
            "signals": [],
            "proposal": proposal.to_dict(),
            "risk_decision": decision.to_dict(),
            "execution_status": "market_data_unavailable_no_trade",
            "execution_costs": self._empty_execution_costs(),
            "order": None,
            "fill": None,
            "reconciliation_ok": True,
            "portfolio": portfolio_snapshot.to_dict(),
            "benchmarks": benchmark_values,
            "benchmark_state": self.benchmarks.to_state(),
            "benchmark_deltas": benchmark_delta_values,
            "positions": self.portfolio.positions_dict(self.latest_prices),
            "research_items": [],
            "research_summaries": [],
        }
        self.cycles.append(result)
        learning_note = self.learning_journal.review_cycle(result)
        result["learning_note"] = learning_note
        self.audit.append("learning_note", learning_note, cycle.cycle_id)
        if self.state_store:
            self.state_store.save_cycle_result(result, self.portfolio)
            self.state_store.save_learning_note(learning_note)
        self.audit.append("cycle_finished", {"cycle_id": cycle.cycle_id, "status": cycle.status}, cycle.cycle_id)
        return result

    def _finish_data_quality_blocked_cycle(
        self,
        cycle: DecisionCycle,
        snapshots,
        data_quality_report: DataQualityReport,
    ) -> dict[str, Any]:
        self.latest_prices = {snapshot.asset: snapshot.price_pln for snapshot in snapshots if snapshot.price_pln > 0}
        proposal = TradeProposal(
            cycle_id=cycle.cycle_id,
            asset=None,
            action=TradeAction.NO_TRADE.value,
            quote_amount_pln=0.0,
            strategy="no_trade",
            thesis="Market data quality gate blocked trading.",
            evidence=[issue.message for issue in data_quality_report.issues],
            uncertainties=["market data quality failed"],
            exit_rule="No position opened.",
            confidence=1.0,
            max_slippage_bps=0,
            valid_until=now_iso(),
        )
        decision = self.risk.evaluate(proposal, None, self.portfolio, self.latest_prices)
        portfolio_snapshot = self.portfolio.snapshot(self.latest_prices)
        benchmark_values = self.benchmarks.values()
        benchmark_delta_values = benchmark_deltas(portfolio_snapshot.total_value_pln, benchmark_values)
        self.audit.append("market_snapshots", {"snapshots": [s.to_dict() for s in snapshots]}, cycle.cycle_id)
        self.audit.append("trade_proposal", proposal.to_dict(), cycle.cycle_id)
        self.audit.append("risk_decision", decision.to_dict(), cycle.cycle_id)
        self.audit.append("portfolio_snapshot", portfolio_snapshot.to_dict(), cycle.cycle_id)
        cycle.status = "finished"
        cycle.finished_at = now_iso()
        result = {
            "cycle": cycle.to_dict(),
            "mode": cycle.mode,
            "snapshots": [s.to_dict() for s in snapshots[:8]],
            "data_quality": data_quality_report.to_dict(),
            "signals": [],
            "proposal": proposal.to_dict(),
            "risk_decision": decision.to_dict(),
            "execution_status": "data_quality_blocked_no_trade",
            "execution_costs": self._empty_execution_costs(),
            "order": None,
            "fill": None,
            "reconciliation_ok": True,
            "portfolio": portfolio_snapshot.to_dict(),
            "benchmarks": benchmark_values,
            "benchmark_state": self.benchmarks.to_state(),
            "benchmark_deltas": benchmark_delta_values,
            "positions": self.portfolio.positions_dict(self.latest_prices),
            "research_items": [],
            "research_summaries": [],
        }
        self.cycles.append(result)
        learning_note = self.learning_journal.review_cycle(result)
        result["learning_note"] = learning_note
        self.audit.append("learning_note", learning_note, cycle.cycle_id)
        if self.state_store:
            self.state_store.save_cycle_result(result, self.portfolio)
            self.state_store.save_learning_note(learning_note)
        self.audit.append("cycle_finished", {"cycle_id": cycle.cycle_id, "status": cycle.status}, cycle.cycle_id)
        return result

    def _empty_execution_costs(self) -> dict[str, float]:
        return {
            "fee_pln": 0.0,
            "slippage_pln": 0.0,
            "spread_cost_pln": 0.0,
            "total_cost_pln": 0.0,
        }

    def _execution_costs(self, notional_pln: float, spread_bps: float, fee_pln: float, slippage_pln: float) -> dict[str, float]:
        spread_cost = notional_pln * spread_bps / 20000
        total = fee_pln + slippage_pln + spread_cost
        return {
            "fee_pln": round(fee_pln, 4),
            "slippage_pln": round(slippage_pln, 4),
            "spread_cost_pln": round(spread_cost, 4),
            "total_cost_pln": round(total, 4),
        }

    def _record_alert(self, cycle_id: str, severity: str, code: str, message: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        alert = {
            "cycle_id": cycle_id,
            "severity": severity,
            "code": code,
            "message": message,
            "context": context or {},
            "created_at": now_iso(),
        }
        self.alerts.append(alert)
        self.alerts = self.alerts[-100:]
        self.audit.append("alert", alert, cycle_id)
        if self.state_store:
            self.state_store.save_alert(alert)
        return alert

    def state(self) -> dict[str, Any]:
        if self.state_store:
            restored_portfolio = self.state_store.load_latest_portfolio()
            if restored_portfolio:
                self.portfolio = restored_portfolio
            self.cycles = self.state_store.load_recent_cycles()
        prices = self.latest_prices or getattr(self.market_data, "prices", {})
        if self.cycles and self.cycles[-1].get("positions"):
            prices = {row["asset"]: row["market_price_pln"] for row in self.cycles[-1]["positions"]}
        snapshot = self.portfolio.snapshot(prices)
        benchmark_values = self.cycles[-1].get("benchmarks", self.benchmarks.values()) if self.cycles else self.benchmarks.values()
        benchmark_delta_values = self.cycles[-1].get("benchmark_deltas") if self.cycles else None
        runner_status = self._runner_status()
        return {
            "portfolio": snapshot.to_dict(),
            "benchmarks": benchmark_values,
            "benchmark_deltas": benchmark_delta_values or benchmark_deltas(snapshot.total_value_pln, benchmark_values),
            "positions": self.portfolio.positions_dict(prices),
            "cycles": self.cycles[-50:],
            "latest_cycle": self.cycles[-1] if self.cycles else None,
            "risk_profile": self.profile.__dict__,
            "strategy_book": self.strategy_book,
            "allowlist": self.allowlist,
            "audit_ok": self.audit.verify_chain(),
            "alerts": self.alerts,
            "mode": "paper",
            "trader_agent_mode": self.trader_agent_mode,
            "trader_risk_style": self.trader_risk_style,
            "risk_profile_name": self.risk_profile_name,
            "market_data_provider": self.market_data_provider_name,
            "autonomy": self.autonomy_policy.summary(),
            "public_web_research_enabled": self.public_web_research_enabled,
            "trader_intel_enabled": self.trader_intel_enabled,
            "latest_research": {
                "items": [item.to_dict() for item in getattr(self.research_agent, "latest_items", [])[:20]],
                "summaries": [summary.to_dict() for summary in getattr(self.research_agent, "latest_summaries", [])[:20]],
            },
            "research_prediction": self.research_prediction_tracker.summary(),
            "trader_intel": self.trader_intel_state(),
            "opportunities": self.opportunity_state(),
            "data_quality": self.cycles[-1].get("data_quality") if self.cycles else None,
            "storage": {
                "enabled": self.state_store is not None,
                "counts": self.state_store.counts() if self.state_store else {},
            },
            "runner": runner_status,
            "learning_notes": self.state_store.load_recent_learning_notes() if self.state_store else [],
            "persistent_alerts": self.state_store.load_recent_alerts() if self.state_store else self.alerts[-20:],
        }

    def run_many(self, count: int, mode: str = "paper") -> list[dict[str, Any]]:
        return [self.run_cycle(mode=mode) for _ in range(count)]

    def _restore_price_history(self, cycles: list[dict[str, Any]]) -> dict[str, list[float]]:
        history: dict[str, list[float]] = {}
        for cycle in cycles[-16:]:
            for snapshot in cycle.get("snapshots", []):
                asset = snapshot.get("asset")
                price = snapshot.get("price_pln")
                if not asset or price is None:
                    continue
                history.setdefault(asset, []).append(float(price))
                history[asset] = history[asset][-16:]
        return history

    def _normalize_snapshot_momentum(self, snapshots: list[MarketSnapshot]) -> list[MarketSnapshot]:
        for snapshot in snapshots:
            history = self.price_history.get(snapshot.asset, [])
            snapshot.previous_price_pln = history[-1] if history else snapshot.price_pln
        for snapshot in snapshots:
            self.price_history.setdefault(snapshot.asset, []).append(snapshot.price_pln)
            self.price_history[snapshot.asset] = self.price_history[snapshot.asset][-16:]
        return snapshots

    def _runner_status(self) -> dict[str, Any] | None:
        if not self.state_store:
            return None
        status = self.state_store.load_latest_runner_status()
        if not status:
            return None
        status = status.copy()
        heartbeat_at = status.get("heartbeat_at")
        interval = float(status.get("interval_seconds") or 0)
        if heartbeat_at:
            try:
                parsed = datetime.fromisoformat(str(heartbeat_at).replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                age_seconds = (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds()
                status["heartbeat_age_seconds"] = round(age_seconds, 2)
                stale_after = max(180.0, interval + 180.0)
                status["stale_after_seconds"] = stale_after
                if status.get("status") in {"running", "waiting"} and age_seconds > stale_after:
                    status["reported_status"] = status["status"]
                    status["status"] = "stale"
                    status["reason"] = f"Runner heartbeat is stale: {age_seconds:.0f}s old."
            except ValueError:
                status["status"] = "stale"
                status["reason"] = "Runner heartbeat timestamp is invalid."
        return status

    def _settle_opportunities(self, cycle_index: int) -> list[dict[str, Any]]:
        if not self.state_store:
            return []
        pending = self.state_store.load_pending_opportunity_candidates()
        outcomes = self.opportunity_recorder.evaluate_due(pending, self.latest_prices, cycle_index)
        if outcomes:
            self.state_store.save_opportunity_outcomes(outcomes)
        return outcomes

    def opportunity_state(self) -> dict[str, Any]:
        if not self.state_store:
            return {
                "candidates": [],
                "outcomes": [],
                "counts": {"candidates": 0, "outcomes": 0, "missed_opportunities": 0},
                "top_blockers": [],
            }
        return self.state_store.opportunity_summary()

    def _update_trader_intel(self, cycle_id: str) -> dict[str, Any] | None:
        if not self.trader_intel_enabled or not self.state_store:
            return None
        imported = [signal.to_dict() for signal in self.trader_signal_provider.fetch(self.latest_prices)]
        for signal in imported:
            self.state_store.save_trader_signal(signal)
        pending = self.state_store.load_pending_trader_signals()
        outcomes = [outcome.to_dict() for outcome in self.trader_outcome_tracker.evaluate_due(pending, self.latest_prices)]
        for outcome in outcomes:
            self.state_store.save_trader_signal_outcome(outcome)
        signals = self.state_store.load_trader_signals(limit=500)
        all_outcomes = self.state_store.load_trader_signal_outcomes(limit=1000)
        scores = [score.to_dict() for score in self.trader_scorer.score(signals, all_outcomes)]
        self.state_store.save_trader_scores(scores)
        return {
            "cycle_id": cycle_id,
            "imported_signals": len(imported),
            "new_outcomes": len(outcomes),
            "scores_updated": len(scores),
            "decision_influence": "disabled",
        }

    def trader_intel_state(self) -> dict[str, Any]:
        summary = self.state_store.trader_intel_summary() if self.state_store else {
            "signals": [],
            "outcomes": [],
            "scores": [],
            "counts": {"signals": 0, "outcomes": 0, "scores": 0},
            "paper_only": True,
            "decision_influence": "disabled",
        }
        summary["enabled"] = self.trader_intel_enabled
        summary["sources"] = self.trader_source_registry.summary()
        summary["rules"] = [
            "signals are evaluated from detected_at",
            "public trader signals cannot directly execute trades",
            "small samples are penalized",
            "private groups and gated sources remain disabled",
        ]
        return summary
