"""Blind archive validation and prequential V18 scoring."""

import json
from math import dist, isclose, log
from random import Random
from statistics import mean
from research_app import news_v16 as v16, news_v17 as v17, news_v18 as v18
from research_app.news_v14 import hybrid, mix
from research.news_v16.score import loss
from research.news_v17.diagnostics import quantile
from .trial import ROOT, read, digest, packet, build, CMD, CAP


def verified():
    import tiktoken

    m = read("manifest.json")
    enc = tiktoken.get_encoding("o200k_base")
    if m["command"] != CMD or m["cap"] != CAP or m["draws"] != 2:
        raise ValueError("run settings")
    for f, h in m["files"].items():
        if digest((ROOT / f).read_text()) != h:
            raise ValueError(f)
    data = read("releases.json")
    p, labels = build(data)
    if p != read("prompts.json"):
        raise ValueError("input")
    raw = read("seal.json")
    if (
        set(raw) != {f"{k}-{j}" for k in p for j in (0, 1)}
        or len({z["thread_hash"] for z in raw.values()}) != 160
    ):
        raise ValueError("sessions")
    for r in labels:
        if any(len(enc.encode_ordinary(p[k])) != r["n"] for k in r["keys"].values()):
            raise ValueError("unequal budgets")
    replies = {}
    for key, x in raw.items():
        k = key.split("-")[0]
        if not x["sha"] == m["hashes"][k] == digest(p[k]):
            raise ValueError(key)
        n = len(enc.encode_ordinary(x["reply"]))
        if n != x["tokens"] or x["allowed"] and n > CAP:
            raise ValueError("cap")
        try:
            obj = json.loads(x["reply"]) if x["allowed"] else None
        except ValueError:
            obj = None
        replies[key] = obj if type(obj) == list and len(obj) == 5 else [None] * 5
    return data, labels, raw, replies


def interval(d, y):
    lo, hi = [quantile(d, p) for p in (0.1, 0.9)]
    return dict(
        cover=int(lo <= y <= hi),
        width=hi - lo,
        score=hi - lo + 10 * max(0, lo - y, y - hi),
        below=int(y < lo),
        above=int(y > hi),
    )


def energy(bag, actual):
    return sum(p * dist(x, actual) for p, x in bag) - 0.5 * sum(
        p * q * dist(x, z) for p, x in bag for q, z in bag
    )


def independent(bag):
    return [(p * q, (c, m)) for p, (c, _) in bag for q, (_, m) in bag]


def joint(bag):
    return [(p, (c, 100 * (1 - c / y))) for p, y, c, i in bag]


def assessment(f, ans, cut, history16, history17):
    native = [hybrid(v16.history(f), json.dumps(x)) for x in ans["native"]]
    finite = [v16.forecast(f, x, cut, history16[j]) for j, x in enumerate(ans["v16"])]
    old = v17.forecast(f, ans["v17"], cut, history17)
    new = v18.forecast(f, ans["v18"])
    raw = new["ai"]
    prior = new["prior"]
    core = [(p / 0.8, y) for p, y, c, i in prior[:4]]
    stat = old["stat"]
    draws = dict(
        native=[z["native"] for z in native],
        v16=[z["final"] for z in finite],
        v17=[z["sales"] if z else stat for z in old["draws"]],
    )
    draws["v18"] = [
        v18.project(prior if bad else v18.parse(a))["sales"]
        for bad, a in zip(new["invalid"], ans["v18"])
    ]
    d = dict(
        native=v17.combine(draws["native"]),
        stat=stat,
        v16=v17.combine(draws["v16"]),
        adaptive=old["final"],
        fixed=mix(stat, old["ai"], 0.5),
        v18=new["distribution"]["sales"],
        prior=v18.project(prior)["sales"],
        ai=v18.project(raw)["sales"],
        no_tail=mix(core, v18.project(raw)["sales"], 0.5),
        v17_ai=old["ai"],
        seasonal=[(1.0, f["history"][-1][1])],
        flat=[(1.0, 100.0)],
    )
    if any(
        not isclose(sum(p for p, x in bag), 1) or any(p < 0 or x <= 0 for p, x in bag)
        for bag in d.values()
    ):
        raise ValueError("mass or support")
    invalid = dict(
        native=["error" in z for z in native],
        v16=[z["invalid"] for z in finite],
        v17=[not z for z in old["draws"]],
        v18=new["invalid"],
    )
    return d, draws, invalid, finite, old, new


