import unittest

from packages.agents.prompt_registry import PromptRegistry
from packages.evals.harness import run_all_evals


class PromptRegistryAndEvalsTests(unittest.TestCase):
    def test_prompt_registry_loads_trader_prompt(self):
        prompt = PromptRegistry().load("trader_agent", "v0.1")
        self.assertIn("Risk Constitution", prompt.content)
        self.assertEqual(prompt.version, "v0.1")

    def test_eval_harness_passes(self):
        results = run_all_evals()
        failed = [result for result in results if not result.passed]
        self.assertEqual(failed, [])


if __name__ == "__main__":
    unittest.main()
