"""Give an auditable contradiction rather than interpreting fit quality as proof."""

from itertools import combinations

import numpy as np

from .contrast_bounds import bounds, sensitivity
from .intervention_discovery import LEVERS, design, fit, forecast, observations
from .source_dependence import audit


def contradiction(trials, bound=1):
    """Find a short integer contrast that cancels every constant switch effect.

    Absence of a returned witness is deliberately not evidence of additivity.
    """
    if type(bound) not in (float, int) or not np.isfinite(bound) or bound < 0:
        raise ValueError("finite nonnegative noise limit required")
    x, y = design(trials, list(LEVERS))
    x = (x / 2).astype(int)
    if len(x) > 24:
        raise ValueError("short-panel audit supports up to 24 pairs")
    for n in range(2, 6):
        sets = np.array(list(combinations(range(len(x)), n)))
        rows = x[sets]
        for columns in combinations(range(4), n - 1):
            selected = rows[:, :, list(columns)]
            w = np.column_stack(
                [
                    (-1) ** j
                    * np.rint(np.linalg.det(np.delete(selected, j, axis=1))).astype(int)
                    for j in range(n)
                ]
            )
            # Test exact cancellation on ALL columns, irrespective of the pivot subset.
            eligible = (np.einsum("ij,ijk->ik", w, rows) == 0).all(axis=1) & (
                w != 0
            ).all(axis=1)
            total = np.einsum("ij,ij->i", w, y[sets])
            margin = abs(total) - bound * abs(w).sum(axis=1)
            hits = np.flatnonzero(eligible & (margin > 1e-8))
            if len(hits):
                i = hits[0]
                weights = w[i] // np.gcd.reduce(abs(w[i]))
                gap = float(weights @ y[sets[i]])
                tolerance = float(bound * abs(weights).sum())
                return {
                    "rows": (sets[i] + 1).tolist(),
                    "multipliers": weights.tolist(),
                    "signed_sum": gap,
                    "allowed": tolerance,
                    "violation": abs(gap) - tolerance,
                }
    return None


def investigate(case, trials, bound=1):
    before = observations(case["history"])
    sources = audit(case["closed"], case["reports"])
    model = fit(trials)
    witness = contradiction(trials, bound)
    state = "reject constant effects" if witness else "constant effects not refuted"
    first = LEVERS[int(np.argmax(np.abs(before)))]
    new = LEVERS[int(np.argmax(model["leader"]))] if not model["unresolved"] else None
    independent = {z: bounds(trials, *case["deploy"], z, bound) for z in "01"}
    signs = {v["status"] for v in independent.values()}
    guarded = (
        next(iter(signs))
        if len(signs) == 1 and signs <= {"positive", "nonpositive"}
        else "defer"
    )
    return {
        "design_only": independent,
        "design_direction": guarded,
        "source_sensitivity": {
            str(q): sensitivity(sources["probability"], q) for q in (0, 0.1, 0.25, 0.5)
        },
        "initial_associations": before,
        "initial_leader": first,
        "review": state,
        "certificate": witness,
        "revised_leader": new,
        "changed": new is not None and first != new,
        "sources": sources,
        "model": model,
        "deployment": forecast(model, sources, *case["deploy"]),
    }


def consistency(low, high, high_probability, stated_probability):
    """Flag opposite decisions under plug-in effects. Never overwrite model forecasts.

    An analyst integrating uncertainty over effects may legitimately disagree.
    The diagnostic is a prompt to justify or correct the sign aggregation.
    """
    if not all(
        type(x) in (int, float) and np.isfinite(x)
        for x in (low, high, high_probability, stated_probability)
    ):
        raise ValueError("expected finite numbers")
    if not 0 <= high_probability <= 1 or not 0 <= stated_probability <= 1:
        raise ValueError("expected unit probabilities")
    implied = (1 - high_probability) * (low > 0) + high_probability * (high > 0)
    return {
        "plug_in": implied,
        "reported": stated_probability,
        "direction_disagrees": (implied > 0.5) != (stated_probability > 0.5),
        "gap": abs(implied - stated_probability),
    }
