"""Paired retrospective comparisons. Never select the estimator from this report."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from research_app.analyst_v2 import transition

from .replay import PERIODS, band
from .snapshots import ROOT, digest, load

ARMS = ("last", "year", "v4", "v6")


def ci(groups):
    # Resample whole issuer or whole calendar-quarter blocks and keep case weighting.
    val = np.array([(sum(g), len(g)) for g in groups], float)
    if len(val) < 2:
        return None
    rng = np.random.default_rng(20261220)
    means = []
    for _ in range(100):
        idx = rng.integers(len(val), size=(100, len(val)))
        sums = val[idx].sum(axis=1)
        means.extend((sums[:, 0] / sums[:, 1]).tolist())
    return np.quantile(means, [0.025, 0.975]).tolist()


def mae(rows, arm):
    return mean(abs(x[arm] - x["actual"]) for x in rows) if rows else None


def turn(rows, arm):
    y = [transition(x["last"], x["actual"]) for x in rows]
    pred = [
        transition(x["last"], x[arm]) if arm != "screen" else x["screen"] for x in rows
    ]
    return {
        k: {
            "n": y.count(k),
            "tp": sum(a == k == b for a, b in zip(y, pred)),
            "fp": sum(b == k and a != k for a, b in zip(y, pred)),
        }
        for k in ("to_profit", "to_loss")
    } | {"abstain": pred.count(None)}


def basic(rows, arms=ARMS):
    return {
        "n": len(rows),
        "issuers": len({x["code"] for x in rows}),
        **{a: mae(rows, a) for a in arms},
    }


def interval(rows, arm):
    pairs = [(x, x["band_" + arm]) for x in rows if x["band_" + arm] is not None]
    if not pairs:
        return {"n": 0}
    return {
        "n": len(pairs),
        "width": mean(b - a for _, (a, b) in pairs),
        "coverage": mean(a <= x["actual"] <= b for x, (a, b) in pairs),
    }


def detailed(rows):
    if len(rows) < 2:
        return basic(rows)
    a = basic(rows)
    n = len(rows)
    groups = defaultdict(list)
    years = defaultdict(list)
    for x in rows:
        groups[x["code"]].append(x)
        years[x["period"]].append(x)
    delta = lambda x: abs(x["v6"] - x["actual"]) - abs(x["v4"] - x["actual"])
    z = sum(map(delta, rows))
    unit = {k: [delta(x) for x in v] for k, v in groups.items()}
    block = {k: [delta(x) for x in v] for k, v in years.items()}
    loo = {k: (z - sum(v)) / (n - len(v)) for k, v in unit.items() if n > len(v)}
    equal = {k: mean(mae(g, k) for g in groups.values()) for k in ("v4", "v6")}
    a.update(
        delta=z / n,
        gain=1 - a["v6"] / a["v4"] if a["v4"] else None,
        equal=equal,
        issuer_ci=ci(list(unit.values())),
        quarter_ci=ci(list(block.values())),
        quarters=len(years),
        loo_n=len(loo),
        loo_max=max(loo.values(), default=None),
        loo_min=min(loo.values(), default=None),
        loo_better=sum(v < 0 for v in loo.values()),
        wins=sum(sum(v) < 0 for v in unit.values()),
        losses=sum(sum(v) > 0 for v in unit.values()),
        changes=sum(x["changed"] for x in rows),
        methods=dict(Counter(x["method"] for x in rows)),
        turns={k: turn(rows, k) for k in ("v4", "v6", "screen")},
        intervals={k: interval(rows, k) for k in ("v4", "v6")},
        by_period={k: basic(v) for k, v in sorted(years.items())},
        by_issuer={
            k: basic(v) | {"loo": loo.get(k), "delta": mean(unit[k])}
            for k, v in sorted(groups.items())
        },
        sensitivity={
            "no_q4": basic([x for x in rows if not x["period"].endswith("Q4")]),
            "no_conflict": basic(
                [x for x in rows if not x["eps_conflict"] and not x["history_conflict"]]
            ),
            "reported": basic([x for x in rows if x["method"] == "reported"]),
            "implied": basic([x for x in rows if x["method"] != "reported"]),
            "target_conflict": basic([x for x in rows if x["eps_conflict"]]),
            "clean_reported": basic(
                [
                    x
                    for x in rows
                    if x["method"] == "reported"
                    and not x["eps_conflict"]
                    and not x["history_conflict"]
                ]
            ),
            "crosschecked_gm": basic([x for x in rows if x["actual_gm"] is not None]),
        },
    )
    a["gates"] = {
        "breadth": n >= 1000 and len(groups) >= 100,
        "gain": bool(a["gain"] is not None and a["gain"] >= 0.05),
        "equal_issuer": equal["v6"] < equal["v4"],
        "all_deletions": len(loo) > 1 and max(loo.values()) < 0,
        "issuer_ci": a["issuer_ci"] is not None and a["issuer_ci"][1] < 0,
        "quarter_ci": a["quarter_ci"] is not None and a["quarter_ci"][1] < 0,
        "as_of_verified": False,
        "prospective": False,
    }
    return a


def research(rows):
    from catboost import CatBoostRegressor
    from sklearn.linear_model import HuberRegressor
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    hold = set(list(load(ROOT / "sample.json"))[180:])
    records = []
    keys = ("margins", "sales", "cost", "sector")
    arms = [
        name + suffix
        for name in ("huber", "cat")
        for suffix in [""] + ["_no_" + k for k in keys]
    ]
    windows = {}
    for t in sorted({x["period"] for x in rows}):
        train = [
            r
            for r in rows
            if r["period"] < t and r["code"] not in hold and r["actual_gm"] is not None
        ]
        test = [r.copy() for r in rows if r["period"] == t and r["code"] in hold]
        if len(train) < 40 or not test:
            continue
        windows[t] = {"train": len(train), "test": len(test)}
        y = np.array([r["actual_gm"] - r["gm"] for r in train])
        sums = defaultdict(float)
        counts = Counter()
        for x, e in zip(train, y):
            sums[x["sector"]] += e
            counts[x["sector"]] += 1

        def features(examples, skip, fitting=False, *, y=y, sums=sums, counts=counts):
            result = []
            for j, x in enumerate(examples):
                # Leave the row out of the sector statistic during fitting.
                sector = x["sector"]
                remove = y[j] if fitting else 0
                mu = (y.sum() - remove) / (len(y) - int(fitting))
                prior = (sums[sector] - remove + 10 * mu) / (
                    counts[sector] - int(fitting) + 10
                )
                result.append(
                    [
                        v
                        for k in keys
                        if k != skip
                        for v in ([prior] if k == "sector" else x["x"][k])
                    ]
                )
            return np.array(result)

        for arm in arms:
            skip = arm.split("_no_")[-1]
            est = (
                make_pipeline(StandardScaler(), HuberRegressor(max_iter=1000))
                if arm.startswith("huber")
                else CatBoostRegressor(
                    depth=3,
                    iterations=60,
                    learning_rate=0.05,
                    loss_function="MAE",
                    random_seed=20261220,
                    thread_count=1,
                    verbose=False,
                    allow_writing_files=False,
                )
            )
            est.fit(features(train, skip, True), y)
            for x, z in zip(test, est.predict(features(test, skip)), strict=True):
                x[arm] = x["v4"] + float(z) * x["scale"] / 100
        for x in test:
            for a in ("huber", "cat", "v4", "v6"):
                x["band_" + a] = band(records, x, a)
        records.extend(test)
    return {
        "windows": windows,
        "scores": basic(records, (*ARMS, *arms)),
        "intervals": {a: interval(records, a) for a in ("huber", "cat", "v4", "v6")},
        "holdout_issuers": len(hold),
    }


def summarize(folder):
    results = {
        "prior": load(folder / "prior.json"),
        "main": {},
        "months": {},
        "missing": {},
        "mismatch": {},
        "frozen": {},
    }
    both = []
    for g in PERIODS:
        for b in range(3):
            name = g + str(b)
            rows = load(folder / (name + "-rows.json"))
            a = load(folder / (name + "-audit.json"))
            results["months"][name] = basic(rows)
            results["missing"][name] = dict(Counter(a.values()))
            results["frozen"][name] = digest(folder / (name + "-frozen.json"))
            if b == 2:
                assert len({(x["code"], x["period"]) for x in rows}) == len(rows)
                results["main"][g] = detailed(rows)
                results["mismatch"][g] = {
                    "added": 0,
                    "lost": 0,
                    "same": len(rows),
                    "all": len(a),
                }
                if g == "D":
                    results["research"] = research(rows)
                both += rows
    assert len({(r["code"], r["period"]) for r in both}) == len(both)
    results["main"]["CD"] = detailed(both)
    results["historical_pass"] = all(
        v
        for group, entry in results["main"].items()
        for criterion, v in entry["gates"].items()
        if criterion not in {"as_of_verified", "prospective"}
        and (criterion != "breadth" or group == "CD")
    )
    # Human approval, verified availability and a prospective cohort are still outstanding.
    results["promote"] = False
    return results


if __name__ == "__main__":
    t = summarize(Path(sys.argv[1]))
    for g, v in t["main"].items():
        print(
            g,
            {
                k: u
                for k, u in v.items()
                if k not in ("by_issuer", "by_period", "sensitivity")
            },
        )
    print(t["research"])
    (ROOT / "results.json").write_text(
        json.dumps(t, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
