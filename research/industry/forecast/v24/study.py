"""Freeze forecasts using only eligible input snapshots. Recompute before reading the outcomes."""

import argparse
import random
from collections import Counter
from decimal import Decimal as D
from decimal import localcontext
from statistics import mean, median

from research.industry.forecast.v23.study import ORDER, PANELS, digest, fixed, fmt, seq
from research_app.economic_inputs import PeerPool

from .prepare import GROUPS, HERE, OLD, PRIOR, read, save, v

PANELS24 = (*PANELS, "transfer")
VARIANTS = {
    "v24": {},
    "company": {"pool": None},
    "one": {"budget": 1},
    "four": {"budget": 4},
    "cost01": {"cost_eps": D(".01")},
    "cost05": {"cost_eps": D(".05")},
}


def pool_for(ticker):
    return PeerPool(
        industry=GROUPS[ticker],
        peers=[dict(industry=GROUPS[name], snapshot=book) for name, book in PRIOR.items() if name != ticker],
    )


def case(raw):
    ticker = raw["issuer"]
    req = v.Request(strategy="v24", snapshot=raw, pool=pool_for(ticker))
    cutoff = req.snapshot.quarters[-1].published
    context = v.context(v.visible(req, cutoff), cutoff, None)
    current, old, base, _ = context
    models = {}
    for name, strategy in (("v22", "v22"), ("v23", "v23")):
        forecast = v.predict(v.Request(snapshot=raw, strategy=strategy), cutoff)
        models[name] = dict(eps=forecast["rows"]["eps"]["revised"], queries=forecast["queries"])
    for n in (1, 2):
        prediction = fixed(context, ORDER, n)
        models[f"fixed{n}"] = dict(eps=prediction["eps"], queries=n)
    growth = current.revenue / old.revenue - 1
    models["elastic50"] = dict(
        eps=fmt(
            seq.eps(seq.model(base, {"revenue": growth, "opex": D(".5") * growth * v.observe(base, "opex")}))
        ),
        queries=1,
    )
    for name, kw in VARIANTS.items():
        forecast = v.predict(req.model_copy(update=kw), cutoff)
        models[name] = dict(
            eps=forecast["rows"]["eps"]["revised"],
            queries=forecast["queries"],
            order=list(forecast["observed"]),
            verdict=forecast["verdict"],
            interval=forecast["interval"],
            stop=forecast["stop_code"],
        )
        if name == "v24":
            active = forecast
    return dict(
        cutoff=cutoff.isoformat(),
        snapshot=digest(raw),
        trace=digest(active),
        target=active["target_eps"],
        band=active["band_eps"],
        levels=active["elasticity"]["levels"],
        beta=active["elasticity"]["beta"],
        steps=[
            dict(
                driver=s["driver"],
                before=s["before"],
                after=s["after"],
                applied=s["applied"],
                expected_gain=s["ranking"][0]["gain_eps"],
                verdict=s["verdict"],
            )
            for s in active["steps"]
        ],
        models=models,
    )


def lock(panel):
    path = (HERE if panel == "transfer" else OLD) / panel
    inputs = read(path / "inputs.json")["cases"]
    with localcontext() as ctx:
        ctx.prec = 60
        cases = {t: case(raw) for t, raw in inputs.items()}
    if panel != "transfer":
        archive = read(OLD / panel / "locked.json")["cases"]
        for t, row in cases.items():
            assert row["models"]["v23"]["eps"] == archive[t]["models"]["active"]["eps"]
    return dict(fingerprint=digest(cases), cases=cases)


def paired(diff):
    rng = random.Random(24)
    vals = list(map(float, diff))
    means = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(10000))
    return dict(
        improvement=fmt(mean(diff)),
        ci95=[round(means[i], 8) for i in (249, 9749)],
        better=sum(x > 0 for x in diff),
        same=diff.count(0),
        worse=sum(x < 0 for x in diff),
    )


def score(panel, frozen):
    rows = frozen["cases"]
    actual = read((HERE if panel == "transfer" else OLD) / panel / "outcomes.json")
    if rows.keys() != actual.keys():
        raise ValueError("Cohort mismatch")
    detail = {}
    for t, r in rows.items():
        y = D(actual[t]["eps"])

        def direction(x):
            return seq.direction(x, r["target"], D(r["band"]))

        item = {}
        for name, p in r["models"].items():
            eps = D(p["eps"])
            decision = p.get("verdict", direction(eps))
            bounds = p.get("interval")
            item[name] = dict(
                error=fmt(abs(y - eps)),
                point_hit=direction(eps) == direction(y),
                hit=None if decision == "defer" else decision == direction(y),
                covered=D(bounds["low"]) <= y <= D(bounds["high"]) if bounds else None,
            )
        detail[t] = dict(actual=fmt(y), decision=direction(y), models=item)
    stats = {}
    for name in next(iter(rows.values()))["models"]:
        results = {t: r["models"][name] for t, r in detail.items()}
        attempted = [t for t, item in results.items() if item["hit"] is not None]
        errors = [D(item["error"]) for item in results.values()]
        stats[name] = dict(
            mae=fmt(mean(errors)),
            median_error=fmt(median(errors)),
            queries=sum(r["models"][name]["queries"] for r in rows.values()),
            point_hits=sum(item["point_hit"] for item in results.values()),
            decided=len(attempted),
            hits=sum(results[t]["hit"] for t in attempted),
            fixed50_on_decided=sum(detail[t]["models"]["elastic50"]["hit"] for t in attempted),
            intervals=sum(item["covered"] is not None for item in results.values()),
            covered=sum(item["covered"] is True for item in results.values()),
        )
    vs = {
        name: paired(
            [D(r["models"][name]["error"]) - D(r["models"]["v24"]["error"]) for r in detail.values()]
        )
        for name in ("elastic50", "v23", "company", "one", "fixed2")
    }
    return dict(
        panel=panel,
        n=len(rows),
        lock=frozen["fingerprint"],
        outcomes=digest(actual),
        stops=dict(Counter(r["models"]["v24"]["stop"] for r in rows.values())),
        actions=dict(Counter(s["driver"] for r in rows.values() for s in r["steps"])),
        failed=sum(not s["applied"] for r in rows.values() for s in r["steps"]),
        models=stats,
        vs=vs,
        cases=detail,
    )


def run(action, panels):
    for panel in panels:
        frozen = lock(panel)
        path = HERE / panel / "locked.json"
        if action == "lock":
            if path.exists() and read(path) != frozen:
                raise ValueError(f"Refusing to replace {panel} forecast lock")
            save(path, frozen)
            print(panel, frozen["fingerprint"], flush=True)
            continue
        if frozen != read(path):
            raise ValueError(f"Changed forecasts on {panel}")
        result = score(panel, frozen)
        dest = path.with_name("results.json")
        if action == "score":
            save(dest, result)
        elif result != read(dest):
            raise ValueError(f"Changed results on {panel}")
        print(panel, result["models"]["v24"], result["vs"]["elastic50"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["lock", "score", "verify"])
    p.add_argument("--panel", choices=PANELS24)
    args = p.parse_args()
    run(args.action, [args.panel] if args.panel else PANELS24)
