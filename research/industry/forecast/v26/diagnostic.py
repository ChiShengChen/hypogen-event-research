"""Post-hoc sensitivity and exact attribution of the change in absolute EPS error."""

import argparse
from decimal import Decimal as D
from decimal import localcontext
from itertools import combinations, permutations
from math import factorial
from statistics import mean, median

from .study import HERE, LOCK, RESULTS, active, digest, fmt, old, sec, source

KEYS = tuple(sec.PARENTS)


def decomposition(result, actual, reference):
    """Move one driver at a time from full carry to historical size, averaging all six orders."""
    inputs = active.baseline(sec.Quarter(**result["anchor"]))
    prob = {k: n["prior"] for k, n in result["nodes"].items()}
    sizes = {k: D(n["effects"][k]["p50"]) for k, n in result["nodes"].items()}
    base = {k: D(x) for k, x in result["full_change"].items()}
    losses = {}
    for i in range(len(KEYS) + 1):
        for selected in combinations(KEYS, i):
            amounts = {k: sizes[k] if k in selected else base[k] for k in KEYS}
            point = sec.scenarios(inputs, prob, amounts)["median_eps"]
            losses[frozenset(selected)] = abs(D(point) - actual)
    if losses[frozenset()] != D(reference["probability_only"]) or losses[frozenset(KEYS)] != D(
        reference["v26_median"]
    ):
        raise ValueError("Changed endpoint")
    parts = dict.fromkeys(KEYS, D(0))
    for order in permutations(KEYS):
        enabled = frozenset()
        for k in order:
            added = enabled | {k}
            parts[k] += losses[added] - losses[enabled]
            enabled = added
    delta = losses[frozenset(KEYS)] - losses[frozenset()]
    if sum(parts.values()) != factorial(len(KEYS)) * delta:
        raise ValueError("Inconsistent contributions")
    return {k: fmt(v / factorial(len(KEYS))) for k, v in parts.items()}, fmt(delta)


def run():
    lock, scores = old.read(LOCK), old.read(RESULTS)
    if scores["lock"] != lock["fingerprint"] or digest(lock["cases"]) != lock["fingerprint"]:
        raise ValueError("Study fingerprint mismatch")
    detail = {}
    with localcontext() as ctx:
        ctx.prec = 60
        for panel in old.PANELS24:
            for ticker, raw in old.read(source(panel) / "inputs.json")["cases"].items():
                key = panel + "/" + ticker
                req = sec.FilingInput(kind="sec", snapshot=raw)
                result = sec.estimate(req, req.snapshot.quarters[-1].published, stress=True)
                stress = result.pop("sensitivity", None)
                if digest(result) != lock["cases"][key]["trace"]:
                    raise ValueError(f"Changed forecast: {key}")
                if not stress:
                    continue
                item = scores["cases"][key]
                contributions, delta = decomposition(result, D(item["actual"]), item["errors"])
                detail[key] = {
                    "delta": delta,
                    "attribution": contributions,
                    **{k: v for k, v in stress.items() if k != "trials"},
                }
    moves = [D(r["max_move"]) for r in detail.values() if r["n"]]
    changes = {k: D(r["delta"]) for k, r in detail.items()}
    largest = max(changes, key=changes.get)
    return {
        "post_hoc": True,
        "lock": lock["fingerprint"],
        "n": len(detail),
        "attempts": sum(r["n"] + r["unavailable"] for r in detail.values()),
        "skipped": sum(r["unavailable"] for r in detail.values()),
        "any_gap": sum(bool(r["unavailable"]) for r in detail.values()),
        "median_max_move": fmt(median(moves)),
        "max_move": fmt(max(moves)),
        "worst_stability": max(detail, key=lambda k: D(detail[k]["max_move"] or 0)),
        "mean_delta": fmt(mean(changes.values())),
        "average_attribution": {k: fmt(mean(D(r["attribution"][k]) for r in detail.values())) for k in KEYS},
        "largest_loss_increase": largest,
        "delta_excluding_largest": fmt(mean(v for k, v in changes.items() if k != largest)),
        "cases": detail,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    output = run()
    destination = HERE / "diagnostic.json"
    if parser.parse_args().action == "save":
        old.save(destination, output)
    elif output != old.read(destination):
        raise ValueError("Sensitivity changed")
    print({k: v for k, v in output.items() if k != "cases"})
