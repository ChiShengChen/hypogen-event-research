"""Reopen a joint-bill singleton only on a concrete observational collision.

The incumbent never loses to a synthetic amount. A new, source-labelled reading
requires a separate row allowance and the original session's remaining attempt.
"""

from collections import Counter
from dataclasses import dataclass, replace
from itertools import islice, product, zip_longest
from random import Random

from pydantic import Field, StrictBool

from . import contrast
from . import receipt_composition as comp
from . import receipt_discrimination as active
from . import receipt_induction as induction
from . import receipt_inquiry as live
from . import receipt_probe as probe
from . import receipt_rebuild as repair
from . import receipt_stress as stress
from . import receipt_synthesis as gen
from .earnings import EarningsError
from .enrichment import digest
from .schema import Schema
from .settlement_math import _number

LIMIT = 16
NOTICE = "反例為假設明細，不能當作新證據。搜尋有上限，請核對條款、單位及適用期間。"
node = gen.node


class Request(Schema):
    session: probe.Joint
    extra_points: int = Field(default=0, strict=True, ge=0, le=3)
    force_search: StrictBool = False
    reading: live.Reading | None = None


def _peel(t):
    """Separate one additive fee from the rest of a row-level net amount."""
    if t.op == "+":
        for a, b in (t.args, t.args[::-1]):
            yield a, b
            for term, rest in _peel(a):
                yield term, node("+", rest, b)
    if t.op in ("-", "POS"):
        for term, rest in _peel(t.args[0]):
            yield term, node(t.op, rest, *t.args[1:])


def _variations(t, prices):
    """Move a charge across a cap or regroup charges sharing the same peak."""
    if t.op == "SUM":
        row = t.args[0]
        for term, rest in _peel(row):
            for agg in ("PEAK", "SUM"):
                yield node("+", node(agg, term), node("SUM", rest))
        if row.op == "+":
            for value in prices:
                if value.unit == row.unit:
                    for op in ("MIN", "MAX"):
                        yield node("SUM", node(op, row, value))
    if t.op == "+":
        # Gather peak terms across either bracketing of a sum.
        for a, b in _peel(t):
            if a.op != "PEAK":
                continue
            if b.op == "PEAK":
                yield node("PEAK", node("+", a.args[0], b.args[0]))
            for other, rest in _peel(b):
                if other.op == "PEAK":
                    yield node(
                        "+", node("PEAK", node("+", a.args[0], other.args[0])), rest
                    )
    if t.op in ("MIN", "MAX"):
        for amount, cap in (t.args, t.args[::-1]):
            for fee, rest in _peel(amount):
                yield node("+", fee, node(t.op, rest, cap))
                if rest.op == cap.op == "SUM":
                    yield node(
                        "+", fee, node("SUM", node(t.op, rest.args[0], cap.args[0]))
                    )
    for i, child in enumerate(t.args):
        for variant in _variations(child, prices):
            yield replace(t, args=t.args[:i] + (variant,) + t.args[i + 1 :])


def neighbors(game, pick):
    winner = game.trees[pick]
    cols = gen.columns(game.p.fields)
    yield from (t for t, _ in game.outside.values())
    for *_, t in repair._pool({pick: winner}, cols):
        yield t
    prices = dict.fromkeys(
        n
        for t in game.trees.values()
        for n in t.walk()
        if n.op == "*" and n.level == "row" and n.unit == gen.MONEY
    )
    for t in (winner, *(v for k, v in game.trees.items() if k != pick)):
        yield from islice(_variations(t, prices), 48)
    inputs = repair._inputs(winner)
    for t in islice(comp.clauses(game.p.fields), 256):
        if repair._inputs(t) == inputs:
            yield t


def grid(game, used):
    """Legal positive examples with equality, reversals, peaks and repeat rows."""
    n = len(game.symbols)
    cases = {
        tuple(sorted(b)) for b in active.single.examples(n) if all(all(r) for r in b)
    }
    for row in product((1, 6), repeat=n):
        other = tuple(7 - x for x in row)
        cases.add((row, row))
        cases.add(tuple(sorted((row, other))))
        cases.add(tuple(sorted((row, row, other))))
    rng = Random(8241 + n)
    for i in range(192):
        b = []
        for _ in range(2 + i % 2):
            row = [rng.randint(1, 6) for _ in range(n)]
            if n > 1 and i % 3 == 0:
                j, k = rng.sample(range(n), 2)
                row[j] = row[k]
            b.append(tuple(row))
        cases.add(tuple(sorted(b)))
    return sorted(cases - used, key=lambda b: (len(b), sum(map(sum, b)), b))


