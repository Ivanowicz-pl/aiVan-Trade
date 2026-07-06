import unittest

from packages.research.source_registry import ResearchSourceRegistry


class ResearchSourceRegistryTests(unittest.TestCase):
    def test_loads_planned_public_sources(self):
        registry = ResearchSourceRegistry("config/research_sources.json")
        names = {source.name for source in registry.active_or_planned_sources()}
        self.assertIn("CryptoPanic", names)
        self.assertIn("GDELT DOC/Event", names)
        self.assertIn("Reddit Data API", names)

    def test_disabled_private_sources_are_excluded_by_default(self):
        registry = ResearchSourceRegistry("config/research_sources.json")
        names = {source.name for source in registry.sources()}
        self.assertNotIn("Discord bot on approved servers", names)
        self.assertNotIn("WhatsApp official API or user exports", names)

    def test_signal_schema_requires_evidence(self):
        registry = ResearchSourceRegistry("config/research_sources.json")
        self.assertIn("evidence", registry.signal_schema())

    def test_blocked_behaviors_include_no_direct_trade_from_one_source(self):
        registry = ResearchSourceRegistry("config/research_sources.json")
        self.assertIn("do not trade directly from one source", registry.blocked_behaviors())


if __name__ == "__main__":
    unittest.main()
