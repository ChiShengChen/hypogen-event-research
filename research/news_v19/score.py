"""Replay six strategies under matching visible-token and list-price allowances."""

from collections import Counter
import json
from math import isclose, isfinite
from random import Random
from statistics import mean
from research_app import news_v19 as engine
from research_app.news_v14 import verify, midpoint
from research_app.news_v15 import route
from research_app.news_v16 import history
from research_app.news_v17 import combine
from research_app.news_v18 import project
from research.news_v18.score import interval
from .trial import read, ROOT, digest, build, jobs, DRAWS, command, CAP
from .sources import packet

ARMS = ("stat", "det", "astra", "sol", "astra19", "sol19")
MODES = ("token", "price", "metered")


def verified():
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    m = read("manifest.json")
    data = read("releases.json")
    if (
        m["cap"] != CAP
        or m["draws"] != DRAWS
        or m["commands"] != {x: command(x) for x in DRAWS}
    ):
        raise ValueError("settings")
    for path, h in m["files"].items():
        if digest((ROOT / path).read_text()) != h:
            raise ValueError(path)
    p, labels = build(data)
    if p != read("prompts.json"):
        raise ValueError("input")
    raw = read("seal.json")
    if set(raw) != set(jobs(p)) or len({x["thread_hash"] for x in raw.values()}) != 250:
        raise ValueError("sessions")
    for t in labels:
        if any(len(enc.encode_ordinary(p[k])) != t["n"] for k in t["keys"].values()):
            raise ValueError("input budget")
    decoded = {}
    for key, a in raw.items():
        k, model, j = key.split("-")
        if not (a["model"] == model and digest(p[k]) == a["sha"] == m["hashes"][k]):
            raise ValueError(key)
        n = len(enc.encode_ordinary(a["reply"]))
        if n != a["tokens"] or a["allowed"] and n > CAP:
            raise ValueError("output cap")
        try:
            result = json.loads(a["reply"]) if a["allowed"] else None
        except ValueError:
            result = None
        decoded[key] = (
            result if type(result) == list and len(result) == 6 else [None] * 6
        )
    return data, labels, raw, decoded


def loss(d, y):
    # CDF integral plus independent weighted energy identity in one sorted pass.
    mass = moment = score = absolute = spread = 0.0
    x0 = min(0.0, y, *(x for _, x in d))  # Gross margins may be negative.
    for p, x in sorted(d, key=lambda t: t[1]):
        if not (isfinite(x) and 0 <= p <= 1):
            raise ValueError("support")
        score += mass**2 * max(0, min(x, y) - x0) + (1 - mass) ** 2 * max(
            0, x - max(x0, y)
        )
        absolute += p * abs(x - y)
        spread += p * (mass * x - moment)
        x0 = x
        mass += p
        moment += p * x
    score += max(0, y - x0)
    if not isclose(mass, 1, abs_tol=1e-10) or not isclose(
        score, absolute - spread, abs_tol=1e-8
    ):
        raise ArithmeticError("CRPS")
    return score


def cost(a):
    u = a["usage"]
    cache = u["cached_input_tokens"]
    return (
        (u["input_tokens"] - cache + 0.05 * cache + 5 * u["output_tokens"])
        * (8 if a["model"] == "astra" else 2)
        / 1e6
    )


def selection(t, raw, mode):
    keys = {
        m + suffix: [k + "-" + m + "-" + str(j) for j in range(n)]
        for m, n in DRAWS.items()
        for arm, suffix in [("native", ""), ("hybrid", "19")]
        for k in [t["keys"][arm]]
    }
    # Supplemental ledger: admit only prefixes fitting the largest first-draw
    # estimated spend in the same batch. No forecasts or outcomes involved.
    cap = max(cost(raw[v[0]]) for v in keys.values())
    for a, v in keys.items():
        if mode == "token":
            keys[a] = v[:1]
        elif mode == "metered":
            keys[a] = v[
                : max(
                    i
                    for i in range(1, len(v) + 1)
                    if sum(cost(raw[k]) for k in v[:i]) <= cap + 1e-10
                )
            ]
        elif mode != "price":
            raise ValueError(mode)
    return keys


def predict(f, answers):
    d = dict(stat=route(history(f), "", [])["statistical"])
    invalid = {}
    meta = {}
    for arm in ("astra", "sol"):
        ds = []
        invalid[arm] = []
        for row in answers[arm]:
            try:
                ds.append(verify(row))
                invalid[arm].append(False)
            except (ValueError, TypeError, ArithmeticError):
                ds.append([(1.0, midpoint(f["history"][-1]))])
                invalid[arm].append(True)
        d[arm] = combine(ds)
    for arm in ("det", "astra19", "sol19"):
        x = engine.forecast(f, answers.get(arm, []))
        d[arm] = x["final"]
        d[arm + "_paired"] = x["paired"]
        d[arm + "_product"] = x["product"]
        invalid[arm] = x["invalid"]
        meta[arm] = x
    return d, invalid, meta


