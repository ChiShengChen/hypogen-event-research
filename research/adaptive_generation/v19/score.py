"""Validate ballots and retain every assigned slot, including abstentions."""

from collections import Counter
from hashlib import sha256
import json
from statistics import mean

from .design import ARMS, CASES, GROUPS, HERE, assignment, raw, request, write
from .panels import panel, run


def size(data):
    return len(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def digest(data):
    return sha256((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()).hexdigest()


def ballot(values, n):
    assert len(values) == 4
    x, y, d, reason = values
    assert len(x) == len(y) == 3 and isinstance(reason, str) and reason.strip()
    assert all(type(v) is int and v in range(3) for v in [*x, *y, d])
    assert n == 2 or (not any(y) and d == 0)
    assert n or not any(x)
    dims = [(i + j) / 2 for i, j in zip(x, y, strict=True)] + [d]
    return dims + [sum(dims)]


def averages(marks):
    return {
        k: mean(values)
        for k, values in zip(
            ("mechanism", "feasibility", "discrimination", "independence", "total"),
            zip(*marks, strict=True),
            strict=True,
        )
    }


def score():
    records = run()
    ratings = {k: {arm: [] for arm in ARMS} for k in CASES}
    positions = {slot: [] for slot in "AB"}
    traces = {}
    for i in range(4):
        mapping = assignment(i)
        traces[f"judge{i}"] = digest(panel(records, i))
        votes = raw(f"rating{i}")
        assert set(votes) == set(CASES)
        for k in CASES:
            assert set(votes[k]) == set("AB")
            for letter, arm in mapping[k].items():
                mark = ballot(votes[k][letter], len(records[k][arm]["selected"]))
                ratings[k][arm].append(mark)
                positions[letter].append(mark)
    events = {}
    summary = {}
    for k in CASES:
        events[k] = {}
        for arm in ARMS:
            d = records[k][arm]
            events[k][arm] = dict(
                **averages(ratings[k][arm]),
                candidates=d["candidate_count"],
                selected=len(d["selected"]),
                pending=len(d.get("pending", [])),
                rejected=len(d["rejected"]),
                error=d.get("error"),
            )
        pairs = zip(ratings[k]["v19"], ratings[k]["v18"], strict=True)
        votes = "".join("+" if u[-1] > v[-1] else "-" if u[-1] < v[-1] else "=" for u, v in pairs)
        events[k]["votes"] = votes
        events[k]["verdict"] = (
            "win" if votes.count("+") >= 3 else "loss" if votes.count("-") >= 3 else "unresolved"
        )
    for arm in ARMS:
        for n in range(2):
            traces[f"{arm}_{n}"] = digest(request(n, arm))

        def aggregate(keys):
            rows = [events[k][arm] for k in keys]
            count = sum(r["selected"] for r in rows)
            return dict(
                **averages([v for k in keys for v in ratings[k][arm]]),
                selected=count,
                slots=len(keys) * 2,
                candidates=sum(r["candidates"] for r in rows),
                pending=sum(r["pending"] for r in rows),
                rejected=sum(r["rejected"] for r in rows),
                conditional_discrimination=(
                    sum(r["discrimination"] * 2 for r in rows) / count if count else None
                ),
            )

        summary[arm] = dict(
            **aggregate(CASES),
            groups=[aggregate(g) for g in GROUPS],
            input_chars=sum(size(request(n, arm)) for n in range(2)),
            output_chars=sum(size(raw(f"{arm}_{n}")) for n in range(2)),
        )
    routes = Counter(q["audit"]["route"] for d in records.values() for q in d["v19"]["selected"])
    return dict(
        summary=summary,
        events=events,
        routes=dict(routes),
        verdicts=dict(Counter(r["verdict"] for r in events.values())),
        by_label={slot: averages(rows) for slot, rows in positions.items()},
        assignment=[assignment(i) for i in range(4)],
        input_sha256=traces,
        raw_sha256={
            p.name: sha256(p.read_bytes()).hexdigest() for p in sorted((HERE / "raw").glob("*.json"))
        },
    )


if __name__ == "__main__":
    out = score()
    write(HERE / "results.json", out)
    print(out["summary"], out["verdicts"])
