"""Generate diagnostic ledgers using only a public schema and anonymous hypotheses.

No reference answer, natural-language event, or model preference enters this search.
A sample is a single period. Fractions are exact, including equality at boundaries.
"""

from fractions import Fraction
from itertools import product
from math import comb
from random import Random

from research_app import mechanism_math as math
from research_app.earnings import EarningsError


def columns(fields):
    return {
        key: math.Input(symbol=key, label=label, unit=unit, kind="row", quote=label)
        for key, (label, unit) in fields.items()
    }


def ledgers(width, seed):
    """Always include equality, zeros, repeats, and offsetting rows."""
    low = (1,) * width
    high = (3,) * width
    for row in product((0, 1, 2), repeat=width):
        yield (row,)
        yield (low, row)
        yield (row, tuple(2 - x for x in row))
        yield (high, low, row)
    rng = Random(seed)
    for _ in range(1024):
        yield tuple(
            tuple(rng.randrange(10) for _ in range(width))
            for _ in range(rng.randint(2, 4))
        )


def signature(trees, symbols, ledger):
    rows = [dict(zip(symbols, map(Fraction, row), strict=True)) for row in ledger]
    return tuple(math.evaluate(expr, rows) for expr in trees)


def separated(values):
    return sum(x != y for i, x in enumerate(values) for y in values[i + 1 :])


def probe(fields, unit, options):
    """Maximize the number of distinguished pairs on a fixed finite search.

    A second, uninformative example is chosen from the same feasible set.
    Both use exactly the same number of rows. Lexicographic ties are independent
    of candidate ordering.
    """
    inputs = columns(fields)
    trees = [math.parse(f, inputs) for f in options.values()]
    if not 2 <= len(trees) <= 6 or any(t.unit != math.dimension(unit) for t in trees):
        raise ValueError("incomparable alternatives")
    seen = set()
    best = {}
    worst = {}
    counts = {}
    representatives = {}
    for ledger in ledgers(len(fields), 731):
        if ledger in seen:
            continue
        seen.add(ledger)
        try:
            values = signature(trees, inputs, ledger)
        except EarningsError:
            continue
        n = len(ledger)
        count = separated(values)
        freq = counts.setdefault(n, [0] * (1 + len(trees)))
        freq[len(set(values))] += 1
        cost = (max(map(max, ledger)), sum(map(sum, ledger)), ledger)
        # All ledgers with the same equality partition add identical information.
        partition = tuple(values.index(value) for value in values)
        price = (n, *cost)
        if partition not in representatives or price < representatives[partition][0]:
            representatives[partition] = (price, ledger, values)
        if n not in best or (-count, cost) < best[n][0]:
            best[n] = ((-count, cost), ledger, values)
        if n not in worst or (count, cost) < worst[n][0]:
            worst[n] = ((count, cost), ledger, values)
    if not best:
        raise ValueError("no feasible ledger")
    n = min(best, key=lambda k: (best[k][0][0], worst[k][0][0], k, best[k][0][1]))

    def view(record):
        _, ledger, values = record
        return {
            "columns": list(inputs),
            "rows": [list(row) for row in ledger],
            "values": dict(zip(options, map(str, values), strict=True)),
        }

    first = best[n][2]

    def combined(record):
        return separated(tuple(zip(first, record[2], strict=True)))

    second = min(representatives.values(), key=lambda r: (-combined(r), r[0]))
    return {
        "followup": view(second) if combined(second) > separated(first) else None,
        "joint_split": combined(second),
        "diagnostic": view(best[n]),
        "control": view(worst[n]),
        "split": -best[n][0][0],
        "control_split": worst[n][0][0],
        "pairs": comb(len(trees), 2),
        "distinct_counts_by_rows": {str(k): v for k, v in sorted(counts.items())},
    }
