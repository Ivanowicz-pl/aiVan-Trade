from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from packages.domain.models import MarketSnapshot


class OhlcvCsvMarketDataProvider:
    """Replay OHLCV candles as market snapshots for repeatable backtests."""

    def __init__(self, path: str | Path, allowlist: list[str] | None = None) -> None:
        self.path = Path(path)
        self.allowlist = set(allowlist or [])
        self._batches = self._load_batches()
        self._index = 0

    def get_snapshots(self) -> list[MarketSnapshot]:
        if self._index >= len(self._batches):
            raise StopIteration("OHLCV CSV market data exhausted")
        batch = self._batches[self._index]
        self._index += 1
        return batch

    def _load_batches(self) -> list[list[MarketSnapshot]]:
        if not self.path.exists():
            raise FileNotFoundError(f"OHLCV CSV file not found: {self.path}")
        with self.path.open("r", encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        if not rows:
            raise ValueError("OHLCV CSV file is empty")
        required = {"timestamp", "asset", "open_pln", "high_pln", "low_pln", "close_pln", "volume"}
        missing = required - set(rows[0].keys())
        if missing:
            raise ValueError(f"OHLCV CSV missing required columns: {sorted(missing)}")

        previous_close_by_asset: dict[str, float] = {}
        max_volume_by_asset = self._max_volume_by_asset(rows)
        grouped: dict[str, list[MarketSnapshot]] = defaultdict(list)
        for row in rows:
            asset = row["asset"].strip().upper()
            if self.allowlist and asset not in self.allowlist:
                continue
            open_price = float(row["open_pln"])
            high = float(row["high_pln"])
            low = float(row["low_pln"])
            close = float(row["close_pln"])
            volume = float(row["volume"])
            previous_close = previous_close_by_asset.get(asset, open_price)
            previous_close_by_asset[asset] = close
            midpoint = max((high + low) / 2, 1e-12)
            volatility_bps = ((high - low) / midpoint) * 10000
            spread_bps = float(row.get("spread_bps") or max(5, min(volatility_bps * 0.04, 120)))
            volume_score = min(volume / max_volume_by_asset.get(asset, volume), 1.0) if volume > 0 else 0.05
            grouped[row["timestamp"].strip()].append(
                MarketSnapshot(
                    asset=asset,
                    price_pln=close,
                    previous_price_pln=previous_close,
                    spread_bps=round(spread_bps, 2),
                    volume_score=round(max(volume_score, 0.05), 3),
                    volatility_bps=round(volatility_bps, 2),
                    source="ohlcv_csv",
                    is_real_data=False,
                    timestamp=row["timestamp"].strip(),
                )
            )
        batches = [grouped[key] for key in sorted(grouped.keys()) if grouped[key]]
        if not batches:
            raise ValueError("OHLCV CSV has no rows matching the allowlist")
        return batches

    def _max_volume_by_asset(self, rows: list[dict[str, str]]) -> dict[str, float]:
        result: dict[str, float] = {}
        for row in rows:
            asset = row["asset"].strip().upper()
            if self.allowlist and asset not in self.allowlist:
                continue
            result[asset] = max(result.get(asset, 0.0), float(row["volume"]))
        return result
