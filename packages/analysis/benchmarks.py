from __future__ import annotations

from dataclasses import dataclass, field

from packages.domain.models import MarketSnapshot


@dataclass
class BenchmarkTracker:
    starting_cash_pln: float
    assets: list[str]
    initial_prices: dict[str, float] = field(default_factory=dict)
    current_prices: dict[str, float] = field(default_factory=dict)

    def update(self, snapshots: list[MarketSnapshot]) -> dict[str, float]:
        for snapshot in snapshots:
            self.current_prices[snapshot.asset] = snapshot.price_pln
            self.initial_prices.setdefault(snapshot.asset, snapshot.price_pln)
        return self.values()

    def values(self) -> dict[str, float]:
        return {
            "hold_cash": round(self.starting_cash_pln, 2),
            "buy_and_hold_btc": round(self._single_asset_value("BTC"), 2),
            "buy_and_hold_eth": round(self._single_asset_value("ETH"), 2),
            "equal_weight_top20": round(self._equal_weight_value(), 2),
        }

    def to_state(self) -> dict[str, object]:
        return {
            "starting_cash_pln": self.starting_cash_pln,
            "assets": self.assets,
            "initial_prices": self.initial_prices,
            "current_prices": self.current_prices,
        }

    @classmethod
    def from_state(cls, state: dict[str, object]) -> "BenchmarkTracker":
        return cls(
            starting_cash_pln=float(state.get("starting_cash_pln") or 0),
            assets=list(state.get("assets") or []),
            initial_prices={str(k): float(v) for k, v in dict(state.get("initial_prices") or {}).items()},
            current_prices={str(k): float(v) for k, v in dict(state.get("current_prices") or {}).items()},
        )

    def _single_asset_value(self, asset: str) -> float:
        initial = self.initial_prices.get(asset)
        current = self.current_prices.get(asset)
        if not initial or not current:
            return self.starting_cash_pln
        return self.starting_cash_pln * (current / initial)

    def _equal_weight_value(self) -> float:
        tracked_assets = [asset for asset in self.assets if asset in self.initial_prices and asset in self.current_prices]
        if not tracked_assets:
            return self.starting_cash_pln
        allocation = self.starting_cash_pln / len(tracked_assets)
        return sum(allocation * (self.current_prices[asset] / self.initial_prices[asset]) for asset in tracked_assets)


def benchmark_deltas(portfolio_value_pln: float, benchmarks: dict[str, float]) -> dict[str, float]:
    return {name: round(portfolio_value_pln - value, 2) for name, value in benchmarks.items()}
