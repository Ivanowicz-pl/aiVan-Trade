import unittest

from packages.agents.heuristic import MarketScout, QuantAgent, TraderAgent
from packages.domain.models import Fill, MarketSnapshot, Signal
from packages.execution.portfolio import PaperPortfolio


class TraderAgentTests(unittest.TestCase):
    def test_real_market_signals_do_not_claim_simulation(self):
        snapshot = MarketSnapshot("BTC", 110.0, 100.0, 10.0, 0.8, 120.0, source="coinbase:BTC-USD", is_real_data=True)
        market_signal = MarketScout().run([snapshot])[0]
        quant_signal = QuantAgent().run([snapshot])[0]
        self.assertEqual(market_signal.uncertainties, [])
        self.assertEqual(quant_signal.uncertainties, [])

    def test_exits_open_position_on_bearish_momentum(self):
        portfolio = PaperPortfolio.create(1000)
        portfolio.apply_fill(Fill("order", "BTC", "buy", 1.0, 100.0, 0.0, 0.0))
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bearish", 0.8, 0.7, ["momentum_bps=-100"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.6, 0.65, ["volatility_bps=80"]),
        ]
        snapshots = [MarketSnapshot("BTC", 98.0, 100.0, 20.0, 0.8, 80.0)]
        proposal = TraderAgent().run("cycle", signals, snapshots, 100, portfolio=portfolio, prices={"BTC": 98.0})
        self.assertEqual(proposal.action, "sell")
        self.assertEqual(proposal.strategy, "exit_risk_reduction")
        self.assertEqual(proposal.quote_amount_pln, 98.0)

    def test_quant_agent_uses_wider_threshold_for_real_crypto_data(self):
        snapshot = MarketSnapshot("BTC", 100.0, 95.0, 5.0, 1.0, 500.0, source="coinbase:BTC-USD", is_real_data=True)
        signal = QuantAgent().run([snapshot])[0]
        self.assertEqual(signal.direction, "risk_ok")

    def test_bearish_research_blocks_new_entry(self):
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bullish", 0.8, 0.7, ["momentum_bps=100"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.6, 0.65, ["volatility_bps=80"]),
            Signal("Public Research Agent", "public_research", "BTC", "bearish", 0.9, 0.7, ["hack"], policy_flags=["high_impact_negative_event"]),
        ]
        snapshots = [MarketSnapshot("BTC", 110.0, 100.0, 10.0, 0.8, 80.0)]
        proposal = TraderAgent().run("cycle", signals, snapshots, 100)
        self.assertEqual(proposal.action, "no_trade")

    def test_bullish_research_can_support_entry(self):
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bullish", 0.6, 0.65, ["momentum_bps=80"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.6, 0.65, ["volatility_bps=80"]),
            Signal("Public Research Agent", "public_research", "BTC", "bullish", 0.9, 0.7, ["approval"], policy_flags=["high_impact_positive_event"]),
        ]
        snapshots = [MarketSnapshot("BTC", 110.0, 100.0, 10.0, 0.8, 80.0)]
        proposal = TraderAgent().run("cycle", signals, snapshots, 100)
        self.assertEqual(proposal.action, "buy")

    def test_high_risk_trader_uses_larger_position_size(self):
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bullish", 1.0, 0.75, ["momentum_bps=220"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.9, 0.65, ["volatility_bps=80"]),
        ]
        snapshots = [MarketSnapshot("BTC", 110.0, 100.0, 10.0, 1.0, 80.0, is_real_data=True)]
        balanced = TraderAgent().run("cycle", signals, snapshots, 1500)
        high_risk = TraderAgent(risk_style="high_risk").run("cycle", signals, snapshots, 1500)
        self.assertGreater(high_risk.quote_amount_pln, balanced.quote_amount_pln)
        self.assertEqual(high_risk.quote_amount_pln, 750)
        self.assertEqual(high_risk.max_slippage_bps, 35)

    def test_trader_blocks_entry_when_expected_move_does_not_cover_costs(self):
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bullish", 0.3, 0.56, ["momentum_bps=55"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.9, 0.65, ["volatility_bps=80"]),
        ]
        snapshots = [MarketSnapshot("BTC", 100.55, 100.0, 120.0, 0.05, 80.0, is_real_data=True)]
        proposal = TraderAgent(risk_style="high_risk").run("cycle", signals, snapshots, 950)
        self.assertEqual(proposal.action, "no_trade")
        self.assertIn("costs", proposal.thesis)

    def test_high_risk_does_not_buy_when_already_fully_exposed(self):
        portfolio = PaperPortfolio.create(1000)
        portfolio.apply_fill(Fill("order", "BTC", "buy", 9.0, 100.0, 0.0, 0.0))
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bullish", 1.0, 0.75, ["momentum_bps=220"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.9, 0.65, ["volatility_bps=80"]),
        ]
        snapshots = [MarketSnapshot("BTC", 102.0, 100.0, 10.0, 1.0, 80.0, is_real_data=True)]
        proposal = TraderAgent(risk_style="high_risk").run("cycle", signals, snapshots, 950, portfolio=portfolio, prices={"BTC": 102})
        self.assertEqual(proposal.action, "no_trade")

    def test_high_risk_blocks_alt_entry_when_market_regime_is_weak(self):
        signals = [
            Signal("Market Scout", "market_momentum", "XRP", "bullish", 1.0, 0.75, ["momentum_bps=220"]),
            Signal("Quant Agent", "volatility_filter", "XRP", "risk_ok", 0.9, 0.65, ["volatility_bps=80"]),
        ]
        snapshots = [
            MarketSnapshot("BTC", 95.0, 100.0, 10.0, 1.0, 80.0, is_real_data=True),
            MarketSnapshot("ETH", 99.0, 100.0, 10.0, 1.0, 80.0, is_real_data=True),
            MarketSnapshot("XRP", 110.0, 100.0, 10.0, 1.0, 80.0, is_real_data=True),
        ]
        proposal = TraderAgent(risk_style="high_risk").run("cycle", signals, snapshots, 950)
        self.assertEqual(proposal.action, "no_trade")


if __name__ == "__main__":
    unittest.main()
