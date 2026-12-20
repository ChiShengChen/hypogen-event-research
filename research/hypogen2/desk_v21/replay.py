"""Offline replay. Generate calls before joining test outcomes. Emit aggregates only."""

import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

from research_app.desk import joint
from research_app.desk.repricing_weights import WEIGHTS

from ..desk_v9 import evaluate as v9
from ..desk_v12.replay import interval, mean
from ..desk_v18.replay import predict as original
from . import fit


def make_call(p, direct, context, models, without, market, **controls):
    state, est, gate = joint.review(context, direct, p["close"], models)
    arms = {}
    sides = dict(
        v19=state["direction"],
        v20=est["direction"],
        v21=gate["direction"],
        up=1,
        down=-1,
        **controls,
    )
    if est["status"] == "research":
        if context.month != p["as_of"][:7]:
            raise ValueError("wrong origin month")
        x = joint.inputs(direct["features"], context)
        arms = {
            "v20": est,
            "no_market": joint.forecast(x[:3], without, p["close"]),
            "independent": joint.forecast(
                x, models["full"], p["close"], independent=True
            ),
            "market_only": joint.forecast(x[3:], market, p["close"]),
        }
        sides.update({k: v["direction"] for k, v in arms.items()})
    return {
        "code": p["code"],
        "period": p["period"],
        "state": state.get("state", "missing"),
        "sides": sides,
        "models": arms,
        "gate": gate,
        "start": p["close"],
    }


def predict(row, contexts, *fits):
    p, old, a, b = original(row, WEIGHTS)
    if a is None:
        return p, None
    return p, make_call(
        p, a, contexts.get(row["as_of"][:7]), *fits, v15=old, v17=b.get("direction")
    )


def external_call(row, context, *fits):
    # Post-hoc transfer check on other months. No revised EPS or ending prices.
    month = row["month"]
    p = {"code": row["code"], "period": month, "close": row["spot"], "as_of": month}
    direct = {
        "status": "research",
        "features": fit.raw_features(row),
        "due": f"{int(month[:4]) + 1}{month[4:]}",
    }
    return make_call(
        p, direct, context, *fits, v26=v9.direction(row["v26"], row["spot"])
    )


def accuracy(rows, arm):
    subset = [r for r in rows if r["sides"].get(arm)]
    n = len(subset)
    return {
        "calls": n,
        "abstain": len(rows) - n,
        "up": sum(r["sides"][arm] == 1 for r in subset),
        "hits": sum(r["sides"][arm] == r["actual"] for r in subset),
        "coverage": n / len(rows) if rows else None,
        "accuracy": mean(r["sides"][arm] == r["actual"] for r in subset),
    }


def contrast(rows, arm, base):
    pairs = [
        (
            r["code"],
            int(r["sides"][arm] == r["actual"]) - int(r["sides"][base] == r["actual"]),
        )
        for r in rows
        if r["sides"].get(arm) and r["sides"].get(base)
    ]
    return {
        "n": len(pairs),
        "delta": mean(v for _, v in pairs),
        "ci95": interval(pairs),
    }


def brier(r, key):
    return (r["models"][key]["p_up"] - (r["actual"] == 1)) ** 2


def distribution(rows, arm):
    obs = [r for r in rows if arm in r["models"]]
    intervals = [(r["models"][arm]["interval80"], r["end"], r["start"]) for r in obs]
    bins = []
    for i in range(10):
        group = [r for r in obs if min(9, int(r["models"][arm]["p_up"] * 10)) == i]
        if group:
            bins.append(
                {
                    "lower": i / 10,
                    "n": len(group),
                    "predicted": mean(r["models"][arm]["p_up"] for r in group),
                    "observed": mean(r["actual"] == 1 for r in group),
                }
            )
    return {
        "n": len(obs),
        "brier": mean(brier(r, arm) for r in obs),
        "normalized_mae": mean(
            abs(r["models"][arm]["price"] - r["end"]) / r["start"] for r in obs
        ),
        "coverage80": mean(lo <= y <= hi for (lo, hi), y, _ in intervals),
        "relative_width": mean((hi - lo) / s for (lo, hi), _, s in intervals),
        "bins": bins,
    }


def sweep(rows):
    result = {}
    for cut in (0.50, 0.55, 0.60, 0.65, 0.70):
        subset = [
            r
            for r in rows
            if r["state"] != "stress"
            and r["gate"].get("stable")
            and r["gate"]["confidence"] >= cut
        ]
        result[f"{cut:.2f}"] = {
            "n": len(subset),
            "coverage": len(subset) / len(rows) if rows else None,
            "hits": sum(r["actual"] == r["sides"]["v20"] for r in subset),
            "up": sum(r["sides"]["v20"] == 1 for r in subset),
            "up_correct": sum(r["actual"] == 1 for r in subset),
            "down_correct": sum(r["actual"] == -1 for r in subset),
            "accuracy": mean(r["actual"] == r["sides"]["v20"] for r in subset),
        }
    return result


