import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from packages.domain.models import MarketSnapshot, TradeProposal
from packages.domain.models import Fill
from packages.execution.portfolio import PaperPortfolio
from packages.risk.manager import RiskManager, RiskProfile


class RiskManagerTests(unittest.TestCase):
    def setUp(self):
        self.profile = RiskProfile(
            max_position_pln=100,
            daily_loss_limit_pln=50,
            max_drawdown_pln=250,
            max_orders_per_day=8,
            max_total_exposure_pln=500,
            max_spread_bps=80,
            max_slippage_bps=50,
            min_confidence=0.6,
        )
        self.risk = RiskManager(self.profile, ["BTC"])
        self.portfolio = PaperPortfolio.create(1000)
        self.snapshot = MarketSnapshot("BTC", 100.0, 99.0, 20.0, 0.8, 70.0)

    def proposal(self, **overrides):
        data = {
            "cycle_id": "cycle",
            "asset": "BTC",
            "action": "buy",
            "quote_amount_pln": 100,
            "strategy": "momentum_volume_filter",
            "thesis": "test",
            "evidence": ["test"],
            "uncertainties": [],
            "exit_rule": "test",
            "confidence": 0.7,
            "max_slippage_bps": 30,
            "valid_until": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        }
        data.update(overrides)
        return TradeProposal(**data)

    def test_approves_valid_proposal(self):
        decision = self.risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "approved")

    def test_no_trade_is_not_required_not_rejected(self):
        decision = self.risk.evaluate(self.proposal(action="no_trade", asset=None, quote_amount_pln=0), None, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "not_required")

    def test_rejects_outside_allowlist(self):
        decision = self.risk.evaluate(self.proposal(asset="ETH"), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "rejected")
        self.assertIn("allowlist", decision.reason.lower())

    def test_rejects_position_too_large(self):
        decision = self.risk.evaluate(self.proposal(quote_amount_pln=101), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "rejected")

    def test_rejects_unknown_order_state(self):
        decision = self.risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100}, has_unknown_order=True)
        self.assertEqual(decision.decision, "rejected")
        self.assertIn("unknown", decision.reason.lower())

    def test_rejects_expired_proposal(self):
        expired = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        decision = self.risk.evaluate(self.proposal(valid_until=expired), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "rejected")
        self.assertIn("expired", decision.reason.lower())

    def test_rejects_sell_without_position(self):
        decision = self.risk.evaluate(self.proposal(action="sell"), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "rejected")
        self.assertIn("without an open", decision.reason.lower())

    def test_approves_sell_with_position(self):
        self.portfolio.apply_fill(Fill("order", "BTC", "buy", 1.0, 100.0, 0.0, 0.0))
        decision = self.risk.evaluate(self.proposal(action="sell", quote_amount_pln=100), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "approved")

    def test_rejects_strategy_outside_strategy_book(self):
        risk = RiskManager(self.profile, ["BTC"], allowed_strategies=["momentum_volume_filter"])
        decision = risk.evaluate(self.proposal(strategy="martingale"), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(decision.decision, "rejected")
        self.assertIn("strategy", decision.reason.lower())

    def test_rejects_during_trade_cooldown(self):
        profile = RiskProfile(
            max_position_pln=100,
            daily_loss_limit_pln=50,
            max_drawdown_pln=250,
            max_orders_per_day=8,
            max_total_exposure_pln=500,
            max_spread_bps=80,
            max_slippage_bps=50,
            min_confidence=0.6,
            cooldown_cycles_after_trade=2,
        )
        risk = RiskManager(profile, ["BTC"])
        first = risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100})
        second = risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100})
        self.assertEqual(first.decision, "approved")
        self.assertEqual(second.decision, "rejected")
        self.assertIn("cooldown", second.reason.lower())

    def test_start_cycle_releases_cooldown(self):
        profile = RiskProfile(
            max_position_pln=100,
            daily_loss_limit_pln=50,
            max_drawdown_pln=250,
            max_orders_per_day=8,
            max_total_exposure_pln=500,
            max_spread_bps=80,
            max_slippage_bps=50,
            min_confidence=0.6,
            cooldown_cycles_after_trade=1,
        )
        risk = RiskManager(profile, ["BTC"])
        self.assertEqual(risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100}).decision, "approved")
        risk.start_cycle()
        self.assertEqual(risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100}).decision, "rejected")
        risk.start_cycle()
        self.assertEqual(risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100}).decision, "approved")

    def test_daily_order_limit_rolls_over_by_utc_date(self):
        profile = RiskProfile(
            max_position_pln=100,
            daily_loss_limit_pln=50,
            max_drawdown_pln=250,
            max_orders_per_day=1,
            max_total_exposure_pln=500,
            max_spread_bps=80,
            max_slippage_bps=50,
            min_confidence=0.6,
        )
        risk = RiskManager(profile, ["BTC"])
        first_day = datetime(2026, 7, 5, 12, tzinfo=timezone.utc)
        second_day = datetime(2026, 7, 6, 12, tzinfo=timezone.utc)
        with patch("packages.risk.manager.datetime") as fake_datetime:
            fake_datetime.now.return_value = first_day
            fake_datetime.fromisoformat.side_effect = datetime.fromisoformat
            self.assertEqual(risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100}).decision, "approved")
            self.assertEqual(risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100}).decision, "rejected")
            fake_datetime.now.return_value = second_day
            risk.start_cycle()
            self.assertEqual(risk.evaluate(self.proposal(), self.snapshot, self.portfolio, {"BTC": 100}).decision, "approved")


if __name__ == "__main__":
    unittest.main()
