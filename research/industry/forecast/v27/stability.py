"""Delete the same own-issuer historical pair in all three methods. Keep the query policy live."""

import argparse
from dataclasses import replace
from decimal import Decimal as D
from decimal import localcontext
from statistics import median

from research_app import adaptive_forecast as adaptive

from .lock import HERE, LOCK, checked, digest, econ, fmt, old, point, previous, request, route, save, sec, seq

FILE = HERE / "stability.json"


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
    methods = {
        "v24": econ.acquire(req, base, prev.revenue, rows, {"industry": industry}, beta, read, target),
        "v27": adaptive.acquire(req, base, prev.revenue, replay, beta, read, target),
    }
    return {k: dict(eps=point(model), order=list(audit["observed"])) for k, (model, audit) in methods.items()}


def case(raw, frozen, prior):
    req, cutoff, context = request(raw)
    event, _, _, history = context
    samples, fit, _ = econ.training_set(req, cutoff, event, history)
    if digest(raw) != frozen["input"]:
        raise ValueError("Input changed")
    baseline = trial(req, context, samples, fit["industry"], None)
    for key, record in baseline.items():
        if record["eps"] != frozen["eps"][key] or record["order"] != frozen["order"][key]:
            raise ValueError("Policy reproduction failed")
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
        t["v26_median"] = {"eps": legacy_eps[day]}
        detail[day] = t
    return detail


def summarize(items, rows):
    stats = {}
    for model in ("v24", "v26_median", "v27"):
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
        stats[model] = dict(
            valid=len(drift),
            changed_order=switched,
            median_max_move=fmt(median(maxima)),
            max_move=fmt(drift[worst]),
            worst=list(worst),
        )
    return stats


def build():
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
                    data[key] = case(raw, rows[key], v26[key])
            print(panel, len(data), flush=True)
    if len(data) != 94:
        raise ValueError("Changed case count")
    return dict(
        lock=lock["fingerprint"],
        n=len(data),
        trials=sum(map(len, data.values())),
        summary=summarize(data, rows),
        cases=data,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    results = build()
    if args.action == "save":
        save(FILE, results)
    elif results != old.read(FILE):
        raise ValueError("Sensitivity changed")
    print(results["summary"])
