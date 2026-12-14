"""Post hoc factorial replay of paired, archived financial estimates."""

import csv
from pathlib import Path
from itertools import product, permutations
from statistics import mean
from research.sector_evaluation import score, GPT

ROOT = Path(__file__).resolve().parents[1] / "docs/experiments/cross-sector"
MASKS = ["".join(t) for t in product("DM", repeat=3)]
METRICS = (
    "loss",
    "R_error",
    "O_error",
    "R_bal",
    "O_bal",
    "directions",
    "joint",
    "leader",
    "joint_driver",
)


def blend(a, b, mask):
    v = {k: float((b if m == "M" else a)["pred_" + k]) for k, m in zip("RCE", mask)}
    v["O"] = v["R"] - v["C"] - v["E"]
    return v


def replay():
    with (ROOT / "forecasts.csv").open() as f:
        raw = list(csv.DictReader(f))
    index = {(r["q"], r["ticker"], r["model"], r["arm"]): r for r in raw}
    assert len(index) == len(raw)
    rows = []
    for (q, t, m, arm), a in index.items():
        if arm != "direct":
            continue
        b = index[q, t, m, "economic"]
        h = index[q, t, "rule", "half"]
        for k in ["sector", "denom"] + [
            p + s for p in ("anchor_", "actual_") for s in "RCEO"
        ]:
            assert a[k] == b[k] == h[k]
        assert all(r["valid"] == "1" for r in (a, b, h))

        def vals(p):
            return {k: float(a[p + "_" + k]) for k in "RCEO"}

        x = dict(
            anchor=vals("anchor"), prior=dict(R=float(a["denom"])), sector=a["sector"]
        )
        for mask in MASKS + ["half"]:
            v = blend(h, h, "DDD") if mask == "half" else blend(a, b, mask)
            row = score(int(q), t, x, vals("actual"), m, mask, v)
            assert row["valid"]
            rows.append(row)
    assert len(rows) == 32 * len(GPT) * 9
    return rows


def summary(rows):
    out = {k: mean(r[k] for r in rows) for k in METRICS if not k.endswith("_bal")}
    for k in "RO":
        groups = [
            [r[k + "_brier"] for r in rows if r[k + "_side"] == s] for s in (-1, 1)
        ]
        out[k + "_bal"] = mean(map(mean, groups)) if all(groups) else None
    return out


def shapley(table, key):
    parts = {k: [] for k in "RCE"}
    for order in permutations(range(3)):
        mask = list("DDD")
        for i in order:
            before = table["".join(mask)][key]
            mask[i] = "M"
            parts["RCE"[i]].append(table["".join(mask)][key] - before)
    return {k: mean(v) for k, v in parts.items()}


def choose(train):
    # Select one mask for all models by mean monetary loss. Ties favor direct.
    if not train:
        return "DDD"
    return min(MASKS, key=lambda m: mean(r["loss"] for r in train if r["arm"] == m))


def analyze(rows):
    sectors = sorted({r["sector"] for r in rows})
    folds = []
    held = []
    with (ROOT / "filings.csv").open() as f:
        dates = {
            r["ticker"]: r["filed"]
            for r in csv.DictReader(f)
            if r["year"] == "2025" and r["q"] == "2"
        }
    for ticker, cutoff in sorted(dates.items()):
        sector = next(r["sector"] for r in rows if r["ticker"] == ticker)
        train = [
            r
            for r in rows
            if r["q"] == 2 and r["sector"] != sector and dates[r["ticker"]] < cutoff
        ]
        mask = choose(train)
        test = [
            r
            for r in rows
            if r["q"] == 3 and r["ticker"] == ticker and r["arm"] == mask
        ]
        assert len(test) == len(GPT)
        held.extend(test)
        folds.append(
            dict(
                ticker=ticker,
                sector=sector,
                cutoff=cutoff,
                training=" ".join(sorted({r["ticker"] for r in train})),
                mask=mask,
                loss=summary(test)["loss"],
                joint=sum(r["joint"] for r in test),
            )
        )
    assert len(held) == 64
    results = []
    parts = []
    for label, panel in [("all", rows), ("Q3", [r for r in rows if r["q"] == 3])] + [
        ("omit " + s, [r for r in rows if r["sector"] != s]) for s in sectors
    ]:
        table = {
            m: summary([r for r in panel if r["arm"] == m]) for m in MASKS + ["half"]
        }
        if label == "Q3":
            table["selected"] = summary(held)
        results.extend(dict(panel=label, mask=m, **v) for m, v in table.items())
        for key in METRICS:
            if table["DDD"][key] is None:
                continue
            phi = shapley(table, key)
            delta = table["MMM"][key] - table["DDD"][key]
            assert abs(sum(phi.values()) - delta) < 1e-9
            parts.append(dict(panel=label, metric=key, delta=delta, **phi))
    return results, parts, folds


def intervals(rows):
    import numpy as np

    names = sorted({r["ticker"] for r in rows})
    w = np.random.default_rng(20261214).multinomial(
        len(names), [1 / len(names)] * len(names), size=10000
    )
    result = []
    for k in "RO":
        for m in ("MMM", "DMM", "half"):
            diff = []
            for sign in (-1, 1):

                def values(arm, t):
                    return [
                        r[k + "_brier"]
                        for r in rows
                        if r["ticker"] == t
                        and r["arm"] == arm
                        and r[k + "_side"] == sign
                    ]

                a = [values(m, t) for t in names]
                b = [values("DDD", t) for t in names]
                num = w @ np.array([sum(i) - sum(j) for i, j in zip(a, b)])
                den = w @ np.array(list(map(len, a)))
                diff.append(num / np.where(den, den, np.nan))
            delta = (diff[0] + diff[1]) / 2
            lo, hi = np.nanpercentile(delta, [2.5, 97.5])
            result.append(
                dict(
                    endpoint=k,
                    comparison=m + "-DDD",
                    valid=np.isfinite(delta).sum(),
                    lower=lo,
                    upper=hi,
                )
            )
    return result


if __name__ == "__main__":
    rows = replay()
    target = ROOT / "drivers"
    target.mkdir(exist_ok=True)
    for name, records in zip(
        ("rows", "summary", "attribution", "folds", "intervals"),
        (rows, *analyze(rows), intervals(rows)),
    ):
        with (target / (name + ".csv")).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(records)
