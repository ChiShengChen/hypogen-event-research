"""An optional single three-row bill that also tests for omitted clauses.

Design on the visible proposal and any earlier receipts, never on the reply to
the current bill. Keep the frozen comparison and repair policies reproducible.
"""

from itertools import product
from random import Random
from typing import Literal

from . import receipt_discrimination as active
from . import receipt_inquiry as live
from . import receipt_rebuild as repair
from . import receipt_stress as stress
from .earnings import EarningsError

DRAWS = 64
LIMIT = 192


def placements(tree):
    """Move a comparison across a rollup, including a term in a larger sum."""
    if not tree.args:
        return
    op = tree.op
    join = repair.edits._join
    if op in ("SUM", "PEAK"):
        child = tree.args[0]
        if child.op in ("+", "-", "MAX", "MIN", "GT", "GE", "POS"):
            for aggs in product(("SUM", "PEAK"), repeat=len(child.args)):
                parts = [
                    f"{agg}({arg.render()})"
                    for agg, arg in zip(aggs, child.args, strict=True)
                ]
                yield join(child.op, parts)
        if child.op in ("+", "-"):
            for i, arg in enumerate(child.args):
                for expr in placements(
                    live.math.Expr(op, (arg,), arg.unit, tree.level)
                ):
                    parts = [f"{op}({x.render()})" for x in child.args]
                    parts[i] = expr
                    yield join(child.op, parts)
    if op in ("MAX", "MIN", "GT", "GE", "POS") and all(
        a.op in ("SUM", "PEAK") for a in tree.args
    ):
        inner = join(op, [a.args[0].render() for a in tree.args])
        for agg in ("SUM", "PEAK"):
            yield f"{agg}({inner})"
    for i, child in enumerate(tree.args):
        for expr in placements(child):
            parts = [x.render() for x in tree.args]
            parts[i] = expr
            yield join(op, parts)


def variants(game):
    cols = {
        f.symbol: live.math.Input(**f.model_dump(), quote=f.label, kind="row")
        for f in game.p.fields
    }

    def candidates():
        for tree, _ in game.outside.values():
            yield tree
        for *_, tree in repair._pool(game.trees, cols):
            yield tree
        for parent in sorted(game.trees.values(), key=lambda t: t.render()):
            for expr in placements(parent):
                try:
                    yield live.math.parse(expr, cols)
                except EarningsError:
                    continue

    seen = set(game.trees.values())
    for tree in candidates():
        if tree in seen or tree.unit != live.math.dimension("元"):
            continue
        seen.add(tree)
        if all(live.math.evaluate(tree, r) == v for r, v in game.known):
            yield tree
        if len(seen) - len(game.trees) >= LIMIT:
            break


def eligible(game):
    """A single reply must identify any exact in-list truth, without a second turn."""
    n = len(game.symbols)
    rng = Random(7814 + n)
    seen = set(game.used)
    for b in game.bank:
        if len(b.rows) == 3 and len(set(b.outputs)) == len(game.ids):
            seen.add(b.rows)
            yield b
    for _ in range(DRAWS):
        rows = tuple(
            sorted(tuple(rng.randint(1, 6) for _ in range(n)) for _ in range(3))
        )
        if rows in seen:
            continue
        seen.add(rows)
        values = game.values(rows)
        try:
            outputs = tuple(
                live.exact(live.math.evaluate(t, values)) for t in game.trees.values()
            )
        except EarningsError:
            continue
        if len(set(outputs)) == len(game.ids):
            yield active.Probe(rows, outputs)


def design(game, bank):
    """One vote per distinct amount vector, restricted to valid exact amounts."""
    inputs = [game.values(p.rows) for p in bank]
    signatures = set()
    for tree in variants(game):
        try:
            sig = tuple(live.exact(live.math.evaluate(tree, x)) for x in inputs)
        except EarningsError:
            continue
        if any(v not in b.outputs for v, b in zip(sig, bank, strict=True)):
            signatures.add(sig)

    def score(i):
        b = bank[i]
        away = [s[i] for s in signatures if s[i] not in b.outputs]
        return len(away), len(set(away)), *stress.variety(b.rows, game.units)

    i = max(range(len(bank)), key=score)
    return bank[i], {
        "mode": "joint",
        "equivalent_questions": len(bank),
        "alternatives": len(signatures),
        "separates": score(i)[0],
    }


class Planner(stress.Planner):
    """Only replace the full session when the three-row question is feasible."""

    def __init__(self, report, body):
        super().__init__(report, body)
        self.detail = None
        cfg = self.cfg
        if cfg.budget != 3 or cfg.max_rows != 3 or len(self.ids) < 2:
            return
        value = active.entropy(self.weights) * cfg.answer_pct / 100
        if value - 3 * cfg.price_millibits / 1000 <= 1e-12:
            return
        bank = tuple(eligible(self))
        if not bank:
            return
        chosen, self.detail = design(self, bank)
        self.candidates = bank
        self.rank = active.policy((chosen,), self.weights, cfg)

    def rerank(self, choice, keep, blocked, matches):
        if self.detail is None:
            return super().rerank(choice, keep, blocked, matches)
        return choice, self.detail


def inspect(report, body):
    game = Planner(report, body)
    result = stress._replay(report, body, game)
    result["joint"] = game.detail is not None
    return result


class Joint(repair.old.Request):
    """A joint bill uses all points, so there can be no paid repair followup."""

    design: Literal["joint"]
    followup: None = None


def observations(report, body):
    game = Planner(report, body)
    result = stress._replay(report, body, game)
    if game.detail is None or result["status"] != "conflict":
        raise EarningsError("三列試算未排除所有候選，請先核對原問題與回覆。")
    known, _ = repair._historical(report, body, game)
    return game, known, result


def rebuild(report, body):
    game, known, result = observations(report, body)
    examined, pool = repair.propose(report, game, known)
    return {
        "original_status": result["status"],
        "examined": examined,
        "distinct": len(pool),
        "observed": [live.exact(v) for _, v in known],
        "suggestions": {f"R{i}": row[1] for i, row in enumerate(pool[:2], 1)},
        "state": "review" if pool else "no_fit",
        "next": None,
        "reply": None,
        "notice": repair.NOTICE,
        **{k: result[k] for k in ("spent", "remaining", "attempts_left")},
    }
