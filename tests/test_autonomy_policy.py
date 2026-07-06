import unittest

from packages.autonomy.policy import AutonomyPolicy


class AutonomyPolicyTests(unittest.TestCase):
    def test_enabled_capability_is_allowed(self):
        policy = AutonomyPolicy("config/autonomy_policy.json")
        decision = policy.evaluate("paper_trade_execute")
        self.assertTrue(decision.allowed)

    def test_blocked_capability_is_not_allowed(self):
        policy = AutonomyPolicy("config/autonomy_policy.json")
        decision = policy.evaluate("real_money_trade_execute")
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.status, "blocked")

    def test_private_group_discovery_is_blocked(self):
        policy = AutonomyPolicy("config/autonomy_policy.json")
        decision = policy.evaluate("private_group_discovery", approved=True)
        self.assertFalse(decision.allowed)

    def test_unknown_capability_is_denied(self):
        policy = AutonomyPolicy("config/autonomy_policy.json")
        decision = policy.evaluate("unknown")
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.status, "unknown")


if __name__ == "__main__":
    unittest.main()
