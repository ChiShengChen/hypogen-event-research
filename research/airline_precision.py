"""Analytical diagnostic for partially observed driver attribution. No additional LLM calls."""

import math
from decimal import Decimal, ROUND_HALF_UP
from collections import Counter
from research import airline_twins as tw
from research.statement_evaluation import write_csv
from research.counterfactual_run import write_once

STEPS = (None, 10.0, 5.0, 2.0, 1.0, 0.5, 0.1, 0.01, 0.0)


def boundary(d):
    b, t = d["base"], d["current"]
    if d["kind"] == "revenue":
        g = (t["total"] - b["other"]) / (b["total"] - b["other"])
        return g, b["load_pct"] * math.sqrt(g)
    g = t["cost"] / b["cost"]
    return g, b["load_pct"] / math.sqrt(g)


def interval(value, step):
    if step is None:
        return None, 0.0, 100.0
    if step == 0:
        return value, value, value
    unit = Decimal(str(step))
    v = float(
        (Decimal(str(value)) / unit).quantize(Decimal(1), rounding=ROUND_HALF_UP) * unit
    )
    return v, max(0.0, v - step / 2), min(100.0, v + step / 2)


def certify(data, step):
    # Return a label only when every load in the rounding interval agrees.
    g, pivot = boundary(data)
    shown, lo, hi = interval(data["current"]["load_pct"], step)
    if g == 1 or lo <= pivot <= hi:
        return shown, None
    # For revenue, the second factor is proportional to load. For cost it is inverse.
    y_larger = (lo > pivot) if data["kind"] == "revenue" else (hi < pivot)
    return shown, "first" if (g > 1) != y_larger else "second"


def sensitivity(batches):
    result = []
    for step in STEPS:
        groups = {}
        n = identified = errors = 0
        for batch in batches:
            for w in batch:
                n += 1
                v, guess = certify(w["data"], step)
                groups.setdefault((w["pair"], v), Counter())[w["truth"]["winner"]] += 1
                identified += int(guess is not None)
                errors += int(guess is not None and guess != w["truth"]["winner"])
        result.append(
            dict(
                step_pp="hidden" if step is None else step,
                worlds=n,
                certified=identified,
                wrong_certificates=errors,
                paired_oracle=sum(max(c.values()) for c in groups.values()) / n,
            )
        )
    return result


def main():
    batches = tw.build()
    result = sensitivity(batches)
    write_once(tw.ROOT / "precision.json", dict(rows=result))
    write_csv(tw.ROOT / "precision.csv", result)
    print(result)


if __name__ == "__main__":
    main()
