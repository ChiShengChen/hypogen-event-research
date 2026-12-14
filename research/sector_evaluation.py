"""Reconstruct every response without inference and settle against later filings."""

from collections import defaultdict
from statistics import mean
import math
from scipy.special import expit, log_ndtr, ndtr
from research import sector_forecast as g, sector_local
from research.sector_sets import KINDS, INSTR, solve, panel, freeze, DIR
from research.sector_binary import masks
from research.identification_audit import paired
from research.statement_evaluation import write_csv
from research.counterfactual_run import write_once

GPT = tuple(g.MODELS)
GPT_ARMS = ("direct", "direct_recalc", "economic_raw", "economic")
SIMPLE = ("prior", "anchor", "half")
SIGMA = 5
BASE = float(2 * ndtr(1 / SIGMA) - 1)


def up(m):
    return float(expit(log_ndtr((m - 1) / SIGMA) - log_ndtr((-m - 1) / SIGMA)))


def zone(m):
    return 1 if m > 1 + 1e-10 else -1 if m < -1 - 1e-10 else 0


def driver(v, a):
    # Use the implied residual when the submitted O and components disagree.
    dr = v["R"] - a["R"]
    dc = a["C"] - v["C"]
    contributions = {"R": dr, "C": dc, "E": v["O"] - a["O"] - dr - dc}
    largest = max(abs(x) for x in contributions.values())
    if largest < 1e-7:
        return "none"
    return ",".join(
        k + ("+" if x > 0 else "-")
        for k, x in contributions.items()
        if abs(abs(x) - largest) < 1e-7
    )


def score(q, ticker, x, y, model, arm, v):
    a = x["anchor"]
    d = x["prior"]["R"]
    valid = (
        all(
            isinstance(v.get(k), (float, int)) and math.isfinite(v[k]) for k in g.FIELDS
        )
        and v["R"] > 0
        and v["C"] >= 0
    )
    r = dict(
        q=q,
        ticker=ticker,
        sector=x["sector"],
        model=model,
        arm=arm,
        valid=int(valid),
        denom=d,
        actual_driver=driver(y, a),
        pred_driver=driver(v, a) if valid else None,
    )
    r["leader"] = int(r["actual_driver"] == r["pred_driver"])
    for k in g.FIELDS:
        r["actual_" + k], r["anchor_" + k], r["pred_" + k] = y[k], a[k], v.get(k)
    r["identity_gap"] = v["O"] - v["R"] + v["C"] + v["E"] if valid else None
    for k in ("R", "O"):
        obs = zone((y[k] - a[k]) * 100 / d)
        m = (v[k] - a[k]) * 100 / d if valid else 0
        p = up(m)
        r[k + "_side"] = obs
        r[k + "_direction"] = zone(m) if valid else None
        r[k + "_up_outside"] = p if valid else None
        r[k + "_p_up"] = (1 - BASE) * p if valid else None
        r[k + "_p_flat"] = BASE if valid else None
        r[k + "_p_down"] = (1 - BASE) * (1 - p) if valid else None
        r[k + "_brier"] = (
            None if obs == 0 else (p - int(obs == 1)) ** 2 if valid else 1.0
        )
        r[k + "_error"] = abs(v[k] - y[k]) * 100 / d if valid else 100.0
    r["loss"] = (r["R_error"] + r["O_error"]) / 2
    r["directions"] = int(all(r[k + "_side"] == r[k + "_direction"] for k in "RO"))
    r["joint"] = int(
        r["directions"] and r["R_error"] <= 3 + 1e-10 and r["O_error"] <= 2 + 1e-10
    )
    r["joint_driver"] = r["joint"] * r["leader"]
    return r


