"""Independent scoring and paired inference. No model calls. Reject missing or mixed receipts."""

import argparse
import csv
import itertools
import json
import statistics
from collections import Counter
from pathlib import Path
import numpy as np

from design import (
    GRID,
    RULES,
    ARMS,
    SHARE,
    bank,
    dump,
    effect,
    errors,
    predict,
    witnesses,
)
from runner import replay, HERE, MODELS

RESULTS = HERE / "results"


def savecsv(path, data):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def full_solution(t):
    # No access to S or T membership. At x the true label switches exactly once.
    k = [sum(effect(t, x, y) <= 0 for y in range(11)) for x in range(11)]

    def lower_median(seq):
        return sorted(seq)[(len(seq) - 1) // 2]

    options = []
    for s in range(1, 11):
        l, r = lower_median(k[:s]), lower_median(k[s:])
        loss = sum(abs(v - (l if x < s else r)) for x, v in enumerate(k))
        options.append((loss, (s, l, r)))
    return min(options)


def baselines():
    guesses = np.array([[predict(h, *p) for p in GRID] for h in RULES])
    out = {}
    for b, packet in enumerate(bank()):
        for key, row in packet.items():
            t = row["task"]
            z = np.array([effect(t, *p) > 0 for p in GRID])
            loss = guesses != z
            S = loss[:, [GRID.index(p) for p in row["S"]]].sum(axis=1)
            T = loss[:, [GRID.index(p) for p in row["T"]]].sum(axis=1)
            best, h = full_solution(t)
            assert best == (S + T).min() and h == RULES[int((S + T).argmin())]
            for method, idx in [
                ("erm", int(S.argmin())),
                ("median", RULES.index(h)),
                ("oracle", int(T.argmin())),
            ]:
                out[b, key, method] = dict(
                    packet=b,
                    key=key,
                    family=t["family"],
                    method=method,
                    rule=dump(RULES[idx]),
                    S=int(S[idx]),
                    T=int(T[idx]),
                )
    return out


def paired(delta):
    d = np.asarray(delta, dtype=np.int64)
    if d.shape != (12,):
        raise ValueError("12 complete packet pairs required")
    denom = 4 * 61
    # Flip packet sums (integer mistake counts) to keep equality exact.
    signs = np.array(list(itertools.product((-1, 1), repeat=12)))
    p = float(np.mean(np.abs(signs @ d) >= abs(d.sum())))
    idx = np.random.default_rng(20261216).integers(0, 12, size=(20000, 12))
    ci = np.percentile(d[idx].mean(axis=1) * 100 / denom, [2.5, 97.5])
    return dict(
        gain_pp=round(d.mean() * 100 / denom, 6),
        lo=round(ci[0], 6),
        hi=round(ci[1], 6),
        p=p,
        win=int((d > 0).sum()),
        tie=int((d == 0).sum()),
        loss=int((d < 0).sum()),
    )


def trajectory(answers, refs):
    data = []
    for b, packet in enumerate(bank()):
        for key, row in packet.items():
            floor = refs[b, key, "oracle"]["T"]
            for a in ARMS:
                pool = []
                best = None
                for r in range(3):
                    h = answers[b, a, r][key]
                    S, T = errors(row, h), errors(row, h, "T")
                    pool.append((S, r, T, h))
                    prior = best
                    best = min(pool)
                    mt = min(u[2] for u in pool)
                    assert floor <= mt <= best[2]
                    if prior:
                        assert best[0] <= prior[0]
                    data.append(
                        dict(
                            packet=b,
                            key=key,
                            family=row["task"]["family"],
                            arm=a,
                            round=r + 1,
                            s=h[0],
                            l=h[1],
                            r=h[2],
                            S=S,
                            T=T,
                            selected=best[1] + 1,
                            best_S=best[0],
                            selected_T=best[2],
                            selection_gap=best[2] - mt,
                            proposal_gap=mt - floor,
                            oracle_T=floor,
                            changed=int(bool(r and pool[-2][-1] != h)),
                            accepted=int(bool(r and best[1] == r)),
                            regression=int(bool(r and best[2] > prior[2])),
                        )
                    )
    return data


def pct(rows, key, n=61):
    return round(100 * statistics.mean(row[key] for row in rows) / n, 6)


def summarize(data, records):
    summary = []
    for a in ARMS:
        arr = [
            [row for row in data if row["arm"] == a and row["round"] == r]
            for r in [1, 2, 3]
        ]
        first, second, last = arr
        calls = [
            x
            for x in records
            if x["arm"] == a or (a in SHARE and x["stage"] == 0 and x["arm"] == "A4")
        ]
        assert len(calls) == 36
        tokens = Counter()
        for c in calls:
            for attempt in c["attempts"]:
                tokens.update(attempt.get("usage", {}))
        summary.append(
            dict(
                arm=a,
                S1=pct(first, "S", 60),
                S2=pct(second, "best_S", 60),
                S3=pct(last, "best_S", 60),
                T1=pct(first, "T"),
                T2=pct(second, "selected_T"),
                T3=pct(last, "selected_T"),
                last_T=pct(last, "T"),
                selection=pct(last, "selection_gap"),
                proposal=pct(last, "proposal_gap"),
                changes=sum(row["changed"] for row in second + last),
                accepts=sum(row["accepted"] for row in second + last),
                regressions=sum(row["regression"] for row in second + last),
                input=tokens["input_tokens"],
                cached=tokens["cached_input_tokens"],
                output=tokens["output_tokens"],
                reasoning=tokens["reasoning_output_tokens"],
            )
        )
    return summary


def contrasts(data):
    agg = Counter()
    for row in data:
        if row["round"] == 3:
            agg[row["packet"], row["arm"]] += row["selected_T"]
    rows = []
    for old, new in [
        ("A5", "A6"),
        ("R", "A6"),
        ("A4", "A5"),
        ("A4", "A6"),
        ("A0", "A6"),
        ("A0", "A1"),
        ("A1", "A2"),
        ("A2", "A3"),
        ("A2", "A4"),
    ]:
        diff = [agg[b, old] - agg[b, new] for b in range(12)]
        rows.append(dict(ref=old, variant=new, **paired(diff)))
    by_packet = [dict(packet=b, **{a: agg[b, a] for a in ARMS}) for b in range(12)]
    return rows, by_packet


def record_regression(data):
    for arm in ["A6", "A5", "R", "A4", "A3", "A2", "A1", "A0"]:
        for i, row in enumerate(data):
            if row["regression"] and row["arm"] == arm:
                b, key = row["packet"], row["key"]
                inst = bank()[b][key]
                prev = data[i - 1]
                old = data[i - row["round"] + prev["selected"]]
                h, g = [tuple(r[k] for k in "slr") for r in [old, row]]
                ex = dict(
                    arm=arm,
                    packet=b,
                    key=key,
                    task=inst["task"],
                    previous=old,
                    update=row,
                )
                for split in ["S", "T"]:
                    ex[split] = [
                        dict(
                            x=x,
                            y=y,
                            effect=effect(inst["task"], x, y),
                            before=predict(h, x, y),
                            after=predict(g, x, y),
                        )
                        for x, y in inst[split]
                        if predict(h, x, y) != predict(g, x, y)
                    ]
                return ex
    return None


def analyze(model, folder, refs):
    answers, records = replay(model, folder)
    dest = RESULTS / model
    dest.mkdir(parents=True, exist_ok=True)
    for r in range(3):
        name = f"stage{r}.jsonl"
        if (dest / name).resolve() != (folder / name).resolve():
            if (dest / name).exists() and (dest / name).read_bytes() != (
                folder / name
            ).read_bytes():
                raise ValueError("Will not replace published responses")
            (dest / name).write_bytes((folder / name).read_bytes())
    data = trajectory(answers, refs)
    summary = summarize(data, records)
    pairs, packets = contrasts(data)
    families = []
    for f in sorted({x["family"] for x in data}):
        families.append(
            dict(
                family=f,
                **{
                    a: pct(
                        [
                            x
                            for x in data
                            if x["arm"] == a and x["family"] == f and x["round"] == 3
                        ],
                        "selected_T",
                    )
                    for a in ARMS
                },
            )
        )
    for name, rows in [
        ("cards", data),
        ("summary", summary),
        ("comparisons", pairs),
        ("packets", packets),
        ("families", families),
    ]:
        savecsv(dest / (name + ".csv"), rows)
    (dest / "regression.json").write_text(
        json.dumps(record_regression(data), indent=2) + "\n"
    )
    tokens = Counter()
    seconds = 0
    errors_seen = []
    for c in records:
        for tr in c["attempts"]:
            tokens.update(tr.get("usage", {}))
            seconds += tr["seconds"]
            if tr.get("error"):
                errors_seen.append(tr["error"])
    witness_count = sum(
        len(witnesses(row, answers[b, "A6", r][key]))
        for b, p in enumerate(bank())
        for key, row in p.items()
        for r in [0, 1]
    )
    info = dict(
        model=MODELS[model],
        successful_calls=len(records),
        failed_attempts=errors_seen,
        usage=tokens,
        call_seconds=round(seconds, 3),
        extra_points_per_arm_A6_R=witness_count,
    )
    (dest / "usage.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")
    print(info, pairs[0])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("models", nargs="*")
    p.add_argument("--source", type=Path, default=RESULTS)
    args = p.parse_args()
    refs = baselines()
    RESULTS.mkdir(exist_ok=True)
    savecsv(RESULTS / "solvers.csv", list(refs.values()))
    for name in ["erm", "median", "oracle"]:
        rows = [x for x in refs.values() if x["method"] == name]
        print(name, pct(rows, "S", 60), pct(rows, "T"))
    for model in args.models:
        analyze(model, args.source / model, refs)
