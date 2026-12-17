"""Score the sealed V27 cohort and both crossed prediction and information policies."""

import argparse
from collections import Counter
from decimal import Decimal as D
from statistics import mean, median

from .lock import (
    HERE,
    LOCK,
    checked,
    fmt,
    old,
    previous,
    save,
    sec,
    seq,
    verify,
)

RESULTS = HERE / "results.json"


def metric(rows, key):
    errors = [D(r["errors"][key]) for r in rows]
    queries = sum(r["queries"][key] for r in rows)
    decisions = [r["hits"][key] for r in rows if r["hits"].get(key) is not None]
    stats = {
        "mae": fmt(mean(errors)),
        "median": fmt(median(errors)),
        "worst": fmt(max(errors)),
        "queries": queries,
        "per_case": fmt(D(queries) / len(rows)),
    }
    if key in ("v24", "v27", "stable"):
        stats.update(decided=len(decisions), hits=sum(decisions))
    return stats


def compare(rows, a, b):
    diff = [(r["cik"], D(r["errors"][a]) - D(r["errors"][b])) for r in rows]
    equal = sum(x == 0 for _, x in diff)
    wins = sum(x < 0 for _, x in diff)
    return dict(**previous.paired(diff), better=wins, same=equal, worse=len(diff) - equal - wins)


def summary(rows, detailed=False):
    use = [r for r in rows if not r["review"]]
    result = {
        "n": len(rows),
        "complete": len(use),
        "issuers": len({r["cik"] for r in use}),
        "models": {k: metric(use, k) for k in use[0]["errors"]},
        "changed_order": sum(r["changed_order"] for r in use),
        "flagged": sum(bool(r["flags"]) for r in use),
        "stops": dict(Counter(r["stop"] for r in use)),
    }
    if not detailed:
        return result
    result["comparisons"] = {
        a + "-vs-" + b: compare(use, a, b)
        for a, b in [
            ("v27", "v24"),
            ("v27", "v26_median"),
            ("v27", "v26_mean"),
            ("v27_one", "v24_one"),
            ("history_at_v24", "v24"),
            ("blend_at_v24", "history_at_v24"),
            ("shift_at_v24", "blend_at_v24"),
            ("shift_at_v24", "v24"),
            ("v27", "shift_at_v24"),
            ("v27", "v24_at_v27"),
            ("v24_at_v27", "v24"),
        ]
    }
    result["nodes"] = {}
    for k in sec.PARENTS:
        scored = [(r["cik"], r["nodes"][k]) for r in rows if r["nodes"][k]["eligible"]]
        result["nodes"][k] = dict(
            n=len(scored),
            **{name: fmt(mean(D(n[name]) for _, n in scored)) for name in ("v26", "peers", "v27")},
            vs_peers=previous.paired([(c, D(n["v27"]) - D(n["peers"])) for c, n in scored]),
        )
    return result


def score(lock):
    cases = checked(lock)
    if lock != old.read(LOCK):
        raise ValueError("Not the frozen forecast file")
    # Reproduce the independent three-metric diagnostic, including the V26 comparator and its eligibility.
    v26 = previous.lock()
    if v26 != old.read(previous.LOCK) or cases.keys() != v26["cases"].keys():
        raise ValueError("Changed V26 reference")
    comparison = previous.score(v26)
    if comparison != old.read(previous.RESULTS):
        raise ValueError("Changed reference outcomes")
    rows = {}
    for key, r in cases.items():
        ref = comparison["cases"][key]
        if ref["cik"] != r["cik"] or r["review"] != ("v26_median" not in ref["errors"]):
            raise ValueError("Changed matched set")
        actual = D(ref["actual"])
        errors = {m: fmt(abs(D(estimate) - actual)) for m, estimate in r["eps"].items()}
        for m in ("v24", "v26_median", "v26_mean"):
            if errors.get(m) != ref["errors"].get(m):
                raise ValueError("Changed archived forecast errors")
        direction = seq.direction(actual, r["target"], D(".01"))
        hits = {
            k: (direction == d if d != "defer" and not r["review"] else None) for k, d in r["verdict"].items()
        }
        nodes = {}
        for k, record in ref["nodes"].items():
            y = record["continued"]
            value = fmt((D(r["probabilities"][k]) - int(y)) ** 2) if record["eligible"] else None
            nodes[k] = {
                "eligible": record["eligible"],
                "continued": y,
                "peers": record.get("peers"),
                "v26": record["brier"],
                "v27": value,
            }
        rows[key] = {
            "cik": r["cik"],
            "actual": ref["actual"],
            "review": r["review"],
            "errors": errors,
            "queries": {k: len(v) for k, v in r["order"].items()},
            "hits": hits,
            "flags": r["flags"],
            "changed_order": r["order"]["v24"] != r["order"]["v27"],
            "stop": r["stop"],
            "nodes": nodes,
        }
    return {
        "lock": lock["fingerprint"],
        "reference": v26["fingerprint"],
        "outcomes": comparison["outcomes"],
        "overall": summary(list(rows.values()), True),
        "panels": {p: summary([r for k, r in rows.items() if k.startswith(p + "/")]) for p in old.PANELS24},
        "cases": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["score", "verify"])
    args = parser.parse_args()
    results = score(verify())
    if args.action == "score":
        save(RESULTS, results)
    elif old.read(RESULTS) != results:
        raise ValueError("Changed evaluation")
    print(results["overall"])
