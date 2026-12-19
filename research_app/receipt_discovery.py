"""Local search for assumptions shared by a set of proposed settlement rules.

The search never sees paid amounts. Every surfaced alternative has a concrete
one- or two-batch witness separating it from every incumbent. A witness says
nothing about whether the clause is economically admissible in this contract.
"""

from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations, product, zip_longest
from random import Random

from . import contrast
from . import mechanism_math as math
from . import receipt_alternatives as extra
from . import receipt_boundary as boundary
from . import receipt_inquiry as base
from .earnings import EarningsError

LIMIT = 48
DISPLAY = 4
INSTRUCTION = (
    extra.CHALLENGE
    + """
probes 是本機改變單項假設得到的待核猜想，只保證用一或兩批合成明細能與每一個舊算法區分。先查它是否符合原文和實務，再找出兩個互補缺口。若不合理就丟棄並自行提出更可信的替代。不能將合成資料或未明示的條款當作已知事實。"""
)
NOTICE = (
    "每組反例合看能區分新算法與所有原候選。合成輸入沒有憑證效力。"
    "請核對給付範圍及商業合理性，未列出其他算法也不代表清單完整。"
)


@dataclass(frozen=True)
class Change:
    axis: str
    action: str
    formula: str


def _join(op, parts):
    if op in ("+", "-", "*"):
        return "(" + op.join(parts) + ")"
    return f"{op}({','.join(parts)})"


def _local(tree):
    op = tree.op
    args = tree.args
    parts = [x.render() for x in args]
    if op == "SUM":
        x = args[0]
        if x.op in ("MIN", "MAX", "POS"):
            yield Change(
                "結算範圍",
                "先合計再套限制",
                _join(x.op, ["SUM(" + y.render() + ")" for y in x.args]),
            )
        if x.op == "*":
            for a, b in (x.args, x.args[::-1]):
                if a.op in ("MIN", "MAX"):
                    vals = [f"SUM({piece.render()}*{b.render()})" for piece in a.args]
                    yield Change("結算範圍", "整批擇價", _join(a.op, vals))
        if x.op == "+":
            for a, b in (x.args, x.args[::-1]):
                if not a.args:
                    yield Change(
                        "收費次數",
                        a.op + " 全批只計最高一筆",
                        f"(PEAK({a.op})+SUM({b.render()}))",
                    )
    if op in ("MIN", "MAX", "POS") and all(a.op == "SUM" for a in args):
        expr = _join(op, [x.args[0].render() for x in args])
        yield Change("結算範圍", "逐列套限制再合計", f"SUM({expr})")
    if op == "POS" and args[0].op == "-" and all(x.op == "SUM" for x in args[0].args):
        a, b = args[0].args
        yield Change(
            "結算範圍",
            "逐列計差額再合計",
            f"SUM(POS({a.args[0].render()}-{b.args[0].render()}))",
        )
    if op == "POS" and args[0].op == "-":
        a, b = args[0].args
        if not a.args and not b.args:
            yield Change("門檻基數", "超過門檻後全量計算", f"GT({a.op},{b.op},{a.op})")
        if b.op == "+":
            c, d = b.args
            yield Change(
                "是否併用",
                "兩項扣抵只取較高者",
                f"POS({a.render()}-MAX({c.render()},{d.render()}))",
            )
    if op in ("MIN", "MAX"):
        flip = "MAX" if op == "MIN" else "MIN"
        yield Change(
            "擇價方向",
            "改為取較高者" if flip == "MAX" else "改為取較低者",
            _join(flip, parts),
        )
        if op == "MAX" and all(not a.args for a in args):
            yield Change("是否併用", "改為兩項合計", _join("+", parts))
        for a, b in (args, args[::-1]):
            if a.op == "+":
                if op == "MIN":
                    x, y = a.args
                    yield Change(
                        "適用費目",
                        "兩項分別適用同額上限",
                        f"(MIN({x.render()},{b.render()})+MIN({y.render()},{b.render()}))",
                    )
                for c, d in (a.args, a.args[::-1]):
                    yield Change(
                        "適用費目",
                        "其中一項獨立計費",
                        f"({op}({c.render()},{b.render()})+{d.render()})",
                    )
    if op == "+" and all(not x.args for x in args):
        yield Change("是否併用", "同列改取較高者", _join("MAX", parts))


