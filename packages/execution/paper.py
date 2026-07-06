from __future__ import annotations

from packages.domain.models import ExecutionOrder, Fill, OrderState, TradeProposal
from packages.execution.portfolio import PaperPortfolio


class PaperExecutor:
    def __init__(self, portfolio: PaperPortfolio, fee_bps: float = 10.0) -> None:
        self.portfolio = portfolio
        self.fee_bps = fee_bps
        self.orders: dict[str, ExecutionOrder] = {}

    def build_order(self, proposal: TradeProposal) -> ExecutionOrder:
        if not proposal.asset or proposal.action == "no_trade":
            raise ValueError("Cannot build an order for no_trade")
        client_order_id = f"{proposal.cycle_id}:{proposal.proposal_id}:{proposal.action}:{proposal.asset}"
        return ExecutionOrder(
            cycle_id=proposal.cycle_id,
            proposal_id=proposal.proposal_id,
            client_order_id=client_order_id,
            asset=proposal.asset,
            side=proposal.action,
            quote_amount_pln=proposal.quote_amount_pln,
            state=OrderState.RISK_APPROVED.value,
        )

    def execute(self, order: ExecutionOrder, price_pln: float, spread_bps: float, slippage_bps: float) -> tuple[ExecutionOrder, Fill]:
        if order.client_order_id in self.orders:
            raise ValueError("Duplicate client_order_id blocked")
        order.state = OrderState.SUBMITTED.value
        self.orders[order.client_order_id] = order
        if order.side == "buy":
            execution_price = price_pln * (1 + (spread_bps / 20000) + (slippage_bps / 10000))
            notional = order.quote_amount_pln
            quantity = notional / execution_price
        else:
            execution_price = price_pln * (1 - (spread_bps / 20000) - (slippage_bps / 10000))
            position = self.portfolio.positions.get(order.asset)
            held_quantity = position.quantity if position else 0.0
            held_notional = held_quantity * execution_price
            notional = min(order.quote_amount_pln, held_notional)
            if notional <= 0:
                order.state = OrderState.BLOCKED.value
                raise ValueError("Cannot sell without an open paper position")
            quantity = notional / execution_price
        fee = notional * self.fee_bps / 10000
        slippage = notional * slippage_bps / 10000
        fill = Fill(
            order_id=order.order_id,
            asset=order.asset,
            side=order.side,
            quantity=quantity,
            price_pln=execution_price,
            fee_pln=fee,
            slippage_pln=slippage,
        )
        self.portfolio.apply_fill(fill)
        order.state = OrderState.FILLED.value
        return order, fill

    def reconcile(self) -> bool:
        return True
