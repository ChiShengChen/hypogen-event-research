"""Delete the same own-issuer historical pair in all three methods. Keep the query policy live."""

import argparse
from dataclasses import replace
from decimal import Decimal as D
from decimal import localcontext
from statistics import median

from research_app import adaptive_forecast as adaptive

from .lock import (
    HERE,
    LOCK,
    checked,
    digest,
    econ,
    fmt,
    old,
    point,
    previous,
    request,
    route,
    save,
    sec,
    seq,
)

FILE = HERE / "stability.json"
SINGLE = HERE / "one_field.json"


def trial(req, context, samples, industry, omitted):
    event, prev, base, _ = context
    issuer = req.snapshot.issuer
    rows = [replace(s) for s in samples if s is not omitted]
    regression = [(s, *pair) for s in rows if (pair := s.regression()) is not None]
    for s in rows:
        s.beta, _ = econ.estimate(regression, s.issuer, s.industry, s.event.filed)
    beta, _ = econ.estimate(regression, issuer, industry)
    target = seq.eps(econ.v.baseline(base))

    def read(k):
        return seq.signal(event, prev, k)

    replay = route.Replay(rows, issuer, industry, event.filed)
    if req.budget == 1:
        value, _ = read("revenue")
        changes = {"revenue": value}
        fixed = econ.model(base, changes, beta)
        routed = replay.predict(base, prev.revenue, changes, beta)["inputs"]
        return {
            k: {"eps": point(model), "order": ["revenue"]}
            for k, model in (("v24_one", fixed), ("v27_one", routed))
        }
    if req.followup == "stable":
        model, audit = adaptive.acquire(
            req,
            base,
            prev.revenue,
            replay,
            beta,
            read,
            target,
            tax_anchor=seq.tax_rate(prev) is not None and seq.tax_rate(base) is not None,
        )
        return {"stable": {"eps": point(model), "order": list(audit["observed"])}}
    methods = {
        "v24": econ.acquire(req, base, prev.revenue, rows, {"industry": industry}, beta, read, target),
        "v27": adaptive.acquire(req, base, prev.revenue, replay, beta, read, target),
    }
    return {
        k: {"eps": point(model), "order": list(audit["observed"])} for k, (model, audit) in methods.items()
    }


def case(raw, frozen, prior, *, single=False):
    req, cutoff, context = request(raw)
    if single:
        req = req.model_copy(update={"budget": 1})
    event, _, _, history = context
    samples, fit, _ = econ.training_set(req, cutoff, event, history)
    if digest(raw) != frozen["input"]:
        raise ValueError("Input changed")
    baseline = trial(req, context, samples, fit["industry"], None)
    for key, record in baseline.items():
        if record["eps"] != frozen["eps"][key] or record["order"] != frozen["order"][key]:
            raise ValueError("Policy reproduction failed")
    if not single:
        legacy = sec.estimate(sec.FilingInput(kind="sec", snapshot=req.snapshot), cutoff, stress=True)
        omissions = legacy.pop("sensitivity")["trials"]
        if digest(legacy) != prior["trace"]:
            raise ValueError("V26 trace mismatch")
        legacy_eps = {r["omitted"]: r["median_eps"] for r in omissions}
    detail = {}
    for s in samples:
        if s.issuer != req.snapshot.issuer:
            continue
        day = s.event.end.isoformat()
        t = trial(req, context, samples, fit["industry"], s)
        if not single:
            t["v26_median"] = {"eps": legacy_eps[day]}
        detail[day] = t
    return detail


def summarize(items, rows, models=("v24", "v26_median", "v27")):
    stats = {}
    for model in models:
        drift = {}
        switched = 0
        for key, trials in items.items():
            base = rows[key]
            for day, predictions in trials.items():
                f = predictions[model]
                if f["eps"] is None:
                    continue
                drift[key, day] = abs(D(f["eps"]) - D(base["eps"][model]))
                switched += f.get("order", base["order"][model]) != base["order"][model]
        maxima = [max(v for (k, _), v in drift.items() if k == key) for key in items]
        worst = max(drift, key=drift.get)
        stats[model] = {
            "valid": len(drift),
            "changed_order": switched,
            "median_max_move": fmt(median(maxima)),
            "max_move": fmt(drift[worst]),
            "worst": list(worst),
        }
    return stats


def build(*, single=False):
    lock = old.read(LOCK)
    rows = checked(lock)
    v26 = checked(old.read(previous.LOCK))
    data = {}
    with localcontext() as ctx:
        ctx.prec = 60
        for panel in old.PANELS24:
            for ticker, raw in old.read(previous.source(panel) / "inputs.json")["cases"].items():
                key = panel + "/" + ticker
                if not rows[key]["review"]:
                    data[key] = case(raw, rows[key], v26[key], single=single)
            print(panel, len(data), flush=True)
    if len(data) != 94:
        raise ValueError("Changed case count")
    return {
        "lock": lock["fingerprint"],
        "n": len(data),
        "trials": sum(map(len, data.values())),
        "summary": summarize(data, rows, ("v24_one", "v27_one")) if single else summarize(data, rows),
        "cases": data,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    parser.add_argument("--single", action="store_true", help="Exploratory revenue-only controls")
    args = parser.parse_args()
    destination = SINGLE if args.single else FILE
    results = build(single=args.single)
    if args.action == "save":
        save(destination, results)
    elif results != old.read(destination):
        raise ValueError("Sensitivity changed")
    print(results["summary"])
