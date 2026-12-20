"""Design a single bill around the capacity of the later two-formula review.

Construct counterfactuals before asking. No counterfactual is a receipt, an
additional prior mass on the visible rules, or a candidate in the final report.
"""

from collections import Counter
from fractions import Fraction
from itertools import islice
from typing import Literal

from . import receipt_discrimination as active
from . import receipt_inquiry as live
from . import receipt_probe as probe
from . import receipt_rebuild as repair
from . import receipt_stress as stress
from . import receipt_synthesis as gen
from .earnings import EarningsError

GRAMMAR_SCAN = 768
GRAMMAR_KEEP = 32
SCOPE_SCAN = 384


def alternatives(game):
    """Same three generation routes as recovery, with a smaller pre-query cap."""
    fields = game.p.fields
    cols = gen.columns(fields)
    trees = list(game.trees.values())
    refs = [gen.features(t) for t in trees]
    seen = set(trees)

    def admit(t):
        if t.unit != gen.MONEY or t in seen:
            return False
        seen.add(t)
        try:
            if len(t.render()) > 128 or gen.m.parse(t.render(), cols) != t:
                return False
            return all(gen.m.evaluate(t, r) == a for r, a in game.known)
        except EarningsError:
            return False

    for *_, t in repair._pool(game.trees, cols):
        if admit(t):
            yield t
    for t in islice(gen.scopes(trees, cols), SCOPE_SCAN):
        if admit(t):
            yield t
    ranked = sorted(
        islice(gen.grammar(fields), GRAMMAR_SCAN),
        key=lambda t: gen.priority(t, refs),
    )
    yield from islice(filter(admit, ranked), GRAMMAR_KEEP)


def signatures(game, bank):
    """One vote per alternative behavior in the feasible three-row design."""
    rows = [game.values(b.rows) for b in bank]
    distinct = set()
    for t in alternatives(game):
        try:
            vector = tuple(live.exact(gen.m.evaluate(t, r)) for r in rows)
        except EarningsError:
            continue
        if any(a not in b.outputs for a, b in zip(vector, bank, strict=True)):
            distinct.add(vector)
    return distinct


def metrics(amounts):
    """Each pair is a possible reply and its number of exposing questions."""
    counts = Counter(v for v, _ in amounts)
    slots = sum(min(2, n) for n in counts.values())
    # Within an equal-amount group, approximate selection by a uniform draw
    # of at most two. More credit for distinguishable but rarely exposed rules.
    recovery = sum(
        Fraction(min(2, counts[v]), counts[v] * frequency) for v, frequency in amounts
    )
    detection = sum(Fraction(1, frequency) for _, frequency in amounts)
    return slots, len(amounts), len(counts), recovery, detection


def design(game, bank, *, objective="recover"):
    vectors = signatures(game, bank)
    frequency = {
        v: sum(a not in b.outputs for a, b in zip(v, bank, strict=True))
        for v in vectors
    }

    def score(i):
        b = bank[i]
        amounts = [(v[i], f) for v, f in frequency.items() if v[i] not in b.outputs]
        slots, exposed, distinct, recovery, detection = metrics(amounts)
        primary = {
            "recover": (recovery, slots),
            "capacity": (slots,),
            "rare": (detection,),
            "detect": (),
        }[objective]
        return (*primary, exposed, distinct, *stress.variety(b.rows, game.units)), {
            "mode": "joint",
            "objective": objective,
            "equivalent_questions": len(bank),
            "alternatives": len(vectors),
            "separates": exposed,
            "amounts": distinct,
            "slots": slots,
        }

    i, (_, detail) = max(
        ((i, score(i)) for i in range(len(bank))), key=lambda item: item[1][0]
    )
    return bank[i], detail


class Planner(probe.Planner):
    """Keep the same feasibility, price, in-list split and stepping fallback."""

    def __init__(self, report, body, *, objective="recover"):
        super().__init__(report, body)
        if self.detail is None:
            return
        chosen, self.detail = design(self, self.candidates, objective=objective)
        self.rank = active.policy((chosen,), self.weights, self.cfg)


def inspect(report, body):
    game = Planner(report, body)
    result = stress._replay(report, body, game)
    return result | {
        "joint": game.detail is not None,
        "anticipate": game.detail is not None,
    }


class Anticipated(repair.old.Request):
    design: Literal["anticipate"]
    followup: None = None


def observations(report, body):
    game = Planner(report, body)
    result = stress._replay(report, body, game)
    if game.detail is None or result["status"] != "conflict":
        raise EarningsError("尚未用預先推導的三列題排除全部候選，請核對問答。")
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
