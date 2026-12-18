"""Fixed panel metrics for V27.5. Only one primary contrast, adaptive minus full adoption."""

import argparse
from collections import Counter
from decimal import Decimal as D
from statistics import mean

from research_app.adaptive_forecast import resolve_nodes
from research_app.sec_quarters import Quarter, Snapshot

from ..holdout.prepare import persist
from ..lock import active, checked, digest, fmt, old, previous, sec, seq
from ..study import compare, metric
from .development import HERE, PRED

RESULTS = HERE / "results.json"


def target_ok(q, event, base):
    return (
        q.fp == active.NEXT[event.fp]
        and q.filed > event.filed
        and 75 <= (q.end - event.end).days <= 110
        and 350 <= (q.end - base.end).days <= 380
    )


def assess(row, raw, actual):
    snapshot = Snapshot.model_validate(raw)
    event, _, base, _ = active.context(snapshot.quarters, snapshot.quarters[-1].published, None)
    if snapshot.cik != row["cik"] or row["input"] != digest(
        snapshot.model_dump(mode="json", exclude_none=True)
    ):
        raise ValueError("Snapshot mismatch")
    target = Quarter.model_validate(actual)
    if not target_ok(target, event, base):
        raise ValueError("Ineligible target")
    actual = target.eps
    errors = {k: fmt(abs(D(x) - actual)) for k, x in row["eps"].items()}
    direction = seq.direction(actual, row["target"], D(".01"))
    nodes = row["nodes"]
    residuals = {
        k: {"vs_baseline": fmt(active.observe(target, k) - D(fmt(active.observe(base, k))))}
        for k in sec.PARENTS
    }
    scores = resolve_nodes({"routing": {"nodes": nodes}}, residuals)
    for k, n in scores.items():
        p = nodes[k]["static_probability"]
        n["static_brier"] = (
            fmt((D(p) - int(n["continued"])) ** 2) if n["eligible"] and p is not None else None
        )
        if (n["static_brier"] is None) != (n["brier"] is None):
            raise ValueError("Unmatched direction losses")
    return dict(
        cik=row["cik"],
        actual=fmt(actual),
        errors=errors,
        delta=fmt(D(errors["adaptive"]) - D(errors["v27"])),
        queries={k: len(v) for k, v in row["order"].items()},
        hits={k: direction == v if v != "defer" else None for k, v in row["verdict"].items()},
        nodes=scores,
    )


def summary(cases):
    rows = list(cases.values())
    more = [r for r in rows if r["queries"]["v27"] > 1]

    def stats(group):
        if not group:
            return {"n": 0}
        models = {}
        for k in group[0]["errors"]:
            models[k] = metric(group, k)
            if k in ("adaptive", "half"):
                hits = [r["hits"][k] for r in group if r["hits"][k] is not None]
                models[k].update(decided=len(hits), hits=sum(hits))
        return {
            "n": len(group),
            "issuers": len({r["cik"] for r in group}),
            "models": models,
            "adaptive_minus": {k: compare(group, "adaptive", k) for k in models if k != "adaptive"},
        }

    calibration = {}
    for key in [*sec.PARENTS, "all"]:
        eligible = [
            (r["cik"], n)
            for r in rows
            for k, n in r["nodes"].items()
            if (key == "all" or k == key) and n["brier"] is not None
        ]
        if eligible:
            calibration[key] = {
                "n": len(eligible),
                "static": fmt(mean(D(n["static_brier"]) for _, n in eligible)),
                "updated": fmt(mean(D(n["brier"]) for _, n in eligible)),
                "paired": previous.paired([(c, D(n["brier"]) - D(n["static_brier"])) for c, n in eligible]),
            }
    return {"overall": stats(rows), "followup": stats(more), "brier": calibration}


def report(frozen, inputs, outcomes):
    cases = checked(frozen)
    if cases.keys() != inputs.keys() or inputs.keys() != outcomes.keys():
        raise ValueError("Unmatched case sets")
    rows, excluded = {}, {}
    for k, row in cases.items():
        result = outcomes[k]
        if result["cik"] != row["cik"]:
            raise ValueError("CIK mismatch")
        if row.get("review"):
            excluded[k] = "share_review"
        elif result["status"] == "matched":
            rows[k] = assess(row, inputs[k], result["quarter"])
        elif result["status"] == "no_unique_match":
            excluded[k] = result["status"]
        else:
            raise ValueError("Unknown exclusion")
    return {
        "lock": frozen["fingerprint"],
        "labels": digest(outcomes),
        "excluded": excluded,
        "updates": dict(Counter(s["reason"] for k in rows for s in cases[k]["steps"][1:])),
        **summary(rows),
        "cases": rows,
    }


def development():
    inputs, outcomes = {}, {}
    for panel in old.PANELS24:
        path = previous.source(panel)
        for ticker, raw in old.read(path / "inputs.json")["cases"].items():
            inputs[panel + "/" + ticker] = raw
        for ticker, raw in old.read(path / "outcomes.json").items():
            key = panel + "/" + ticker
            outcomes[key] = {"cik": inputs[key]["cik"], "status": "matched", "quarter": raw}
    return report(old.read(PRED), inputs, outcomes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    result = development()
    if args.action == "save":
        persist(RESULTS, result)
    elif result != old.read(RESULTS):
        raise ValueError("Changed development scores")
    print(result["overall"]["adaptive_minus"]["v27"])