def forecast_rows(q):
    raw = g.freeze(q)
    small = sector_local.numerical(q)
    data = g.cases(q)
    rows = []
    previous = g.source(2025, q - 1)
    for ref, filing in zip(previous, g.source(2025, q), strict=True):
        assert ref["filed"] < filing["period"] < filing["filed"]
        ticker = filing["ticker"]
        x, y = data[ticker], g.full(filing["values"])

        def add(model, arm, v):
            rows.append(score(q, ticker, x, y, model, arm, v))

        for model in GPT:
            for mode in ("direct", "economic"):
                v = raw[f"{model}-{ticker}-{mode}"]
                add(model, "direct" if mode == "direct" else "economic_raw", v)
                coherent = dict(v, O=v["R"] - v["C"] - v["E"])
                add(
                    model, "direct_recalc" if mode == "direct" else "economic", coherent
                )
        for arm in SIMPLE[:2]:
            add("rule", arm, x[arm])
        add("rule", "half", {k: (x["prior"][k] + x["anchor"][k]) / 2 for k in g.FIELDS})
        add("Qwen", "grid", small[ticker])
    return rows


def groups(rows, *keys):
    d = defaultdict(list)
    for row in rows:
        d[tuple(row[k] for k in keys)].append(row)
    return d


def stats(rows):
    r = dict(
        n=len(rows),
        events=len(groups(rows, "q", "ticker")),
        invalid=sum(1 - x["valid"] for x in rows),
        identity_errors=sum(x["valid"] and abs(x["identity_gap"]) > 0.01 for x in rows),
    )
    for k in [
        "loss",
        "R_error",
        "O_error",
        "directions",
        "joint",
        "leader",
        "joint_driver",
    ]:
        r[k] = mean(x[k] for x in rows)
    for k in "RO":
        for t, label in [(1, "up"), (-1, "down")]:
            side = [x for x in rows if x[k + "_side"] == t]
            r[k + "_" + label + "_events"] = len(groups(side, "q", "ticker"))
            r[k + "_" + label + "_brier"] = (
                mean(x[k + "_brier"] for x in side) if side else None
            )
            r[k + "_" + label + "_recall"] = (
                mean(x[k + "_direction"] == t for x in side) if side else None
            )
        vals = [r[k + "_" + label + "_brier"] for label in ["up", "down"]]
        r[k + "_balanced"] = mean(vals) if None not in vals else None
    return r


def difference(rows, metric, after, before):
    def avg(arm):
        return mean(x[metric] for x in rows if x["arm"] == arm)

    return avg(after) - avg(before)


def summarize(rows):
    summary = []
    for axis in ["all", "sector", "q"]:
        for (subset,), part in groups([dict(x, all="all") for x in rows], axis).items():
            for (model, arm), a in groups(part, "model", "arm").items():
                summary.append(
                    dict(by=axis, subset=subset, model=model, arm=arm, **stats(a))
                )
            for (arm,), a in groups(
                [x for x in part if x["model"] in GPT], "arm"
            ).items():
                summary.append(
                    dict(by=axis, subset=subset, model="GPT", arm=arm, **stats(a))
                )
    return summary


def real():
    rows = forecast_rows(2) + forecast_rows(3)
    assert len(rows) == 640
    write_csv(g.ROOT / "forecasts.csv", rows)
    write_csv(g.ROOT / "scores.csv", summarize(rows))
    diffs = []
    for (ticker,), a in groups(rows, "ticker").items():
        diffs.append(
            dict(
                ticker=ticker,
                sector=a[0]["sector"],
                **{
                    metric: difference(a, metric, "economic", "direct")
                    for metric in [
                        "loss",
                        "joint",
                        "directions",
                        "leader",
                        "joint_driver",
                    ]
                },
            )
        )
    write_csv(g.ROOT / "by_company.csv", diffs)
    result = dict(
        primary=paired([x["loss"] for x in diffs], "sector_loss"),
        omit_sector={
            s: mean(x["loss"] for x in diffs if x["sector"] != s)
            for s, in groups(diffs, "sector")
        },
        omit_company={
            c: mean(x["loss"] for x in diffs if x["ticker"] != c) for c in g.NAMES
        },
    )
    for alt in ["prior", "anchor", "half"]:
        result["vs_" + alt] = paired(
            [
                difference(a, "loss", "economic", alt)
                for a in groups(rows, "ticker").values()
            ],
            "vs_" + alt,
        )
    result["joint"] = paired([x["joint"] for x in diffs], "sector_joint")
    write_once(g.ROOT / "statistics.json", result)
    return result


