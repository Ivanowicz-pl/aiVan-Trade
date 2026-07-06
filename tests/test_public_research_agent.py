import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from apps.worker.engine import ArenaEngine
from packages.agents.heuristic import ResearchAgent
from packages.domain.models import MarketSnapshot
from packages.research.gdelt import GdeltResearchProvider
from packages.research.models import ResearchItem
from packages.research.scoring import ResearchScorer


class _FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class PublicResearchAgentTests(unittest.TestCase):
    def scorer(self):
        return ResearchScorer(
            positive_terms=["approval", "upgrade", "listing"],
            negative_terms=["hack", "lawsuit", "delisting"],
            manipulation_terms=["100x", "buy now"],
        )

    def test_gdelt_provider_normalizes_articles(self):
        payload = {
            "articles": [
                {
                    "title": "Bitcoin ETF approval draws inflows",
                    "url": "https://example.com/btc",
                    "seendate": "20260702120000",
                    "domain": "example.com",
                    "language": "English",
                    "sourcecountry": "US",
                }
            ]
        }
        provider = GdeltResearchProvider({"BTC": ["Bitcoin", "BTC"]}, cache_path=Path(tempfile.gettempdir()) / "gdelt-test.json")
        with patch("packages.research.gdelt.urlopen", return_value=_FakeResponse(payload)):
            items = provider.fetch([MarketSnapshot("BTC", 100, 99, 5, 0.8, 100)])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].asset, "BTC")
        self.assertEqual(items[0].source, "GDELT")

    def test_research_scorer_detects_bearish_manipulation_risk(self):
        items = [
            ResearchItem("ETH", "Ethereum bridge hack reported", "https://example.com/1", "test", "now", domain="a.com"),
            ResearchItem("ETH", "Buy now ETH 100x guaranteed", "https://example.com/2", "test", "now", domain="b.com"),
        ]
        summaries = self.scorer().summarize(items)
        self.assertEqual(summaries[0].sentiment, "bearish")
        self.assertGreater(summaries[0].manipulation_risk, 0)
        signal = self.scorer().to_signals(summaries)[0]
        self.assertEqual(signal.signal_type, "public_research")
        self.assertIn("untrusted_external_text", signal.policy_flags)

    def test_research_agent_returns_guard_when_disabled(self):
        signal = ResearchAgent().run([MarketSnapshot("BTC", 100, 99, 5, 0.8, 100)])[0]
        self.assertEqual(signal.signal_type, "research_guard")

    def test_research_agent_returns_empty_when_enabled_without_items(self):
        class EmptyProvider:
            def fetch(self, snapshots):
                return []

        signal = ResearchAgent(provider=EmptyProvider(), scorer=self.scorer()).run([MarketSnapshot("BTC", 100, 99, 5, 0.8, 100)])[0]
        self.assertEqual(signal.signal_type, "research_empty")
        self.assertIn("public_web_research", signal.policy_flags)

    def test_engine_can_include_public_research_signal_when_enabled(self):
        class FakeProvider:
            def fetch(self, snapshots):
                return [ResearchItem("BTC", "Bitcoin upgrade approved", "https://example.com", "fake", "now", domain="example.com")]

        with tempfile.TemporaryDirectory() as temp:
            with patch.dict("os.environ", {"ENABLE_PUBLIC_WEB_RESEARCH": "true"}, clear=False):
                engine = ArenaEngine(audit_path=Path(temp) / "audit.jsonl", market_data_provider="simulated")
                engine.research_agent = ResearchAgent(provider=FakeProvider(), scorer=self.scorer())
                result = engine.run_cycle()
        signal_types = {signal["signal_type"] for signal in result["signals"]}
        self.assertIn("public_research", signal_types)
        self.assertTrue(result["proposal"]["action"] in {"buy", "sell", "no_trade"})


if __name__ == "__main__":
    unittest.main()
