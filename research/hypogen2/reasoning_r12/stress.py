"""Supplementary proof tests, separate from the paired human-readable responses."""

from collections import Counter
from copy import deepcopy
from itertools import product

from research_app.experiment_partner import evidence, negotiate
from research_app.verified_contrasts import certify, verify

from .worlds import make


def enumerate_small():
    # Exhaust all integer assignments with the first node pinned to zero.
    # Two chain measurements imply |middle|<=3 and |end|<=6.
    valid = invalid = 0
    for (a, b, c), (u, v, w) in product(
        product((-2, 0, 2), repeat=3), product((0, 1), repeat=3)
    ):
        rows = [
            ["00000", "10000", a, u],
            ["10000", "11000", b, v],
            ["11000", "00000", c, w],
        ]
        values = [
            y
            for x, y in product(range(-3, 4), range(-6, 7))
            if abs(x - a) <= u and abs(y - x - b) <= v and abs(-y - c) <= w
        ]
        try:
            proof = certify(rows, ["0000", "1100"], [0, 1, 2])
        except ValueError:
            if values:
                raise
            invalid += 1
        else:
            if not values or proof["intervals"] != [
                [min(values), max(values)],
                None,
                None,
            ]:
                raise ValueError("enumeration disagrees")
            valid += 1
    return {"feasible": valid, "contradictory": invalid}


def alternatives(p):
    q = deepcopy(p)
    q["status"][2] = "N" if q["status"][2] != "N" else "P"
    yield "wrong_interaction", q
    for i, w in enumerate(p["witnesses"]):
        q = deepcopy(p)
        if "cut" in w:
            q["witnesses"][i]["cut"] = []
            yield "missing_cut", q
        else:
            q["witnesses"][i]["lower"]["path"][0] *= -1
            yield "reversed_edge", q
            q = deepcopy(p)
            q["intervals"][i][1] += 1
            yield "altered_bound", q
            q = deepcopy(p)
            q["witnesses"][i]["upper"]["surface"] = {}
            yield "missing_surface", q


def run():
    checks = Counter()
    for seed in range(51000, 51010):
        obs, h = make(seed)
        for k, x in obs.items():
            pair = negotiate(x, [])["plan"]
            rows = evidence(x, [[j, h[k]["responses"][j - 1]] for j in pair])[0]
            args = (rows, x["deploy"], x["cuts"])
            p = certify(*args)
            verify(*args, p)
            checks["accepted"] += 1
            for reason, bad in alternatives(p):
                try:
                    verify(*args, bad)
                except ValueError:
                    checks[reason] += 1
                else:
                    raise ValueError(f"accepted mutation {reason}")
    return {"small": enumerate_small(), "checks": dict(checks)}