def replay(data, labels, raw, decoded, mode):
    rows = []
    used = {k: set() for k in ARMS}
    for t in labels:
        company = data[t["symbol"]]
        i = t["i"]
        f = packet(company, i)
        ids = selection(t, raw, mode)
        for k, v in ids.items():
            used[k].update(v)
        answers = {k: [decoded[key][t["pos"]] for key in v] for k, v in ids.items()}
        d, invalid, meta = predict(f, answers)
        origin, target = company["rows"][i : i + 2]
        if target["date"] <= origin["date"]:
            raise ValueError("time")
        y, c, inv = [
            100 * target[k] / origin["sales"] for k in ("sales", "cost", "metric")
        ]
        actual = dict(cost=c, inventory=inv, margin=100 * (1 - c / y))
        metrics = {}
        for k, x in meta.items():
            cols = project(x["atoms"])
            for field, v in actual.items():
                metrics[k + "_" + field] = loss(cols[field], v)
        scores = {k: loss(bag, y) for k, bag in d.items()}
        rows.append(
            dict(
                **t,
                cut=origin["date"],
                published=target["date"],
                y=y,
                **actual,
                invalid=invalid,
                scores=scores,
                metrics=metrics,
                intervals={k: interval(d[k], y) for k in ARMS},
                weight={k: v["weight"] for k, v in meta.items()},
                draws={k: len(v) for k, v in ids.items()}
            )
        )
    usage = {}
    for k, v in used.items():
        calls = [raw[key] for key in sorted(v)]
        usage[k] = dict(
            calls=len(calls),
            visible=sum(z["tokens"] for z in calls),
            estimated_usd=sum(cost(z) for z in calls),
            invalid=sum(sum(r["invalid"].get(k, [])) for r in rows),
            **{
                f: sum(z["usage"].get(f, 0) for z in calls)
                for f in (
                    "input_tokens",
                    "cached_input_tokens",
                    "output_tokens",
                    "reasoning_output_tokens",
                )
            }
        )
    return rows, usage


def means(rows, k):
    return {x: mean(r[k][x] for r in rows) for x in rows[0][k]}


def paired(rows, groups, a, b):
    d = [v[b] - v[a] for v in groups.values()]
    rng = Random(1919)
    bts = sorted(sum(rng.choices(d, k=len(d))) / len(d) for _ in range(10000))
    diff = [r["scores"][b] - r["scores"][a] for r in rows]
    return dict(
        gain=mean(diff),
        ci=[bts[249], bts[9749]],
        wins=sum(x > 1e-9 for x in diff),
        ties=sum(abs(x) <= 1e-9 for x in diff),
        issuers=sum(x > 1e-9 for x in d),
    )


def summary(rows, usage):
    groups = {
        t: means([r for r in rows if r["symbol"] == t], "scores")
        for t in sorted({r["symbol"] for r in rows})
    }
    if len(groups) != 30 or any(
        n != 5 for n in Counter(r["symbol"] for r in rows).values()
    ):
        raise ValueError("panel")
    comparisons = [
        ("astra19", "sol"),
        ("astra19", "astra"),
        ("sol19", "sol"),
        ("sol19", "astra19"),
        ("astra", "sol"),
        ("det", "stat"),
    ]
    for k in ("astra19", "sol19"):
        comparisons.extend([(k, "det"), (k, k + "_product"), (k, k + "_paired")])
    risk = {
        k: {
            **{
                name: mean(r["intervals"][k][name] for r in rows)
                for name in ("cover", "width", "score", "below", "above")
            },
            "worst15": mean(sorted(r["scores"][k] for r in rows)[-15:]),
        }
        for k in ARMS
    }
    good = [r for r in rows if not any(any(v) for v in r["invalid"].values())]
    return dict(
        scores=means(rows, "scores"),
        usage=usage,
        risk=risk,
        metrics=means(rows, "metrics"),
        comparisons={
            a + "_vs_" + b: paired(rows, groups, a, b) for a, b in comparisons
        },
        issuers=groups,
        rounds=[
            means([r for r in rows if r["i"] == i], "scores") for i in range(8, 13)
        ],
        complete=dict(n=len(good), scores=means(good, "scores") if good else {}),
        rows=rows,
    )


def score():
    args = verified()
    return dict(
        seal=digest((ROOT / "seal.json").read_text()),
        **{m: summary(*replay(*args, m)) for m in MODES}
    )


if __name__ == "__main__":
    print(
        json.dumps(score(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    )
