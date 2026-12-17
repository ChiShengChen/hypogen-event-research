"""Score matched EPS, keeping repeated periods together for issuer-level resampling and deletion."""

from collections import Counter, defaultdict
from decimal import Decimal as D
from statistics import mean

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old, previous
from ..v27.think.score import trace
from .data import EARLIER, HERE, PANELS, STRESS
from .freeze import frozen
from .outcomes import validate

ARMS = ("revenue", "original", "statistical", "tagged")
PAIRS = (("tagged", "original"), ("statistical", "original"), ("tagged", "statistical"))


def compare(rows, a, b):
    diffs = [(r["cik"], D(r["loss"][a]) - D(r["loss"][b])) for r in rows]
    groups = defaultdict(list)
    for cik, d in diffs:
        groups[cik].append(d)
    changed = sum(r["eps"][a] != r["eps"][b] for r in rows)
    negative, positive = sum(d < 0 for _, d in diffs), sum(d > 0 for _, d in diffs)
    result = {
        "delta": fmt(mean(d for _, d in diffs)),
        "better": negative,
        "worse": positive,
        "same": len(diffs) - negative - positive,
        "changed": changed,
        "ci95": None,
        "influence": None,
    }
    if len(groups) > 1 and negative + positive:
        result["ci95"] = previous.paired(diffs)["ci95"]
        key = max(sorted(groups), key=lambda k: abs(sum(groups[k])))
        result["influence"] = {
            "cik": key,
            "issuer": next(r["issuer"] for r in rows if r["cik"] == key),
            "rows": len(groups[key]),
            "sum_delta": fmt(sum(groups[key])),
            "omit_delta": fmt(mean(d for cik, d in diffs if cik != key)),
        }
    return result


def summarize(records):
    valid = [r for r in records if "loss" in r]
    if not valid:
        raise ValueError("No unique matched quarter")
    keys = {(r["cik"], r["end"]) for r in valid}
    if len(keys) != len(valid):
        raise ValueError("Repeated company and target")
    return {
        "eligible": len(records),
        "matched": len(valid),
        "issuers": len({r["cik"] for r in valid}),
        "eligibility": dict(Counter(r["status"] for r in records)),
        "extra_reads": sum(r["extra"] for r in records),
        "unmatched_reads": sum(r["extra"] for r in records if "loss" not in r),
        "mae": {arm: fmt(mean(D(r["loss"][arm]) for r in valid)) for arm in ARMS},
        "comparisons": {a + "_minus_" + b: compare(valid, a, b) for a, b in PAIRS},
    }


def score(panel):
    forecast = frozen(panel)
    predictions = checked(forecast)
    labels = old.read(HERE / panel / "outcomes.json")
    actual = validate(panel, forecast, labels)
    path = forecast["path"]
    states = trace(predictions, path)
    if len(path["asks"]) > len(predictions):
        raise ValueError("Budget exceeded")
    cases = {}
    for k, row in predictions.items():
        eps = row["eps"]
        nominal, capped = D(row["statistical_delta"]), D(row["tagged_delta"])
        if (
            D(eps["statistical"]) - D(eps["original"]) != nominal
            or D(eps["tagged"]) - D(eps["original"]) != capped
            or abs(capped) > abs(nominal)
            or capped * nominal < 0
            or (capped and row["status"] != "matched")
        ):
            raise ValueError("Inconsistent base correction")
        item = {
            "issuer": k,
            "cik": row["cik"],
            "status": row["status"],
            "eps": eps,
            "extra": len(states[k]),
            "selected": row["selected"],
        }
        if k in actual:
            item.update(
                actual=fmt(actual[k]),
                end=labels["cases"][k]["quarter"]["end"],
                loss={key: fmt(abs(D(eps[key]) - actual[k])) for key in ARMS},
            )
        cases[k] = item
    return {
        "forecast": digest(forecast),
        "outcomes": digest(labels),
        "summary": summarize(list(cases.values())),
        "missing": sorted(cases.keys() - actual.keys()),
        "cases": cases,
    }


def summary(results):
    def group(keys):
        return summarize([r for p in keys for r in results[p]["cases"].values()])

    return {
        "scheduled_2025": group(STRESS),
        "extension": group(EARLIER),
        "years": {str(y): group(p for p, (_, t, _) in EARLIER.items() if t == y) for y in (2022, 2023, 2024)},
        "cases": {p: r["summary"] for p, r in results.items()},
    }


if __name__ == "__main__":
    panels = {}
    for name in PANELS:
        report = panels[name] = score(name)
        persist(HERE / name / "results.json", report)
        print(name, report["summary"]["matched"], report["summary"]["mae"], flush=True)
    persist(HERE / "summary.json", summary(panels))
