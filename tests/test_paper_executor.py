import unittest
from datetime import datetime, timedelta, timezone

from packages.domain.models import TradeProposal
from packages.execution.paper import PaperExecutor
from packages.execution.portfolio import PaperPortfolio


class PaperExecutorTests(unittest.TestCase):
    def test_duplicate_client_order_id_is_blocked(self):
        portfolio = PaperPortfolio.create(1000)
        executor = PaperExecutor(portfolio)
        proposal = TradeProposal(
            cycle_id="cycle",
            asset="BTC",
            action="buy",
            quote_amount_pln=100,
            strategy="momentum_volume_filter",
            thesis="test",
            evidence=["test"],
            uncertainties=[],
            exit_rule="test",
            confidence=0.7,
            max_slippage_bps=30,
            valid_until=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        )
        first = executor.build_order(proposal)
        second = executor.build_order(proposal)
        executor.execute(first, 100, 20, 30)
        with self.assertRaises(ValueError):
            executor.execute(second, 100, 20, 30)

    def test_sell_fill_is_limited_to_open_position(self):
        portfolio = PaperPortfolio.create(1000)
        executor = PaperExecutor(portfolio)
        buy = TradeProposal(
            cycle_id="cycle-buy",
            asset="BTC",
            action="buy",
            quote_amount_pln=100,
            strategy="momentum_volume_filter",
            thesis="buy",
            evidence=["test"],
            uncertainties=[],
            exit_rule="test",
            confidence=0.7,
            max_slippage_bps=0,
            valid_until=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        )
        buy_order = executor.build_order(buy)
        _, buy_fill = executor.execute(buy_order, 100, 0, 0)
        sell = TradeProposal(
            cycle_id="cycle-sell",
            asset="BTC",
            action="sell",
            quote_amount_pln=1000,
            strategy="exit_risk_reduction",
            thesis="sell",
            evidence=["test"],
            uncertainties=[],
            exit_rule="test",
            confidence=0.7,
            max_slippage_bps=0,
            valid_until=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        )
        sell_order = executor.build_order(sell)
        _, sell_fill = executor.execute(sell_order, 100, 0, 0)
        self.assertLessEqual(sell_fill.quantity, buy_fill.quantity)
        self.assertEqual(portfolio.positions["BTC"].quantity, 0.0)

    def test_slippage_is_not_subtracted_twice_from_cash(self):
        portfolio = PaperPortfolio.create(1000)
        executor = PaperExecutor(portfolio)
        proposal = TradeProposal(
            cycle_id="cycle-buy",
            asset="BTC",
            action="buy",
            quote_amount_pln=100,
            strategy="momentum_volume_filter",
            thesis="buy",
            evidence=["test"],
            uncertainties=[],
            exit_rule="test",
            confidence=0.7,
            max_slippage_bps=50,
            valid_until=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        )
        order = executor.build_order(proposal)
        _, fill = executor.execute(order, 100, 20, 50)
        notional = fill.quantity * fill.price_pln
        self.assertAlmostEqual(portfolio.cash_pln, 1000 - notional - fill.fee_pln, places=8)
        self.assertGreater(fill.slippage_pln, 0)


if __name__ == "__main__":
    unittest.main()
