"""Replay the sealed paired experiment in strict publication order."""

from collections import Counter, defaultdict
import json
from statistics import mean
from random import Random
from math import isclose

from research_app.news_v14 import hybrid, mix
from research_app.news_v15 import route
from research_app import news_v16 as v16, news_v17 as v17
from research.news_v16.score import loss
from .trial import ROOT, build, digest, packet, read
from .diagnostics import extra

ARMS = ("native", "v15", "v16", "full", "masked")


def verified():
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    m = read("manifest.json")
    for f, h in m["files"].items():
        if digest((ROOT / f).read_text()) != h:
            raise ValueError("changed " + f)
    data = read("releases.json")
    prompts, labels = build(data)
    if prompts != read("prompts.json"):
        raise ValueError("changed inputs")
    replies = read("seal.json")
    if set(replies) != {k + "-" + str(i) for k in prompts for i in (0, 1)}:
        raise ValueError("keys")
    if len({v["thread_hash"] for v in replies.values()}) != len(replies):
        raise ValueError("reused session")
    decoded = {}
    for label in labels:
        for k in label["keys"].values():
            if len(enc.encode_ordinary(prompts[k])) != label["n"]:
                raise ValueError("input budget")
    for key, r in replies.items():
        k = key.split("-")[0]
        if not digest(prompts[k]) == m["hashes"][k] == r["sha"]:
            raise ValueError("answer mismatch")
        n = len(enc.encode_ordinary(r["reply"]))
        if n != r["tokens"] or r["allowed"] and n > m["cap"]:
            raise ValueError("budget mismatch")
        try:
            a = json.loads(r["reply"]) if r["allowed"] else None
        except ValueError:
            a = None
        decoded[key] = a if type(a) == list and len(a) == 4 else [None] * 4
    return data, labels, replies, decoded


def case(f, answers, cut, past16, past17):
    h = v16.history(f)
    native = [hybrid(h, json.dumps(rows)) for rows in answers["native"]]
    old = [route(h, json.dumps(rows), v16.terms(f)) for rows in answers["v15"]]
    finite = [
        v16.forecast(f, rows, cut, past16[i]) for i, rows in enumerate(answers["v16"])
    ]
    full = v17.forecast(f, answers["full"], cut, past17)
    masked = v17.assemble(f, answers["masked"])
    stat = full["stat"]
    w = full["selection"]["weight"]
    invalid = dict(
        native=["error" in x for x in native],
        v15=[bool(x["error"]) for x in old],
        v16=[x["invalid"] for x in finite],
        full=[not x for x in full["draws"]],
        masked=[not x for x in masked["draws"]],
    )
    draws = dict(
        native=[x["native"] for x in native],
        v15=[x["v15"] for x in old],
        v16=[x["final"] for x in finite],
    )
    for k, x in (("full", full), ("masked", masked)):
        draws[k] = [d["sales"] if d else stat for d in x["draws"]]
    dist = {k: v17.combine(ds) for k, ds in draws.items()}
    dist.update(
        empirical=old[0]["empirical"],
        stat=stat,
        v17=full["final"],
        fixed=mix(stat, full["ai"], 0.5),
        masked_policy=mix(stat, masked["ai"], w),
    )
    return full, finite, draws, dist, invalid


def replay(data, labels, decoded):
    prior16 = [[], []]
    prior17 = []
    out = []

    def cutoff(label):
        return data[label["symbol"]]["rows"][label["i"]]["date"]

    for item in sorted(labels, key=cutoff):
        firm = data[item["symbol"]]
        i = item["i"]
        f = packet(firm, i)
        cut = cutoff(item)
        answers = {
            arm: [decoded[k + "-" + str(j)][item["pos"]] for j in (0, 1)]
            for arm, k in item["keys"].items()
        }
        a, b, draws, dist, invalid = case(f, answers, cut, prior16, prior17)
        target = firm["rows"][i + 1]
        published = target["date"]
        base = firm["rows"][i]["sales"]
        y = target["sales"] * 100 / base
        c = target["cost"] * 100 / base
        m = 100 * (1 - c / y)
        for j in range(2):
            prior16[j].append(v16.settle(b[j], published, y))
        prior17.append(v17.settle(a, y, published))
        scores = {k: loss(d, y) for k, d in dist.items()}
        per_draw = {k: [loss(d, y) for d in ds] for k, ds in draws.items()}
        w = a["selection"]["weight"]
        actual_improvement = scores["stat"] - scores["v17"]
        q = prior17[-1]
        if not isclose(w * (q["a"] - w * q["b"]), actual_improvement, abs_tol=1e-9):
            raise ArithmeticError("quadratic mismatch")
        if a["selection"]["last"] and a["selection"]["last"] >= cut:
            raise ValueError("time leakage")
        components = {}
        for name, bags in [
            ("full", a["draws"]),
            ("v16", [x if not x["invalid"] else None for x in b]),
        ]:
            if all(bags):
                components[name] = dict(
                    cost=loss(v17.combine([z["cost"] for z in bags]), c),
                    margin_pp=loss(v17.combine([z["margin"] for z in bags]), m),
                )
        out.append(
            dict(
                **item,
                cut=cut,
                published=published,
                y=y,
                c=c,
                m=m,
                scores=scores,
                per_draw=per_draw,
                selection=a["selection"],
                proxy=a["reliability"],
                invalid=invalid,
                components=components,
                gain=actual_improvement,
                mask_gain=scores["masked"] - scores["full"],
                forecast=dist["v17"],
                scenarios=draws["full"]
            )
        )
    return out


