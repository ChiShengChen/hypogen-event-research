"""Check the blind ballots before computing paired, event-level results."""

from collections import Counter
from itertools import product
from statistics import mean

from .design import ARMS, CASES, HERE, RAW, digest, read, write
from .panels import RATERS, LABELS, assignment, masked, pieces, run, display

DIMS = ("mechanism", "feasibility", "discrimination", "independence", "total", "industry", "overclaim")
PAIRS = (("economic", "v20"), ("economic", "first"), ("first", "v20"))


def validate(case, vote):
    assert set(vote) == {"cards", "groups"}
    for k in vote:
        assert set(case[k]) == set(vote[k]), (k, case[k].keys(), vote[k].keys())
    for ratings in vote["cards"].values():
        assert type(ratings) is list and len(ratings) == 3
        assert all(type(x) is int and 0 <= x <= 2 for x in ratings)
    for group, values in vote["groups"].items():
        assert type(values) is list and len(values) == 4
        d, insight, over, reason = values
        assert all(type(x) is int and 0 <= x <= 2 for x in (d, insight, over)) and over <= 1
        assert type(reason) is str and reason.strip()
        n = len(case["groups"][group])
        assert 0 <= n <= 2 and (n == 2 or d == 0) and (n or not (over or insight))


def stats(case, vote, label):
    scores = [vote["cards"][code] for code in case["groups"][label]]
    d, insight, over, _ = vote["groups"][label]
    dims = [sum(q[x] for q in scores) / 2 for x in range(3)] + [d]
    return dict(zip(DIMS, dims + [sum(dims), insight, over], strict=True))


def averages(rows):
    rows = list(rows)
    return {d: mean(r[d] for r in rows) for d in DIMS}


def verdict(vals):
    if sum(x > 0 for x in vals) >= 2:
        return "win"
    if sum(x < 0 for x in vals) >= 2:
        return "loss"
    return "unresolved"


def exact(deltas):
    """Two-sided sign-flip tail with ties included. Enumeration skips zeros."""
    xs = [v for v in deltas if v]
    threshold = abs(sum(xs))
    total = 0
    for signs in product((-1, 1), repeat=len(xs)):
        total += abs(sum(s * x for s, x in zip(signs, xs, strict=True))) >= threshold - 1e-10
    return total / (2 ** len(xs))


def paired(ratings, cases, a, b, key):
    diffs = {k: [x[key] - y[key] for x, y in zip(ratings[k][a], ratings[k][b], strict=True)] for k in cases}
    deltas = {k: mean(vals) for k, vals in diffs.items()}
    counts = Counter(verdict(vals) for vals in diffs.values())
    loo = [mean(v for k, v in deltas.items() if k != ignore) for ignore in cases] if len(cases) > 1 else []
    return dict(
        delta=mean(deltas.values()),
        p_sign_flip=exact(deltas.values()),
        votes={out: counts[out] for out in ("win", "loss", "unresolved")},
        by_judge=[mean(x) for x in zip(*diffs.values(), strict=True)],
        leave_one_out_range=[min(loo), max(loo)] if loo else None,
    )


def score(phase="revised"):
    from . import locked

    assert phase in ("locked", "revised")
    records = locked.run() if phase == "locked" else run()
    ratings = {k: {a: [] for a in ARMS} for k in CASES}
    masks, requests, aliases = {}, {}, {}
    for i in RATERS:
        mask = assignment(i)
        masks[str(i)] = mask
        aliases[str(i)] = {}
        requests[str(i)] = [digest(p) for p in pieces(records, i)]
        for c in LABELS:
            assert Counter(m[c] for m in mask.values()) == Counter({a: 4 for a in ARMS})
        votes = read(RAW / phase / f"vote{i}.json")
        assert set(votes) == set(CASES)
        for k in CASES:
            case, alias = masked(records, i, k)
            aliases[str(i)][k] = alias
            validate(case, votes[k])
            for label, arm in mask[k].items():
                ratings[k][arm].append(stats(case, votes[k], alias[label]))
    for k in CASES:
        for c in LABELS:
            assert {m[k][c] for m in masks.values()} == set(ARMS)

    def summary(auto, vals):
        selected = len(auto["selected"])
        shown = len(display(auto, True))
        return dict(
            selected=selected,
            leads=shown - selected,
            shown=shown,
            paths=sum("path" in x for x in auto["pending"]),
            overclaim_votes=sum(x["overclaim"] for x in vals),
            **averages(vals),
        )

    events = {k: {a: summary(records[k][a], ratings[k][a]) for a in ARMS} for k in CASES}
    slices = dict(
        all=CASES,
        historical=CASES[:8],
        targeted=CASES[8:],
        excluding_chip=[k for k in CASES if k != "S1"],
        matched_full=[k for k in CASES if all(events[k][a]["shown"] == 2 for a in ("economic", "v20"))],
        all_full=[k for k in CASES if all(v["shown"] == 2 for v in events[k].values())],
    )

    def aggregate(cases):
        out = {}
        for arm in ARMS:
            group = [events[k][arm] for k in cases]
            counts = {
                v: sum(row[v] for row in group)
                for v in ("selected", "leads", "shown", "paths", "overclaim_votes")
            }
            out[arm] = dict(**counts, **averages(group))
        return dict(
            cases=list(cases),
            scores=out,
            comparisons={
                a + "_vs_" + b: {k: paired(ratings, cases, a, b, k) for k in ("industry", "total")}
                for a, b in PAIRS
            },
        )

    return dict(
        slices={key: aggregate(group) for key, group in slices.items() if group},
        per_event=events,
        by_judge_case=ratings,
        mask=masks,
        aliases=aliases,
        judge_requests=requests,
        phase=phase,
        raw={
            str(p.relative_to(RAW)): digest(read(p))
            for p in sorted([*RAW.glob("a*.json"), *(RAW / phase).glob("vote*.json")])
        },
        errors={k: row["v20"]["error"] for k, row in records.items() if "error" in row["v20"]},
    )


if __name__ == "__main__":
    for phase in ("locked", "revised"):
        result = score(phase)
        write(HERE / f"{phase}.json", result)
        print(phase)
        for name, s in result["slices"].items():
            print(
                name,
                len(s["cases"]),
                [
                    (arm, round(r["industry"], 3), round(r["total"], 3), r["selected"], r["leads"])
                    for arm, r in s["scores"].items()
                ],
            )
            print(s["comparisons"]["economic_vs_v20"]["total"])
