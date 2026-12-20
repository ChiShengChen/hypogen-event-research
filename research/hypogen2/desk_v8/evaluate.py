import json
import math
import random
import sys
from pathlib import Path

from research_app.desk.inquiry import cell, impact, plan, revise
from research_app.desk.turn_weights import WEIGHTS
from research_app.desk.turns import probability


def lookup(r, i):
    return None if i is None or r["answer"] is None else r["answer"][i]


def fit(train):
    groups = [[] for _ in range(9)]
    for r in train:
        assert r["g"] == "D" and r["period"] <= "2025Q4"
        for i in range(3):
            a = lookup(r, i)
            delta = abs(r["eps"] - r["actual"]) - abs(revise(r, i, a) - r["actual"])
            groups[cell(r, i)].append((a is not None, delta))
    return [
        dict(
            n=len(g),
            answered=sum(x for x, y in g),
            gain=sum(y for x, y in g) / (len(g) + 20),
        )
        for g in groups
    ]


def rate(r, eps):
    x = r["x"].copy()
    s = 1 if r["direction"] == "to_profit" else -1
    x["relative_eps"] = min(5, max(-5, s * eps / r["normal"]))
    x["margin6"] = min(5, max(-5, s * eps * 20 / r["scale"]))
    return probability(x, WEIGHTS)[0]


def flip(r, eps):
    return int(round(eps, 2) * (1 if r["direction"] == "to_profit" else -1) > 0)


def test(rows, w):
    arms = ["control", "gross", "random", "largest", "v8"]
    results = {}
    for k in arms:
        total = asked = answered = used = gain = fixed = broken = 0
        for r in rows:
            i = {
                "control": None,
                "gross": 0,
                "random": random.Random("V8/" + r["code"] + r["period"]).randrange(3),
                "largest": max(range(3), key=lambda j: abs(impact(r, j))),
                "v8": plan(r, w),
            }[k]
            answer = lookup(r, i)
            eps = revise(r, i, answer)
            r[k] = [rate(r, eps), eps, i, answer]
            asked += i is not None
            answered += answer is not None
            if r["actual"] is None:
                continue
            used += i is not None
            total += abs(eps - r["actual"])
            gain += abs(r["eps"] - r["actual"]) - abs(eps - r["actual"])
            ok = flip(r, eps) == r["y"]
            old = flip(r, r["eps"]) == r["y"]
            fixed += ok and not old
            broken += old and not ok
        for t in ("2026Q2", "2026Q3"):
            batch = sorted(
                [r for r in rows if r["period"] == t],
                key=lambda r: (-r[k][0], r["code"]),
            )
            for j, r in enumerate(batch):
                r[k].append(j < math.ceil(len(batch) / 5))
        picked = [r for r in rows if r[k][-1]]
        n = sum(r["actual"] is not None for r in rows)
        results[k] = dict(
            n=n,
            asked=asked,
            answered=answered,
            used=used,
            mae=total / n,
            per100=100 * gain / used if used else None,
            fixed=fixed,
            broken=broken,
            profit=sum(r["direction"] == "to_profit" and r["y"] == 1 for r in picked),
            loss=sum(r["direction"] == "to_loss" and r["y"] == 1 for r in picked),
            fp=sum(r["y"] == 0 for r in picked),
            pending=sum(r["y"] is None for r in picked),
        )
    return results


def main(src, out):
    out.mkdir(exist_ok=True)
    rows = json.loads((src / "derived.json").read_text())
    train = [r for r in rows if r["period"] <= "2025Q4" and r["actual"] is not None]
    w = fit(train)
    hold = [r for r in rows if r["period"] > "2025Q4"]
    assert len(train) == 808 and len(hold) == 526
    res = {g: test([r.copy() for r in hold if r["g"] == g], w) for g in ("C", "D")}
    res["main"] = test(hold, w)
    print(res["main"])
    print(w)
    res["cases"] = [
        {
            k: r[k]
            for k in [
                "code",
                "period",
                "g",
                "direction",
                "actual",
                "control",
                "v8",
                "y",
            ]
        }
        for r in hold
    ]
    res["weights"] = w
    (out / "results.json").write_text(json.dumps(res, allow_nan=False))
    (out / "inquiry_weights.py").write_text(
        "WEIGHTS = " + json.dumps(w, indent=4) + "\n"
    )


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