def _admit(t, columns, known):
    f = t.render()
    if t.unit != gen.MONEY or len(f) > 128:
        return False
    try:
        return (
            all(gen.m.evaluate(t, rows) == v for rows, v in known)
            and gen.m.parse(f, columns) == t
        )
    except EarningsError:
        return False


def _amount(t, rows):
    try:
        return live.exact(gen.m.evaluate(t, rows))
    except EarningsError:
        return None


def screen(game, known, pick, batches):
    """Trigger on a second fit *and* a distinct prediction, never on syntax."""
    cols = gen.columns(game.p.fields)
    seen = set(game.trees.values())
    incumbent = game.trees[pick]
    baseline = [_amount(incumbent, x) for x in batches]
    hits = []
    for t in neighbors(game, pick):
        if t in seen:
            continue
        seen.add(t)
        if not _admit(t, cols, known):
            continue
        for b, v in zip(batches, baseline, strict=True):
            if v is not None and _amount(t, b) not in (None, v):
                hits.append(t)
                break
        if len(hits) >= LIMIT:
            break
    return hits


def _search(report, game, known, seeds):
    _, local = repair.propose(report, game, known)
    fields = game.p.fields
    pool = comp.expand(
        fields, known, references=list(game.trees.values()), incumbents=local
    )
    weights = comp.parameters()["recovery"]
    order = comp.order([r["features"] for r in pool.rows], weights)
    cols = gen.columns(fields)
    candidates = [gen.m.parse(pool.rows[i]["formula"], cols) for i in order]
    # Never let a large grammar crowd out all of the local witnesses.
    witnesses = [t for t in seeds if _admit(t, cols, known)]
    candidates = [
        t for pair in zip_longest(candidates, witnesses) for t in pair if t is not None
    ]
    return list(dict.fromkeys(candidates)), pool.capped or pool.prior.truncated


def _panel(candidates, batches, limit, *, incumbent=None):
    """One vote per predicted response vector. A finite grid is not a proof."""
    groups = {}
    for tree in candidates:
        vector = tuple(_amount(tree, x) for x in batches)
        if tree == incumbent or None not in vector:
            groups.setdefault(vector, tree)
        if len(groups) == limit:
            break
    return list(groups.values()), list(groups)


def _design(game, rows, panel, vectors, limit):
    """Half the design weight on the incumbent, half by reciprocal rival rank."""
    if len(panel) < 2:
        return None
    weights = [1 / j for j in range(1, len(panel))]
    best = None
    for batch, outputs in zip(rows, zip(*vectors, strict=True), strict=True):
        if len(batch) > limit or None in outputs or len(set(outputs)) == 1:
            continue
        mass = Counter({outputs[0]: sum(weights)})
        for v, w in zip(outputs[1:], weights, strict=True):
            mass[v] += w
        gain = active.entropy(mass.values()) * game.cfg.answer_pct / 100
        net = gain - len(batch) * game.cfg.price_millibits / 1000
        split = sum(y != outputs[0] for y in outputs)
        key = (round(net, 12), split, -len(batch))
        if best is None or key > best[0]:
            best = (key, active.Probe(batch, outputs), gain, net, split)
    if not best:
        return None
    _, b, gain, net, split = best
    j = next(j for j, y in enumerate(b.outputs) if y != b.outputs[0])
    shown = active.Probe(b.rows, (b.outputs[0], b.outputs[j]))
    card = active.describe(
        game.p,
        active.Choice(shown, 0, 0, 0, 0, ()),
        (0, 1),
        ("original", "alternative"),
    )
    return {k: card[k] for k in ("question", "rows", "predictions", "cost")} | {
        "alternative": panel[j].render(),
        "separates": split,
        "gain_bits": round(gain, 9),
        "net_bits": round(net, 9),
    }


@dataclass
class Audit:
    public: dict
    seeds: list
    panel: list
    batches: list


