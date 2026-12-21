"""Negotiate a two-test budget with an analyst, with no future readings."""

from itertools import combinations
from math import inf, isfinite

from .active_contrasts import _add, _edge, constraints
from .verified_contrasts import certify, inspect_claim, integer, validate


def evidence(case, readings):
    if set(case) != {"seen", "menu", "deploy", "cuts"} or len(readings) > 2:
        raise ValueError("use only pre-experiment fields and at most two readings")
    menu = case["menu"]
    if not 2 <= len(menu) <= 32:
        raise ValueError("need 2 to 32 tests")
    rows = list(case["seen"])
    available = set(range(1, len(menu) + 1))
    for a, b, e in menu:
        _edge(a, b)
        if not integer(e) or e < 0:
            raise ValueError("invalid menu radius")
    for j, y in readings:
        if type(j) is not int or j not in available:
            raise ValueError("unknown or repeated test")
        available.remove(j)
        a, b, e = menu[j - 1]
        rows.append([a, b, y, e])
    validate(rows, case["deploy"], case["cuts"])
    return rows, sorted(available)


def negotiate(case, readings, proposal=None):
    """Retain a nondominated maximum-coverage plan, including the analyst's order."""
    rows, available = evidence(case, readings)
    budget = 2 - len(readings)
    if budget == 0:
        raise ValueError("budget spent")
    if proposal is not None and (
        len(proposal) != budget
        or any(type(i) is not int or i not in available for i in proposal)
        or len(set(proposal)) != budget
    ):
        raise ValueError("invalid proposal")
    menu = case["menu"]
    u, v = [int(s, 2) for s in case["deploy"]]
    before = certify(rows, case["deploy"], case["cuts"])
    weights = [1 if s in ("U", "?") else 0 for s in before["status"]]
    d = constraints(rows)
    radius = (d + d.transpose(0, 2, 1)) / 2
    edges = {i: (*_edge(*menu[i - 1][:2]), menu[i - 1][2]) for i in available}

    def widths(group):
        m = radius
        for i in group:
            m = _add(m, edges[i])
        a, b = map(float, m[:, u, v])
        return (2 * a, 2 * b, 2 * (a + b))

    def key(w):
        return (
            sum(map(isfinite, w)),
            sum(t / (2 + r) for t, r in zip(weights, w, strict=True)),
            sum(1 / (2 + r) for r in w),
        )

    options = {g: widths(g) for g in combinations(available, budget)}
    singles = {i: key(widths([i])) for i in available}

    def best(groups):
        g = max(groups, key=lambda g: (key(options[g]), max(singles[i] for i in g)))
        return sorted(g, key=lambda i: singles[i], reverse=True)

    auto = best(options)
    plan = auto
    reason = "automatic"
    requested = None
    if proposal is not None:
        requested = options[tuple(sorted(proposal))]
        if key(requested)[0] < key(options[tuple(sorted(auto))])[0]:
            reason = "connectivity"
        else:
            improve = [
                g
                for g, w in options.items()
                if w != requested
                and all(a <= b for a, b in zip(w, requested, strict=True))
            ]
            if improve:
                plan = best(improve)
                reason = "precision"
            else:
                plan = list(proposal)
                reason = "accepted"

    def finite(w):
        return [int(v) if v < inf else None for v in w]

    return {
        "pick": plan[0],
        "plan": plan,
        "automatic": auto,
        "reason": reason,
        "proposed_widths": None if requested is None else finite(requested),
        "widths": finite(options[tuple(sorted(plan))]),
        "alternatives": len(options),
    }


def consult(case, readings, proposal=None, claim=None):
    rows, _ = evidence(case, readings)
    proof = certify(rows, case["deploy"], case["cuts"])
    if len(readings) == 2 and proposal is not None:
        raise ValueError("budget spent")
    return {
        "decision": negotiate(case, readings, proposal) if len(readings) < 2 else None,
        "proof": proof,
        "review": inspect_claim(proof, claim["status"], claim["points"])
        if claim
        else None,
    }
