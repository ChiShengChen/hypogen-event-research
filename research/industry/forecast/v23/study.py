"""Replay the locked historical comparison without SEC downloads or model calls."""

import argparse
import random
from collections import Counter
from decimal import Decimal as D
from decimal import localcontext
from statistics import mean

from research_app import active_forecast as v
from research_app import sequential_forecast as seq
from research_app.earnings_baseline import fmt
from research_app.enrichment import digest
from research_app.sec_quarters import Snapshot

from .prepare import HERE, PANELS, read, save

ORDER = ["revenue", "opex", "gross_margin", "tax_rate"]
SWEEP = {"cap1": (1, "0"), "cap2": (2, "0"), "cap3": (3, "0"), "cost01": (4, "0.01"), "cost05": (4, "0.05")}


def fixed(context, order, count):
    event, previous, base, _ = context
    changes = {}
    for driver in order[:count]:
        change, _ = seq.signal(event, previous, driver)
        if change is not None and seq.model(base, changes | {driver: change}) is not None:
            changes[driver] = change
    return dict(eps=fmt(seq.eps(seq.model(base, changes))), queries=count, order=order[:count])


def summary(forecast):
    return dict(
        eps=forecast["rows"]["eps"]["revised"],
        queries=forecast["queries"],
        order=[step["driver"] for step in forecast["steps"]],
    )


def case(raw):
    req = v.Request(strategy="v23", snapshot=raw)
    cutoff = req.snapshot.quarters[-1].published
    context = v.context(v.visible(req, cutoff), cutoff, None)
    original = v.predict(v.Request(snapshot=req.snapshot), cutoff)
    forecast = v.predict(req, cutoff)
    active = summary(forecast)
    n = active["queries"]
    static = [r["driver"] for r in forecast["ranking"]] + ["tax_rate"]
    same = active["order"][:1] + [k for k in ORDER if k not in active["order"][:1]]
    assert sorted(static) == sorted(ORDER)
    models = dict(
        prior=fixed(context, ORDER, 0),
        v22=dict(
            eps=original["rows"]["eps"]["revised"],
            queries=original["queries"],
            order=[original["selected"]] if original["selected"] else [],
        ),
        matched=fixed(context, ORDER, n),
        same_first=fixed(context, same, n),
        static=fixed(context, static, n),
        all=fixed(context, ORDER, 4),
        active=active,
    )
    for name, (budget, cost) in SWEEP.items():
        models[name] = summary(
            v.predict(v.Request(strategy="v23", snapshot=req.snapshot, budget=budget, cost_eps=cost), cutoff)
        )
    assert models["cap1"]["eps"] == models["v22"]["eps"]
    assert models["active"] == fixed(context, active["order"], n)
    return dict(
        as_of=forecast["as_of"],
        input_sha256=digest(raw),
        trace_sha256=digest(forecast),
        target=forecast["target_eps"],
        band=forecast["band_eps"],
        models=models,
        steps=[
            {
                **{k: s[k] for k in ("driver", "before", "after", "applied", "verdict", "value", "stress")},
                "gain_eps": s["ranking"][0]["gain_eps"],
                "support": s["ranking"][0].get("support", len(forecast["history"])),
            }
            for s in forecast["steps"]
        ],
        stop_code=forecast["stop_code"],
        remaining_stress=forecast["remaining_stress"],
        remaining_net_eps={x["driver"]: x["net_eps"] for x in forecast["remaining_ranking"]},
    )


def lock(panel):
    with localcontext() as ctx:
        ctx.prec = 60
        cases = {k: case(raw) for k, raw in read(HERE / panel / "inputs.json")["cases"].items()}
    if panel.endswith("Q1"):
        old = HERE.parent / "v22" / ("later" if panel.startswith("2026") else "") / "locked.json"
        prior = read(old)["cases"]
        assert cases.keys() == prior.keys()
        for k, r in cases.items():
            assert r["models"]["v22"]["eps"] == prior[k]["forecast"]["rows"]["eps"]["revised"]
    return dict(fingerprint=digest(cases), cases=cases)


def paired(differences):
    rng = random.Random(23)
    vals = [float(x) for x in differences]
    draws = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(10000))
    return dict(
        mae_reduction=fmt(mean(differences)),
        ci95=[round(draws[i], 8) for i in (249, 9749)],
        better=sum(x > 0 for x in differences),
        tied=differences.count(0),
        worse=sum(x < 0 for x in differences),
    )


def score(panel, locked):
    actuals = read(HERE / panel / "outcomes.json")
    inputs = read(HERE / panel / "inputs.json")["cases"]
    rows = locked["cases"]
    if not actuals.keys() == inputs.keys() == rows.keys():
        raise ValueError("Unpaired outcomes")
    detail = {}
    for ticker, row in rows.items():
        raw = inputs[ticker]
        req = v.Request(strategy="v23", snapshot=raw)
        pred = v.predict(req, req.snapshot.quarters[-1].published)
        if digest(pred) != row["trace_sha256"]:
            raise ValueError("Forecast trace mismatch")
        book = Snapshot.model_validate({**raw, "quarters": raw["quarters"] + [actuals[ticker]]})
        resolved = v.resolve(pred, book)
        actual = resolved["residuals"]["eps"]["actual"]

        def verdict(x):
            return seq.direction(x, row["target"], D(row["band"]))

        errors = {k: fmt(abs(D(m["eps"]) - D(actual))) for k, m in row["models"].items()}
        hits = {k: verdict(m["eps"]) == verdict(actual) for k, m in row["models"].items()}
        assert hits["active"] == resolved["verdict_hit"]
        detail[ticker] = dict(
            actual=actual, errors=errors, hits=hits, directions=resolved["driver_directions"]
        )
    models = {}
    for k in next(iter(rows.values()))["models"]:
        models[k] = dict(
            mae=fmt(mean(D(r["errors"][k]) for r in detail.values())),
            hits=sum(r["hits"][k] for r in detail.values()),
            queries=sum(r["models"][k]["queries"] for r in rows.values()),
        )
    comparisons = {
        k: paired([D(r["errors"][k]) - D(r["errors"]["active"]) for r in detail.values()])
        for k in ("matched", "v22", "static", "same_first", "prior", "all")
    }
    return dict(
        panel=panel,
        fingerprint=locked["fingerprint"],
        outcomes_sha256=digest(actuals),
        n=len(rows),
        stops=dict(Counter(r["stop_code"] for r in rows.values())),
        followups=sum(len(r["steps"]) > 1 for r in rows.values()),
        changed_order=sum(
            r["models"]["active"]["order"] != r["models"]["static"]["order"] for r in rows.values()
        ),
        failed=sum(not s["applied"] for r in rows.values() for s in r["steps"]),
        models=models,
        vs=comparisons,
        cases=detail,
    )


def study(action):
    for panel in PANELS:
        locked = lock(panel)
        path = HERE / panel / "locked.json"
        if action == "lock":
            if path.exists() and read(path) != locked:
                raise ValueError("Refusing to overwrite an existing forecast")
            save(path, locked)
            print(panel, locked["fingerprint"])
            continue
        if read(path) != locked:
            raise ValueError(f"Changed forecast {panel}")
        result = score(panel, locked)
        dest = HERE / panel / "results.json"
        if action == "score":
            save(dest, result)
        elif read(dest) != result:
            raise ValueError(f"Changed result {panel}")
        print(panel, result["models"]["active"], result["vs"]["matched"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lock", "score", "verify"))
    study(parser.parse_args().action)