def _one(tree):
    yield from _local(tree)
    for i, x in enumerate(tree.args):
        for edit in _one(x):
            parts = [y.render() for y in tree.args]
            parts[i] = edit.formula
            yield replace(edit, formula=_join(tree.op, parts))


def changes(tree):
    # Reverse both branches when the original form partitions a threshold.
    pairs = sorted({pair for n in tree.walk() if (pair := boundary.threshold(n))})
    for pair in pairs:
        other = boundary.reverse_equality(tree, pair)
        yield Change("等號歸屬", "調整 " + " = ".join(pair) + " 的計法", other.render())
    yield from _one(tree)


def _probes(keys):
    """Only normalized synthetic amounts. No actual invoice, dates or labels."""
    uniform = (1,) * len(keys)
    for row in product((0, 1), repeat=len(keys)):
        yield (row,)
        yield (row, tuple(1 - x for x in row))
    yield (uniform, uniform)
    rng = Random(5812 + len(keys))
    for i in range(40):
        yield tuple(tuple(rng.randrange(7) for _ in keys) for _ in range(1 + i % 3))


def _totals(tree, batches):
    return tuple(math.evaluate(tree, rows) for rows in batches)


def _options(trees, columns):
    # Round robin across candidates so one complex expression cannot eat the cap.

    sources = sorted(trees, key=lambda k: trees[k].render())
    seen = set(trees.values())
    tested = 0
    for group in zip_longest(*(changes(trees[k]) for k in sources)):
        for src, ed in zip(sources, group, strict=True):
            if ed is None:
                continue
            try:
                expr = math.parse(ed.formula, columns)
            except EarningsError:
                continue
            if expr.unit != math.dimension("元") or expr in seen:
                continue
            seen.add(expr)
            yield src, ed, expr
            tested += 1
            if tested == LIMIT:
                return


def _certificate(initial, sig, valid, cost):
    """For a fixed alternative a trial covers exactly the incumbents it contradicts.

    Finding a witness of size <= 2 only needs the cheapest index per distinct
    surviving set. An empty set wins immediately. Otherwise look for disjoint
    survivor sets. Do not concatenate batches: pooling may change the answers.
    """
    cheapest = {}
    for i in sorted(valid, key=cost):
        keep = frozenset(k for k, y in initial.items() if y[i] == sig[i])
        if not keep:
            return (i,)
        cheapest.setdefault(keep, i)
    pairs = (
        (i, j)
        for (left, i), (right, j) in combinations(cheapest.items(), 2)
        if left.isdisjoint(right)
    )
    return min(pairs, key=lambda ij: (cost(ij[1]), cost(ij[0])), default=())


def audit(report, p, *, max_batches=2):
    trees = base.compile_rules(contrast.event_body(report), p)
    keys = sorted(f.symbol for f in p.fields)
    columns = {
        f.symbol: math.Input(**f.model_dump(), quote=f.label, kind="row")
        for f in p.fields
    }
    probes = list(_probes(keys))
    rows = [
        [dict(zip(keys, map(Fraction, row), strict=True)) for row in batch]
        for batch in probes
    ]
    initial = {k: _totals(tree, rows) for k, tree in trees.items()}
    groups = [set(values) for values in zip(*initial.values(), strict=True)]
    valid = {
        i
        for i, values in enumerate(groups)
        if min(values) >= 0 and max(values) < 10**12
    }
    unanimous = {i for i in valid if len(groups[i]) == 1}
    tested = 0
    existing = set(initial.values())
    candidates = []
    for src, edit, expr in _options(trees, columns):
        tested += 1
        sig = _totals(expr, rows)
        if sig in existing or min(sig) < 0 or max(sig) >= 10**12:
            continue
        external = {i for i in valid if sig[i] not in groups[i]}

        def cost(i):
            return (i not in unanimous, len(probes[i]), sum(map(sum, probes[i])), i)

        proof = _certificate(initial, sig, valid, cost)
        if not proof or len(proof) > max_batches:
            continue
        existing.add(sig)
        candidates.append((edit, src, sig, external, proof))
    covered = set()
    axes = set()
    suggestions = []
    while candidates and len(suggestions) < DISPLAY:

        def priority(item):
            edit, _src, _sig, outside, _proof = item
            new = outside - covered
            return (
                -(edit.axis not in axes),
                -(edit.axis in ("等號歸屬", "結算範圍", "適用費目")),
                -len(new & unanimous),
                -len(new),
                -len(outside & unanimous),
                -len(outside),
                len(edit.formula),
                edit.formula,
            )

        chosen = min(candidates, key=priority)
        candidates.remove(chosen)
        edit, src, sig, outside, proof = chosen
        witnesses = [
            {
                "rows": [{k: str(v) for k, v in row.items()} for row in rows[i]],
                "before": {k: base.exact(y[i]) for k, y in initial.items()},
                "after": base.exact(sig[i]),
                "same": [k for k, y in initial.items() if y[i] == sig[i]],
            }
            for i in proof
        ]
        label = f"試案{len(suggestions) + 1} · {src} {edit.action}"
        if label in {r.label for r in p.rules}:
            continue
        suggestions.append(
            {
                "origin": src,
                "axis": edit.axis,
                "change": edit.action,
                "rule": {"label": label, "formula": edit.formula},
                "witness": witnesses,
                "outside": len(outside),
                "agreement_broken": len(outside & unanimous),
            }
        )
        covered.update(outside)
        axes.add(edit.axis)
    return {
        "tested": tested,
        "batches": len(valid),
        "unanimous": len(unanimous),
        "suggestions": suggestions,
        "notice": NOTICE,
    }


