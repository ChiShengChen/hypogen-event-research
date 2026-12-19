"""Local, bounded synthesis of settlement formulae. Never fit numerical constants.

The independent grammar has no rule-list input. Recovery also admits changes
of aggregation scope and protects the previous repairer's first two proposals.
"""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product
from random import Random

from . import mechanism_math as m
from . import receipt_inquiry as live
from . import receipt_probe as probe
from .earnings import EarningsError

MONEY = m.dimension("元")
MAX_PROGRAMS = 12000
MAX_SURVIVORS = 96


def node(op, *args):
    unit = args[-1].unit
    if op == "*":
        unit = m.combine(args[0].unit, args[1].unit, 1)
    level = "period" if op in ("SUM", "PEAK") else args[0].level
    return m.Expr(op, args, unit, level)


def binary(x, y, units):
    if x.unit == y.unit:
        for op in ("+", "MIN", "MAX"):
            yield node(op, x, y)
        for a, b in ((x, y), (y, x)):
            yield node("POS", node("-", a, b))
    if m.combine(x.unit, y.unit, 1) in units:
        yield node("*", x, y)


def grammar(fields):
    """Bottom-up, disjoint column subsets. Only SUM/PEAK cross levels."""
    atoms = [m.Expr(f.symbol, (), m.dimension(f.unit), "row") for f in fields]
    n = len(atoms)
    units = {a.unit for a in atoms} | {MONEY}
    width = 96 if n <= 4 else 8
    bank = {}

    def terms(ids, level):
        if len(ids) == 1:
            if level == "row":
                yield atoms[ids[0]]
            return
        for count in range(1, len(ids) // 2 + 1):
            for left in combinations(ids, count):
                right = tuple(i for i in ids if i not in left)
                if len(left) == len(right) and left > right:
                    continue
                for x, y in product(bank[left, level], bank[right, level]):
                    yield from binary(x, y, units)
        if len(ids) >= 3:
            for i, j in combinations(ids, 2):
                if atoms[i].unit != atoms[j].unit:
                    continue
                rest = tuple(k for k in ids if k not in (i, j))
                for a, b, v in product(
                    bank[(i,), level], bank[(j,), level], bank[rest, level]
                ):
                    for x, y in ((a, b), (b, a)):
                        yield node("GT", x, y, v)
                        yield node("GE", x, y, v)

    for size in range(1, n + 1):
        for ids in combinations(range(n), size):
            row = list(terms(ids, "row"))
            if size == n:
                for x in row:
                    if x.unit == MONEY:
                        yield node("SUM", x)
                        yield node("PEAK", x)
                for x in terms(ids, "period"):
                    if x.unit == MONEY:
                        yield x
                return
            bank[ids, "row"] = row[:width]
            totals = [node(agg, x) for x in row[:width] for agg in ("SUM", "PEAK")]
            # Retain both row-first and period-first families even when truncated.
            mixed = []
            for term in terms(ids, "period"):
                mixed.append(term)
                if len(mixed) >= width:
                    break
            bank[ids, "period"] = (totals[: width // 2] + mixed + totals[width // 2 :])[
                :width
            ]


def columns(fields):
    return {
        f.symbol: m.Input(**f.model_dump(), quote=f.label, kind="row") for f in fields
    }


def scopes(trees, cols):
    """Try pooling before vs after nonlinear operations, including coupled terms."""

    def lift(x, agg):
        if not x.args:
            return node(agg, x)
        if x.op == "*":
            return node(agg, x)
        return node(x.op, *(lift(a, agg) for a in x.args))

    def lower(x):
        if x.op in ("SUM", "PEAK"):
            return x.args[0]
        return node(x.op, *(lower(a) for a in x.args))

    def reframe(t):
        # A floor can apply once to the settlement instead of once per row.
        if t.op == "POS":
            yield t.args[0]
        if t.op in ("GE", "GT"):
            a, b, v = t.args
            yield node("GE" if t.op == "GT" else "GT", a, b, v)
            if v.op == "*" and a in v.args:
                other = v.args[1] if a == v.args[0] else v.args[0]
                yield node("*", node("POS", node("-", a, b)), other)
        for i, arg in enumerate(t.args):
            for changed in reframe(arg):
                yield node(t.op, *t.args[:i], changed, *t.args[i + 1 :])

    for t in sorted(trees, key=lambda t: t.render()):
        row = lower(t)
        for agg in ("SUM", "PEAK"):
            yield node(agg, row)
            yield lift(row, agg)
        for x in reframe(t):
            yield x
            yield node("POS", x)
            yield node("SUM", lower(x))
            yield lift(lower(x), "SUM")
        for formula in probe.placements(t):
            try:
                yield m.parse(formula, cols)
            except EarningsError:
                continue


def features(tree):
    """Similar operators on similar sets of fields are weak structural evidence."""
    bag = Counter()

    def visit(t):
        if not t.args:
            return frozenset((t.op,))
        mask = frozenset().union(*(visit(x) for x in t.args))
        bag[t.op] += 1
        bag[t.op, mask] += 2
        bag[mask] += 1
        return mask

    visit(tree)
    return bag


def priority(tree, references):
    size = sum(1 for _ in tree.walk())
    rare = sum(t.op in ("GT", "GE", "PEAK") for t in tree.walk())
    bag = features(tree) if references else Counter()
    distances = [sum((bag - r).values()) + sum((r - bag).values()) for r in references]
    novel = (
        sum(
            n
            for k, n in bag.items()
            if isinstance(k, str) and not any(k in r for r in references)
        )
        if references
        else 0
    )
    return (
        novel,
        min(distances, default=0),
        sum(distances),
        size + rare,
        size,
        tree.render(),
    )


def examples(fields):
    rng = Random(8781)
    bills = [({f.symbol: Fraction(v) for f in fields},) for v in (0, 1)]
    for i in range(22):
        bills.append(
            tuple(
                {f.symbol: Fraction(rng.randrange(7)) for f in fields}
                for _ in range(1 + i % 3)
            )
        )
    return bills


@dataclass
class Result:
    programs: int
    matched: int
    truncated: bool
    # Rows represent behavior on the finite probe set, not confirmed clauses.
    pool: list
    selected: list
    origins: list


def search(fields, known, *, references=(), incumbents=()):
    """Only observations from the same settlement are admissible."""
    if not known:
        raise EarningsError("自主推導需要至少一筆可核對的金額。")
    if not 1 <= len(fields) <= 6:
        raise EarningsError("請提供一至六個可核對的欄位。")
    cols = columns(fields)
    if len(cols) != len(fields):
        raise EarningsError("欄位代號不能重複。")
    refs = [features(t) for t in references]
    bills = examples(fields)
    # Bound work on long ledgers. Lookup uses the shortest example first.
    ordered = sorted(known, key=lambda x: len(x[0]))
    for rows, amount in ordered:
        if not rows or any(r.keys() != cols.keys() for r in rows):
            raise EarningsError("每列必須完整填寫對應欄位。")
        live.exact(amount)
    limit = min(MAX_PROGRAMS, max(256, 90000 // sum(len(rows) for rows, _ in ordered)))
    examined = 0
    matched = {}
    truncated = False
    for source, stream in (
        ("grammar", grammar(fields)),
        ("scope", scopes(references, cols)),
    ):
        cap = limit if source == "grammar" else examined + min(384, limit)
        for t in stream:
            if examined >= cap:
                truncated = True
                break
            examined += 1
            if t.unit != MONEY or any(m.evaluate(t, rows) != y for rows, y in ordered):
                continue
            formula = t.render()
            if formula in matched:
                matched[formula][1].add(source)
            elif len(formula) <= 128:
                try:
                    parsed = m.parse(formula, cols)
                except EarningsError:
                    continue
                if parsed == t:
                    matched[formula] = (t, {source})
    ranked = sorted(
        (t for t, _ in matched.values()),
        key=lambda t: ("scope" not in matched[t.render()][1], priority(t, refs)),
    )
    if len(ranked) > MAX_SURVIVORS:
        truncated = True
    groups = {}

    def add(t, source):
        try:
            sig = tuple(live.exact(m.evaluate(t, b)) for b in bills)
        except EarningsError:
            return None
        groups.setdefault(sig, {"formula": t.render(), "sources": set()})
        groups[sig]["sources"].update(source)
        return sig

    # Keep the historical top two even when the new vocabulary is large.
    selected = [x[1]["formula"] for x in incumbents[:2]]
    origins = ["local"] * len(selected)
    for x in incumbents:
        add(x[2], {"local"})
    for t in ranked[:MAX_SURVIVORS]:
        n = len(groups)
        add(t, matched[t.render()][1])
        if len(groups) > n and len(selected) < 2:
            selected.append(t.render())
            origins.append("scope" if "scope" in matched[t.render()][1] else "grammar")
    pool = [
        {"formula": x["formula"], "sources": sorted(x["sources"])}
        for x in groups.values()
    ]
    return Result(examined, len(matched), truncated, pool, selected, origins)
