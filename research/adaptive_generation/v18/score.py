"""Descriptive, event-level results for the matched final question batches."""

from collections import Counter
from hashlib import sha256
import json
from statistics import mean
from .design import HERE, ARMS, CASES, load, mapping, task, write
from .panels import run, panel


def digest(x):
    return sha256((json.dumps(x, ensure_ascii=False, indent=2) + "\n").encode()).hexdigest()


def size(x):
    if isinstance(x, str):
        return len(x)
    return sum(size(i) for i in x)


def compact(x):
    return len(json.dumps(x, ensure_ascii=False, separators=(",", ":")))


def score():
    data = run()
    ratings = {k: {a: [] for a in ARMS} for k in CASES}
    traces = [task(a) for a in ARMS]
    position = {letter: [] for letter in "ABCDE"}
    for i in range(5):
        traces.append(panel(data, i))
        ballot = load(f"rating{i+1}")
        assert set(ballot) == set(CASES)
        for k, votes in ballot.items():
            assert set(votes) == set("ABCDE")
            for letter, row in votes.items():
                a = mapping(k, i)[letter]
                assert len(row) == 5 and all(type(v) is int and v in range(3) for v in row[:4])
                assert isinstance(row[-1], str) and row[-1].strip()
                n = len(data[k][a]["cards"])
                assert n or sum(row[:4]) == 0
                assert n > 1 or row[3] == 0
                ratings[k][a].append(row[:4])
                position[letter].append(sum(row[:4]))
    summary = {}
    for a in ARMS:
        cards = [c for k in CASES for c in data[k][a]["cards"]]
        marks = [v for k in CASES for v in ratings[k][a]]
        summary[a] = dict(
            mean=mean(map(sum, marks)),
            dimensions=[mean(x) for x in zip(*marks, strict=True)],
            events={k: mean(map(sum, ratings[k][a])) for k in CASES},
            displayed=len(cards),
            mean_chars=mean(map(size, cards)) if cards else 0,
            over_180=sum(size(c) > 180 for c in cards),
            inputs=compact(task(a)),
            output=compact(load(a)),
        )
    comparison = {}
    for a in ARMS[:-1]:
        signs = {}
        for k in CASES:
            signs[k] = "".join(
                "+" if sum(x) > sum(y) else "-" if sum(x) < sum(y) else "="
                for x, y in zip(ratings[k]["v18"], ratings[k][a], strict=True)
            )
        outcomes = Counter(
            "wins" if s.count("+") >= 3 else "losses" if s.count("-") >= 3 else "unresolved"
            for s in signs.values()
        )
        comparison[a] = dict(signs=signs, **{k: outcomes[k] for k in ("wins", "losses", "unresolved")})
    return dict(
        summary=summary,
        versus=comparison,
        position_means={l: mean(v) for l, v in position.items()},
        assignment=[{k: mapping(k, i) for k in CASES} for i in range(5)],
        input_sha256=list(map(digest, traces)),
        raw_sha256={
            p.name: sha256(p.read_bytes()).hexdigest() for p in sorted((HERE / "raw").glob("*.json"))
        },
    )


if __name__ == "__main__":
    s = score()
    write(HERE / "results.json", s)
    print(s["summary"])
    print(s["versus"])
