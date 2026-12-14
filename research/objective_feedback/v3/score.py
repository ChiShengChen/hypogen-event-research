"""Offline scoring of every draw. No model access, no use of query labels by selection."""

import csv, itertools
from functools import lru_cache
import numpy as np
from tasks import cases, OUT, MODELS, SLOTS, GEN, INP, GRID, values, RULES, BOOK
from receipts import replay

MAIN = ["FF", "CC", "PP", "GG", "TT", "GT"]
PAIRS = [("GG", "PP"), ("GG", "CC"), ("GT", "GG"), ("GT", "TT")]
NBOOT = 20000


def save(name, rows):
    with (OUT / (name + ".csv")).open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def assess(t, e):
    pred = values(e)
    y = values(t["expr"])
    tr = t["tr"]
    valid = np.isfinite(pred[tr]).all()
    loss = float(((pred[tr] - y[tr]) ** 2).sum()) if valid else np.inf
    q = np.ones(len(GRID), bool)
    q[tr] = False
    # A support failure is ineligible. At a query, an undefined value misses that point.
    ok = (np.abs(pred - y) <= 1.0e-9) & valid
    inside = ok[:81][q[:81]]
    outside = ok[81:]
    assert len(inside) == 73 and len(outside) == 208
    return dict(
        valid=int(valid),
        sse=loss,
        fit=int(ok[tr].all()),
        exact=int(ok[q].all()),
        all_grid=int(ok.all()),
        point=ok[q].mean(),
        interpolation=inside.mean(),
        extrapolation=outside.mean(),
        inter_exact=int(inside.all()),
        extra_exact=int(outside.all()),
    )


def orders():
    ret = {"draft": [("D",)]}
    for a in "FCGPT":
        u, v = a + "1", a + "2"
        ret["raw_" + a] = [(u,), (v,)]
        ret["D+" + a] = [("D", u), ("D", v)]
        ret[a + a] = [("D", u, v), ("D", v, u)]
    ret["GT"] = [
        ("D", *o)
        for g, t in itertools.product(("G1", "G2"), ("T1", "T2"))
        for o in [(g, t), (t, g)]
    ]
    return ret


def select(a, order):
    return min(order, key=lambda s: a[s]["sse"])


def policy(a, rec, order):
    winner = select(a, order)
    r = a[winner]
    oracle = max(a[s]["exact"] for s in order)
    # Equal behavior uses the full grid, treating two undefined points as equivalent.
    vecs = set()
    for s in order:
        if not a[s]["valid"]:
            continue
        v = np.nan_to_num(values(rec[s]["answer"]), nan=1e10) + 0.0
        vecs.add(v.tobytes())
    return dict(
        **{
            k: r[k]
            for k in (
                "exact",
                "fit",
                "point",
                "interpolation",
                "extrapolation",
                "inter_exact",
                "extra_exact",
                "valid",
                "all_grid",
            )
        },
        oracle=oracle,
        miss=oracle - r["exact"],
        unique=len(vecs),
        input_positions=INP * len(order),
        generated=GEN * len(order),
        content_input=sum(INP - rec[s]["pad"] for s in order),
        answer_tokens=sum(rec[s]["used"] for s in order)
    )


def mean_rows(rows):
    return {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}


def paired_intervals(tensor):
    # Average panels and named models before resampling rules.
    rng = np.random.default_rng(26121583)
    n = len(BOOK)
    idx = rng.integers(0, 6, (NBOOT, n, 6)) + 6 * np.arange(n)[None, :, None]
    rows = []
    for m in ["pooled", *MODELS]:
        for a, b in PAIRS:
            avg = lambda x: (
                tensor[x].mean(0) if m == "pooled" else tensor[x][list(MODELS).index(m)]
            )
            delta = (avg(a) - avg(b)).reshape(-1, 2).mean(1) * 100.0
            level = 0.9875 if m == "pooled" else 0.95
            alpha = (1 - level) / 2
            low, high = np.quantile(delta[idx].mean((1, 2)), [alpha, 1 - alpha])
            rows.append(
                dict(
                    model=m,
                    left=a,
                    right=b,
                    pp=delta.mean(),
                    lo=low,
                    hi=high,
                    level=level,
                    wins=int((delta > 0).sum()),
                    ties=int((delta == 0).sum()),
                    losses=int((delta < 0).sum()),
                )
            )
    return rows


