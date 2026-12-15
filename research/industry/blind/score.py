"""Validate every ballot before unmasking, then aggregate first within case."""

from collections import Counter
from statistics import mean
from .design import ARMS, CASES, HERE, RAW, compact, digest, jobs, read, write
from .panels import LABELS, RATERS, assignment, display, pieces, run

DIMS = ("mechanism", "feasibility", "discrimination", "independence", "total", "industry", "overclaim")
PAIRS = (("industry", "v19"), ("industry", "v18"), ("v19", "v18"))


def ballot(row, n):
    assert type(row) is list and len(row) == 6
    x, y, d, insight, over, why = row
    assert all(type(q) is list and len(q) == 3 for q in (x, y))
    assert all(type(a) is int and a in range(3) for a in [*x, *y, d, insight])
    assert type(over) is int and over in (0, 1) and type(why) is str and why.strip()
    assert 0 <= n <= 2
    assert n == 2 or (not any(y) and d == 0)
    assert n or not (any(x) or insight or over)
    dims = [(u + v) / 2 for u, v in zip(x, y, strict=True)] + [d]
    return dict(zip(DIMS, dims + [sum(dims), insight, over], strict=True))


def averages(rows):
    rows = list(rows)
    return {d: mean(r[d] for r in rows) for d in DIMS}


def verdict(diffs):
    if sum(x > 0 for x in diffs) >= 2:
        return "win"
    if sum(x < 0 for x in diffs) >= 2:
        return "loss"
    return "unresolved"


def paired(ratings, cases, a, b, key):
    diffs = {k: [x[key] - y[key] for x, y in zip(ratings[k][a], ratings[k][b], strict=True)] for k in cases}
    deltas = {k: mean(vals) for k, vals in diffs.items()}
    counts = Counter(verdict(vals) for vals in diffs.values())
    loo = [mean(v for k, v in deltas.items() if k != ignore) for ignore in cases] if len(cases) > 1 else []
    return dict(
        delta=mean(deltas.values()),
        votes={out: counts[out] for out in ("win", "loss", "unresolved")},
        by_judge=[mean(x) for x in zip(*diffs.values(), strict=True)],
        leave_one_out_range=[min(loo), max(loo)] if loo else None,
    )


def score():
    records = run()
    ratings = {k: {a: [] for a in ARMS} for k in CASES}
    positions = {c: [] for c in LABELS}
    masks, requests, receipts = {}, {}, {}
    for job, group, arm in jobs():
        reply = read(RAW / f"a{job[1:]}.json")
        receipts[job] = dict(arm=arm, sha256=digest(reply), chars=len(compact(reply)))
    for i in RATERS:
        masks[i] = assignment(i)
        requests[i] = [digest(p) for p in pieces(records, i)]
        for c in LABELS:
            assert Counter(m[c] for m in masks[i].values()) == Counter({a: 4 for a in ARMS})
        votes = read(RAW / f"judge{i}.json")
        assert set(votes) == set(CASES)
        for k in CASES:
            assert set(votes[k]) == set(LABELS)
            for c, a in masks[i][k].items():
                mark = ballot(votes[k][c], len(display(records[k][a], desk=True)))
                ratings[k][a].append(mark)
                positions[c].append(mark)
    for k in CASES:
        for c in LABELS:
            assert {masks[i][k][c] for i in RATERS} == set(ARMS)

    def summary(auto, vals):
        selected = len(auto["selected"])
        shown = len(display(auto, desk=True))
        return dict(
            selected=selected,
            leads=shown - selected,
            shown=shown,
            rejected=len(auto["rejected"]),
            candidates=auto["candidate_count"],
            paths=len(auto.get("industry", {}).get("routes", [])),
            overclaim_votes=sum(v["overclaim"] for v in vals),
            **averages(vals),
        )

    events = {k: {a: summary(records[k][a], ratings[k][a]) for a in ARMS} for k in CASES}
    slices = dict(
        all=CASES,
        historical=CASES[:8],
        targeted=CASES[8:],
        excluding_chip=tuple(k for k in CASES if k != "S1"),
        targeted_excluding_chip=CASES[9:],
        triggered=tuple(k for k in CASES if events[k]["industry"]["paths"]),
        no_trigger=tuple(k for k in CASES if not events[k]["industry"]["paths"]),
    )

    def aggregate(cases):
        out = {}
        for arm in ARMS:
            group = [events[k][arm] for k in cases]
            stats = {
                v: sum(row[v] for row in group)
                for v in ("selected", "leads", "shown", "candidates", "rejected", "paths", "overclaim_votes")
            }
            out[arm] = dict(**stats, **averages(group))
        return dict(
            cases=cases,
            scores=out,
            comparisons={
                a + "_vs_" + b: {k: paired(ratings, cases, a, b, k) for k in ("industry", "total")}
                for a, b in PAIRS
            },
        )

    return dict(
        slices={key: aggregate(g) for key, g in slices.items() if g},
        per_event=events,
        positions={c: averages(v) for c, v in positions.items()},
        by_judge_case=ratings,
        mask=masks,
        judge_requests=requests,
        generation_answers=receipts,
        input_chars={
            a: sum(r["chars"] for r in read(HERE / "requests.json").values() if r["arm"] == a) for a in ARMS
        },
        output_chars={a: sum(r["chars"] for r in receipts.values() if r["arm"] == a) for a in ARMS},
        errors={
            k: {a: r["error"] for a, r in group.items() if "error" in r}
            for k, group in records.items()
            if any("error" in r for r in group.values())
        },
    )


if __name__ == "__main__":
    result = score()
    write(HERE / "results.json", result)
    for key, s in result["slices"].items():
        print(
            key,
            [
                (a, round(r["industry"], 3), round(r["total"], 3), r["selected"], r["leads"])
                for a, r in s["scores"].items()
            ],
        )
        print(s["comparisons"]["industry_vs_v19"])