def packet(report, p, diagnosis):
    data = extra.packet(report, p, challenge=True)
    data["probes"] = [
        [s["origin"], s["axis"], s["change"], s["rule"]["formula"]]
        for s in diagnosis["suggestions"]
    ]
    return data


def local(report, p, diagnosis):
    """Simulate choosing the first two proposals. No automatic promotion in the UI."""
    added = [base.Rule(**s["rule"]) for s in diagnosis["suggestions"][:2]]
    candidate = extra.Candidates(**(p.model_dump() | {"rules": p.rules + added}))
    base.compile_rules(contrast.event_body(report), candidate)
    return candidate


def guided(report, p, adapter):
    diagnosis = audit(report, p)
    data = packet(report, p, diagnosis)
    if not callable(getattr(adapter, "_generate", None)):
        raise EarningsError("尚未設定模型，仍可在本機檢查共同假設。")

    class Guided:
        def _generate(self, schema, instruction, payload):
            return adapter._generate(schema, INSTRUCTION, data)

    return extra.extend(report, p, Guided()) | {"discovery": diagnosis}


def remaining(report, body, result, suggestions):
    """Look for unexplored formulas fitting every observed receipt, as an advisory only."""
    if result["next"] or len(result["active"]) != 1:
        return []
    p = body.proposal
    event = contrast.event_body(report)
    trees = base.compile_rules(event, p)
    pick = result["active"][0]
    columns = {
        f.symbol: math.Input(**f.model_dump(), quote=f.label, kind="row")
        for f in p.fields
    }
    used = {t["ticket"] for t in result["trace"]}
    known = {
        t["ticket"]: Fraction(t["amount"])
        for t in result["trace"]
        if t["amount"] is not None
    }
    rows = {
        b.id: [{k: Fraction(v) for k, v in row.items()} for row in b.rows]
        for b in body.batches
    }
    current = {q: math.evaluate(trees[pick], batch) for q, batch in rows.items()}
    flags = []
    for s in suggestions:
        other = math.parse(s["rule"]["formula"], columns)
        amounts = {q: math.evaluate(other, batch) for q, batch in rows.items()}
        if not all(amounts[q] == v for q, v in known.items()):
            continue
        try:
            for v in amounts.values():
                base.exact(v)
        except EarningsError:
            continue
        q = next(
            (q for q in sorted(set(rows) - used) if current[q] != amounts[q]), None
        )
        flags.append(
            {
                **s,
                "ticket": q,
                "incumbent": pick,
                "disagreement": None
                if q is None
                else [base.exact(current[q]), base.exact(amounts[q])],
            }
        )
    return flags


def inspect(report, body):
    result = boundary.plan(report, body)
    alerts = []
    if not result["next"] and len(result["active"]) == 1:
        alerts = remaining(
            report, body, result, audit(report, body.proposal)["suggestions"]
        )
    return {**result, "other_explanations": alerts}
