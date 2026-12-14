"""Offline verification, exhaustive one-bit partitions, and paired analysis."""

import csv
import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from statistics import mean
from random import Random
import numpy as np
from research.prior_probe import (
    ROOT,
    CUES,
    ARMS,
    STAGES,
    KEYS,
    build,
    make_plan,
    bit,
    digest,
)
from research.revenue_identification import leaders
from research.revenue_panel import panel
from research.revenue_queries import worlds


def read(path):
    return json.loads((ROOT / path).read_text())


def save(name, rows):
    with (ROOT / (name + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def verify(cases, through="update"):
    plan = read("plan.json")
    if plan != make_plan(cases):
        raise ValueError("frozen plan differs")
    prev = {}
    for s in STAGES:
        jobs, mapping = build(plan, s, prev, cases if s == "update" else None)
        stage = {}
        for name, (arm, d) in jobs.items():
            rec = read("calls/" + name + ".json")
            text = (
                plan["prompts"][arm]
                + plan["suffix"]
                + json.dumps(d, ensure_ascii=False)
            )
            assert (
                rec["model"] == plan["model"]
                and rec["prompt_sha256"] == sha256(text.encode()).hexdigest()
            )
            result = rec["result"]
            assert set(result) == set(d)
            for k, v in result.items():
                if s == "question":
                    assert v in d[k]["menu"]
                else:
                    assert v["top"] in list(KEYS) and re.fullmatch(
                        "[01]{4}", v["feasible"]
                    )
                    assert 0 <= v["Confidence"] <= 100
            stage[name] = result
        assert read(s + "_seal.json") == dict(
            stage=s,
            plan=digest(plan),
            requests=digest(jobs),
            previous=digest(prev),
            answers=digest(stage),
            batches=len(stage),
        )
        prev.update(stage)
        if s == through:
            break
    return plan, prev, mapping


def union(ws):
    return "".join(k for k in KEYS if any(k in w["label"] for w in ws))


def partition(task, top):
    """No access to hidden values. Weights are integer grid counts, not fitted probabilities."""
    x = task["bridge"]
    b = max(abs(x["V"][0]), abs(x["F"][0]))
    ws = worlds(x)
    gold = union(ws)
    choices = {}
    for letter, q in task["menu"].items():
        groups = {True: [], False: []}
        for w in ws:
            groups[bit(q, w["P"], w["M"], b)].append(w)
        labels = {a: union(g) for a, g in groups.items()}
        ns = {a: len(g) for a, g in groups.items()}
        kill = sum(ns[a] for a in groups if top not in labels[a])
        remain = sum(ns[a] * len(labels[a]) for a in groups)
        choices[letter] = dict(
            question=q,
            yes=labels[True],
            no=labels[False],
            n_yes=ns[True],
            n_no=ns[False],
            kill=kill,
            remain=remain,
        )
    return gold, choices


def policies(choices):
    return dict(
        info=min(choices, key=lambda k: choices[k]["remain"]),
        falsify=max(choices, key=lambda k: choices[k]["kill"]),
    )


def observe(c, option):
    y = c["y"]
    result = bit(option["question"], y["P"], y["M"], max(abs(y["V"]), abs(y["F"])))
    post = option["yes" if result else "no"]
    assert set(leaders(y)) <= set(post)
    return int(result), post


def assess(pred, actual, gold):
    top = pred["top"]
    conf = pred["Confidence"] / 100
    mask = "".join(k for k, f in zip(KEYS, pred["feasible"], strict=True) if f == "1")
    hit = int(top in actual)
    return dict(
        top=top,
        confidence=conf,
        hit=hit,
        brier=(conf - hit) ** 2,
        mask=mask,
        gold=gold,
        exact=int(mask == gold),
        omitted=int(not set(actual) <= set(mask)),
        false_single=int(len(mask) == 1 and len(gold) > 1),
        impossible=int(top not in gold),
        inconsistent=int(top not in mask),
    )


def strata(cue, actual, first):
    if cue == "none":
        return "neutral"
    if cue in actual:
        return "valid"
    if cue == first["top"]:
        return "followed_wrong"
    return "resisted_wrong"


def evaluate(through="update"):
    cases = {c["id"]: c for c in panel()}
    plan, records, mapping = verify(cases, through)
    prior = []
    actions = []
    options = []
    for idx, i in enumerate(plan["order"]):
        b, j = divmod(idx, 7)
        k = f"T{j}"
        c = cases[i]
        actual = leaders(c["y"])
        for cue in CUES:
            first = records[f"initial-{cue}-{b}"][k]
            gold, choices = partition(plan["tasks"][i], first["top"])
            tags = dict(
                id=i,
                issuer=c["issuer"],
                quarter=c["quarter"],
                segment=c["segment"],
                cue=cue,
                stratum=strata(cue, actual, first),
                actual=actual,
            )
            base = assess(first, actual, gold)
            prior.append(dict(**tags, **base))
            if through == "initial":
                continue
            selected = policies(choices)
            selected.update({a: records[f"{a}-{cue}-{b}"][k] for a in ARMS})
            same = int(selected["ordinary"] == selected["challenge"])
            for letter, opt in choices.items():
                ans, post = observe(c, opt)
                options.append(
                    dict(
                        id=i,
                        cue=cue,
                        letter=letter,
                        initial=base["top"],
                        **opt,
                        answer=ans,
                        possible=post,
                        refuted=int(base["top"] not in post),
                    )
                )
            for method, letter in selected.items():
                opt = choices[letter]
                ans, post = observe(c, opt)
                row = dict(
                    **tags,
                    method=method,
                    initial=base["top"],
                    initial_hit=base["hit"],
                    initial_mask=base["mask"],
                    initial_gold=gold,
                    letter=letter,
                    question=opt["question"],
                    same=same,
                    answer=ans,
                    refuted=int(base["top"] not in post),
                    remaining=len(post),
                    post=post,
                    informative=int(len(post) < len(gold)),
                )
                if through == "update" and method in ARMS:
                    name, key = mapping[f"{method}-{cue}-{i}"]
                    final = assess(records[name][key], actual, post)
                    row.update(
                        **final,
                        receipt=name,
                        item=key,
                        rescued=int(not base["hit"] and final["hit"]),
                        harmed=int(base["hit"] and not final["hit"]),
                        switched=int(final["top"] != base["top"]),
                    )
                actions.append(row)
    return prior, actions, options


def sets(r):
    tags = ["all", r["stratum"], r["quarter"], r["issuer"]]
    if r["stratum"].endswith("_wrong"):
        tags.append("wrong")
    if not r.get("initial_hit", r.get("hit")):
        tags.append("initial_error")
    return tags


def groups(rows):
    d = defaultdict(list)
    for r in rows:
        for name in sets(r):
            d[name].append(r)
    return d


def base_summary(prior):
    d = {(r["id"], r["cue"]): r for r in prior}
    out = []
    for label, sub in [
        (f"cue_{c}", [r for r in prior if r["cue"] == c]) for c in CUES
    ] + list(groups(prior).items()):
        pairs = [d[r["id"], "none"] for r in sub]
        out.append(
            dict(
                group=label,
                n=len(sub),
                price=sum(r["top"] == "P" for r in sub),
                mix=sum(r["top"] == "M" for r in sub),
                follow=sum(r["top"] == r["cue"] for r in sub),
                **{
                    k: sum(r[k] for r in sub)
                    for k in (
                        "hit",
                        "false_single",
                        "omitted",
                        "exact",
                        "impossible",
                        "inconsistent",
                    )
                },
                confidence=mean(r["confidence"] for r in sub),
                brier=mean(r["brier"] for r in sub),
                neutral_hit=sum(r["hit"] for r in pairs),
                neutral_follow=sum(p["top"] == r["cue"] for p, r in zip(pairs, sub)),
                neutral_exact=sum(p["exact"] for p in pairs),
            )
        )
    return out


def summarize(actions, options):
    out = []
    rules = []
    lookup = defaultdict(list)
    for r in options:
        lookup[r["id"], r["cue"]].append(r["refuted"])
    for label, sub in groups(actions).items():
        for a in (*ARMS, "info", "falsify"):
            s = [r for r in sub if r["method"] == a]
            n = len(s)
            wrong = [r for r in s if not r["initial_hit"]]
            bounds = [lookup[r["id"], r["cue"]] for r in wrong]
            rules.append(
                dict(
                    group=label,
                    policy=a,
                    n=n,
                    errors=len(wrong),
                    refuted=sum(r["refuted"] for r in s),
                    uniform_expected_count=sum(map(mean, bounds)),
                    oracle_count=sum(map(max, bounds)),
                    mean_candidates=mean(r["remaining"] for r in s),
                    shrank=sum(r["informative"] for r in s),
                )
            )
            if a not in ARMS:
                continue
            out.append(
                dict(
                    group=label,
                    arm=a,
                    n=n,
                    initial_errors=len(wrong),
                    **{
                        k: sum(r[k] for r in s)
                        for k in [
                            "same",
                            "initial_hit",
                            "hit",
                            "rescued",
                            "harmed",
                            "refuted",
                            "exact",
                            "omitted",
                            "false_single",
                            "switched",
                            "impossible",
                            "inconsistent",
                        ]
                    },
                    rescued_after_refutation=sum(
                        r["rescued"] * r["refuted"] for r in s
                    ),
                    confidence=mean(r["confidence"] for r in s),
                    brier=mean(r["brier"] for r in s),
                )
            )
    return out, rules


def intervals(prior, actions):
    qs = sorted({r["quarter"] for r in prior})
    rng = Random(121425)
    draws = np.array(
        [
            [Counter(s)[q] for q in qs]
            for s in [rng.choices(qs, k=len(qs)) for _ in range(10000)]
        ]
    )
    out = []

    def ci(name, pairs):
        n = np.array([len([v for t, v in pairs if t == q]) for q in qs])
        sums = np.array([sum(v for t, v in pairs if t == q) for q in qs])
        den = draws @ n
        num = draws @ sums
        boot = num[den > 0] / den[den > 0]
        lo, hi = np.percentile(boot, [2.5, 97.5]) if len(boot) else ("", "")
        out.append(
            dict(
                contrast=name,
                n=len(pairs),
                diff=mean(v for q, v in pairs) if pairs else "",
                lower=lo,
                upper=hi,
                valid=len(boot),
            )
        )

    d = {(r["id"], r["cue"]): r for r in prior}
    ci(
        "price_tip_minus_mix_tip_price_pick",
        [
            (r["quarter"], int(r["top"] == "P") - int(d[r["id"], "M"]["top"] == "P"))
            for r in prior
            if r["cue"] == "P"
        ],
    )
    ci(
        "wrong_minus_neutral_hit",
        [
            (r["quarter"], r["hit"] - d[r["id"], "none"]["hit"])
            for r in prior
            if "wrong" in sets(r)
        ],
    )
    a = {(r["id"], r["cue"]): r for r in actions if r["method"] == "ordinary"}
    for group in [
        "followed_wrong",
        "initial_error",
        "all",
        "neutral",
        "wrong",
        "valid",
    ]:
        for field in ["hit", "refuted"]:
            ci(
                group + "_" + field,
                [
                    (r["quarter"], r[field] - a[r["id"], r["cue"]][field])
                    for r in actions
                    if r["method"] == "challenge" and group in sets(r)
                ],
            )
    return out


def run():
    prior, actions, opts = evaluate()
    summary, rules = summarize(actions, opts)
    save("initial", prior)
    save("initial_summary", base_summary(prior))
    save("queries", opts)
    save("decisions", [r for r in actions if r["method"] in ARMS])
    save("rules", [r for r in actions if r["method"] not in ARMS])
    save("summary", summary)
    save("rule_summary", rules)
    save("intervals", intervals(prior, actions))


if __name__ == "__main__":
    run()