def summary(cases):
    a = {k: mean(r["scores"][k] for r in cases) for k in cases[0]["scores"]}
    return dict(
        n=len(cases),
        crps=a,
        ai_gain=a["stat"] - a["v17"],
        mask_gain=a["masked"] - a["full"],
        policy_mask_gain=a["masked_policy"] - a["v17"],
        weight=mean(r["selection"]["weight"] for r in cases),
        wins={
            k: sum(r["scores"]["v17"] < r["scores"][k] - 1e-10 for r in cases)
            for k in a
        },
        ties={
            k: sum(abs(r["scores"]["v17"] - r["scores"][k]) < 1e-10 for r in cases)
            for k in a
        },
    )


def grouped(cases, key):
    groups = defaultdict(list)
    for r in cases:
        groups[key(r)].append(r)
    return {k: summary(groups[k]) for k in sorted(groups)}


def intervals(groups):
    rng = Random(1717)
    out = {}
    for k in ["native", "stat", "empirical", "v15", "v16", "fixed", "masked_policy"]:
        deltas = [r["crps"][k] - r["crps"]["v17"] for r in groups.values()]
        n = len(deltas)
        b = sorted(sum(rng.choices(deltas, k=n)) / n for _ in range(10000))
        out[k] = dict(
            delta=mean(deltas),
            interval=[b[249], b[9749]],
            wins=sum(x > 1e-10 for x in deltas),
        )
    return out


def score():
    data, labels, replies, decoded = verified()
    rows = replay(data, labels, decoded)
    cases = [r for r in rows if r["i"] > 8]
    if len(cases) != 80 or any(not r["published"].startswith("2026") for r in cases):
        raise ValueError("wrong cohort")
    issuers = grouped(cases, lambda r: r["symbol"])
    for r in rows:
        if sum(c["published"] < r["cut"] for c in rows) != r["selection"]["n"]:
            raise ValueError("training coverage")
    components = [r["components"] for r in cases if len(r["components"]) == 2]
    comp = (
        {
            k: {j: mean(x[k][j] for x in components) for j in ("cost", "margin_pp")}
            for k in ("full", "v16")
        }
        if components
        else {}
    )
    repeat = {}
    for k in ARMS:
        values = [r["per_draw"][k] for r in cases]
        keys = {r["keys"][k] for r in cases}
        repeat[k] = dict(
            first=mean(x[0] for x in values),
            second=mean(x[1] for x in values),
            gap=mean(abs(a - b) for a, b in values),
            pooling_gain=mean(mean(x) for x in values)
            - mean(r["scores"][k] for r in cases),
            invalid=sum(sum(r["invalid"][k]) for r in cases),
            test_tokens=sum(
                replies[key + "-" + str(j)]["tokens"] for key in keys for j in (0, 1)
            ),
        )
    valid = [r for r in cases if not any(r["invalid"]["full"] + r["invalid"]["masked"])]
    return dict(
        seal=digest((ROOT / "seal.json").read_text()),
        test=summary(cases),
        issuers=issuers,
        groups=grouped(cases, lambda r: r["selection"]["key"]),
        by_round=grouped(cases, lambda r: r["i"] - 8),
        paired=summary(valid) if valid else None,
        intervals=intervals(issuers),
        repeat=repeat,
        diagnostics=extra(data, cases, decoded),
        component_n=len(components),
        components=comp,
        invalid_all={k: sum(sum(r["invalid"][k]) for r in rows) for k in ARMS},
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(score(), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    )
