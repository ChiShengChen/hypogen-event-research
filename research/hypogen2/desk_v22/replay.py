"""Offline replay. No individual estimates or observations in published output."""

import json
import sys
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path

from research_app.desk import excess, joint
from research_app.desk.joint_weights import MODELS
from research_app.desk.repricing_weights import WEIGHTS as V16

from ..desk_v9 import evaluate as v9
from ..desk_v18.replay import predict as desk_features
from ..desk_v21 import fit as v20
from . import diagnostics, fit, score


def forecast(x, context, weights):
    # Pass only origin features to either live model. No settlement columns.
    estimate = excess.predict(x, weights)
    price = joint.forecast(joint.inputs(x, context), MODELS["full"], 1.0)["price"]
    return {
        "v20_raw": price - 1,
        "market": estimate["vs_market"],
        "peer": estimate["vs_peers"],
        "no_market_eps": min(
            excess.LIMIT,
            max(-excess.LIMIT, joint.mean(x[1:], weights["market_without_eps"])),
        ),
        "no_peer_eps": estimate["peer_without_eps"],
    }


def settled(r, label, call):
    a, c = label
    market, peer = fit.checked_targets(r, a, c)
    common = {
        "month": r["month"],
        "code": r["code"],
        "sector": c["sector"],
        "v26_raw": r["v26"] / r["spot"] - 1,
        "v20_raw": call["v20_raw"],
        "zero": 0.0,
    }
    return {
        "market": dict(
            common,
            target=market,
            v35=a["alpha"] + a["sectorMove"],
            v22=call["market"],
            without_eps=call["no_market_eps"],
        ),
        "peer": dict(
            common,
            target=peer,
            v35=a["alpha"],
            v22=call["peer"],
            without_eps=call["no_peer_eps"],
        ),
    }


def results(rows):
    return {k: score.summarize([r[k] for r in rows]) for k in ("peer", "market")}


def intersection(folder, archive, labels, contexts, weights):
    inputs = json.loads((folder / "inputs.json").read_bytes())
    calls = {}
    for x in inputs:
        k = x["as_of"][:7], x["code"]
        if k in calls:
            raise ValueError("duplicate Desk input")
        p, _, direct, _ = desk_features(x, V16)
        call = None
        if direct and direct["status"] == "research":
            call = forecast(direct["features"], contexts[k[0]], weights)
        calls[k] = p, call, x["peers"], direct
    observed = json.loads((folder / "outcomes.json").read_bytes())
    counts = Counter()
    rows = []
    cross = []
    for (k, (p, call, peers, direct)), y in zip(calls.items(), observed, strict=True):
        settled_v9 = v9.settle(p, y)
        if settled_v9["price_status"] != "scored":
            counts["excluded_v9"] += 1
            continue
        if call is None:
            raise ValueError("missing estimate")
        cross.append(
            {
                "month": k[0],
                "code": k[1],
                "peers": peers,
                "change": settled_v9["end"] / p["close"] - 1,
                "v22": call["peer"],
                "v20": call["v20_raw"],
                "eps_only": direct["features"][0],
                "without_eps": call["no_peer_eps"],
            }
        )
        if k not in archive:
            counts["no_benchmark"] += 1
        else:
            r = archive[k]
            if not (
                isclose(r["spot"], p["close"])
                and isclose(r["actual"], settled_v9["end"])
            ):
                raise ValueError("mismatched Desk price pair")
            rows.append(settled(r, labels[k], call))
    return {"excluded": dict(counts), **results(rows)}, diagnostics.mutual_pairs(cross)


def main(folder, data, out):
    weights, train = fit.train(data)
    contexts = v20.panel(data)
    archive, labels = fit.panel(data, fit.TEST)
    if len(archive) != 490 or len({m for m, _ in archive}) != 11:
        raise ValueError("incomplete evaluation")
    keys = sorted(archive)
    calls = {
        k: forecast(v20.raw_features(archive[k]), contexts[k[0]], weights) for k in keys
    }
    rows = [settled(archive[k], labels[k], calls[k]) for k in keys]
    files = [
        folder / "inputs.json",
        folder / "outcomes.json",
        data / "market-regimes.json",
        *(
            data / f"{name}-{y}.json"
            for name in ("revisions32", "adaptive36", "adaptive-market")
            for y in range(2022, 2026)
        ),
    ]
    overlap, mutual = intersection(folder, archive, labels, contexts, weights)
    stats = {
        "inputs_sha256": sha256(
            b"".join(sha256(f.read_bytes()).digest() for f in files)
        ).hexdigest(),
        "training": train,
        "test": results(rows),
        "desk_overlap": overlap,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(
        json.dumps(stats, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    (out / "diagnostics.json").write_text(
        json.dumps(
            {
                "earlier": diagnostics.earlier(data),
                "desk_mutual": mutual,
                "factor": diagnostics.decompose(archive, rows),
            },
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
    (out / "excess_weights.py").write_text(fit.module(weights))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
