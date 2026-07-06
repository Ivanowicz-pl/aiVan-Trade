from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from packages.domain.models import MarketSnapshot


DEFAULT_PRICES_PLN = {
    "BTC": 245000.0,
    "ETH": 13500.0,
    "SOL": 610.0,
    "BNB": 2400.0,
    "XRP": 2.25,
    "ADA": 1.75,
    "DOGE": 0.55,
    "AVAX": 95.0,
    "DOT": 24.0,
    "TRX": 0.45,
    "LINK": 58.0,
    "MATIC": 2.6,
    "LTC": 330.0,
    "BCH": 1650.0,
    "ATOM": 28.0,
    "UNI": 31.0,
    "ETC": 82.0,
    "XLM": 0.42,
    "APT": 26.0,
    "ARB": 3.8,
}


@dataclass
class SimulatedMarketDataProvider:
    assets: list[str]
    seed: int = 42
    tick: int = 0
    prices: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.random = random.Random(self.seed)
        self.prices = {asset: DEFAULT_PRICES_PLN.get(asset, 10.0) for asset in self.assets}

    def get_snapshots(self) -> list[MarketSnapshot]:
        self.tick += 1
        snapshots: list[MarketSnapshot] = []
        for index, asset in enumerate(self.assets):
            previous = self.prices[asset]
            cycle_wave = math.sin((self.tick + index) / 4.0) * 0.006
            noise = self.random.gauss(0, 0.004)
            drift = 0.0002 if asset in {"BTC", "ETH", "SOL"} else 0.00005
            change = max(min(drift + cycle_wave + noise, 0.035), -0.035)
            price = max(previous * (1 + change), 0.0001)
            self.prices[asset] = price
            volatility_bps = abs(change) * 10000 + self.random.uniform(20, 90)
            spread_bps = self.random.uniform(12, 110) + volatility_bps * 0.04
            volume_score = max(0.05, min(1.0, 0.8 - index * 0.025 + self.random.uniform(-0.1, 0.1)))
            snapshots.append(
                MarketSnapshot(
                    asset=asset,
                    price_pln=round(price, 6),
                    previous_price_pln=round(previous, 6),
                    spread_bps=round(spread_bps, 2),
                    volume_score=round(volume_score, 3),
                    volatility_bps=round(volatility_bps, 2),
                    source="simulated",
                    is_real_data=False,
                )
            )
        return snapshots