def summarize(rows, external=False):
    chosen = [r for r in rows if r["sides"]["v21"]]
    controls = ("v26",) if external else ("v15", "v17")
    methods = (
        *controls,
        "v19",
        "v20",
        "v21",
        "up",
        "down",
        "no_market",
        "independent",
        "market_only",
    )
    result = {
        "n": len(rows),
        "issuers": len({r["code"] for r in rows}),
        "selected_issuers": len({r["code"] for r in chosen}),
        "reasons": dict(Counter(r["gate"]["status"] for r in rows)),
        "methods": {k: accuracy(rows, k) for k in methods},
        "on_selected": {
            k: accuracy(chosen, k) for k in (*controls, "up", "down", "market_only")
        },
        "flat_mae": mean(abs(r["end"] / r["start"] - 1) for r in rows),
    }
    result["uncertainty"] = {
        k: distribution(rows, k)
        for k in ("v20", "no_market", "independent", "market_only")
    }
    result["thresholds"] = sweep(rows)
    result["contrasts"] = {
        a + "_minus_" + b: contrast(rows, a, b)
        for a in ("v20", "v21")
        for b in (controls[0], "up", "down", "no_market", "market_only")
    }
    result["brier_delta_ci95"] = {
        key: interval(
            (r["code"], brier(r, "v20") - brier(r, key))
            for r in rows
            if key in r["models"]
        )
        for key in ("independent", "no_market")
    }
    for field in ("period", "state"):
        groups = {}
        for k in sorted({r[field] for r in rows}):
            part = [r for r in rows if r[field] == k]
            groups[k] = dict(
                n=len(part),
                **{
                    a: accuracy(part, a)
                    for a in (
                        *controls,
                        "v19",
                        "v20",
                        "v21",
                        "up",
                        "down",
                        "market_only",
                    )
                },
            )
        result[field] = groups
    return result


def main(folder, data, out):
    contexts = fit.panel(data)
    *fits, training = fit.train(data, contexts)
    inputs = json.loads((folder / "inputs.json").read_bytes())
    if len(inputs) != len({r["id"] for r in inputs}):
        raise ValueError("duplicate test origin")
    calls = [predict(x, contexts, *fits) for x in inputs]
    months = {x["as_of"][:7] for x in inputs}
    others = [
        r
        for r in fit.archive(data, (2024, 2025))
        if "2024-06" <= r["month"] <= "2025-11" and r["month"] not in months
    ]
    extra = [external_call(r, contexts[r["month"]], *fits) for r in others]
    outcomes = json.loads((folder / "outcomes.json").read_bytes())
    rows = []
    excluded = Counter()
    for (p, r), y in zip(calls, outcomes, strict=True):
        scored = v9.settle(p, y)
        if scored["price_status"] != "scored":
            excluded[scored["price_status"]] += 1
            continue
        rows.append(
            dict(r, end=scored["end"], actual=v9.direction(scored["end"], p["close"]))
        )
    for r, y in zip(extra, others, strict=True):
        r.update(end=y["actual"], actual=v9.direction(y["actual"], r["start"]))
    sources = [
        folder / "inputs.json",
        folder / "outcomes.json",
        data / "market-regimes.json",
        *(data / f"revisions32-{y}.json" for y in range(2022, 2026)),
    ]
    ve, cov, vp = fits[0]["full"]["cov"]
    summary = {
        "training": training,
        "origins": len(inputs),
        "excluded": dict(excluded),
        "positive_residual_correlation": cov / (ve * vp) ** 0.5,
        "inputs_sha256": sha256(
            b"".join(sha256(p.read_bytes()).digest() for p in sources)
        ).hexdigest(),
        "all": summarize(rows),
        "matched": summarize([r for r in rows if r["sides"]["v15"]]),
    }
    out.mkdir(exist_ok=True, parents=True)
    (out / "summary.json").write_text(
        json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    diagnostics = {
        "other_months": summarize(extra, True),
        "previously_uncalled": summarize([r for r in rows if not r["sides"]["v15"]]),
    }
    (out / "diagnostics.json").write_text(
        json.dumps(diagnostics, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    (out / "joint_weights.py").write_text(fit.module(fits[0]))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
