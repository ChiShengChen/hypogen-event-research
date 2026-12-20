"""Private inputs stay local. Rebuild aggregate comparisons and runtime weights."""

import json
import sys
from collections import Counter
from hashlib import sha256
from math import log
from pathlib import Path
from statistics import fmean, median

from research_app.desk import repricing

from ..desk_v9 import evaluate as v9
from ..desk_v12.replay import interval
from ..desk_v15.replay import call
from . import events, fit


def predict(x, weights):
    p, gap, _ = call(x, [])
    if "projection" not in p:
        return p, None, None, None
    a, b = repricing.predict(p["projection"], p["market"], x["history_pe"], weights)
    return p, gap["direction"], a, b


def summarize(rows, ci=False):
    stats = {"n": len(rows), "issuers": len({r["code"] for r in rows})}
    for arm in (
        "v15",
        "up",
        "flat",
        "v9",
        "v16",
        "v17",
        "eps_only",
        "pe_only",
        "raw_eps_dynamic",
    ):
        called = [r for r in rows if r["sides"].get(arm)]
        errors = [
            abs(r["prices"][arm] - r["end"]) / r["close"]
            for r in rows
            if arm in r["prices"]
        ]
        m = {
            "calls": len(called),
            "hits": sum(r["sides"][arm] == r["actual"] for r in called),
            "up": sum(r["sides"][arm] == 1 for r in called),
            "priced": len(errors),
            "normalized_mae": fmean(errors) if errors else None,
        }
        if ci and arm in ("v16", "v17"):
            for base in ("up", "v15"):
                pairs = [
                    (
                        r["code"],
                        int(r["sides"][arm] == r["actual"])
                        - int(r["sides"][base] == r["actual"]),
                    )
                    for r in called
                    if r["sides"][base]
                ]
                m[f"hit_delta_{base}"] = {
                    "n": len(pairs),
                    "ci95": interval(pairs),
                    "delta": fmean(y for _, y in pairs) if pairs else None,
                }
            m["error_delta_flat_ci95"] = interval(
                (
                    r["code"],
                    (abs(r["prices"][arm] - r["end"]) - abs(r["close"] - r["end"]))
                    / r["close"],
                )
                for r in rows
                if arm in r["prices"]
            )
        stats[arm] = m
    return stats


def prices(folder, weights):
    inputs = json.loads((folder / "inputs.json").read_bytes())
    if len({r["id"] for r in inputs}) != len(inputs):
        raise ValueError("duplicate origin")
    calls = [predict(x, weights) for x in inputs]
    outcomes = json.loads((folder / "outcomes.json").read_bytes())
    rows = []
    pe_errors = []
    skipped = Counter()
    coverage = Counter()
    for (p, old, a, b), y in zip(calls, outcomes, strict=True):
        scored = v9.settle(p, y)
        if scored["price_status"] != "scored":
            skipped[scored["price_status"]] += 1
            continue
        end, start = scored["end"], p["close"]
        market = p["market"]
        est = {"flat": start, "v9": market["prices"]["both"]}
        coverage[a["status"]] += 1
        if a["status"] == "research":
            est.update(
                v16=a["price"],
                v17=b["price"],
                eps_only=b["eps_only"],
                pe_only=b["pe_only"],
                raw_eps_dynamic=b["raw_eps_dynamic"],
            )
            if scored["eps_status"] == "scored" and scored["actual_eps"] > 0:
                realized = end / scored["actual_eps"]
                pe_errors.append(
                    (
                        p["code"],
                        {
                            key: abs(log(pe / realized))
                            for key, pe in {
                                "spot": market["spot"],
                                "combined": market["combined"],
                                "prior": a["prior_pe"],
                                "dynamic": b["dynamic_pe"],
                            }.items()
                        },
                    )
                )
        sides = {k: v9.direction(v, start) for k, v in est.items()}
        sides.update(v15=old, up=1)
        rows.append(
            {
                "code": p["code"],
                "period": p["period"],
                "actual": v9.direction(end, start),
                "close": start,
                "end": end,
                "prices": est,
                "sides": sides,
            }
        )
    pe = {"n": len(pe_errors)}
    if pe_errors:
        for k in pe_errors[0][1]:
            values = [v[k] for c, v in pe_errors]
            pe[k] = {"mean": fmean(values), "median": median(values)}
        for base in ("spot", "combined", "prior"):
            pe[f"dynamic_minus_{base}_ci95"] = interval(
                (c, v["dynamic"] - v[base]) for c, v in pe_errors
            )
    result = {
        "origins": len(inputs),
        "excluded": dict(skipped),
        "coverage": dict(coverage),
        "absolute_log_pe": pe,
    }
    for name, subset in (
        ("all", rows),
        ("matched", [r for r in rows if r["sides"]["v15"]]),
    ):
        result[name] = summarize(subset, True)
        # Added after the primary replay to diagnose offsetting EPS and P/E changes.
        paired = [r for r in subset if "v17" in r["prices"]]
        opposite = [
            r for r in paired if r["sides"]["eps_only"] * r["sides"]["pe_only"] == -1
        ]
        result[name]["exploratory_offset"] = {
            "paired": len(paired),
            "opposite": len(opposite),
            "median_absolute_change": {
                key: median(abs(r["prices"][key] / r["close"] - 1) for r in paired)
                for key in ("eps_only", "pe_only", "v17")
            }
            if paired
            else {},
            "switched_from_eps_only": sum(
                r["sides"]["eps_only"] != r["sides"]["v17"] for r in paired
            ),
            "corrected": sum(
                r["sides"]["eps_only"] != r["actual"] == r["sides"]["v17"]
                for r in paired
            ),
            "lost": sum(
                r["sides"]["eps_only"] == r["actual"] != r["sides"]["v17"]
                for r in paired
            ),
        }
        result[name]["periods"] = {
            q: summarize([r for r in subset if r["period"] == q])
            for q in sorted({r["period"] for r in subset})
        }
    return result


def main(folder, data, out):
    weights, training = fit.train(data)
    summary = {
        "training": training,
        "price": prices(folder, weights),
        "reaction": events.replay(data),
    }
    sources = [
        folder / "inputs.json",
        folder / "outcomes.json",
        *(
            data / f"{f}.json"
            for f in (
                "revisions32-2022",
                "revisions32-2023",
                "events",
                "hypogen-analyst",
                "hypogen-analyst-results",
                "price-TAIEX",
            )
        ),
    ]
    codes = sorted(
        {
            e["id"]
            for e in events.load(data / "events.json")["events"]
            if e["kind"] == "財報"
        }
    )
    sources.extend(data / f"price-{c}.json" for c in codes)
    summary["inputs_sha256"] = sha256(
        b"".join(sha256(p.read_bytes()).digest() for p in sources)
    ).hexdigest()
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    (out / "repricing_weights.py").write_text(fit.module(weights))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
