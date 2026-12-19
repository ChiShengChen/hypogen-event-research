"""Prepare an unobserved contract question when every historical batch ties."""

from collections import Counter
from fractions import Fraction
from itertools import product
from random import Random

from . import contrast
from . import receipt_discovery as discovery
from . import receipt_inquiry as live
from .earnings import EarningsError


def examples(n):
    """Small positive bills first, then boundary and heterogeneous cases."""
    for value in (1, 0):
        for row in product((value, value + 1), repeat=n):
            yield (row,)
            yield (row, row)
            yield (row, tuple(2 * value + 1 - x for x in row))
    rng = Random(24109 + n)
    for i in range(96):
        yield tuple(
            tuple(rng.randint(1, 6) for _ in range(n)) for _ in range(1 + i % 3)
        )


def question(report, p, batches, active):
    """Only build a question if all surviving rules tie on each supplied bill."""
    if len(active) < 2 or not batches:
        return None
    trees = live.compile_rules(contrast.event_body(report), p)
    remaining = {k: trees[k] for k in active}
    table = live.predictions(remaining, p, batches)
    if any(len(set(row.values())) > 1 for row in table.values()):
        return None
    keys = [f.symbol for f in p.fields]
    best = None
    for rows in examples(len(keys)):
        values = [dict(zip(keys, map(Fraction, row), strict=True)) for row in rows]
        try:
            predicted = {
                k: live.exact(live.math.evaluate(tree, values))
                for k, tree in remaining.items()
            }
        except EarningsError:
            continue
        groups = Counter(predicted.values())
        if len(groups) < 2:
            continue
        # Minimize the worst remaining ambiguity, then favor more distinct payouts.
        rank = (
            max(groups.values()),
            -len(groups),
            any(0 in row for row in rows),
            len(rows),
            sum(map(sum, rows)),
            rows,
        )
        if best is None or rank < best[0]:
            best = rank, predicted, rows
    if best is None:
        return None
    _, predicted, rows = best
    lines = [
        "、".join(f"{f.label} {v} {f.unit}" for f, v in zip(p.fields, row, strict=True))
        for row in rows
    ]
    text = " / ".join(f"第{i}列為{line}" for i, line in enumerate(lines, 1))
    request = (
        f"若合約允許以下情形，且全期只有這些明細（{text}），"
        f"「{p.target}」依約應結清多少元？請列明適用條款與計算過程。若此情形不成立，也請說明限制。"
    )
    return {
        "question": request,
        "predictions": predicted,
        "rows": [dict(zip(keys, map(str, row), strict=True)) for row in rows],
        "distinct": len(set(predicted.values())),
        "candidates": len(remaining),
    }


def plan(report, body):
    result = discovery.inspect(report, body)
    follow = None
    if not result["next"] and len(result["active"]) > 1:
        follow = question(report, body.proposal, body.batches, result["active"])
    return {**result, "clause_question": follow}
