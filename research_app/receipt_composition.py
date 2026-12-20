"""Synthesize contracts with shared inputs and rank distinct exact fits locally."""

import json
from collections import Counter
from dataclasses import dataclass
from functools import cache
from itertools import combinations, permutations, product, zip_longest
from pathlib import Path

from . import receipt_synthesis as gen
from .earnings import EarningsError

m = gen.m
node = gen.node
MAX_EXTRA = 1024
KEEP = 64


def clauses(fields):
    """A threshold can also be a billable quantity or the end of a price band."""
    atoms = [m.Expr(f.symbol, (), m.dimension(f.unit), "row") for f in fields]
    cash = [a for a in atoms if a.unit == gen.MONEY]

    def total(x):
        return node("SUM", x)

    for a, b in permutations(atoms, 2):
        if a.unit != b.unit:
            continue
        rates = [r for r in atoms if m.combine(a.unit, r.unit, 1) == gen.MONEY]
        excess = node("POS", node("-", a, b))
        for price in rates:

            def money(amount, price=price):
                return node("*", amount, price)

            yield total(money(node("+", excess, node("POS", node("-", b, a)))))
            yield node(
                "*", node("POS", node("-", total(a), total(b))), node("PEAK", price)
            )
            for alt in rates:
                partial = node("*", excess, alt)
                for base in (a, b, node("MIN", a, b), node("MAX", a, b)):
                    yield total(node("+", money(base), partial))
                    yield node("+", total(money(base)), node("PEAK", partial))
                yield node(
                    "+",
                    total(money(a)),
                    node(
                        "*",
                        node("POS", node("-", total(a), total(b))),
                        node("PEAK", alt),
                    ),
                )
                if price == alt:
                    continue
                for x, y in product((a, b, node("+", a, b)), repeat=2):
                    for high, low in (("GT", "GE"), ("GE", "GT")):
                        left, right = money(x), node("*", y, alt)
                        yield total(
                            node("+", node(high, a, b, left), node(low, b, a, right))
                        )
                        yield node(
                            "+",
                            node(high, total(a), total(b), total(left)),
                            node(low, total(b), total(a), total(right)),
                        )
            for cap in cash:
                yield total(node("MAX", money(a), node("MIN", money(b), cap)))
                yield total(node("MIN", money(a), node("MAX", money(b), cap)))
            for c in atoms:
                if c in (a, b) or c.unit != a.unit:
                    continue
                for x in (a, node("+", a, b)):
                    for y in (a, node("+", a, b)):
                        for gate in ("GE", "GT"):
                            yield total(node(gate, x, c, money(y)))
                            yield node(gate, total(x), total(c), total(money(y)))
                for op in ("MIN", "MAX"):
                    yield total(money(node("+", node(op, a, c), node(op, b, c))))
                yield total(
                    money(
                        node(
                            "+",
                            node("POS", node("-", a, c)),
                            node("POS", node("-", b, c)),
                        )
                    )
                )
        for gate in ("GT", "GE"):
            amounts = list(cash)
            for price in rates:
                for x in (a, b, excess):
                    amount = node("*", x, price)
                    amounts.append(amount)
                    for fixed in cash:
                        for op in ("MIN", "MAX", "+"):
                            yield total(node(gate, a, b, node(op, amount, fixed)))
                        yield total(node("+", fixed, node(gate, a, b, amount)))
                        yield total(node("+", node(gate, a, b, fixed), amount))
            for payment in amounts:
                yield total(node(gate, a, b, payment))
                yield node("PEAK", node(gate, a, b, payment))
                yield node(gate, total(a), total(b), total(payment))
            for c, d in permutations([x for x in cash if x not in (a, b)], 2):
                other = "GE" if gate == "GT" else "GT"
                yield total(node("+", node(gate, a, b, c), node(other, b, a, d)))


def replacements(t, parts):
    """Fill one hole with a typed fragment, including fragments using a new field."""
    for p in parts.get((t.unit, t.level), ()):
        if p != t:
            yield p
    for i, child in enumerate(t.args):
        for p in replacements(child, parts):
            yield node(t.op, *t.args[:i], p, *t.args[i + 1 :])


def splice(refs):
    trees = sorted(refs, key=lambda t: t.render())
    parts = {}
    for tree in trees:
        for p in tree.walk():
            parts.setdefault((p.unit, p.level), {})[p] = None
    for group in zip_longest(*(replacements(t, parts) for t in trees)):
        for t in group:
            if t is not None:
                yield t
    for a, b in combinations(trees, 2):
        yield node("MAX", a, b)
        yield node("MIN", a, b)


def profile(t):
    """Coarse structural features. No issuer, notice, clause text or amounts."""
    nodes = list(t.walk())
    leaves = Counter(n.op for n in nodes if not n.args)
    ops = Counter(n.op for n in nodes if n.args)
    return nodes, leaves, ops, gen.features(t)


