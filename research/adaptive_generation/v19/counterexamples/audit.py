"""Exact support misspecification examples. No financial data or model calls."""

import json
from itertools import product
from pathlib import Path

from research_app.support_sets import analyze, resolve

HERE = Path(__file__).resolve().parent
# Values of the firm-wide fee change X and other-segment change Y.
CASES = {
    "total": ((0, 10), (1, 5)),
    "other_segment": ((4, 6), (1, 5)),
    "two_checks": ((4, 10), (1, 5)),
    "coarse_bins": ((4, 10), (1, 5, 9)),
}
NARROW = (0,)
BOUNDS = (-6, 6)
CHALLENGE = (-4, 4)


def worlds(case, trends):
    """U is the focal segment's fee change absent the event. Incremental cost is 2."""
    xs, ys = CASES[case]
    for x, y, u in product(xs, ys, trends):
        delta = x - y - u - 2
        yield {
            "x": x,
            "y": y,
            "u": u,
            "delta": delta,
            "cell": ("A" if x > 5 else "B") + ("Y" if y > 3 else "N"),
            "truth": "mechanism" if delta > 0 else "rival",
        }


def supports(case, trends):
    rows = list(worlds(case, trends))
    return tuple(
        sorted({r["cell"] for r in rows if r["truth"] == truth}) for truth in ("mechanism", "rival")
    )


def evaluate(case, trends):
    codes = supports(case, trends)
    audit = analyze(*codes, controlled=True)
    wrong, ambiguous = [], 0
    rows = list(worlds(case, CHALLENGE))
    for row in rows:
        first, second = row["cell"]
        verdict = resolve(*codes, controlled=True, first=first, second=second)
        # Every challenge cell occurs in the construction sample.
        assert verdict != "neither"
        if verdict == "both":
            ambiguous += 1
        elif verdict != row["truth"]:
            wrong.append(dict(row, predicted=verdict))
    return {
        "positive": codes[0],
        "nonpositive": codes[1],
        "route": audit["route"],
        "shared": audit["overlap"],
        "trials": len(rows),
        "decided": len(rows) - ambiguous,
        "wrong_exclusions": len(wrong),
        "counterexamples": wrong,
    }


def report():
    return {
        name: {"declared": evaluate(name, NARROW), "expanded": evaluate(name, BOUNDS)} for name in CASES
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