def score():
    data = replay()
    primary = {k: np.zeros((len(MODELS), len(cases()))) for k in MAIN}
    calls, proposals, groups, summary, summary_rules, bygroup = [], [], {}, [], [], []
    groups = {p: [] for p in orders()}
    for mi, m in enumerate(MODELS):
        for t in cases():
            i = t["idx"]
            keys = dict(
                model=m, task=i, rule=t["rule"], group=t["group"], panel=t["panel"]
            )
            rec = {s: data[m, i, s] for s in SLOTS}
            a = {s: assess(t, r["answer"]) for s, r in rec.items()}
            for s, r in rec.items():
                calls.append(
                    dict(
                        **keys,
                        slot=s,
                        expression=r["answer"],
                        **a[s],
                        input_positions=len(r["input"]),
                        pad=r["pad"],
                        draws=len(r["output"]),
                        answer_tokens=r["used"],
                        stop=r["stop"],
                        seed=r["seed"]
                    )
                )
            for method, options in orders().items():
                z = mean_rows([policy(a, rec, o) for o in options])
                if method in MAIN:
                    assert z["input_positions"] == 624 and z["generated"] == 72
                    primary[method][mi, i] = z["exact"]
                groups[method].append(z)
                proposals.append(dict(**keys, policy=method, **z))
    for m in ["pooled", *MODELS]:
        mask = [
            (j, task)
            for j, (mdl, task) in enumerate(itertools.product(MODELS, cases()))
            if m in ("pooled", mdl)
        ]
        for name, r in groups.items():
            summary.append(
                dict(
                    model=m,
                    policy=name,
                    n=len(mask),
                    **mean_rows([r[j] for j, t in mask])
                )
            )
            if name not in MAIN and name != "draft":
                continue
            for g in BOOK:
                bygroup.append(
                    dict(
                        model=m,
                        policy=name,
                        group=g,
                        **mean_rows([r[j] for j, t in mask if t["group"] == g])
                    )
                )
            for i, (g, expr) in enumerate(RULES):
                summary_rules.append(
                    dict(
                        model=m,
                        policy=name,
                        rule=i,
                        group=g,
                        target=expr,
                        **mean_rows([r[j] for j, t in mask if t["rule"] == i])
                    )
                )
    contrasts = paired_intervals(primary)
    decomp = []
    for m in ["pooled", *MODELS]:
        rows = {r["policy"]: r for r in summary if r["model"] == m}
        gap = lambda k: 100 * (rows["GT"][k] - (rows["GG"][k] + rows["TT"][k]) / 2)
        penalty = 50 * abs(rows["GG"]["exact"] - rows["TT"]["exact"])
        net = 100 * (
            rows["GT"]["exact"] - max(rows["GG"]["exact"], rows["TT"]["exact"])
        )
        assert abs(gap("oracle") - gap("miss") - penalty - net) < 1e-9
        decomp.append(
            dict(
                model=m,
                coverage_pp=gap("oracle"),
                regret_pp=gap("miss"),
                half_repeat_pp=penalty,
                net_pp=net,
            )
        )
    for file, rows in [
        ("draws", calls),
        ("policies", proposals),
        ("summary", summary),
        ("strata", bygroup),
        ("rules", summary_rules),
        ("contrasts", contrasts),
        ("decomposition", decomp),
    ]:
        save(file, rows)
    print("Outcomes", len(calls), len(proposals), "policy rows")
    for r in summary:
        if r["policy"] in MAIN + ["draft"]:
            print(
                r["model"],
                r["policy"],
                round(100 * r["exact"], 3),
                round(100 * r["point"], 3),
            )
    for r in contrasts[:4]:
        print(r)


if __name__ == "__main__":
    score()
