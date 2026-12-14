"""Replay locked airline forecasts, then score with independently stored financial disclosures."""

import math
from pathlib import Path
from statistics import mean
from collections import defaultdict

from research import airline_generation as gen, identification_audit as paired
from research import joint_settlement as score
from research.statement_evaluation import read, write_csv
from research.counterfactual_run import write_once

ROOT = gen.ROOT
TERMS = ("price", "traffic", "other", "unit_cost", "capacity_cost")
THRESHOLDS = {"tight": (2, 1), "joint": (3, 2), "wide": (4, 3)}
METHODS = (
    "direct",
    "direct_closed",
    "economic_raw",
    "economic",
    "carry",
    "prior",
    "special",
)


def effects(a, b):
    # Split each price x volume interaction equally. Costs carry the opposite sign.
    terms = {
        "price": (b["yield_c"] - a["yield_c"]) * (a["rpm"] + b["rpm"]) / 200,
        "traffic": (b["rpm"] - a["rpm"]) * (a["yield_c"] + b["yield_c"]) / 200,
        "other": b["other"] - a["other"],
        "unit_cost": -(b["casm_c"] - a["casm_c"]) * (a["asm"] + b["asm"]) / 200,
        "capacity_cost": -(b["asm"] - a["asm"]) * (a["casm_c"] + b["casm_c"]) / 200,
    }
    if not math.isclose(sum(terms.values()), b["op"] - a["op"], abs_tol=1e-7):
        raise ValueError("profit bridge does not close")
    return terms


def leaders(terms):
    peak = max(abs(v) for v in terms.values())
    if peak <= 1e-8:
        return []
    return [
        (k, 1 if v > 0 else -1) for k, v in terms.items() if abs(abs(v) - peak) < 1e-8
    ]


def leader_credit(actual, pred):
    truth, choice = leaders(actual), leaders(pred)
    if not choice or not truth:
        return 0.0
    return len(set(truth) & set(choice)) / (len(truth) * len(choice))


def labels(c, o):
    for field in ("issuer", "year"):
        if c[field] != o[field]:
            raise ValueError("mismatched outcome")
    if not (
        c["cutoff"]
        < str(c["year"]) + "-06-30"
        < o["source"]["reported"]
        < str(c["year"]) + "-10-01"
    ):
        raise ValueError("bad outcome date")
    if f'{c["year"]}0630' not in o["source"]["url"]:
        raise ValueError("wrong quarter")
    data = gen.check(o["actual"])
    implied = gen.close(gen.drivers(data))
    ref = gen.anchor(c)
    denom = c["q2_prior"]["total"]
    # Preserve reported operating income, even if rounded differently from revenue less expenses.
    return dict(
        data=data,
        implied=implied,
        base=ref,
        denom=denom,
        realized=effects(ref, implied),
        reported_minus_implied=data["op"] - implied["op"],
    )


def assess(y, path):
    result = {"valid": "invalid" not in path}
    d = y["denom"]
    for k in ("total", "op"):
        value = y["data"][k]
        actual = gen.zone(100 * (value - y["base"][k]) / d)
        if not result["valid"]:
            metrics = dict(
                actual=actual,
                hit=False,
                rps=1.0,
                brier=None if actual == "base" else 1.0,
                abs_pp=None,
            )
        else:
            p = path[k]
            err = 100 * (p["amount"] - value) / d
            metrics = dict(
                actual=actual,
                direction=p["zone"],
                predicted=p["amount"],
                hit=p["zone"] == actual,
                rps=score.score_prob(p["probs"], actual)["rps"],
                brier=(
                    None
                    if actual == "base"
                    else (p["up_if_outside"] - int(actual == "bull")) ** 2
                ),
                q=p["up_if_outside"],
                abs_pp=abs(err),
                err_pp=err,
            )
        result.update({k + "_" + name: v for name, v in metrics.items()})
    result["directions"] = result["total_hit"] and result["op_hit"]
    for name, (a, b) in THRESHOLDS.items():
        result[name] = (
            result["directions"]
            and result["total_abs_pp"] <= a + 1e-10
            and result["op_abs_pp"] <= b + 1e-10
        )
    if not result["valid"]:
        result.update(leader=0, mechanism_joint=0)
        return result, {}
    bridge = effects(y["base"], path["implied"])
    result.update(
        leader=leader_credit(y["realized"], bridge),
        forecast_driver=" ".join(f"{k}{v:+d}" for k, v in leaders(bridge)),
        actual_driver=" ".join(f"{k}{v:+d}" for k, v in leaders(y["realized"])),
        reconciliation_pp=100 * (path["op"]["amount"] - path["implied"]["op"]) / d,
    )
    result["mechanism_joint"] = result["leader"] * result["joint"]
    for k in TERMS:
        delta = 100 * bridge[k] / d
        truth = 100 * y["realized"][k] / d
        result[k + "_abs_pp"] = abs(delta - truth)
        result[k + "_hit"] = gen.zone(delta) == gen.zone(truth)
    return result, bridge


