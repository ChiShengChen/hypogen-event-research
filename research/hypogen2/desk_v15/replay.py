"""Aggregate-only replays of the continuation policy and expectation gaps."""

import json
import sys
from datetime import date
from hashlib import sha256
from math import fsum
from pathlib import Path

from research_app.desk import expectation

from ..desk_v9 import evaluate as v9
from ..desk_v12 import replay as prior
from . import stopping


def match(records, code, snapshot):
    end = date.fromisoformat(snapshot)
    eligible = [
        r
        for r in records
        if r["code"] == code
        and r["fy"] == end.year
        and r["n"] >= 3
        and 1 <= (end - date.fromisoformat(r["at"][:10])).days <= 60
    ]
    return max(eligible, key=lambda x: (x["at"], int(x["id"])), default=None)


def call(row, records):
    if row["snapshot"] > row["as_of"] or row["code"] + "-" + row["period"] != row["id"]:
        raise ValueError("inconsistent origin")
    p = v9.predict(row)
    if "projection" not in p:
        return p, None, None
    rolling = expectation.implied(p["projection"], p["market"])
    quote = match(records, row["code"], row["snapshot"])
    fy = expectation.fiscal(
        row["past"],
        p["projection"],
        int(row["period"][-1]),
        quote["eps"] if quote else None,
    )
    return p, rolling, fy


def summarize(pairs):
    cited = [r for r in pairs if r["side"] is not None]
    eps = [r for r in cited if r["realized"] is not None]
    return {
        "n": len(pairs),
        "calls": len(cited),
        "above": sum(r["side"] == 1 for r in cited),
        "price_correct": sum(r["side"] == r["price"] for r in cited),
        "always_up_correct": sum(r["price"] == 1 for r in cited),
        "eps_scored": len(eps),
        "eps_always_above": sum(r["realized"] == 1 for r in eps),
        "eps_correct": sum(r["realized"] == r["side"] for r in eps),
    }


def prices(folder, records):
    inputs = json.loads((folder / "inputs.json").read_bytes())
    if len({i["id"] for i in inputs}) != len(inputs):
        raise ValueError("duplicate origins")
    predictions = [call(row, records) for row in inputs]
    outcomes = json.loads((folder / "outcomes.json").read_bytes())
    pairs = []
    annual = []
    for (p, gap, fy), y in zip(predictions, outcomes, strict=True):
        scored = v9.settle(p, y)
        if scored["price_status"] == "scored":
            actual = None
            if scored["eps_status"] == "scored" and gap["direction"] is not None:
                actual = v9.direction(
                    scored["actual_eps"], (gap["low"] + gap["high"]) / 2
                )
            pairs.append(
                {
                    "code": p["code"],
                    "period": p["period"],
                    "side": gap["direction"],
                    "price": v9.direction(scored["end"], p["close"]),
                    "realized": actual,
                }
            )
        if fy and fy["consensus_eps"] is not None and not y["action"]:
            future = y["actual"][: 5 - int(p["period"][-1])]
            if None not in future:
                target = fsum(future) + fy["reported_eps"]
                annual.append(
                    (
                        p["code"],
                        abs(target - fy["model_eps"]),
                        abs(target - fy["consensus_eps"]),
                    )
                )
    return {
        "pooled": summarize(pairs),
        "price_hit_delta_vs_up_ci95": prior.interval(
            (r["code"], int(r["side"] == r["price"]) - int(r["price"] == 1))
            for r in pairs
            if r["side"] is not None
        ),
        "eps_hit_delta_vs_above_ci95": prior.interval(
            (r["code"], int(r["side"] == r["realized"]) - int(r["realized"] == 1))
            for r in pairs
            if r["side"] is not None and r["realized"] is not None
        ),
        "by_period": {
            k: summarize([x for x in pairs if x["period"] == k])
            for k in sorted({x["period"] for x in pairs})
        },
        "annual": {
            "n": len(annual),
            "companies": len({x[0] for x in annual}),
            "model_mae": prior.mean(x[1] for x in annual),
            "consensus_mae": prior.mean(x[2] for x in annual),
            "model_better": sum(x[1] < x[2] for x in annual),
            "difference_ci95": prior.interval((c, m - a) for c, m, a in annual),
        },
    }


def write(derived, market, quotes, output):
    rows = json.loads(derived.read_bytes())
    results, gate = stopping.run(rows)
    prices_result = prices(market, json.loads(quotes.read_bytes()) if quotes else [])
    out = {
        "protocol": sha256(
            Path(__file__).with_name("PROTOCOL.md").read_bytes()
        ).hexdigest(),
        "stopping": results,
        "expectations": prices_result,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "summary.json").write_text(
        json.dumps(out, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    )
    (output / "continuation.py").write_text(
        '"""D 2025 continuation calibration for a proposal fit through 2024."""\n\nGATE = '
        + json.dumps(gate, allow_nan=False, indent=4).replace("null", "None")
        + "\n"
    )


if __name__ == "__main__":
    derived, market, quotes, output = sys.argv[1:]
    write(
        Path(derived),
        Path(market),
        Path(quotes) if quotes != "-" else None,
        Path(output),
    )
