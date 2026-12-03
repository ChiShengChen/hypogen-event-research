"""Opt-in generation guidance, not a semantic validator or model call.

The original policies and output schema remain unchanged. The fresh-generation
adapter appends this exact suffix only to Hypogen's stage-zero instruction when
the independently sealed experimental policy is selected.
"""

INDEPENDENT_ANTECEDENTS_POLICY = (
    "For a predictive claim, state an operational antecedent that can be checked independently of the "
    "outcome in `conditions`, and explain its link to the outcome in `mechanism`. A condition must not "
    "assert the same future change as `prediction`, or merely restate an accounting identity that entails "
    "it. Use the existing public observation fields to distinguish the antecedent observation from the "
    "outcome observation and the relevant period. Keep facts, unverified necessary conditions, and "
    "predicted outcomes distinct. If the available material supports only a boundary, prerequisite, or "
    "accounting decomposition, describe that scope explicitly in the existing text and retain the missing "
    "predictive link as a gap; do not present it as an independently supported outcome forecast. Preserve "
    "the original research goal and do not invent an antecedent, source, numeric threshold, date, or an "
    "extra candidate to fill a quota."
)
INDEPENDENT_ANTECEDENTS_SUFFIX = "\n\n" + INDEPENDENT_ANTECEDENTS_POLICY