def evaluate(c, o, forecasts):
    y = labels(c, o)
    rows, terms = [], []
    for method in METHODS:
        options = forecasts[method]
        f = options["first"]
        metrics, e = assess(y, f)
        key = dict(issuer=c["issuer"], year=c["year"], method=method)
        if "rival" in options:
            r = options["rival"]
            metrics["rival_joint"] = assess(y, r)[0]["joint"]
            metrics["distinct"] = all("invalid" not in a for a in (f, r)) and any(
                f[k]["zone"] != r[k]["zone"] for k in ("total", "op")
            )
        rows.append(
            key
            | dict(
                actual_R=y["data"]["total"],
                actual_O=y["data"]["op"],
                reference_R=y["base"]["total"],
                reference_O=y["base"]["op"],
                denominator=y["denom"],
            )
            | metrics
        )
        if e:
            for k in TERMS:
                terms.append(
                    key
                    | dict(
                        driver=k,
                        predicted_m=e[k],
                        actual_m=y["realized"][k],
                        rounded_op_residual_m=y["reported_minus_implied"],
                        **{
                            field: metrics[k + "_" + field]
                            for field in ("hit", "abs_pp")
                        },
                    )
                )
    return rows, terms


def compare(rows, a, b, k):
    lookup = {(r["issuer"], r["year"]): r[k] for r in rows if r["method"] == b}
    diffs = defaultdict(list)
    for r in rows:
        if r["method"] != a:
            continue
        y = lookup.pop((r["issuer"], r["year"]))
        x = r[k]
        if (x is None) != (y is None):
            raise ValueError("different support")
        if x is not None:
            diffs[r["issuer"]].append(float(x) - float(y))
    if lookup:
        raise ValueError("missing pairs")
    if not diffs:
        return None
    values = [mean(ds) for ds in diffs.values()]
    return paired.paired(values, "air-" + a + b + k) | dict(
        companies=len(values),
        events=sum(map(len, diffs.values())),
        company_delta={s: mean(v) for s, v in diffs.items()},
        case_delta=mean(x for v in diffs.values() for x in v),
    )


def holm(two):
    keys = sorted(two, key=lambda k: two[k]["two_sided_flip"])
    last = 0
    for i, k in enumerate(keys):
        last = min(1.0, max(last, (len(keys) - i) * two[k]["two_sided_flip"]))
        two[k]["holm"] = last


def summary(rows):
    results = {}
    for name, rs in (
        [("all", rows)]
        + [(str(year), [r for r in rows if r["year"] == year]) for year in gen.YEARS]
        + [
            (
                "exclude_ALK_2025",
                [r for r in rows if (r["issuer"], r["year"]) != ("ALK", 2025)],
            ),
            ("exclude_ALGT", [r for r in rows if r["issuer"] != "ALGT"]),
        ]
    ):
        out = {}
        for m in METHODS:
            cases = [r for r in rs if r["method"] == m]
            values = dict(n=len(cases), invalid=sum(not r["valid"] for r in cases))
            for metric in (
                "total_brier",
                "op_brier",
                "total_abs_pp",
                "op_abs_pp",
                "total_hit",
                "op_hit",
                "directions",
                "tight",
                "joint",
                "wide",
                "total_rps",
                "op_rps",
                "leader",
                "mechanism_joint",
                "rival_joint",
                "distinct",
                *(k + "_" + e for k in TERMS for e in ("hit", "abs_pp")),
            ):
                v = [float(r[metric]) for r in cases if r.get(metric) is not None]
                if metric.endswith("brier"):
                    values[metric + "_n"] = len(v)
                if v:
                    values[metric] = mean(v)
            out[m] = values
        comps = {}
        for a, b in [
            ("economic", "direct"),
            ("economic", "direct_closed"),
            ("direct_closed", "direct"),
            ("economic", "economic_raw"),
            ("economic", "special"),
        ]:
            pair = {
                k: compare(rs, a, b, k)
                for k in ("total_brier", "joint", "op_brier", "directions", "leader")
            }
            comps[a + "-vs-" + b] = pair
        results[name] = dict(methods=out, comparisons=comps)
    primary = results["all"]["comparisons"]["economic-vs-direct"]
    holm({k: primary[k] for k in ("total_brier", "joint")})
    return results


def actuals(year):
    outcomes = read(Path(f"benchmarks/airline_outcomes_{year}.json"))
    if tuple(o["issuer"] for o in outcomes) != gen.ISSUERS or any(
        o["year"] != year for o in outcomes
    ):
        raise ValueError("outcome cohort")
    return outcomes


def main():
    # Verify both archived predictions, prompts, receipts and identities before reading labels.
    runs = {year: gen.run(year, limit=0) for year in gen.YEARS}
    rows, terms = [], []
    for year in gen.YEARS:
        for c, o in zip(gen.inputs(year), actuals(year), strict=True):
            r, b = evaluate(c, o, runs[year][c["issuer"]])
            rows.extend(r)
            terms.extend(b)
    data = summary(rows)
    write_once(ROOT / "results.json", data)
    write_csv(ROOT / "scores.csv", rows)
    write_csv(ROOT / "bridge.csv", terms)
    for group, out in data.items():
        print(
            group,
            "R Brier / O Brier / R-MAE / O-MAE / both directions / joint / leader / strict",
        )
        for arm, r in out["methods"].items():
            print(
                arm,
                *[
                    round(r.get(k, -1), 5)
                    for k in (
                        "total_brier",
                        "op_brier",
                        "total_abs_pp",
                        "op_abs_pp",
                        "directions",
                        "joint",
                        "leader",
                        "mechanism_joint",
                    )
                ],
            )
        if group == "all":
            print(
                {
                    k: (v["delta"], v["two_sided_flip"], v.get("holm"))
                    for k, v in out["comparisons"]["economic-vs-direct"].items()
                }
            )


if __name__ == "__main__":
    main()
