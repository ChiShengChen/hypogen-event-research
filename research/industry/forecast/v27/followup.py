"""Post-hoc stress of follow-up reliability. Never revise the primary V27 policy or predictions."""

import argparse
from collections import defaultdict
from decimal import Decimal as D
from decimal import localcontext

from . import stability
from .lock import (
    HERE,
    LOCK,
    active,
    checked,
    digest,
    econ,
    fmt,
    old,
    previous,
    request,
    save,
    seq,
)
from .study import RESULTS, compare, metric

DEST = HERE / "followup.json"


def simulate():
    primary = checked(old.read(LOCK))
    forecasts, attempts = {}, {}
    with localcontext() as ctx:
        ctx.prec = 60
        for panel in old.PANELS24:
            for ticker, raw in old.read(previous.source(panel) / "inputs.json")["cases"].items():
                key = panel + "/" + ticker
                row = primary[key]
                req, cutoff, context = request(raw)
                if digest(raw) != row["input"]:
                    raise ValueError("Changed cohort")
                req = req.model_copy(update={"followup": "stable"})
                prediction = active.predict(req, cutoff)
                if prediction["steps"][0]["after"] != row["eps"]["v27_one"]:
                    raise ValueError("Changed revenue-only prediction")
                forecasts[key] = {
                    "trace": digest(prediction),
                    "eps": {"stable": prediction["rows"]["eps"]["revised"]},
                    "order": {"stable": list(prediction["observed"])},
                    "verdict": prediction["verdict"],
                    "failed": sum(not t["applied"] for t in prediction["steps"]),
                    "stop": prediction["stop_code"],
                }
                if row["review"]:
                    continue
                event, _, _, history = context
                samples, fit, _ = econ.training_set(req, cutoff, event, history)
                attempts[key] = {
                    s.event.end.isoformat(): stability.trial(req, context, samples, fit["industry"], s)
                    for s in samples
                    if s.issuer == ticker
                }
            print(panel, len(attempts), flush=True)
    if forecasts.keys() != primary.keys() or sum(map(len, attempts.values())) != 598:
        raise ValueError("Changed stress cohort")
    return forecasts, attempts


def summary(forecasts, attempts):
    original = old.read(LOCK)
    baseline = checked(original)
    result = old.read(RESULTS)
    if original["fingerprint"] != result["lock"]:
        raise ValueError("Inconsistent primary results")
    paired, rows = [], {}
    effect = defaultdict(list)
    for key, f in forecasts.items():
        r = result["cases"][key]
        rows[key] = dict(**f, trials=attempts.get(key, {}))
        if r["review"]:
            continue
        actual = D(r["actual"])
        y = seq.direction(actual, baseline[key]["target"], D(".01"))
        error = fmt(abs(D(f["eps"]["stable"]) - actual))
        rows[key]["error"] = error
        paired.append(
            {
                "cik": r["cik"],
                "queries": r["queries"] | {"stable": len(f["order"]["stable"])},
                "errors": r["errors"] | {"stable": error},
                "hits": r["hits"] | {"stable": None if f["verdict"] == "defer" else f["verdict"] == y},
            }
        )
        for name, order, e in [
            ("v27", baseline[key]["order"]["v27"], r["errors"]["v27"]),
            ("stable", f["order"]["stable"], error),
        ]:
            if len(order) > 1:
                effect[name + "/" + order[1]].append(D(e) - D(r["errors"]["v27_one"]))
    stats = {
        k: {
            "n": len(v),
            "better": sum(x < 0 for x in v),
            "worse": sum(x > 0 for x in v),
            "delta": fmt(sum(v) / len(v)),
        }
        for k, v in effect.items()
    }
    models = ("v24", "v24_one", "v26_median", "v27", "v27_one", "stable")
    comparisons = {
        a + "-vs-" + b: compare(paired, a, b)
        for a, b in [("stable", m) for m in models[:-1]]
        + [("v27_one", "v24"), ("v27_one", "v26_median"), ("v27", "v27_one")]
    }
    return {
        "exploratory": True,
        "primary": original["fingerprint"],
        "forecast_digest": digest(forecasts),
        "metrics": {k: metric(paired, k) for k in models},
        "comparisons": comparisons,
        "added_checks": stats,
        "stability": stability.summarize(attempts, forecasts, ("stable",))["stable"],
        "cases": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    output = summary(*simulate())
    if args.action == "save":
        save(DEST, output)
    elif output != old.read(DEST):
        raise ValueError("Changed exploratory results")
    print({k: v for k, v in output.items() if k != "cases"})
