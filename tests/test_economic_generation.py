"""Offline tests: no model access, no result claims."""
import unittest
from unittest.mock import patch

from research.economic_generation import EconomicScenarioCodex, EconomicScenarioLive, EXTRA
from research_app.scenario_research import ScenarioResearchGeneration


class EconomicGenerationTests(unittest.TestCase):
    def test_a0_prompt_is_identical_to_frozen_scenario_generator(self):
        with patch.object(EconomicScenarioCodex, "_generate", return_value="ok") as mocked:
            adapter = EconomicScenarioCodex("A0")
            self.assertEqual(adapter.hypotheses({"event_text": "demo"}), "ok")
        instruction = mocked.call_args.args[1]
        self.assertTrue(instruction.endswith(ScenarioResearchGeneration.hypothesis_extension))
        self.assertEqual(adapter.hypothesis_extension, ScenarioResearchGeneration.hypothesis_extension)

    def test_research_arms_preserve_schema_and_call_count(self):
        for arm in ("A1", "A2", "A3"):
            with self.subTest(arm=arm):
                with patch.object(EconomicScenarioCodex, "_generate", return_value="ok") as mocked:
                    adapter = EconomicScenarioCodex(arm)
                    adapter.hypotheses({"event_text": "demo"})
                self.assertEqual(mocked.call_count, 1)
                self.assertEqual(mocked.call_args.args[0], adapter.hypothesis_schema)
                self.assertTrue(mocked.call_args.args[1].endswith(EXTRA[arm]))
                self.assertIn("scale_basis_or_gap", adapter.hypothesis_extension)
                self.assertEqual(adapter.identity["research_arm"], arm)

    def test_no_extra_arm_is_accepted(self):
        with self.assertRaises(ValueError):
            EconomicScenarioCodex("A4")

    def test_live_arm_uses_same_extension(self):
        with patch.object(EconomicScenarioLive, "_generate", return_value="ok") as mocked:
            EconomicScenarioLive("A1").hypotheses({"event_text": "demo"})
        self.assertIn("ECONOMIC BRIDGE EXPERIMENT A1", mocked.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
