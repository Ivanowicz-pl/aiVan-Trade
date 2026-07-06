from __future__ import annotations

import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from packages.domain.models import MarketSnapshot
from packages.research.models import ResearchItem


class CryptoPanicResearchProvider:
    base_url = "https://cryptopanic.com/api/v1/posts/"

    def __init__(
        self,
        api_key: str,
        asset_keywords: dict[str, list[str]],
        timeout_seconds: float = 3.0,
        max_assets_per_cycle: int = 4,
        cache_path: str | Path = "data/runtime/cryptopanic_research.json",
    ) -> None:
        self.api_key = api_key
        self.asset_keywords = asset_keywords
        self.timeout_seconds = timeout_seconds
        self.max_assets_per_cycle = max_assets_per_cycle
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)

    def fetch(self, snapshots: list[MarketSnapshot]) -> list[ResearchItem]:
        if not self.api_key:
            return []
        items: list[ResearchItem] = []
        for snapshot in snapshots[: self.max_assets_per_cycle]:
            try:
                items.extend(self._fetch_asset(snapshot.asset))
            except Exception:
                items.extend(self._cached_asset_items(snapshot.asset))
        self._write_cache(items)
        return items

    def _fetch_asset(self, asset: str) -> list[ResearchItem]:
        params = {
            "auth_token": self.api_key,
            "currencies": asset,
            "kind": "news",
            "public": "true",
        }
        request = Request(f"{self.base_url}?{urlencode(params)}", headers={"User-Agent": "AI-Capital-Arena/0.1 public research"})
        with urlopen(request, timeout=self.timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
        rows = payload.get("results", [])
        return [self._item_from_post(asset, row) for row in rows if row.get("url") and row.get("title")]

    def _item_from_post(self, asset: str, row: dict) -> ResearchItem:
        source = row.get("source") or {}
        votes = row.get("votes") or {}
        title = str(row.get("title", ""))[:300]
        vote_suffix = ""
        if votes:
            vote_suffix = f" [votes positive={votes.get('positive', 0)} negative={votes.get('negative', 0)} important={votes.get('important', 0)}]"
        return ResearchItem(
            asset=asset,
            title=f"{title}{vote_suffix}",
            url=str(row.get("url", "")),
            source="CryptoPanic",
            published_at=str(row.get("published_at") or ""),
            domain=str(source.get("domain") or source.get("title") or "cryptopanic.com"),
            language="",
            source_country="",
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
