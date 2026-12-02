"""Offline candidate-selection policies for the objective-selector experiment.

Inputs are already source-eligible candidates and a complete, external assessment
of that pool. This module neither generates candidates nor verifies semantic
truth. Six-axis scores and mechanism families are reviewer proxies, not calibrated
probabilities. It is deliberately separate from the production shortlist.
"""

from collections.abc import Mapping, Sequence
from fractions import Fraction
from itertools import combinations
from math import isfinite


AXES = ("E", "M", "A", "P", "F", "U")
POLICIES = frozenset({
    "source_order", "gate_source_order", "quality_top3", "diverse_quality",
})


def _sequence(value, name):
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        raise ValueError(f"{name} must be a sequence of mappings")
    return value


def _identifier(value, name):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name} must be a nonempty string without surrounding whitespace")
    return value


def _assessments_by_id(assessments):
    if isinstance(assessments, Mapping):
        pairs = list(assessments.items())
    else:
        pairs = []
        for row in _sequence(assessments, "assessments"):
            if not isinstance(row, Mapping):
                raise ValueError("each assessment must be a mapping")
            if "candidate_id" not in row:
                raise ValueError("each assessment in a sequence requires candidate_id")
            pairs.append((row["candidate_id"], row))

    result = {}
    for ident, row in pairs:
        _identifier(ident, "assessment candidate_id")
        if ident in result:
            raise ValueError(f"duplicate assessment candidate_id: {ident}")
        if not isinstance(row, Mapping):
            raise ValueError(f"assessment {ident} must be a mapping")
        if "candidate_id" in row and row["candidate_id"] != ident:
            raise ValueError(f"assessment candidate_id does not match mapping key: {ident}")
        result[ident] = row
    return result


def _validate_assessment(ident, row):
    scores = row.get("scores")
    if not isinstance(scores, Mapping) or set(scores) != set(AXES):
        raise ValueError(f"assessment {ident} requires exactly the six scores {AXES}")
    for axis in AXES:
        if type(scores[axis]) is not int or scores[axis] not in (0, 1, 2):
            raise ValueError(f"assessment {ident} score {axis} must be an integer 0, 1, or 2")

    for field in ("goal_aligned", "actionable_next_step"):
        if type(row.get(field)) is not bool:
            raise ValueError(f"assessment {ident} {field} must be a boolean")
    family = row.get("mechanism_family")
    if not isinstance(family, str) or not family.strip():
        raise ValueError(f"assessment {ident} mechanism_family must be a nonempty string")
    # Whitespace trimming does not infer semantic equivalence or rename a family.
    family = family.strip()
    flags = row.get("major_error_flags")
    if not isinstance(flags, list) or any(
        not isinstance(flag, str) or not flag.strip() for flag in flags
    ):
        raise ValueError(f"assessment {ident} major_error_flags must be a list of nonempty strings")

    reasons = [f"score_below_minimum:{axis}" for axis in AXES if scores[axis] < 1]
    if not row["goal_aligned"]:
        reasons.append("goal_not_aligned")
    if not row["actionable_next_step"]:
        reasons.append("no_actionable_next_step")
    if flags:
        reasons.append("major_error_flags")
    return {
        "score_total": sum(scores[axis] for axis in AXES),
        "quality": Fraction(sum(scores[axis] for axis in AXES), 12),
        "mechanism_family": family,
        "eligible": not reasons,
        "reasons": reasons,
    }


def _objective(indices, rows, penalty):
    by_family = {}
    for index in indices:
        row = rows[index]
        family = row["mechanism_family"]
        by_family[family] = max(by_family.get(family, Fraction(0)), row["quality"])
    mechanism_utility = sum(by_family.values(), Fraction(0))
    card_cost = penalty * len(indices)
    return mechanism_utility - card_cost, mechanism_utility, card_cost


def _finite_output(value):
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError("selection objective exceeds the finite JSON number range") from exc
    if not isfinite(result):
        raise ValueError("selection objective exceeds the finite JSON number range")
    return result


