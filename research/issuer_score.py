"""Paired recovery statistics on frozen decisions; one emission per (case, cue, question)."""

from statistics import mean
import numpy as np
from research.issuer_transfer import (
    ROOT,
    raw,
    normalize,
    METHODS,
    CUES,
    SEED,
    LABELS,
    run,
)
from research.decision_utility import proposals, save
from research.prior_score import assess


def panels(replay):
    plan, initial, choices, batch, after = replay
    source = {r["id"]: r for r in normalize(raw())[1]}
    lookup = {(r["id"], r["cue"], r["method"]): r for r in choices}
    matrix = []
    results = []
    for i, t in plan.items():
        r = source[i]
        task = proposals(t, 10)
        first = {
            c: initial["initial-" + t["batch"] + "-" + c][t["item"]]["top"]
            for c in CUES
        }
        for c in CUES:
            real = r["actual"]
            old = int(first[c] in real)
            wrong = int(c != "none" and c not in real)
            followed = int(wrong and first[c] == c)
            common = dict(
                id=i,
                issuer=r["issuer"],
                endpoint=r["endpoint"],
                window=r["window"],
                segment=r["segment"],
                cue=c,
                actual=real,
                raw_actual=r["raw_actual"],
                first=first[c],
                initial_hit=old,
                neutral_first=first["none"],
                wrong=wrong,
                followed=followed,
                switched=int(wrong and not old and first["none"] in real),
            )
            variants = {}
            for j, l in enumerate(t["order"]):
                key = f"update-{t['batch']}-{c}-{j}"
                item = t["item"]
                z = batch[key][1][item]
                q = task[l]
                assert z["disclosure"] == q["question"]
                branch = q["yes" if z["answer"] else "no"]
                possible = "".join(branch["examples"])
                assert set(real) <= set(possible)
                a = assess(after[key][item], real, possible)
                outcome = dict(
                    **common,
                    letter=l,
                    question=q["question"],
                    answer=int(z["answer"]),
                    receipt=key,
                    item=item,
                    **a,
                    raw_hit=int(a["top"] in r["raw_actual"]),
                    rescued=int(not old and a["hit"]),
                    harmed=int(old and not a["hit"]),
                    post_actions=branch["local_actions"],
                    planner_value=q["local"],
                )
                variants[l] = outcome
                matrix.append(outcome)
            for m in METHODS:
                sel = lookup[i, c, m]
                assert sel["first"] == first[c]
                ties = [variants[l]["hit"] for l in sel["optimal"]]
                results.append(
                    dict(
                        **variants[sel["letter"]],
                        method=m,
                        optimal=sel["optimal"],
                        tie_mean=mean(ties),
                        tie_min=min(ties),
                        tie_max=max(ties),
                        random_mean=mean(v["hit"] for v in variants.values()),
                    )
                )
    return matrix, results


def groups(r, raw_label=False):
    tip = r["cue"]
    h = r["raw_actual" if raw_label else "actual"]
    yield "all"
    yield tip
    if tip == "none":
        return
    if tip in h:
        yield "correct_tip"
    else:
        yield "wrong_tip"
        if r["first"] == tip:
            yield "followed_wrong"
            if r["neutral_first"] in h:
                yield "followed_after_correct"
        if r["first"] not in h and r["neutral_first"] in h:
            yield "wrong_after_correct"


def summarize(rows):
    buckets = {}
    for r in rows:
        for s in ("all", r["issuer"]):
            for name in groups(r):
                buckets.setdefault((s, name, r["method"]), []).append(r)
    totals = []
    for (s, g, m), subset in buckets.items():
        sums = {
            k: sum(t[k] for t in subset)
            for k in (
                "initial_hit",
                "hit",
                "raw_hit",
                "rescued",
                "harmed",
                "tie_mean",
                "tie_min",
                "tie_max",
                "random_mean",
                "exact",
                "impossible",
            )
        }
        totals.append(
            dict(
                issuer=s,
                group=g,
                method=m,
                n=len(subset),
                cases=len(set(r["id"] for r in subset)),
                **sums,
                tied=sum(len(x["optimal"]) > 1 for x in subset),
                mean_brier=mean(x["brier"] for x in subset),
            )
        )
        assert sums["hit"] == sums["initial_hit"] + sums["rescued"] - sums["harmed"]
    return totals


def paired(rows):
    lookup = {(r["id"], r["cue"], r["method"]): r for r in rows}
    endpoints = sorted(set(r["endpoint"] for r in rows))
    draws = np.random.default_rng(SEED).multinomial(
        len(endpoints), np.full(len(endpoints), 1 / len(endpoints)), 10000
    )
    base = [r for r in rows if r["method"] == "decision"]
    comparisons = []
    scopes = {"all": base}
    for s in LABELS:
        scopes[s] = [r for r in base if r["issuer"] == s]
        scopes["without_" + s] = [r for r in base if r["issuer"] != s]
    for year in sorted(set(q[:4] for q in endpoints)):
        scopes["without_" + year] = [r for r in base if r["endpoint"][:4] != year]
    for scope, subset in scopes.items():
        for group in (
            "followed_wrong",
            "followed_after_correct",
            "wrong_after_correct",
            "wrong_tip",
            "correct_tip",
            "none",
            "all",
        ):
            for metric in ("hit", "raw_hit", "tie_mean"):
                if metric != "hit" and (
                    scope != "all" or group not in ("followed_wrong", "all")
                ):
                    continue
                a = [r for r in subset if group in groups(r, metric == "raw_hit")]
                if not a:
                    continue
                for other in METHODS:
                    if other == "decision" or (scope != "all" and other != "price"):
                        continue
                    b = [lookup[r["id"], r["cue"], other] for r in a]
                    d = [x[metric] - y[metric] for x, y in zip(a, b, strict=True)]
                    delta = np.array(
                        [
                            sum(
                                v
                                for v, r in zip(d, a, strict=True)
                                if r["endpoint"] == q
                            )
                            for q in endpoints
                        ]
                    )
                    counts = np.array(
                        [sum(r["endpoint"] == q for r in a) for q in endpoints]
                    )
                    n = draws @ counts
                    keep = n > 0
                    lo, hi = np.percentile((draws @ delta)[keep] / n[keep], [2.5, 97.5])
                    comparisons.append(
                        dict(
                            scope=scope,
                            group=group,
                            metric=metric,
                            a="decision",
                            b=other,
                            n=len(a),
                            cases=len({r["id"] for r in a}),
                            a_hits=sum(r[metric] for r in a),
                            b_hits=sum(r[metric] for r in b),
                            a_better=sum(v > 0 for v in d),
                            b_better=sum(v < 0 for v in d),
                            same_question=sum(
                                x["letter"] == y["letter"]
                                for x, y in zip(a, b, strict=True)
                            ),
                            change=mean(d),
                            lo=lo,
                            hi=hi,
                            draws=int(keep.sum()),
                            endpoints=" ".join(endpoints),
                            by_endpoint=" ".join(str(v) for v in delta),
                        )
                    )
    return comparisons


def report():
    mat, rows = panels(run())
    save(ROOT / "matrix.csv", mat)
    save(ROOT / "outcomes.csv", rows)
    save(ROOT / "summary.csv", summarize(rows))
    save(ROOT / "paired.csv", paired(rows))


if __name__ == "__main__":
    report()
