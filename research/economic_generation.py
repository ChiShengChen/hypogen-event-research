"""Isolated research-only economic hypothesis generation arms.

The production configured_adapter() remains unchanged. Arms add generation
instructions to the existing ScenarioCodex/ScenarioLive schema and validator.
No other selector, evidence ingestion, or scoring operation is modified.
"""
from __future__ import annotations

from typing import Literal

from research_app.adapters import ScenarioCodex, ScenarioLive
from research_app.scenario_research import ScenarioResearchGeneration

Arm = Literal["A0", "A1", "A2", "A3"]

A1 = (
    "\nECONOMIC BRIDGE EXPERIMENT A1 (generation only). For every viable stance_case, "
    "identify the exact affected economic unit (product, contract, project or financing tranche); "
    "explicitly compare it with the supported no-event, pre-announcement or already-funded "
    "baseline in baseline. Distinguish additive revenue from replaced/displaced revenue, "
    "gross proceeds from net financing, and operating profit from cash financing. "
    "State the signed transmission through realized price, quantity, mix, variable cost, "
    "fixed cost, financing cost or dilution, at an evidenced scope and period. "
    "In scale_basis_or_gap identify the necessary denominator and evidence, or say that "
    "its value is unavailable. Do NOT invent numbers, causal links, finance inputs or sources. "
    "If no public metric can distinguish the mechanism, use the evidence gap instead. "
    "For each prediction supply a plausible falsifier within the same scope and period. "
    "Preserve the original output schema, candidate caps and citation rules. "
)
A2 = (
    "\nCONTRASTIVE GENERATION EXPERIMENT A2. Before writing the same output fields, "
    "consider two competing mechanisms for the event: incremental operating impact "
    "versus substitution, displacement or business-as-usual. "
    "Use a single observable that would discriminate them in the same time window. "
    "Prefer distinct mechanisms rather than different wording of one conjecture; "
    "do not increase the number of delivered cases or add output keys. "
    "A baseline can remain unknown if no disclosed comparison exists. "
)
A3 = (
    "\nACCOUNTING SCOPE EXPERIMENT A3. Internally check that the financial bridge "
    "does not treat a financing inflow as operating earnings, double-count displaced "
    "volume, confuse gross and net, or ignore dilution, revenue recognition, "
    "accounting scope, currency, unit magnitude and period alignment. "
    "When unsupported, explicitly abstain from quantification and record the missing "
    "evidence in the existing scale_basis_or_gap/evidence_gap fields. "
    "Never add fictional numbers or make the validation criteria stricter; "
    "this is a generation instruction, not a post-generation filter. "
)
EXTRA = {"A0": "", "A1": A1, "A2": A1 + A2, "A3": A1 + A2 + A3}


class _EconomicArm:
    """Construct only in an explicit research run, never via configured_adapter."""

    economic_arm: Arm
    hypothesis_extension: str

    def _configure_economic_arm(self, arm: Arm) -> None:
        if arm not in EXTRA:
            raise ValueError(f"Unknown economic generation arm: {arm}")
        self.economic_arm = arm
        self.hypothesis_extension = ScenarioResearchGeneration.hypothesis_extension + EXTRA[arm]
        self.identity = {**self.identity, "research_arm": arm}
        # A0 is the unmodified #61 generation prompt. Extra arm metadata is
        # research bookkeeping only and does not enter the prompt.


class EconomicScenarioCodex(_EconomicArm, ScenarioCodex):
    def __init__(self, arm: Arm = "A0", **kwargs):
        super().__init__(**kwargs)
        self._configure_economic_arm(arm)


class EconomicScenarioLive(_EconomicArm, ScenarioLive):
    def __init__(self, arm: Arm = "A0"):
        super().__init__()
        self._configure_economic_arm(arm)
