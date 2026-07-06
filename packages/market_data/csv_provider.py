from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from packages.domain.models import MarketSnapshot


class CsvMarketDataProvider:
    """Deterministic replay provider for historical or exported market data."""

    def __init__(self, path: str | Path, allowlist: list[str] | None = None) -> None:
        self.path = Path(path)
        self.allowlist = set(allowlist or [])
        self._batches = self._load_batches()
        self._index = 0

    def get_snapshots(self) -> list[MarketSnapshot]:
        if self._index >= len(self._batches):
            raise StopIteration("CSV market data exhausted")
        batch = self._batches[self._index]
        self._index += 1
        return batch

    def _load_batches(self) -> list[list[MarketSnapshot]]:
        if not self.path.exists():
            raise FileNotFoundError(f"CSV market data file not found: {self.path}")
        with self.path.open("r", encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        if not rows:
            raise ValueError("CSV market data file is empty")
        required = {"timestamp", "asset", "price_pln"}
        missing = required - set(rows[0].keys())
        if missing:
            raise ValueError(f"CSV market data missing required columns: {sorted(missing)}")

        previous_by_asset: dict[str, float] = {}
        grouped: dict[str, list[MarketSnapshot]] = defaultdict(list)
        for row in rows:
            asset = row["asset"].strip().upper()
            if self.allowlist and asset not in self.allowlist:
                continue
            price = float(row["price_pln"])
            previous = float(row["previous_price_pln"]) if row.get("previous_price_pln") else previous_by_asset.get(asset, price)
            previous_by_asset[asset] = price
            timestamp = row["timestamp"].strip()
            grouped[timestamp].append(
                MarketSnapshot(
                    asset=asset,
                    price_pln=price,
                    previous_price_pln=previous,
                    spread_bps=float(row.get("spread_bps") or 30),
                    volume_score=float(row.get("volume_score") or 0.5),
                    volatility_bps=float(row.get("volatility_bps") or 100),
                    source="csv",
                    is_real_data=False,
                    timestamp=timestamp,
                )
            )
        batches = [grouped[key] for key in sorted(grouped.keys()) if grouped[key]]
        if not batches:
            raise ValueError("CSV market data has no rows matching the allowlist")
        return batches