def indices(mask):
    if len(mask) != 6 or set(mask) - set("01"):
        raise ValueError("mask")
    return {i for i, s in enumerate(mask) if s == "1"}


def set_score(i, kind, model, arm, actual, guess, true_id):
    a, b = indices(actual), indices(guess)
    if true_id not in a:
        raise ValueError("missing true candidate")
    return dict(
        case=i,
        kind=kind,
        model=model,
        arm=arm,
        true_index0=true_id,
        feasible=actual,
        answer=guess,
        exact=int(a == b),
        jaccard=len(a & b) / len(a | b),
        truth_covered=int(true_id in b),
        all_covered=int(a <= b),
        feasible_size=len(a),
        size=len(b),
        empty=int(not b),
        singleton=int(len(b) == 1),
        multi=int(len(b) > 1),
        false_singleton=int(len(a) > 1 and len(b) == 1),
    )


def set_stats(rows):
    r = dict(n=len(rows))
    for field in [
        "exact",
        "jaccard",
        "truth_covered",
        "all_covered",
        "feasible_size",
        "size",
        "empty",
        "singleton",
        "multi",
    ]:
        r[field] = mean(x[field] for x in rows)
    ambiguous = [x for x in rows if x["feasible_size"] > 1]
    r["false_singleton"] = (
        mean(x["false_singleton"] for x in ambiguous) if ambiguous else None
    )
    if len(rows) == 64:
        pairs = [
            {x["kind"]: indices(x["answer"]) for x in part}
            for part in groups(rows, "case").values()
        ]
        r["noise_stability"] = mean(v["noise"] == v["coarse"] for v in pairs)
        r["non_nested"] = mean(
            not v[b] <= v[a]
            for v in pairs
            for a, b in [("missing", "coarse"), ("coarse", "fine")]
        )
        r["exact_path"] = mean(
            all(x["exact"] for x in part) for part in groups(rows, "case").values()
        )
        r["fine_minus_coarse"] = mean(
            x["exact"] for x in rows if x["kind"] == "fine"
        ) - mean(x["exact"] for x in rows if x["kind"] == "coarse")
    return r


def sets():
    data = panel()
    raw = freeze()
    local = masks()
    rows = []
    for i, (tasks, true_id) in enumerate(data):
        for kind, task in tasks.items():
            actual = solve(task)

            def add(model, arm, guess):
                rows.append(set_score(i, kind, model, arm, actual, guess, true_id))

            for arm in INSTR:
                for model in GPT:
                    add(model, arm, raw[f"{model}-{arm}-{kind}-{i//4}"][f"T{i%4}"])
                add("Qwen", arm, local[f"{arm}-{kind}-{i}"])
            for name, guess in dict(
                first="100000", all="111111", linear=solve(task, True), enumerate=actual
            ).items():
                add("rule", name, guess)
    assert len(rows) == 896
    summary = []
    for (model, arm), part in groups(rows, "model", "arm").items():
        for kind in ("all", *KINDS):
            sub = part if kind == "all" else [x for x in part if x["kind"] == kind]
            summary.append(dict(model=model, arm=arm, kind=kind, **set_stats(sub)))
    for arm in INSTR:
        for kind in ("all", *KINDS):
            parts = [
                r
                for r in summary
                if r["model"] in GPT and r["arm"] == arm and r["kind"] == kind
            ]
            metrics = {
                k: mean(x[k] for x in parts)
                for k in parts[0]
                if k not in ("n", "model", "arm", "kind") and parts[0][k] is not None
            }
            summary.append(
                dict(
                    model="GPT",
                    arm=arm,
                    kind=kind,
                    n=sum(x["n"] for x in parts),
                    **metrics,
                )
            )
    write_csv(DIR / "scores.csv", summary)
    write_csv(DIR / "masks.csv", rows)
    gpt = [x for x in rows if x["model"] in GPT]
    changes = [
        difference(a, "exact", "filter", "direct") for a in groups(gpt, "case").values()
    ]
    result = dict(primary=paired(changes, "set_exact"), case_deltas=changes)
    write_once(DIR / "statistics.json", result)
    return result


if __name__ == "__main__":
    print(real())
    print(sets())
