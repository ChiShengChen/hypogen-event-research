"""Matched scores from archived model calls, clustered on calendar year."""

from collections import Counter
import numpy as np

from research.magnitude_transfer import ROOT, SEED, ARMS, CUES, read_cases, run
from research.decision_utility import save
from research.revenue_identification import leaders


def collect(replay, cases=None):
    plan, first, choices, groups, index, after = replay
    if cases is None:
        cases, _ = read_cases()
    if set(plan) != set(cases) or len(index) != sum(
        map(len, (set(v.values()) for v in choices.values()))
    ):
        raise ValueError("choice coverage mismatch")
    for i, r in cases.items():
        t = plan[i]
        item = t["item"]
        h = leaders(r["y"])
        guesses = {
            c: first["initial-" + t["batch"] + "-" + c][item]["top"] for c in CUES
        }
        for c in CUES:
            k = guesses[c]
            wrong = c != "none" and c not in h
            follow = wrong and k == c
            row = dict(
                id=i,
                issuer=r["issuer"],
                year=r["year"],
                window=r["window"],
                segment=r["segment"],
                actual=h,
                cue=c,
                first=k,
                initial_hit=int(k in h),
                neutral_first=guesses["none"],
                followed=int(follow),
                strict=int(follow and guesses["none"] in h),
                changed=int(choices[i, c]["native"] != choices[i, c]["threshold"]),
            )
            for arm in ARMS:
                q = choices[i, c][arm]
                name, key = index[i, c, q]
                data = groups[name][1][key]
                pred = after[name][key]
                if data["disclosure"] != q or data["first"]["top"] != k:
                    raise ValueError("unmatched disclosure")
                for suffix, value in dict(
                    q=q,
                    answer=int(data["answer"]),
                    top=pred["top"],
                    hit=int(pred["top"] in h),
                    confidence=pred["Confidence"],
                    call=name,
                    item=key,
                ).items():
                    row[arm + "_" + suffix] = value
            yield row


def strata(rows):
    yield "all", rows
    for s in ("changed", "followed", "strict", "initial_hit"):
        yield s, [r for r in rows if r[s]]
    for label, allowed in (("visible_unique", "VF"), ("hidden_unique", "PM")):
        yield label, [
            r for r in rows if len(r["actual"]) == 1 and r["actual"] in allowed
        ]
    for col in ("cue", "issuer", "year"):
        for value in sorted(set(r[col] for r in rows)):
            yield col + "_" + value, [r for r in rows if r[col] == value]
    for k in ("P", "V", "M", "F", "tie"):
        yield "leader_" + k, [
            r for r in rows if (r["actual"] if len(r["actual"]) == 1 else "tie") == k
        ]
    for yr in sorted(set(r["year"] for r in rows)):
        yield "omit_" + yr, [r for r in rows if r["year"] != yr]


def compare(group, rows, control):
    n = len(rows)
    years = sorted(set(r["year"] for r in rows))
    diffs = [r["threshold_hit"] - r[control + "_hit"] for r in rows]
    out = dict(
        group=group,
        control=control,
        n=n,
        sources=len(set(r["id"] for r in rows)),
        years=len(years),
        initial=sum(r["initial_hit"] for r in rows),
        changed=sum(r["changed"] for r in rows),
    )
    for a in ARMS:
        out[a] = sum(r[a + "_hit"] for r in rows)
        out[a + "_lost"] = sum(r["initial_hit"] and not r[a + "_hit"] for r in rows)
    out.update(
        wins=diffs.count(1),
        losses=diffs.count(-1),
        ties=diffs.count(0),
        delta_pp=round(100 * sum(diffs) / n, 6) if n else "",
        low_pp="",
        high_pp="",
    )
    if group == "all":
        sums = np.array(
            [
                sum(d for r, d in zip(rows, diffs, strict=True) if r["year"] == y)
                for y in years
            ]
        )
        sizes = np.array([sum(r["year"] == y for r in rows) for y in years])
        ix = np.random.default_rng(SEED).integers(len(years), size=(10000, len(years)))
        ci = np.percentile(
            100 * sums[ix].sum(axis=1) / sizes[ix].sum(axis=1), [2.5, 97.5]
        )
        out.update(low_pp=round(float(ci[0]), 6), high_pp=round(float(ci[1]), 6))
    return out


def score():
    replay = run()
    rows = list(collect(replay))
    summary = [compare(g, t, c) for g, t in strata(rows) for c in ("native", "price")]
    if len(rows) != len(set((r["id"], r["cue"]) for r in rows)) or len(rows) != 3 * len(
        replay[0]
    ):
        raise ValueError("duplicate or incomplete panel")
    save(ROOT / "outcomes.csv", rows)
    save(ROOT / "summary.csv", summary)
    print("unique one-bit answers", len(replay[4]), "batches", len(replay[3]))
    print("native queries", Counter(r["native_q"] for r in rows))
    print(*summary[:2], sep="\n")
    return rows, summary


if __name__ == "__main__":
    score()