def select_candidates(candidates, assessments, policy, max_selected=3, card_penalty=0.05):
    """Select IDs without changing candidates or their external assessments.

    ``assessments`` may be a sequence with ``candidate_id`` in each row, or an
    ID-to-assessment mapping. Every candidate must have exactly one assessment;
    missing, extra and malformed labels are errors even for ``source_order``.

    Policies:
      * source_order: the first K inputs, regardless of semantic eligibility;
      * gate_source_order: the first K passing the external semantic gate;
      * quality_top3: the best K gate-passing scores, ties in source order;
      * diverse_quality: exact optimization of sum_g max_h_in_g(q_h) - lambda|S|
        over gate-passing subsets with cardinality at most K. Empty max is zero.

    The gate requires each 0--2 axis to be at least 1, goal alignment, an
    actionable next step and no reviewer major-error flag. It is a proxy gate,
    not a formal correctness guarantee. Same-family candidates only contribute
    their maximum score. Exact objective ties prefer fewer cards, then the
    lexicographically earlier tuple of source indices. The diverse result is
    displayed by quality, with source order breaking quality ties.

    ``objective`` uses the same raw proxy formula for every policy. A source-order
    result may violate the gate; ``selected_gate_violations`` makes that explicit.
    It must not be described as a feasible solution to the gated optimization.
    ``card_penalty`` is an engineering preference, not observed monetary cost.
    Enumeration is intended for small experimental pools and small K.
    """
    if not isinstance(policy, str) or policy not in POLICIES:
        raise ValueError(f"unknown selection policy: {policy!r}")
    if type(max_selected) is not int or max_selected < 0:
        raise ValueError("max_selected must be a nonnegative integer")
    if type(card_penalty) not in (int, float):
        raise ValueError("card_penalty must be a finite nonnegative int or float")
    try:
        valid_penalty = isfinite(card_penalty) and card_penalty >= 0
    except (OverflowError, ValueError):
        valid_penalty = False
    if not valid_penalty:
        raise ValueError("card_penalty must be a finite nonnegative int or float")
    penalty = Fraction(str(card_penalty))

    ids = []
    seen = set()
    for candidate in _sequence(candidates, "candidates"):
        if not isinstance(candidate, Mapping):
            raise ValueError("each candidate must be a mapping")
        ident = _identifier(candidate.get("id"), "candidate id")
        if ident in seen:
            raise ValueError(f"duplicate candidate id: {ident}")
        seen.add(ident)
        ids.append(ident)

    labels = _assessments_by_id(assessments)
    missing, extra = set(ids) - set(labels), set(labels) - set(ids)
    if missing or extra:
        raise ValueError(f"assessment coverage mismatch: missing={sorted(missing)}, extra={sorted(extra)}")
    rows = [_validate_assessment(ident, labels[ident]) for ident in ids]
    eligible = [index for index, row in enumerate(rows) if row["eligible"]]
    by_quality = lambda index: (-rows[index]["quality"], index)

    if policy == "source_order":
        selected = list(range(min(max_selected, len(ids))))
    elif policy == "gate_source_order":
        selected = eligible[:max_selected]
    elif policy == "quality_top3":
        selected = sorted(eligible, key=by_quality)[:max_selected]
    else:
        best, best_objective = (), Fraction(0)
        for size in range(1, min(max_selected, len(eligible)) + 1):
            for subset in combinations(eligible, size):
                value = _objective(subset, rows, penalty)[0]
                if value > best_objective or (
                    value == best_objective and (len(subset), subset) < (len(best), best)
                ):
                    best, best_objective = subset, value
        selected = sorted(best, key=by_quality)

    objective, mechanism_utility, card_cost = _objective(selected, rows, penalty)
    return {
        "policy": policy,
        "max_selected": max_selected,
        "card_penalty": float(penalty),
        "selected_ids": [ids[index] for index in selected],
        "objective": _finite_output(objective),
        "objective_components": {
            "mechanism_utility": _finite_output(mechanism_utility), "card_cost": _finite_output(card_cost),
        },
        "eligible_ids": [ids[index] for index in eligible],
        "selected_gate_violations": [ids[index] for index in selected if not rows[index]["eligible"]],
        "rejections": [
            {"candidate_id": ident, "reasons": list(row["reasons"])}
            for ident, row in zip(ids, rows) if not row["eligible"]
        ],
        "candidate_diagnostics": {
            ident: {
                "quality": float(row["quality"]), "score_total": row["score_total"],
                "mechanism_family": row["mechanism_family"], "eligible": row["eligible"],
            }
            for ident, row in zip(ids, rows)
        },
    }