def mechanism(f, new, old, y, c, i):
    m = 100 * (1 - c / y)
    y0, _, _, c0, i0 = f["history"][-1]

    def bridge(y, c):
        a = log(c / c0)
        b = log((c0 / y0) / (c / y))
        if not isclose(a + b, log(y / y0), abs_tol=1e-12):
            raise ArithmeticError()
        return (a, b)

    a, b = bridge(y, c)
    z = joint(new["atoms"])
    prod = independent(z)
    metrics = dict(
        energy=energy(z, (c, m)),
        independent=energy(prod, (c, m)),
        independent_sales=loss([(p, c1 / (1 - m1 / 100)) for p, (c1, m1) in prod], y),
    )
    for k, bag in [("prior", new["prior"]), ("ai", new["ai"]), ("v18", new["atoms"])]:
        cols = v18.project(bag)
        for col, truth in dict(cost=c, margin=m, inventory=i, turn=c / i).items():
            metrics[k + "_" + col] = loss(cols[col], truth)
        for col, event, fn in [
            ("build", i > i0, lambda Y, C, I: I > i0),
            ("expand", c / y < c0 / y0, lambda Y, C, I: C / Y < c0 / y0),
            (
                "clear",
                i < i0 and c / y > c0 / y0,
                lambda Y, C, I: I < i0 and C / Y > c0 / y0,
            ),
        ]:
            prob = sum(w for w, Y, C, I in bag if fn(Y, C, I))
            metrics[k + "_" + col] = (prob - int(event)) ** 2
        for idx, name in enumerate(("cost_effect", "margin_effect")):
            metrics[k + "_" + name] = loss(
                [(w, 100 * bridge(Y, C)[idx]) for w, Y, C, I in bag], 100 * (a, b)[idx]
            )
    if all(old["draws"]):
        base = [
            (p / 2, (C, M))
            for row in old["draws"]
            for (p, C), (_, M) in zip(row["cost"], row["margin"])
        ]
        metrics.update(
            v17_energy=energy(base, (c, m)),
            matched_v18=metrics["energy"],
            matched_ai=energy(joint(new["ai"]), (c, m)),
        )
    return metrics


def replay(data, labels, replies):
    rows = []
    history16 = [[], []]
    history17 = []

    def cutoff(t):
        return data[t["symbol"]]["rows"][t["i"]]["date"]

    for t in sorted(labels, key=cutoff):
        firm = data[t["symbol"]]
        j = t["i"]
        f = packet(firm, j)
        cut = cutoff(t)
        answers = {
            arm: [replies[k + "-" + str(x)][t["pos"]] for x in (0, 1)]
            for arm, k in t["keys"].items()
        }
        d, draws, bad, finite, old, new = assessment(
            f, answers, cut, history16, history17
        )
        n = sum(r["published"] < cut for r in rows)
        if any(x["selection"]["n"] != n for x in finite + [old]):
            raise ValueError("future feedback")
        target = firm["rows"][j + 1]
        pub = target["date"]
        if cut >= pub:
            raise ValueError("target date")
        y, c, i = [
            100 * target[k] / firm["rows"][j]["sales"]
            for k in ("sales", "cost", "metric")
        ]
        for bank, forecast in zip(history16, finite):
            bank.append(v16.settle(forecast, pub, y))
        history17.append(v17.settle(old, y, pub))
        rows.append(
            dict(
                **t,
                cut=cut,
                published=pub,
                past=n,
                y=y,
                c=c,
                m=100 * (1 - c / y),
                inventory=i,
                invalid=bad,
                scores={k: loss(x, y) for k, x in d.items()},
                intervals={k: interval(x, y) for k, x in d.items()},
                draws={k: [loss(x, y) for x in v] for k, v in draws.items()},
                metrics=mechanism(f, new, old, y, c, i),
                atoms=new["atoms"],
                v17_weight=old["selection"]["weight"],
                v16_weight=[x["used"] for x in finite],
            )
        )
    return rows


def averages(rows, key):
    return {
        k: mean(r[key][k] for r in rows if k in r[key])
        for k in sorted(set().union(*(r[key] for r in rows)))
    }


def summarize(rows, raw):
    issuers = {
        t: averages([r for r in rows if r["symbol"] == t], "scores")
        for t in sorted({r["symbol"] for r in rows})
    }
    if len(issuers) != 20 or any(
        sum(r["symbol"] == t for r in rows) != 5 for t in issuers
    ):
        raise ValueError("panel")
    rng = Random(1818)
    comparisons = {}
    for k, s in averages(rows, "scores").items():
        deltas = [x[k] - x["v18"] for x in issuers.values()]
        b = sorted(mean(rng.choices(deltas, k=len(deltas))) for _ in range(10000))
        stats = {
            j: mean(r["intervals"][k][j] for r in rows)
            for j in ("score", "cover", "width", "below", "above")
        }
        scores = sorted(r["scores"][k] for r in rows)
        comparisons[k] = dict(
            crps=s,
            delta=mean(deltas),
            ci=[b[249], b[9749]],
            wins=sum(r["scores"][k] > r["scores"]["v18"] + 1e-9 for r in rows),
            issuers=sum(x > 1e-9 for x in deltas),
            worst10=mean(scores[-10:]),
            **stats,
        )
    repeat = {}
    for arm in rows[0]["keys"]:
        keys = {r["keys"][arm] for r in rows}
        repeat[arm] = dict(
            tokens=sum(raw[k + "-" + str(i)]["tokens"] for k in keys for i in (0, 1)),
            invalid=sum(sum(r["invalid"][arm]) for r in rows),
            crps=[mean(r["draws"][arm][j] for r in rows) for j in (0, 1)],
        )
    return dict(
        comparisons=comparisons,
        issuers=issuers,
        rounds=[
            averages([r for r in rows if r["i"] == j], "scores") for j in range(8, 13)
        ],
        repeat=repeat,
        metrics=averages(rows, "metrics"),
        matched=sum("v17_energy" in r["metrics"] for r in rows),
        rows=rows,
    )


def score():
    data, labels, raw, replies = verified()
    return dict(
        seal=digest((ROOT / "seal.json").read_text()),
        **summarize(replay(data, labels, replies), raw),
    )


if __name__ == "__main__":
    print(
        json.dumps(score(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    )
