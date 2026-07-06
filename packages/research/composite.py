from __future__ import annotations

from packages.domain.models import MarketSnapshot
from packages.research.models import ResearchItem


class CompositeResearchProvider:
    def __init__(self, providers: list) -> None:
        self.providers = providers

    def fetch(self, snapshots: list[MarketSnapshot]) -> list[ResearchItem]:
        items: list[ResearchItem] = []
        for provider in self.providers:
            items.extend(provider.fetch(snapshots))
        seen: set[tuple[str, str]] = set()
        deduped: list[ResearchItem] = []
        for item in items:
            key = (item.asset, item.url)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return deduped
