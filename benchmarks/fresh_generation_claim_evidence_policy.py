"""Opt-in constructive guidance in the existing fresh-generation response fields.

This replaces the experimental arm's legacy branch/question instructions. It
does not construct an enforced ledger, validate semantic support, alter answers,
or call a model. Original policies, schemas and native gates remain unchanged.
"""

COMMON_POLICY = (
    "Use the original research goal and each shared task target as the units of inquiry. "
    "For each claim, distinguish what the visible source establishes, the comparison needed, and the "
    "scope or unresolved condition limiting the conclusion. Keep support, counterevidence, comparison "
    "and scope roles in the existing reasons and evidence_ids; do not add a ledger field or extra step. "
    "Cite a visible source only when its content matters to that claim, including a relevant baseline "
    "or limiting source even when it does not establish the outcome. Do not copy every available ID "
    "or treat the number of citations as evidence strength. Match entity, metric, population or business "
    "scope, period and claim strength. A disclosed policy or plan is not an achieved result; conditional "
    "rights are not established holdings or realized benefits. Absence of disclosure is not an adverse "
    "outcome. Resolve only the part supported or contradicted by the visible record and preserve the "
    "remaining uncertainty in the delivered reason or gaps. A plausible mechanism or a source citation "
    "alone does not establish a prediction."
)

STAGE_ZERO_POLICY = (
    " At stage 0, propose a candidate only when it makes an uncertain, research-relevant proposition "
    "that a feasible public observation could count against. Distinguish a claim about a comparison "
    "or evidence scope from a prediction about an outcome. A bounded comparison or scope claim must "
    "assert something discriminating about the case that could be false; a definition, checklist of "
    "missing data, restatement of the target, or 'if the result is good then the result is good' is not "
    "a hypothesis. Explain why its resolution changes the original research judgment. For an outcome "
    "prediction, give an operational antecedent observable independently of the outcome, its mechanism, "
    "and an observation that would count against that mechanism; neither the predicted change nor an "
    "accounting identity can supply the missing antecedent. Keep unverified conditions distinct from "
    "known facts. Use the existing conditions, mechanism, prediction and falsifier fields to state "
    "the proposition and its contrary observation without changing its scope between them. Use the "
    "existing financial fields to describe the relevant economic measure or its unestablished link; "
    "use direction=unknown and name the missing scale input when the evidence does not support a "
    "financial direction or magnitude. Do not manufacture a forecast to fill those fields. Identify "
    "a plausible public observation from the supplied context; review_by is an analyst review date "
    "within the supplied horizon, not an invented publication promise. Prefer distinct useful claims, "
    "respect the existing stance and candidate limits, and retain zero candidates with a precise gap "
    "when no defensible claim is available. A useful question can still address the original goal. "
    "Choose the feasible next check whose contrasting observations most change a claim, a necessary "
    "comparison or the shared goal. Ask about an uncertain prerequisite before relying on it. In the "
    "existing question expectations, state distinct observations on the same check and the different "
    "updates they warrant; stances or unavailable data alone do not distinguish explanations. Explain "
    "why that check matters now, allowing other or mixed causes where relevant."
)

STAGE_ONE_POLICY = (
    " At stage 1, update every original candidate and every task target from the newly visible evidence "
    "and the recorded action receipt. Reassess previous findings and their citations rather than "
    "assuming the latest source replaces the earlier record. Retain a prior supporting, comparison or "
    "scope source when it remains relevant; explain a changed conclusion and stop citing a source "
    "when its role no longer applies. Separate a verified prerequisite from the economic or other "
    "outcome it merely enables. Preserve the exact original claim and put any narrower supported "
    "application in its update reason. Select the remaining feasible check for its ability to resolve "
    "a consequential uncertainty or distinguish competing explanations in the original goal. Give "
    "distinct conditional observations and the different updates they warrant in the existing question "
    "fields. A failed or unavailable retrieval supplies no outcome evidence. Use the shared action "
    "contract to stop or wait when appropriate; neither adds evidence or permits a new candidate."
)

STAGE_TWO_POLICY = (
    " At stage 2, deliver the final assessment for every task target and every initial candidate. "
    "For each delivered reason, state the supported or contradicted part, the evidence needed to "
    "interpret it, and the remaining scope limit or missing link. Use the relevant sources accumulated "
    "across the available stages; the most recent source need not replace a still-relevant baseline, "
    "comparison or limiting disclosure. Do not promote a plan, policy, prerequisite, conditional "
    "entitlement or plausible mechanism into an achieved outcome. Keep unresolved claims unresolved "
    "when the record cannot decide them. Preserve initial candidate wording, record withdrawals or "
    "narrower applications in the updates, and use the required final stop without a new question, "
    "candidate or evidence acquisition."
)

STAGE_POLICIES = (STAGE_ZERO_POLICY, STAGE_ONE_POLICY, STAGE_TWO_POLICY)


def instruction(stage):
    """Return the exact replacement suffix for one of the three existing stages."""
    if type(stage) is not int or stage not in range(3):
        raise ValueError("Claim-evidence policy stage must be the integer 0, 1 or 2")
    return (f"\n\nHypogen claim-evidence obligation policy (stage {stage}):\n"
            + COMMON_POLICY + STAGE_POLICIES[stage])
