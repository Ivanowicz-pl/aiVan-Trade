from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from packages.domain.models import MarketSnapshot


@dataclass
class CoinbaseMarketDataProvider:
    symbol_to_product: dict[str, str]
    target_currency: str = "PLN"
    timeout_seconds: int = 15
    cache_path: Path = Path("data/runtime/coinbase_markets.json")
    cache_ttl_seconds: int = 30

    def get_snapshots(self) -> list[MarketSnapshot]:
        payload = self._fetch_with_cache()
        return self._parse(payload)

    def _fetch_with_cache(self) -> dict[str, Any]:
        cached = self._read_cache()
        if cached and (datetime.now(timezone.utc).timestamp() - cached["fetched_at"] <= self.cache_ttl_seconds):
            return cached["payload"]
        try:
            payload = self._fetch()
        except Exception:
            if cached:
                return cached["payload"]
            raise
        self._write_cache(payload)
        return payload

    def _fetch(self) -> dict[str, Any]:
        usd_pln = self._fetch_usd_pln()
        products: dict[str, dict[str, Any]] = {}
        for symbol, product_id in self.symbol_to_product.items():
            try:
                ticker = self._get_json(f"https://api.exchange.coinbase.com/products/{product_id}/ticker")
                stats = self._get_json(f"https://api.exchange.coinbase.com/products/{product_id}/stats")
            except Exception:
                continue
            products[symbol] = {"product_id": product_id, "ticker": ticker, "stats": stats}
        if not products:
            raise RuntimeError("Coinbase returned no usable product data")
        return {"usd_pln": usd_pln, "products": products}

    def _fetch_usd_pln(self) -> float:
        payload = self._get_json("https://api.coinbase.com/v2/exchange-rates?currency=USD")
        rate = payload.get("data", {}).get("rates", {}).get(self.target_currency)
        if not rate:
            raise RuntimeError(f"Coinbase exchange rate USD/{self.target_currency} unavailable")
        return float(rate)

    def _get_json(self, url: str) -> dict[str, Any]:
        request = urllib.request.Request(url, headers={"accept": "application/json", "user-agent": "ai-capital-arena/0.1"})
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    def _parse(self, payload: dict[str, Any]) -> list[MarketSnapshot]:
        usd_pln = float(payload["usd_pln"])
        volumes = []
        for data in payload["products"].values():
            try:
                volumes.append(float(data["ticker"].get("volume") or data["stats"].get("volume") or 0))
            except (TypeError, ValueError):
                pass
        max_volume = max(volumes) if volumes else 1.0
        snapshots: list[MarketSnapshot] = []
        for symbol, data in payload["products"].items():
            ticker = data["ticker"]
            stats = data["stats"]
            price_usd = float(ticker.get("price") or stats.get("last") or 0)
            if price_usd <= 0:
                continue
            bid_usd = float(ticker.get("bid") or price_usd)
            ask_usd = float(ticker.get("ask") or price_usd)
            open_usd = float(stats.get("open") or price_usd)
            high_usd = float(stats.get("high") or price_usd)
            low_usd = float(stats.get("low") or price_usd)
            volume = float(ticker.get("volume") or stats.get("volume") or 0)
            spread_bps = max(((ask_usd - bid_usd) / price_usd) * 10000, 0.1) if price_usd else 0.1
            volatility_bps = abs((high_usd - low_usd) / price_usd) * 10000 if price_usd else 0.0
            volume_score = max(0.05, min(1.0, volume / max_volume if max_volume else 0.05))
            snapshots.append(
                MarketSnapshot(
                    asset=symbol,
                    price_pln=round(price_usd * usd_pln, 8),
                    previous_price_pln=round(open_usd * usd_pln, 8),
                    spread_bps=round(spread_bps, 2),
                    volume_score=round(volume_score, 3),
                    volatility_bps=round(volatility_bps, 2),
                    source=f"coinbase:{data['product_id']}",
                    is_real_data=True,
                    timestamp=ticker.get("time") or datetime.now(timezone.utc).isoformat(),
                )
            )
        if not snapshots:
            raise RuntimeError("Coinbase returned no usable market snapshots")
        return snapshots

    def _read_cache(self) -> dict[str, Any] | None:
        if not self.cache_path.exists():
            return None
        try:
            with self.cache_path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
            if not isinstance(payload.get("payload"), dict):
                return None
            return payload
        except (OSError, json.JSONDecodeError):
            return None

    def _write_cache(self, payload: dict[str, Any]) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        with self.cache_path.open("w", encoding="utf-8") as handle:
            json.dump({"fetched_at": datetime.now(timezone.utc).timestamp(), "payload": payload}, handle, ensure_ascii=False)

