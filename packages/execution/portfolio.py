from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.domain.models import Fill, PortfolioSnapshot, Position


@dataclass
class PaperPortfolio:
    starting_cash_pln: float = 10000.0
    cash_pln: float = 10000.0
    realized_pnl_pln: float = 0.0
    positions: dict[str, Position] = field(default_factory=dict)
    peak_value_pln: float = 10000.0
    max_drawdown_pln: float = 0.0
    fees_paid_pln: float = 0.0

    @classmethod
    def create(cls, starting_cash_pln: float = 10000.0) -> "PaperPortfolio":
        return cls(starting_cash_pln=starting_cash_pln, cash_pln=starting_cash_pln, peak_value_pln=starting_cash_pln)

    @classmethod
    def from_state(cls, state: dict[str, Any]) -> "PaperPortfolio":
        portfolio = cls(
            starting_cash_pln=float(state["starting_cash_pln"]),
            cash_pln=float(state["cash_pln"]),
            realized_pnl_pln=float(state.get("realized_pnl_pln", 0.0)),
            peak_value_pln=float(state.get("peak_value_pln", state["starting_cash_pln"])),
            max_drawdown_pln=float(state.get("max_drawdown_pln", 0.0)),
            fees_paid_pln=float(state.get("fees_paid_pln", 0.0)),
        )
        portfolio.positions = {
            asset: Position(asset=asset, quantity=float(row["quantity"]), average_entry_pln=float(row["average_entry_pln"]))
            for asset, row in state.get("positions", {}).items()
        }
        return portfolio

    def apply_fill(self, fill: Fill) -> None:
        position = self.positions.setdefault(fill.asset, Position(asset=fill.asset))
        notional = fill.quantity * fill.price_pln
        self.fees_paid_pln += fill.fee_pln
        if fill.side == "buy":
            total_cost_before = position.quantity * position.average_entry_pln
            total_cost_after = total_cost_before + notional
            new_quantity = position.quantity + fill.quantity
            position.quantity = new_quantity
            position.average_entry_pln = total_cost_after / new_quantity if new_quantity > 0 else 0.0
            self.cash_pln -= notional + fill.fee_pln + fill.slippage_pln
        elif fill.side == "sell":
            sell_quantity = min(position.quantity, fill.quantity)
            realized = (fill.price_pln - position.average_entry_pln) * sell_quantity
            position.quantity -= sell_quantity
            self.realized_pnl_pln += realized - fill.fee_pln - fill.slippage_pln
            self.cash_pln += sell_quantity * fill.price_pln - fill.fee_pln - fill.slippage_pln
            if position.quantity <= 1e-12:
                position.quantity = 0.0
                position.average_entry_pln = 0.0

    def exposure_pln(self, prices: dict[str, float]) -> float:
        return sum(pos.market_value(prices.get(asset, 0.0)) for asset, pos in self.positions.items())

    def snapshot(self, prices: dict[str, float]) -> PortfolioSnapshot:
        positions_value = self.exposure_pln(prices)
        total = self.cash_pln + positions_value
        self.peak_value_pln = max(self.peak_value_pln, total)
        drawdown = self.peak_value_pln - total
        self.max_drawdown_pln = max(self.max_drawdown_pln, drawdown)
        cost_basis = sum(pos.quantity * pos.average_entry_pln for pos in self.positions.values())
        unrealized = positions_value - cost_basis
        return PortfolioSnapshot(
            cash_pln=round(self.cash_pln, 2),
            positions_value_pln=round(positions_value, 2),
            total_value_pln=round(total, 2),
            realized_pnl_pln=round(self.realized_pnl_pln, 2),
            unrealized_pnl_pln=round(unrealized, 2),
            max_drawdown_pln=round(self.max_drawdown_pln, 2),
        )

    def positions_dict(self, prices: dict[str, float]) -> list[dict]:
        rows = []
        for asset, position in self.positions.items():
            if position.quantity <= 0:
                continue
            price = prices.get(asset, position.average_entry_pln)
            rows.append(
                {
                    "asset": asset,
                    "quantity": round(position.quantity, 8),
                    "average_entry_pln": round(position.average_entry_pln, 6),
                    "market_price_pln": round(price, 6),
                    "market_value_pln": round(position.market_value(price), 2),
                    "unrealized_pnl_pln": round(position.market_value(price) - position.quantity * position.average_entry_pln, 2),
                }
            )
        return rows

    def to_state(self) -> dict[str, Any]:
        return {
            "starting_cash_pln": self.starting_cash_pln,
            "cash_pln": self.cash_pln,
            "realized_pnl_pln": self.realized_pnl_pln,
            "peak_value_pln": self.peak_value_pln,
            "max_drawdown_pln": self.max_drawdown_pln,
            "fees_paid_pln": self.fees_paid_pln,
            "positions": {
                asset: {
                    "quantity": position.quantity,
                    "average_entry_pln": position.average_entry_pln,
                }
                for asset, position in self.positions.items()
                if position.quantity > 0
            },
        }
