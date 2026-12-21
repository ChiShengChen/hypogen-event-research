"""Supplementary paired diagnostics. No fitting or model calls."""

import json
from random import Random
from statistics import mean
from math import isclose
from .trial import read
from .drivers import reconcile
from research.news_v16.score import loss


def paired(rows, fn):
    issuers = sorted({r["symbol"] for r in rows})
    a = [mean(fn(r) for r in rows if r["symbol"] == t) for t in issuers]
    rng = Random(1818)
    samples = sorted(sum(rng.choices(a, k=len(a))) / len(a) for _ in range(10000))
    return dict(
        delta=mean(a),
        ci=[samples[249], samples[9749]],
        issuers=sum(v > 1e-9 for v in a),
    )


def verify(rows):
    for r in rows:
        atoms = r["atoms"]
        if not isclose(sum(p for p, *_ in atoms), 1):
            raise ValueError("mass")
        if not isclose(
            loss([(p, y) for p, y, c, i in atoms], r["y"]), r["scores"]["v18"]
        ):
            raise ValueError("loss")
        if r["past"] != sum(z["published"] < r["cut"] for z in rows):
            raise ValueError("feedback")
        if any(z["published"] <= r["cut"] for z in rows if z["i"] == r["i"]):
            raise ValueError("batch timing")
        for j in ("cost", "margin", "inventory", "turn", "build", "expand", "clear"):
            x = r["metrics"]
            if x["v18_" + j] > (x["prior_" + j] + x["ai_" + j]) / 2 + 1e-8:
                raise ValueError("mixture convexity")
    drivers = reconcile(rows)
    return dict(
        price_volume=drivers,
        checks={
            "energy_pairing": paired(
                rows, lambda r: r["metrics"]["independent"] - r["metrics"]["energy"]
            ),
            "revenue_pairing": paired(
                rows, lambda r: r["metrics"]["independent_sales"] - r["scores"]["v18"]
            ),
            "tail_interval": paired(
                rows,
                lambda r: r["intervals"]["no_tail"]["score"]
                - r["intervals"]["v18"]["score"],
            ),
            "inventory_gain": paired(
                rows,
                lambda r: r["metrics"]["prior_inventory"]
                - r["metrics"]["v18_inventory"],
            ),
            "margin_gain": paired(
                rows,
                lambda r: r["metrics"]["prior_margin"] - r["metrics"]["v18_margin"],
            ),
            "cost_gain": paired(
                rows, lambda r: r["metrics"]["prior_cost"] - r["metrics"]["v18_cost"]
            ),
            "increment_fixed": paired(
                rows, lambda r: r["scores"]["stat"] - r["scores"]["fixed"]
            ),
        },
    )


if __name__ == "__main__":
    print(json.dumps(verify(read("results.json")["rows"]), indent=2, allow_nan=False))
