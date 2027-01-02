"""Score a complete sealed run, updating labels only after public filing."""

import json
from collections import Counter, defaultdict
from math import isclose
from random import Random
from statistics import mean

from research_app.news_v11 import crps
from research_app.news_v14 import hybrid, mix
from research_app.news_v15 import route
from research_app.news_v16 import forecast, history, menu, settle, terms
from research.news_v14.score import integral
from .trial import ROOT, build, digest, packet, read


def verified():
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    data = read("releases.json")
    m = read("manifest.json")
    for f, h in m["files"].items():
        if digest((ROOT / f).read_text()) != h:
            raise ValueError("changed input " + f)
    prompts, labels = build(data)
    if prompts != read("prompts.json"):
        raise ValueError("prompts")
    replies = read("seal.json")
    if set(replies) != set(prompts):
        raise ValueError("batch count")
    decoded = {}
    for k, row in replies.items():
        if not digest(prompts[k]) == m["hashes"][k] == row["sha"]:
            raise ValueError("prompt digest")
        if len(enc.encode_ordinary(row["reply"])) != row["tokens"]:
            raise ValueError("token mismatch")
        if row["tokens"] > m["cap"] and row["allowed"]:
            raise ValueError("over budget")
        try:
            a = json.loads(row["reply"]) if row["allowed"] else None
        except ValueError:
            a = None
        decoded[k] = a if type(a) == list and len(a) == 4 else [None] * 4
    for label in labels:
        if any(
            len(enc.encode_ordinary(prompts[k])) != label["n"]
            for k in label["keys"].values()
        ):
            raise ValueError("input budget")
    return data, labels, decoded, replies


def evaluate(f, answers, cut, records):
    h = history(f)
    a = hybrid(h, json.dumps(answers["native"]))
    b = route(h, json.dumps(answers["v15"]), terms(f))
    v = forecast(f, answers["bridge"], cut, records)
    # Freeze the full policy's assignment. Masking changes only the proposed distribution.
    z = forecast(f, answers["masked"], cut, records)
    stat = v["stat"]
    dist = dict(
        native=a["native"],
        empirical=a["empirical"],
        stat=stat,
        v15=b["v15"],
        raw=v["ai"],
        half=mix(stat, v["ai"], 0.5),
        v16=v["final"],
        masked=z["ai"],
        masked_policy=mix(stat, z["ai"], v["selection"]["weight"]),
        guide=a["guide"],
    )
    invalid = dict(
        native="error" in a,
        v15=bool(b["error"]),
        bridge=v["invalid"],
        masked=z["invalid"],
    )
    return v, dist, invalid, b["ai_weight"]


def loss(d, y):
    s = crps(d, y)
    if not isclose(s, integral(d, y), abs_tol=1e-9):
        raise ArithmeticError((d, y))
    return s


def replay(data, labels, decoded):
    records = []
    out = []

    def date_of(item):
        return data[item["symbol"]]["rows"][item["i"]]["date"]

    for item in sorted(labels, key=date_of):
        t, i = item["symbol"], item["i"]
        f = packet(data[t], i)
        cut = date_of(item)
        answers = {k: decoded[key][item["pos"]] for k, key in item["keys"].items()}
        past = [r for r in records if r["published"] < cut]
        v, d, invalid, w15 = evaluate(f, answers, cut, past)
        # First access to the target in this individual forecast.
        series = data[t]["rows"]
        target = series[i + 1]
        y = 100 * target["sales"] / series[i]["sales"]
        c = 100 * target["cost"] / series[i]["sales"]
        m = 100 * (1 - target["cost"] / target["sales"])
        records.append(settle(v, target["date"], y))
        scores = {k: loss(x, y) for k, x in d.items()}
        components = None
        if not v["invalid"]:
            components = dict(
                cost=loss(v["cost"], c),
                margin_pp=loss(v["margin"], m),
                cost_hold=abs(c - f["history"][-1][3]),
                margin_hold=abs(m - (100 - f["history"][-1][3])),
            )
        out.append(
            dict(
                **item,
                cut=cut,
                published=target["date"],
                y=y,
                cost=c,
                margin_pp=m,
                last_training=max((r["published"] for r in past), default=None),
                selection=v["selection"],
                used=v["used"],
                v15_weight=w15,
                invalid=invalid,
                component_scores=components,
                scores=scores,
                gain=scores["stat"] - scores["v16"],
                mask_gain=scores["masked"] - scores["raw"],
                distributions=d
            )
        )
    return out


def summary(cases):
    scores = [r["scores"] for r in cases]
    means = {k: mean(s[k] for s in scores) for k in scores[0]}
    return dict(
        n=len(cases),
        crps=means,
        wins={k: sum(s["v16"] < s[k] - 1e-10 for s in scores) for k in means},
        ties={k: sum(abs(s["v16"] - s[k]) < 1e-10 for s in scores) for k in means},
        ai_gain=means["stat"] - means["v16"],
        mask_gain=means["masked"] - means["raw"],
        policy_mask_gain=means["masked_policy"] - means["v16"],
        weights=dict(Counter(str(r["used"]) for r in cases)),
    )


def grouped(cases, key):
    groups = defaultdict(list)
    for r in cases:
        groups[key(r)].append(r)
    return {k: summary(groups[k]) for k in sorted(groups)}


def sensitivity(issuers):
    """Secondary paired resampling, not a substitute for new cohorts."""
    rng = Random(1640)
    out = {}
    for k in ("native", "empirical", "v15", "stat", "half", "masked_policy"):
        gains = [v["crps"][k] - v["crps"]["v16"] for v in issuers.values()]
        n = len(gains)
        draws = sorted(sum(rng.choices(gains, k=n)) / n for _ in range(10000))
        omit = [(sum(gains) - g) / (n - 1) for g in gains]
        out[k] = dict(
            gain=mean(gains),
            wins=sum(x > 1e-10 for x in gains),
            descriptive_interval=[draws[249], draws[9749]],
            omit_one=[min(omit), max(omit)],
        )
    return out


def score():
    data, labels, decoded, replies = verified()
    cases = replay(data, labels, decoded)
    issuers = grouped(cases, lambda r: r["symbol"])
    components = [r["component_scores"] for r in cases if r["component_scores"]]
    arms = list(labels[0]["keys"])
    return dict(
        seal=digest((ROOT / "seal.json").read_text()),
        all=summary(cases),
        invalid={k: sum(r["invalid"][k] for r in cases) for k in arms},
        visible={
            k: sum(replies[x]["tokens"] for x in sorted({r["keys"][k] for r in cases}))
            for k in arms
        },
        component_n=len(components),
        component_mean=(
            {k: mean(c[k] for c in components) for k in components[0]}
            if components
            else {}
        ),
        sensitivity=sensitivity(issuers),
        by_issuer=issuers,
        by_condition=grouped(cases, lambda r: r["selection"]["key"]),
        by_round=grouped(cases, lambda r: str(r["i"] - 3)),
        by_field=grouped(cases, lambda r: data[r["symbol"]]["field"]),
        cases=cases,
    )


if __name__ == "__main__":
    print(
        json.dumps(score(), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    )
