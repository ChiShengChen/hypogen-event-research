"""Rebuild both blind comparisons. Event means, never ballot rows, are the paired units."""

from collections import Counter
from statistics import mean
from .design import CASES, HERE, RAW, NEW, read, write, compact, digest, jobs, location
from .panels import GROUP_ARMS, LABELS, pieces, assignment, run

DIMS = ("mechanism", "feasibility", "discrimination", "independence", "total", "industry", "overclaim")
BASE = tuple(k for k in CASES if k not in NEW)


def ballot(row, n):
    assert type(row) is list and len(row) == 6
    x, y, d, insight, over, why = row
    assert all(type(q) is list and len(q) == 3 for q in (x, y))
    assert all(type(a) is int and a in range(3) for a in [*x, *y, d, insight])
    assert type(over) is int and over in (0, 1) and type(why) is str and why.strip()
    assert 0 <= n <= 2
    assert n == 2 or (not any(y) and d == 0)
    assert n or not (any(x) or insight or over)
    parts = [(u + v) / 2 for u, v in zip(x, y, strict=True)] + [d]
    return dict(zip(DIMS, parts + [sum(parts), insight, over], strict=True))


def averages(rows):
    rows = list(rows)
    return {d: mean(r[d] for r in rows) for d in DIMS}


def sign_flip(deltas):
    """Exact two-sided enumeration with ties. Values are dyadic fractions."""
    sums = [0]
    for v in deltas:
        sums = [x + y for x in sums for y in (-v, v)]
    observed = abs(sum(deltas))
    return sum(abs(x) >= observed for x in sums) / len(sums)


def verdict(vals):
    for sign, label in ((1, "win"), (-1, "loss")):
        if sum(sign * x > 0 for x in vals) > len(vals) // 2:
            return label
    return "unresolved"


def paired(ratings, cases, other, dim):
    diffs = {
        k: [x[dim] - y[dim] for x, y in zip(ratings[k]["v20"], ratings[k][other], strict=True)]
        for k in cases
    }
    event = {k: mean(v) for k, v in diffs.items()}
    votes = Counter(verdict(v) for v in diffs.values())
    loo = [mean(v for k, v in event.items() if k != omit) for omit in event] if len(event) > 1 else []
    return dict(
        delta=mean(event.values()),
        votes={o: votes[o] for o in ("win", "loss", "unresolved")},
        by_judge=[mean(x) for x in zip(*diffs.values(), strict=True)],
        leave_one_out_range=[min(loo), max(loo)] if loo else None,
        exact_sign_flip_p=sign_flip(list(event.values())),
        event_deltas=event,
    )


def collect(records, kind):
    arms = GROUP_ARMS[kind]
    ratings = {k: {a: [] for a in arms} for k in CASES}
    positions = {l: [] for l in LABELS[kind]}
    masks, receipts = {}, {}
    for i in range(1, len(arms) + 1):
        labels = assignment(kind, i)
        masks[str(i)] = labels
        inputs = list(pieces(records, kind, i))
        votes = read(RAW / f"{kind}{i}.json")
        receipts[str(i)] = dict(packets=[digest(p) for p in inputs], answer=digest(votes))
        assert set(votes) == set(CASES)
        for label in LABELS[kind]:
            assert Counter(v[label] for v in labels.values()) == Counter(
                {a: len(CASES) // len(arms) for a in arms}
            )
        for k, row in votes.items():
            assert set(row) == set(LABELS[kind])
            for label, a in labels[k].items():
                try:
                    mark = ballot(row[label], len(records[k][a][kind]))
                except AssertionError as exc:
                    raise ValueError(f"Invalid {kind} ballot {i} {k} {label}") from exc
                ratings[k][a].append(mark)
                positions[label].append(mark)
    for k in CASES:
        for label in LABELS[kind]:
            assert {s[k][label] for s in masks.values()} == set(arms)
    return dict(
        ratings=ratings,
        mask=masks,
        hashes=receipts,
        positions={k: averages(v) for k, v in positions.items()},
    )


def panel_summary(records, kind):
    bundle = collect(records, kind)
    ratings = bundle["ratings"]
    arms = GROUP_ARMS[kind]

    def one(k, a):
        r = records[k][a]
        metrics = averages(ratings[k][a])
        counts = dict(shown=len(r[kind]), overclaim_votes=sum(v["overclaim"] for v in ratings[k][a]))
        if kind == "desk":
            counts.update(
                selected=r["selected"],
                leads=r["leads"],
                rejected=len(r["rejected"]),
                candidates=r["candidates"],
            )
        else:
            counts.update(available=r["available_paths"])
        return dict(**counts, **metrics)

    events = {k: {a: one(k, a) for a in arms} for k in CASES}

    def summary(cases):
        out = {}
        for a in arms:
            rows = [events[k][a] for k in cases]
            counts = {v: sum(r[v] for r in rows) for v in rows[0] if v not in DIMS}
            out[a] = dict(**counts, **averages(rows), nonempty=sum(r["shown"] > 0 for r in rows))
        comp = {
            a: {d: paired(ratings, cases, a, d) for d in ("industry", "total", "feasibility")}
            for a in arms
            if a != "v20"
        }
        return dict(cases=list(cases), scores=out, v20_minus=comp)

    subsets = dict(
        development=BASE,
        fresh=tuple(NEW),
        unexposed=tuple(k for k in BASE if k not in ("S1", "D05", "D07")),
    )
    for label, cases in (("development", BASE), ("fresh", tuple(NEW))):
        for threshold in (1, 2):
            subset = tuple(
                k for k in cases if min(events[k][a]["shown"] for a in ("industry", "v20")) >= threshold
            )
            if subset:
                subsets[f"{label}_both_{threshold}"] = subset
    return dict(
        slices={name: summary(ids) for name, ids in subsets.items()}, per_event=events, **bundle
    )


def score():
    records = run()
    manifest = read(HERE / "requests.json")
    receipts = {}
    for job, _, arm in jobs():
        raw = read(location(job))
        receipts[job] = dict(
            arm=arm,
            sha256=digest(raw),
            input_chars=manifest[job]["chars"],
            output_chars=len(compact(raw)),
        )
    errors = {
        k: {a: t["error"] for a, t in r.items() if "error" in t}
        for k, r in records.items()
        if any("error" in t for t in r.values())
    }
    return dict(
        generation=receipts,
        errors=errors,
        **{kind: panel_summary(records, kind) for kind in GROUP_ARMS},
    )


if __name__ == "__main__":
    result = score()
    write(HERE / "results.json", result)
    for kind in GROUP_ARMS:
        for name, s in result[kind]["slices"].items():
            print(
                kind,
                name,
                [
                    (a, v["shown"], round(v["industry"], 3), round(v["total"], 3))
                    for a, v in s["scores"].items()
                ],
            )
