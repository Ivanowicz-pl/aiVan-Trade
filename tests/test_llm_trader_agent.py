import unittest

from packages.agents.llm_trader import LLMTraderAgent
from packages.domain.models import MarketSnapshot, Signal


class FakeClient:
    def __init__(self, payload):
        self.payload = payload

    def complete_trade_proposal(self, system_prompt, payload):
        return self.payload


class LLMTraderAgentTests(unittest.TestCase):
    def agent(self, payload):
        return LLMTraderAgent(
            client=FakeClient(payload),
            allowed_assets=["BTC"],
            allowed_strategies=["momentum_volume_filter", "exit_risk_reduction", "no_trade"],
        )

    def inputs(self):
        signals = [
            Signal("Market Scout", "market_momentum", "BTC", "bullish", 0.8, 0.7, ["momentum"]),
            Signal("Quant Agent", "volatility_filter", "BTC", "risk_ok", 0.5, 0.65, ["volatility"]),
        ]
        snapshots = [MarketSnapshot("BTC", 100.0, 99.0, 20.0, 0.8, 80.0)]
        return signals, snapshots

    def test_valid_llm_output_becomes_trade_proposal(self):
        raw = {
            "asset": "BTC",
            "action": "buy",
            "quote_amount_pln": 100,
            "strategy": "momentum_volume_filter",
            "thesis": "BTC momentum is positive.",
            "evidence": ["momentum"],
            "uncertainties": ["paper mode"],
            "exit_rule": "Exit on bearish momentum.",
            "confidence": 0.7,
            "max_slippage_bps": 30,
        }
        signals, snapshots = self.inputs()
        proposal = self.agent(raw).run("cycle", signals, snapshots, 100)
        self.assertEqual(proposal.action, "buy")
        self.assertEqual(proposal.asset, "BTC")

    def test_forbidden_strategy_falls_back_to_no_trade(self):
        raw = {
            "asset": "BTC",
            "action": "buy",
            "quote_amount_pln": 100,
            "strategy": "martingale",
            "thesis": "Bad strategy.",
            "evidence": ["test"],
            "uncertainties": [],
            "exit_rule": "none",
            "confidence": 0.7,
            "max_slippage_bps": 30,
        }
        signals, snapshots = self.inputs()
        proposal = self.agent(raw).run("cycle", signals, snapshots, 100)
        self.assertEqual(proposal.action, "no_trade")
        self.assertIn("strategy", proposal.thesis.lower())

    def test_missing_fields_falls_back_to_no_trade(self):
        signals, snapshots = self.inputs()
        proposal = self.agent({"action": "buy"}).run("cycle", signals, snapshots, 100)
        self.assertEqual(proposal.action, "no_trade")

    def test_client_error_falls_back_to_no_trade(self):
        class BrokenClient:
            def complete_trade_proposal(self, system_prompt, payload):
                raise RuntimeError("network down")

        signals, snapshots = self.inputs()
        agent = LLMTraderAgent(
            client=BrokenClient(),
            allowed_assets=["BTC"],
            allowed_strategies=["momentum_volume_filter"],
        )
        proposal = agent.run("cycle", signals, snapshots, 100)
        self.assertEqual(proposal.action, "no_trade")
        self.assertIn("network down", proposal.thesis)


if __name__ == "__main__":
    unittest.main()

