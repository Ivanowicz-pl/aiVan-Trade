import unittest

from apps.worker.compare_agents import build_report
from packages.analysis.metrics import calculate_run_metrics, compare_metrics


class MetricsAndCompareTests(unittest.TestCase):
    def test_calculate_run_metrics_counts_actions(self):
        cycles = [
            {
                "proposal": {"action": "buy"},
                "risk_decision": {"decision": "approved"},
                "execution_status": "filled",
                "portfolio": {"total_value_pln": 10010, "max_drawdown_pln": 5},
                "benchmarks": {"hold_cash": 10000},
                "benchmark_deltas": {"hold_cash": 10},
                "positions": [{"asset": "BTC"}],
                "execution_costs": {"slippage_pln": 1.0, "spread_cost_pln": 0.25},
            },
            {
                "proposal": {"action": "no_trade"},
                "risk_decision": {"decision": "not_required"},
                "execution_status": "no_trade",
                "portfolio": {"total_value_pln": 10010, "max_drawdown_pln": 5},
                "benchmarks": {"hold_cash": 10000},
                "benchmark_deltas": {"hold_cash": 10},
                "positions": [{"asset": "BTC"}],
                "execution_costs": {"slippage_pln": 0.0, "spread_cost_pln": 0.0},
            },
            {
                "proposal": {"action": "buy"},
                "risk_decision": {"decision": "rejected"},
                "execution_status": "risk_rejected",
                "portfolio": {"total_value_pln": 10010, "max_drawdown_pln": 5},
                "benchmarks": {"hold_cash": 10000},
                "benchmark_deltas": {"hold_cash": 10},
                "positions": [{"asset": "BTC"}],
                "execution_costs": {"slippage_pln": 0.0, "spread_cost_pln": 0.0},
            },
        ]
        metrics = calculate_run_metrics("heuristic", cycles, 10000, 0.5)
        self.assertEqual(metrics.trades, 1)
        self.assertEqual(metrics.no_trades, 1)
        self.assertEqual(metrics.approved, 1)
        self.assertEqual(metrics.risk_rejections, 1)
        self.assertEqual(metrics.total_return_pln, 10)
        self.assertEqual(metrics.total_trading_cost_pln, 1.75)

    def test_compare_metrics_selects_highest_final_value(self):
        first = calculate_run_metrics("a", [{"proposal": {"action": "no_trade"}, "risk_decision": {"decision": "rejected"}, "execution_status": "no_trade", "portfolio": {"total_value_pln": 10000, "max_drawdown_pln": 0}, "benchmarks": {}, "benchmark_deltas": {}, "positions": []}], 10000, 0)
        second = calculate_run_metrics("b", [{"proposal": {"action": "buy"}, "risk_decision": {"decision": "approved"}, "execution_status": "filled", "portfolio": {"total_value_pln": 10005, "max_drawdown_pln": 2}, "benchmarks": {}, "benchmark_deltas": {}, "positions": []}], 10000, 0)
        comparison = compare_metrics([first, second])
        self.assertEqual(comparison["winner"], "b")

    def test_build_report_runs_requested_modes(self):
        report = build_report(cycles=3, starting_cash_pln=10000, seed=42, modes=["heuristic", "llm"], market_data_provider="simulated")
        self.assertEqual(len(report["runs"]), 2)
        self.assertIn(report["comparison"]["winner"], {"heuristic", "llm"})
        self.assertEqual({run["metrics"]["agent_mode"] for run in report["runs"]}, {"heuristic", "llm"})
        self.assertIn("hold_cash", report["runs"][0]["metrics"]["benchmarks"])


if __name__ == "__main__":
    unittest.main()
