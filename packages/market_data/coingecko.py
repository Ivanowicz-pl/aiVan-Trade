from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from packages.domain.models import MarketSnapshot


@dataclass
class CoinGeckoMarketDataProvider:
    symbol_to_id: dict[str, str]
    vs_currency: str = "pln"
    timeout_seconds: int = 20
    cache_path: Path = Path("data/runtime/coingecko_markets.json")
    cache_ttl_seconds: int = 60

    def get_snapshots(self) -> list[MarketSnapshot]:
        rows = self._fetch_with_cache()
        return self._parse(rows)

    def _fetch_with_cache(self) -> list[dict[str, Any]]:
        cached = self._read_cache()
        if cached and (datetime.now(timezone.utc).timestamp() - cached["fetched_at"] <= self.cache_ttl_seconds):
            return cached["rows"]
        try:
            rows = self._fetch()
        except Exception:
            if cached:
                return cached["rows"]
            raise
        self._write_cache(rows)
        return rows

    def _fetch(self) -> list[dict[str, Any]]:
        ids = ",".join(self.symbol_to_id.values())
        query = urllib.parse.urlencode(
            {
                "vs_currency": self.vs_currency,
                "ids": ids,
                "price_change_percentage": "24h",
                "per_page": "250",
                "page": "1",
            }
        )
        request = urllib.request.Request(
            f"https://api.coingecko.com/api/v3/coins/markets?{query}",
            headers=self._headers(),
            method="GET",
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, list):
            raise RuntimeError("CoinGecko returned a non-list payload")
        return payload

    def _read_cache(self) -> dict[str, Any] | None:
        if not self.cache_path.exists():
            return None
        try:
            with self.cache_path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
            if not isinstance(payload.get("rows"), list):
                return None
            return payload
        except (OSError, json.JSONDecodeError):
            return None

    def _write_cache(self, rows: list[dict[str, Any]]) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"fetched_at": datetime.now(timezone.utc).timestamp(), "rows": rows}
        with self.cache_path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)

    def _headers(self) -> dict[str, str]:
        headers = {"accept": "application/json", "user-agent": "ai-capital-arena/0.1"}
        api_key = os.environ.get("COINGECKO_API_KEY")
        if api_key:
            headers["x-cg-demo-api-key"] = api_key
        return headers

    def _parse(self, rows: list[dict[str, Any]]) -> list[MarketSnapshot]:
        id_to_symbol = {coin_id: symbol for symbol, coin_id in self.symbol_to_id.items()}
        by_id = {row.get("id"): row for row in rows}
        volumes = [float(row.get("total_volume") or 0) for row in rows]
        max_volume = max(volumes) if volumes else 1.0
        snapshots: list[MarketSnapshot] = []
        for coin_id, symbol in id_to_symbol.items():
            row = by_id.get(coin_id)
            if not row:
                continue
            price = float(row.get("current_price") or 0)
            if price <= 0:
                continue
            change_pct = float(row.get("price_change_percentage_24h_in_currency") or row.get("price_change_percentage_24h") or 0)
            previous = price / (1 + change_pct / 100) if change_pct > -99 else price
            high = float(row.get("high_24h") or price)
            low = float(row.get("low_24h") or price)
            volatility_bps = abs((high - low) / price) * 10000 if price else abs(change_pct) * 100
            volume = float(row.get("total_volume") or 0)
            volume_score = max(0.05, min(1.0, volume / max_volume if max_volume else 0.05))
            # CoinGecko does not expose bid/ask spread here. Estimate friction from liquidity and volatility.
            spread_bps = max(8.0, min(150.0, 12 + (1 - volume_score) * 80 + volatility_bps * 0.015))
            snapshots.append(
                MarketSnapshot(
                    asset=symbol,
                    price_pln=round(price, 8),
                    previous_price_pln=round(previous, 8),
                    spread_bps=round(spread_bps, 2),
                    volume_score=round(volume_score, 3),
                    volatility_bps=round(volatility_bps, 2),
                    source=f"coingecko:{coin_id}",
                    is_real_data=True,
                    timestamp=self._timestamp(row.get("last_updated")),
                )
            )
        if not snapshots:
            raise RuntimeError("CoinGecko returned no usable market snapshots")
        return snapshots

    def _timestamp(self, value: str | None) -> str:
        if not value:
            return datetime.now(timezone.utc).isoformat()
        return value.replace("Z", "+00:00")
