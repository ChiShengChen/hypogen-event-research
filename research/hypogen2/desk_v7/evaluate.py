"""Run from project root with the derived input directory and output directory."""

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from research_app.desk.turns import probability

P = ("2026Q2", "2026Q3")
D = ("to_profit", "to_loss")


def fit(rows, drop=()):
    assert rows and all(r["g"] == "D" and r["period"] < "2026Q2" for r in rows)
    keys = sorted(set(rows[0]["x"]) - set(drop))
    a = [[r["x"][k] for k in keys] for r in rows]
    s = StandardScaler()
    x = s.fit_transform(a)
    m = LogisticRegression(C=0.2, max_iter=2000).fit(x, [r["y"] for r in rows])
    w = dict(
        through=max(r["period"] for r in rows),
        n=len(rows),
        intercept=float(m.intercept_[0]),
        center=dict(zip(keys, s.mean_.tolist())),
        slopes=dict(zip(keys, (m.coef_[0] / s.scale_).tolist())),
    )
    assert np.allclose(
        [probability(r["x"], w)[0] for r in rows], m.predict_proba(x)[:, 1]
    )
    return w


def rank(rows, models):
    def key(r, k):
        if k in models:
            return (-r["scores"][k], r["code"])
        v = "v6" if k == "v6" else "v4"
        hit = any(
            r[name] == r["direction"]
            for name in (["screen", "v4"] if k == "union" else [k])
        )
        return (not hit, -r[v + "_distance"], r["code"])

    for r in rows:
        r["scores"] = {
            k: probability(r["x"], w.get(r["direction"], w))[0]
            for k, w in models.items()
        }
        r["rank"] = {}
    for t in sorted(set(r["period"] for r in rows)):
        group = [r for r in rows if r["period"] == t]
        assert len(set(r["code"] for r in group)) == len(group)
        for k in ["screen", "v4", "v6", "union", *models]:
            for i, r in enumerate(sorted(group, key=lambda r: key(r, k)), 1):
                r["rank"][k] = i
            for r in group:
                r["pool"] = len(group)


def ratio(a, b):
    return a / b if b else None


def picked(r, k, b):
    return r["rank"][k] <= (r["pool"] * b + 99) // 100


def metrics(rows, k, b):
    chosen = [r for r in rows if picked(r, k, b)]
    active = [r for r in chosen if k != "screen" or r["screen"] is not None]
    tp = sum(r["y"] == 1 for r in active)
    fp = sum(r["y"] == 0 for r in active)
    pos = sum(r["y"] == 1 for r in rows)
    neg = sum(r["y"] == 0 for r in rows)
    return dict(
        n=len(rows),
        picks=len(chosen),
        pending=sum(r["y"] is None for r in chosen),
        abstained=len(chosen) - len(active),
        covered_turns=sum(r["y"] == 1 for r in chosen),
        covered_flat=sum(r["y"] == 0 for r in chosen),
        positive=pos,
        negative=neg,
        tp=tp,
        fp=fp,
        miss=pos - tp,
        recall=ratio(tp, pos),
        fpr=ratio(fp, neg),
        precision=ratio(tp, tp + fp),
    )


def boot(rows):
    codes = sorted(set(r["code"] for r in rows))
    a = np.zeros((len(codes), 3, 2))
    for r in rows:
        if r["y"] is None:
            continue
        j = D.index(r["direction"]) if r["y"] else 2
        a[codes.index(r["code"]), j] += [
            int(picked(r, "v7", 20))
            - int(picked(r, "screen", 20) and r["screen"] is not None),
            1,
        ]
    rng = np.random.default_rng(20261220)
    z = a[rng.integers(len(codes), size=(4000, len(codes)))].sum(axis=1)
    return [
        np.percentile(q[q[:, 1] > 0, 0] / q[q[:, 1] > 0, 1], [2.5, 97.5]).tolist()
        if q[:, 1].sum()
        else None
        for q in z.transpose(1, 0, 2)
    ]


def calibration(rows):
    a = [(r["scores"]["v7"], r["y"]) for r in rows if r["y"] is not None]
    bins = []
    for j in range(5):
        s = [v for v in a if min(4, int(5 * v[0])) == j]
        if s:
            bins.append([j, len(s), *np.mean(s, axis=0).tolist()])
    return dict(
        brier=sum((p - y) ** 2 for p, y in a) / len(a),
        bins=bins,
        ece=sum(n * abs(p - y) for j, n, p, y in bins) / len(a),
    )


def run(data, name):
    train = [
        r for r in data if r["period"] < P[0] and r["g"] == "D" and r["y"] is not None
    ]
    test = [
        r
        for r in data
        if r["period"] in P
        and (name != "C" or r["g"] == "C")
        and (name != "observed" or r["observed"])
    ]
    rows = [r.copy() for r in test if r["x"]]
    models = dict(
        v7=fit(train),
        split={d: fit([r for r in train if r["direction"] == d]) for d in D},
        no_signal=fit(train, ["signal", "abstain"]),
        no_eps=fit(train, ["margin4", "margin6", "relative_eps"]),
        no_cost=fit(
            train, ["cost_change", "cost_range", "nonop", "below_change", "prior_op"]
        ),
    )
    rank(rows, models)
    stats = {
        b: {
            k: {
                d: metrics([r for r in rows if d == "all" or r["direction"] == d], k, b)
                for d in ("all", *D)
            }
            for k in rows[0]["rank"]
        }
        for b in (10, 20, 30)
    }
    summary = dict(
        zero=len(test) - len(rows),
        training=len(train),
        calibration=calibration(rows),
        intervals=boot(rows),
        stats=stats,
        rows=[
            {
                k: r[k]
                for k in (
                    "code",
                    "g",
                    "period",
                    "direction",
                    "y",
                    "rank",
                    "pool",
                    "scores",
                    "screen",
                    "v4",
                    "v6",
                )
            }
            for r in rows
        ],
    )
    return summary, models["v7"]


def rolling(data):
    result = []
    for t in sorted(set(r["period"] for r in data if "2025Q2" <= r["period"] < P[0])):
        train = [
            r for r in data if r["g"] == "D" and r["period"] < t and r["y"] is not None
        ]
        rows = [r.copy() for r in data if r["period"] == t and r["x"]]
        rank(rows, {"v7": fit(train)})
        result.extend(rows)
    return {k: metrics(result, k, 20) for k in ("screen", "v7")}


def main(src, out):
    out.mkdir(exist_ok=True)
    data = json.loads((src / "full.json").read_text())
    obj = {"rolling": rolling(data)}
    for name in ("main", "observed", "C", "strict"):
        s, w = run(
            json.loads((src / "strict.json").read_text()) if name == "strict" else data,
            name,
        )
        if name == "main":
            (out / "turn_weights.py").write_text(
                "# Frozen research model, D only.\nWEIGHTS = "
                + json.dumps(w, indent=4)
                + "\n"
            )
        obj[name] = s
        print(name, len(s["rows"]), s["zero"], s["training"], s["intervals"])
        for k, m in s["stats"][20].items():
            if name == "main" or k in ("v7", "screen"):
                print(k, *[m[d]["tp"] for d in D], m["all"]["fp"], m["all"]["pending"])
    (out / "results.json").write_text(
        json.dumps(obj, allow_nan=False, separators=(",", ":"))
    )


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