def features(t, sources, rank, fields, refs):
    nodes, leaves, ops, bag = profile(t)
    n = len(fields)
    size = len(nodes)
    common = set(nodes)
    stats = {
        "first": int(rank == 0),
        "second": int(rank == 1),
        "local": int("local" in sources),
        "scope": int("scope" in sources),
        "grammar": int("grammar" in sources),
        "clause": int("clause" in sources),
        "splice": int("splice" in sources),
        "routes": len(sources) - 1,
        "missing": n - len(leaves),
        "complete": int(n == len(leaves)),
        "reused": sum(leaves.values()) - len(leaves),
        "nodes": size,
        "root_sum": int(t.op == "SUM"),
        "root_peak": int(t.op == "PEAK"),
        "rollups": ops["SUM"] + ops["PEAK"],
        "peaks": ops["PEAK"],
        "floor": ops["POS"],
        "comparisons": ops["GT"] + ops["GE"],
        "product": ops["*"],
        "caps": ops["MAX"] + ops["MIN"],
        "total_rate": sum(
            x.op == "SUM" and any(v < 0 for _, v in x.unit) for x in nodes
        ),
        "gate_reuse": sum(
            x.op in ("GT", "GE") and x.args[0] in set(x.args[2].walk()) for x in nodes
        ),
    }
    if refs:
        distances = [
            sum((bag - r).values()) + sum((r - bag).values()) for *_, r in refs
        ]
        stats.update(
            near=min(distances),
            far=max(distances),
            total=sum(distances),
            new_ops=sum(
                v for k, v in ops.items() if all(k not in op for _, _, op, _ in refs)
            ),
            delta=min(abs(size - len(a)) for a, *_ in refs),
            excess=size - max(len(a) for a, *_ in refs),
            new_parts=sum(
                1 for x in common if x.args and all(x not in a for a, *_ in refs)
            ),
            same_root=sum(t.op == a[0].op for a, *_ in refs),
            novel_repeat=sum(
                max(0, v - max(ls[k] for _, ls, _, _ in refs))
                for k, v in leaves.items()
            ),
            shared=sum(sum(x.args != () and x in common for x in a) for a, *_ in refs),
        )
    return stats


@dataclass
class Pool:
    prior: gen.Result
    rows: list
    previous: int
    examined: int
    capped: bool


def expand(fields, known, *, references=(), incumbents=()):
    prior = gen.search(fields, known, references=references, incumbents=incumbents)
    cols = gen.columns(fields)
    bills = gen.examples(fields)
    profiles = [profile(t) for t in references]
    seen = set(references)
    groups = {}
    labels = {x["formula"]: x["sources"] for x in prior.pool}

    def add(t, f, source):
        try:
            sig = tuple(gen.live.exact(m.evaluate(t, b)) for b in bills)
        except EarningsError:
            return
        if sig not in groups:
            groups[sig] = [t, f, set(source)]
        else:
            groups[sig][2].update(source)

    for f in dict.fromkeys(prior.selected + list(labels)):
        t = m.parse(f, cols)
        seen.add(t)
        add(t, f, labels.get(f, ["local"]))
    previous = len(groups)
    steps = 0
    limit = min(MAX_EXTRA, max(64, 45000 // sum(len(rows) for rows, _ in known)))
    ordered = sorted(known, key=lambda x: len(x[0]))
    capped = False
    for pair in zip_longest(clauses(fields), splice(references)):
        for source, t in zip(("clause", "splice"), pair, strict=True):
            if t is None or t in seen or t.unit != gen.MONEY:
                continue
            seen.add(t)
            steps += 1
            if steps > limit or len(groups) >= previous + KEEP:
                capped = True
                break
            f = t.render()
            if len(f) > 128 or any(m.evaluate(t, r) != v for r, v in ordered):
                continue
            try:
                if m.parse(f, cols) != t:
                    continue
            except EarningsError:
                continue
            add(t, f, [source])
        if capped:
            break
    rows = []
    for i, (t, f, sources) in enumerate(groups.values()):
        rank = prior.selected.index(f) if f in prior.selected else -1
        if i < previous:
            # The old-pool reranker sees no information from the new search.
            sources = sources - {"clause", "splice"}
        rows.append(
            {
                "formula": f,
                "sources": sorted(sources),
                "features": features(t, sources, rank, fields, profiles),
            }
        )
    return Pool(prior, rows, previous, min(steps, limit), capped)


def order(features, weights):
    def score(i):
        return sum(x * weights[k] for k, x in features[i].items())

    return sorted(range(len(features)), key=score, reverse=True)


WEIGHTS = Path(__file__).with_name("receipt_preferences.json")


@cache
def parameters():
    return json.loads(WEIGHTS.read_text(encoding="utf8"))


def ranked(pool, task, *, previous_only=False):
    weights = parameters()[task]
    rows = pool.rows[: pool.previous] if previous_only else pool.rows
    return [rows[i] for i in order([x["features"] for x in rows], weights)[:2]]
