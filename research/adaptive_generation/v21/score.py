"""Score identical content once per judge, then aggregate paired outcomes at event level."""

from itertools import product
from statistics import mean

from .design import ARMS, CASES, HERE, RAW, digest, read, save
from .panels import AXES, blinded, build, tokens

SEALED = (
    "111ff3f1d25d026e2c47eb06069c4e433fb8932b1a28bc6f00a754d6715209e8",
    "c7e9f7ed69556e93b84ee93ce60fe385d2c1392d560bb8e6e763b00e73ba1562",
    "59f2f8288eb41c8bdd34ae76bfaa4cba33970a9a925b29b93585a506de2589c9",
)


def validate(packet, votes):
    assert set(votes) == set(CASES)
    for key, cases in votes.items():
        groups = packet["events"][key]["groups"]
        assert set(cases) == set(groups)
        duplicates = {}
        for label, rows in cases.items():
            for card, row in zip(groups[label], rows, strict=True):
                assert len(row) == 8 and all(type(x) is int and 0 <= x <= 4 for x in row[:7])
                assert row[6] in (0, 1) and isinstance(row[7], str) and row[7].strip()
                assert duplicates.setdefault(digest(card), row[:7]) == row[:7], (key, label, row)


def contrast(deltas):
    total = abs(sum(deltas))
    n = len(deltas)
    p = (
        sum(abs(sum(s * d for s, d in zip(signs, deltas))) >= total for signs in product((-1, 1), repeat=n))
        / 2**n
    )
    return dict(
        points=round(mean(deltas) * 100 / 144, 4),
        win=sum(d > 0 for d in deltas),
        loss=sum(d < 0 for d in deltas),
        tie=deltas.count(0),
        two_sided=p,
    )


def score():
    runs = build()
    rotations = []
    votes = {k: {a: [] for a in ARMS} for k in CASES}
    for i in range(3):
        packet, order = blinded(runs, i)
        assert digest(packet) == SEALED[i]
        ballots = read(RAW / f"r{i}.json")
        validate(packet, ballots)
        rotations.append(dict(packet_hash=digest(packet), ballot_hash=digest(ballots), codes=order))
        for k in CASES:
            for a in ARMS:
                votes[k][a].append(ballots[k].get(order[k][a], []))
    raw = {k: {} for k in CASES}
    summary = {}
    for a in ARMS:
        cost = []
        axes = [0] * 6
        unsupported = 0
        shown = accepted = financial = 0
        for k in CASES:
            item = runs[k][a]
            cards = len(item["display"])
            shown += cards
            current = sum(item["cost"].values()) + sum(item.get("extra", {}).values())
            cost.append(current)
            item.update(total_tokens=current, display_tokens=tokens(item["display"]))
            for r in (item.get("audit") or {}).get("items", []):
                accepted += r["accepted"]
                financial += bool(r["finance"]["financial_impact"])
            matrix = [row for ballot in votes[k][a] for row in ballot]
            assert len(matrix) == 3 * cards
            for row in matrix:
                unsupported += row[6]
                for j in range(6):
                    axes[j] += row[j]
            value = raw[k][a] = sum(sum(row[:6]) for row in matrix)
            item["points"] = round(value * 100 / 144, 4)
        summary[a] = dict(
            points=round(mean([raw[k][a] for k in CASES]) * 100 / 144, 4),
            by_axis={name: round(v / (6 * len(CASES)), 4) for name, v in zip(AXES, axes)},
            per_judge=[
                round(100 * sum(sum(r[:6]) for k in CASES for r in votes[k][a][j]) / (48 * len(CASES)), 3)
                for j in range(3)
            ],
            mean_tokens=round(mean(cost), 2),
            max_tokens=max(cost),
            mean_display_tokens=round(mean(runs[k][a]["display_tokens"] for k in CASES), 2),
            presented=shown,
            accepted=accepted,
            computed_rows=financial,
            unsupported_votes=unsupported,
            card_votes=3 * shown,
        )
    contrasts = {}
    for i, j in ((3, 2), (1, 0), (3, 1), (2, 0)):
        a, b = ARMS[i], ARMS[j]
        contrasts[f"{a} - {b}"] = contrast([raw[k][a] - raw[k][b] for k in CASES])
    return dict(summary=summary, contrasts=contrasts, rotations=rotations, cases=runs)


if __name__ == "__main__":
    result = score()
    save(HERE / "results.json", result)
    print(result["summary"], result["contrasts"])
