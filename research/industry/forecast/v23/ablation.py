"""Post-hoc checks on all V23 filings. Do not modify the original forecasts or their score."""

import argparse
from decimal import Decimal as D
from decimal import localcontext
from statistics import mean, median

from .study import HERE, ORDER, PANELS, digest, fixed, fmt, paired, read, save, seq, v

DEST = HERE / "ablation.json"


def variants(raw, row):
    req = v.Request(snapshot=raw)
    cutoff = req.snapshot.quarters[-1].published
    ctx = v.context(v.visible(req, cutoff), cutoff, None)
    event, old, base, _ = ctx
    prior = D(row["target"])
    growth = event.revenue / old.revenue - 1
    expense = base.gross - base.operating_income
    predictions = {
        k: (D(m["eps"]), m["queries"])
        for k, m in row["models"].items()
        if k in ("prior", "v22", "active", "cap2", "matched", "same_first", "all")
    }
    for n in (1, 2, 3):
        y = D(fixed(ctx, ORDER, n)["eps"])
        predictions[f"fixed{n}"] = (y, n)
        predictions[f"fixed{n}_half_delta"] = ((prior + y) / 2, n)
    predictions["active_half_delta"] = ((prior + predictions["active"][0]) / 2, predictions["active"][1])
    predictions["net_margin"] = (prior * (1 + growth), 1)
    predictions["eps_difference"] = (prior + event.eps - old.eps, 1)
    for name, beta in [("unchanged", D(0)), ("elastic50", D(".5")), ("elastic100", D(1))]:
        inputs = seq.model(base, {"revenue": growth, "opex": beta * expense * growth})
        predictions[name] = (seq.eps(inputs), 1)
    assert predictions.pop("unchanged") == predictions["fixed1"]
    return predictions


def panel(p):
    data = read(HERE / p / "inputs.json")["cases"]
    locked = read(HERE / p / "locked.json")
    rows = locked["cases"]
    assert digest(rows) == locked["fingerprint"]
    estimates = {t: variants(raw, rows[t]) for t, raw in data.items()}
    outcomes = read(HERE / p / "outcomes.json")
    assert data.keys() == rows.keys() == outcomes.keys()
    skipped = [t for t, r in rows.items() if not r["steps"]]
    models = {}
    errors = {}
    for name in next(iter(estimates.values())):
        err, hits = {}, {}
        for t, r in rows.items():
            actual = D(outcomes[t]["eps"])
            y = estimates[t][name][0]
            err[t] = abs(actual - y)
            hits[t] = seq.direction(y, r["target"], D(r["band"])) == seq.direction(
                actual, r["target"], D(r["band"])
            )
        errors[name] = err
        models[name] = dict(
            mae=fmt(mean(err.values())),
            median_absolute_error=fmt(median(err.values())),
            hits=sum(hits.values()),
            hits_on_skips=sum(hits[t] for t in skipped),
            queries=sum(m[name][1] for m in estimates.values()),
        )
    comparisons = {}
    for name in ("active", "fixed1"):
        diff = [errors[name][t] - errors["elastic50"][t] for t in rows]
        comparisons[name] = dict(
            **paired(diff),
            relative_pct=fmt(100 * sum(diff) / sum(errors[name].values())),
            excluding_two_biggest_gains=fmt(mean(sorted(diff)[:-2])),
        )
    assert models["active"]["mae"] == read(HERE / p / "results.json")["models"]["active"]["mae"]
    return dict(
        v23=locked["fingerprint"],
        n=len(rows),
        skips=skipped,
        models=models,
        elastic50_vs=comparisons,
        forecasts={t: {k: fmt(y) for k, (y, _) in m.items()} for t, m in estimates.items()},
    )


def run():
    with localcontext() as ctx:
        ctx.prec = 60
        return {p: panel(p) for p in PANELS}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("save", "verify"))
    output = run()
    if parser.parse_args().action == "save":
        save(DEST, output)
    elif read(DEST) != output:
        raise ValueError("Ablation changed")
    for k, r in output.items():
        print(k, r["models"]["elastic50"], r["elastic50_vs"]["active"])