def assess(report, game, known, used, pick, limit=3, force=False):
    rows = grid(game, used)
    batches = [[dict(zip(game.symbols, r, strict=True)) for r in b] for b in rows]
    seeds = screen(game, known, pick, batches)
    winner = game.trees[pick]
    panel = [winner]
    example = None
    capped = False
    if seeds or force:
        candidates, capped = _search(report, game, known, seeds)
        panel, vectors = _panel(
            [winner, *candidates], batches, LIMIT + 1, incumbent=winner
        )
        capped |= len(panel) == LIMIT + 1
        example = _design(game, rows, panel, vectors, limit)
    public = {
        "pick": pick,
        "formula": winner.render(),
        "observed": [live.exact(y) for _, y in known],
        "trigger": "collision" if seeds else "manual" if force else "none",
        "searched": bool(seeds or force),
        "capped": capped,
        "alternatives": len(panel) - 1,
        "example": example,
        "notice": NOTICE,
    }
    return Audit(public, seeds, panel, batches)


def decide(report, game, known, audit, rows, value):
    """Only an observed amount can dislodge the incumbent. Refit on all bills."""
    winner = audit.panel[0]
    if gen.m.evaluate(winner, rows) == value:
        return "consistent", [winner], False
    known = [*known, (rows, value)]
    candidates, capped = _search(report, game, known, [*audit.seeds, *audit.panel])
    # An ex-ante prediction gets priority over a fit discovered after the reply.
    survivors = [t for t in audit.panel[1:] if gen.m.evaluate(t, rows) == value]
    if len(survivors) == 1:
        candidates = list(dict.fromkeys(survivors + candidates))
    selected, _ = _panel(candidates, audit.batches, 2)
    return "contradicted", selected, capped


def _result(report, session, game, state, extra=0, force=False, reply=None):
    if not game.detail or state["status"] != "singleton" or not state["trace"]:
        raise EarningsError("請先取得三列題的精確回覆，且原清單只剩一式。")
    known, used = repair._historical(report, session, game)
    audit = assess(report, game, known, used, state["active"][0], extra or 3, force)
    detail = dict(audit.public)
    example = detail["example"]
    allow = example and example["net_bits"] > 0 and state["attempts_left"] > 0
    query = None
    verdict = "ambiguous" if detail["alternatives"] else "unverified"
    selected = []
    cost = 0
    surviving = None
    capped = False
    if allow and extra:
        query = dict(example)
        query["key"] = digest(
            [
                "joint-recheck-v1",
                contrast.event_card(report),
                session.model_dump(),
                extra,
                force,
                detail,
                [t.render() for t in audit.panel],
            ]
        )
    if reply is not None:
        if query is None or query["key"] != reply.key:
            raise EarningsError("反例回覆與原問答、查證額度或反例明細不符。")
        cost = query["cost"]
        query = None
        verdict = "missing"
        if reply.amount is not None:
            value = _number(reply.amount)
            detail["observed"] = [*detail["observed"], live.exact(value)]
            inputs = repair.old._values(example["rows"])
            surviving = sum(gen.m.evaluate(t, inputs) == value for t in audit.panel[1:])
            verdict, selected, capped = decide(
                report, game, known, audit, inputs, value
            )
    names = {f.symbol: f.label for f in game.p.fields}
    return detail | {
        "verdict": verdict,
        "next": query,
        "can_request": bool(allow and reply is None),
        "extra_spent": cost,
        "extra_remaining": extra - cost,
        "spent": state["spent"] + cost,
        "attempts_left": state["attempts_left"] - int(reply is not None),
        "refit_capped": capped,
        "surviving_alternatives": surviving,
        "proposals": [
            {"formula": t.render(), "explanation": induction.wording(t, names)}
            for t in selected
        ],
    }


def inspect(report, body):
    session = body.session
    game = probe.Planner(report, session)
    state = stress._replay(report, session, game)
    return _result(
        report, session, game, state, body.extra_points, body.force_search, body.reading
    )


def plan(report, session):
    """Add an automatic, no-spend review alongside the frozen closed-list trace."""
    game = probe.Planner(report, session)
    state = stress._replay(report, session, game)
    state["joint"] = game.detail is not None
    if state["joint"] and state["status"] == "singleton":
        state["recheck"] = _result(report, session, game, state)
    return state
