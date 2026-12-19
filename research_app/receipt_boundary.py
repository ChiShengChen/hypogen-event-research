"""Post-selection audit for unresolved inclusive versus strict thresholds.

A finite witness proves disagreement only. Never count it as a paid receipt,
change the original question, or include an unseen rule in a probability.
"""

from dataclasses import replace
from fractions import Fraction

from . import contrast
from . import mechanism_math as math
from . import receipt_alternatives as alternatives
from . import receipt_inquiry as base
from .earnings import EarningsError

_FLIP = {"GE": "GT", "GT": "GE"}


def threshold(node):
    if node.op not in _FLIP:
        return None
    a, b = node.args[:2]
    if a.args or b.args or a.op == b.op:
        return None
    return tuple(sorted((a.op, b.op)))


def reverse_equality(tree, pair):
    # Switch both halves of complementary branches, not just their payout branch.
    op = _FLIP[tree.op] if threshold(tree) == pair else tree.op
    return replace(
        tree, op=op, args=tuple(reverse_equality(x, pair) for x in tree.args)
    )


def _diff(original, changed, rows):
    y = math.evaluate(original, rows)
    z = math.evaluate(changed, rows)
    if y == z:
        return None
    try:
        return {"original": base.exact(y), "alternative": base.exact(z)}
    except EarningsError:
        return None


def _witness(tree, other, columns, pair):
    for level, x in ((1, 1), (1, 2), (2, 1), (0, 1), (1, 0)):
        row = {k: Fraction(level if k in pair else x) for k in columns}
        delta = _diff(tree, other, [row])
        if delta:
            return {"row": {k: str(v) for k, v in row.items()}, **delta}
    return None


def audit(report, body, result):
    """Flag a missing boundary test only after the base process has stopped."""
    if len(result["active"]) != 1 or result["next"]:
        return []
    p = body.proposal
    k = result["active"][0]
    original = base.compile_rules(contrast.event_body(report), p)[k]
    labels = {f.symbol: f.label for f in p.fields}
    pairs = sorted({pair for n in original.walk() if (pair := threshold(n))})
    if not pairs:
        return []
    paid = {row["ticket"] for row in result["trace"] if row["amount"] is not None}
    used = {row["ticket"] for row in result["trace"]}
    batches = {
        b.id: [{s: Fraction(v) for s, v in row.items()} for row in b.rows]
        for b in body.batches
    }
    flags = []
    for pair in pairs:
        other = reverse_equality(original, pair)
        if any(_diff(original, other, batches[i]) for i in paid):
            continue
        pending = next(
            (
                i
                for i in sorted(set(batches) - used)
                if _diff(original, other, batches[i])
            ),
            None,
        )
        witness = _witness(original, other, labels, pair)
        if not pending and not witness:
            continue
        a, b = pair
        flags.append(
            {
                "rule": k,
                "symbols": list(pair),
                "available_ticket": pending,
                "question": f"「{labels[a]}」恰好等於「{labels[b]}」時，合約按達標還是未達標結算？請查等號條文或恰好相等的簽認明細。",
                "synthetic": witness,
            }
        )
    return flags


def plan(report, body):
    result = alternatives.plan(report, body)
    return {**result, "boundary_questions": audit(report, body, result)}
