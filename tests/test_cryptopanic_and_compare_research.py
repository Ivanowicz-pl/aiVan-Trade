import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from apps.worker.compare_research import build_report
from packages.domain.models import MarketSnapshot
from packages.research.composite import CompositeResearchProvider
from packages.research.cryptopanic import CryptoPanicResearchProvider
from packages.research.models import ResearchItem


class _FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class CryptoPanicAndCompareResearchTests(unittest.TestCase):
    def test_cryptopanic_provider_returns_empty_without_key(self):
        provider = CryptoPanicResearchProvider("", {"BTC": ["Bitcoin"]})
        self.assertEqual(provider.fetch([MarketSnapshot("BTC", 100, 99, 5, 0.8, 100)]), [])

    def test_cryptopanic_provider_normalizes_posts(self):
        payload = {
            "results": [
                {
                    "title": "Bitcoin upgrade attracts inflows",
                    "url": "https://example.com/btc",
                    "published_at": "2026-07-02T10:00:00Z",
                    "source": {"domain": "example.com"},
                    "votes": {"positive": 3, "negative": 0, "important": 1},
                }
            ]
        }
        provider = CryptoPanicResearchProvider("key", {"BTC": ["Bitcoin"]}, cache_path=Path(tempfile.gettempdir()) / "cryptopanic-test.json")
        with patch("packages.research.cryptopanic.urlopen", return_value=_FakeResponse(payload)):
            items = provider.fetch([MarketSnapshot("BTC", 100, 99, 5, 0.8, 100)])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].source, "CryptoPanic")

    def test_composite_provider_deduplicates_urls(self):
        class Provider:
            def fetch(self, snapshots):
                return [ResearchItem("BTC", "title", "https://example.com", "source", "now")]

        provider = CompositeResearchProvider([Provider(), Provider()])
        items = provider.fetch([MarketSnapshot("BTC", 100, 99, 5, 0.8, 100)])
        self.assertEqual(len(items), 1)

    def test_compare_research_report_has_two_variants(self):
        report = build_report(1, 10000, 1, "simulated", "cryptopanic")
        self.assertEqual(len(report["runs"]), 2)
        self.assertEqual(report["runs"][0]["enabled"], False)
        self.assertEqual(report["runs"][1]["enabled"], True)


if __name__ == "__main__":
    unittest.main()
