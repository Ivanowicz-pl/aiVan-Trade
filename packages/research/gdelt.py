from __future__ import annotations

import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from packages.domain.models import MarketSnapshot
from packages.research.models import ResearchItem


class GdeltResearchProvider:
    base_url = "https://api.gdeltproject.org/api/v2/doc/doc"

    def __init__(
        self,
        asset_keywords: dict[str, list[str]],
        timespan_minutes: int = 240,
        max_records_per_asset: int = 8,
        timeout_seconds: float = 3.0,
        max_assets_per_cycle: int = 4,
        cache_path: str | Path = "data/runtime/gdelt_research.json",
    ) -> None:
        self.asset_keywords = asset_keywords
        self.timespan_minutes = timespan_minutes
        self.max_records_per_asset = max_records_per_asset
        self.timeout_seconds = timeout_seconds
        self.max_assets_per_cycle = max_assets_per_cycle
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)

    def fetch(self, snapshots: list[MarketSnapshot]) -> list[ResearchItem]:
        items: list[ResearchItem] = []
        for snapshot in snapshots[: self.max_assets_per_cycle]:
            keywords = self.asset_keywords.get(snapshot.asset, [snapshot.asset])
            query = self._build_query(snapshot.asset, keywords)
            try:
                items.extend(self._fetch_asset(snapshot.asset, query))
            except Exception:
                items.extend(self._cached_asset_items(snapshot.asset))
        self._write_cache(items)
        return items

    def _build_query(self, asset: str, keywords: list[str]) -> str:
        quoted = [f'"{keyword}"' if " " in keyword else keyword for keyword in keywords[:3]]
        return f"({' OR '.join(quoted)}) cryptocurrency"

    def _fetch_asset(self, asset: str, query: str) -> list[ResearchItem]:
        params = {
            "query": query,
            "mode": "ArtList",
            "format": "json",
            "timespan": f"{self.timespan_minutes}m",
            "maxrecords": str(self.max_records_per_asset),
            "sort": "HybridRel",
        }
        url = f"{self.base_url}?{urlencode(params)}"
        request = Request(url, headers={"User-Agent": "AI-Capital-Arena/0.1 public research"})
        with urlopen(request, timeout=self.timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
        rows = payload.get("articles", [])
        return [self._item_from_article(asset, row) for row in rows if row.get("url") and row.get("title")]

    def _item_from_article(self, asset: str, row: dict) -> ResearchItem:
        return ResearchItem(
            asset=asset,
            title=str(row.get("title", ""))[:300],
            url=str(row.get("url", "")),
            source="GDELT",
            published_at=str(row.get("seendate") or row.get("date") or ""),
            domain=str(row.get("domain", "")),
            language=str(row.get("language", "")),
            source_country=str(row.get("sourcecountry", "")),
        )

    def _write_cache(self, items: list[ResearchItem]) -> None:
        payload = {"created_at_unix": time.time(), "items": [item.to_dict() for item in items]}
        self.cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _cached_asset_items(self, asset: str) -> list[ResearchItem]:
        if not self.cache_path.exists():
            return []
        try:
            payload = json.loads(self.cache_path.read_text(encoding="utf-8"))
            rows = payload.get("items", [])
            return [ResearchItem(**row) for row in rows if row.get("asset") == asset]
        except Exception:
            return []
