"""Exact finite-world audit of joint.Optimizer. No product data or outcome labels."""

import json
from dataclasses import dataclass
from functools import cache
from itertools import combinations, product
from math import fsum, isclose, prod
from pathlib import Path
from statistics import fmean

from research_app import joint

CARDS = {
    "A": {"id": "A", "quality": 0.8, "stance": "up", "evidence_ids": ["x", "y"]},
    "B": {"id": "B", "quality": 0.9, "stance": "up", "evidence_ids": ["x"]},
    "C": {"id": "C", "quality": 0.7, "stance": "down", "evidence_ids": ["z"]},
}
SAME_EVENT = {
    k: {"id": k, "quality": 1.0, "stance": "event", "evidence_ids": ["one_event"]}
    for k in CARDS
}
LIMIT = 2
REGIMES = ("matched", "inverted_prior", "inverted_edges", "no_signal", "rare_answers")
ARCHIVE = Path(__file__).with_name("utility.json")


def designs():
    priors = ((0.2, 0.5, 0.8), (0.7, 0.4, 0.3), (0.45, 0.45, 0.45))
    graphs = (
        (),
        (("A", "B", 6.0), ("A", "C", 0.2)),
        (("C", "A", 0.1), ("A", "B", 3.0)),
    )
    # Each row gives (reliability, availability) for A, B, C.
    profiles = (
        ((0.85, 0.9), (0.85, 0.9), (0.85, 0.9)),
        ((0.6, 0.7), (0.95, 0.8), (0.8, 0.95)),
    )
    for prior, graph, profile, cost in product(
        priors, graphs, profiles, (0.03, 0.1, 0.2)
    ):
        yield joint.Plan(
            instruments=[
                joint.Instrument(
                    id=k, prior=p, reliability=r, availability=a, cost=cost
                )
                for k, p, (r, a) in zip(CARDS, prior, profile, strict=True)
            ],
            edges=[
                joint.Influence(parent=u, child=v, odds_ratio=o) for u, v, o in graph
            ],
            budget=LIMIT * cost,
            size=2,
            depth=2,
        )


def truth(plan, regime):
    """Change the data law only. The decision maker never sees this copy."""
    law = plan.model_copy(deep=True)
    if regime == "inverted_edges":
        for e in law.edges:
            e.odds_ratio = 1 / e.odds_ratio
    elif regime == "inverted_prior":
        for q in law.instruments:
            q.prior = 1 - q.prior
    elif regime == "no_signal":
        for q in law.instruments:
            q.reliability = 0.5
    elif regime == "rare_answers":
        for q in law.instruments:
            q.availability *= 0.25
    elif regime != "matched":
        raise ValueError(regime)
    return law


@dataclass(frozen=True)
class Leaf:
    history: tuple[tuple[str, str], ...]
    selection: tuple[str, ...]


def policies(plan, cards=CARDS):
    """Freeze every policy before scoring it under alternative data laws."""
    engines = {
        d: joint.Optimizer(plan.model_copy(update={"depth": d}), list(cards.values()))
        for d in (1, 2)
    }

    @cache
    def state(depth, history):
        return engines[depth].state(
            [
                joint.Observation(id=k, outcome=a, source=k, note="synthetic")
                for k, a in history
            ]
        )

    def walk(history=(), *, fixed=None, depth=2):
        decision = state(depth, history)
        i = len(history)
        if fixed is None:
            key = decision["next_id"]
        else:
            key = fixed[i] if i < len(fixed) else None
        if key is None:
            yield Leaf(history, tuple(decision["stop"]["selected_ids"]))
            return
        if i >= LIMIT:
            raise AssertionError("Policy exceeded the two-check horizon")
        for answer in joint.ANSWERS:
            yield from walk(history + ((key, answer),), fixed=fixed, depth=depth)

    available = {
        q.id: q.cost for q in plan.instruments if q.cost <= plan.budget + joint.EPS
    }
    # For compulsory checks the order cannot affect cost or the final posterior.
    fixed = {
        seq: tuple(walk(fixed=seq))
        for n in range(LIMIT + 1)
        for seq in combinations(available, n)
        if fsum(available[k] for k in seq) <= plan.budget + joint.EPS
    }
    first = tuple(available)[:1]
    best = max(fixed.values(), key=lambda leaves: evaluate(plan, leaves, cards)["net"])
    return {
        "prior": fixed[()],
        "first": fixed[first],
        "best_fixed": best,
        "voi_1": tuple(walk(depth=1)),
        "voi_2": tuple(walk(depth=2)),
    }, state(2, ())["value"]


def world_mass(law, world):
    mass = 1.0
    for q in law.instruments:
        odds = q.prior / (1 - q.prior)
        for e in law.edges:
            if e.child == q.id and e.parent in world:
                odds *= e.odds_ratio
        mass *= (odds if q.id in world else 1) / (1 + odds)
    return mass


def likelihood(q, answer, world):
    if answer == "unknown":
        return 1 - q.availability
    correct = (answer == "support") == (q.id in world)
    return q.availability * (q.reliability if correct else 1 - q.reliability)


def payoff(plan, selection, world, cards=CARDS):
    """Realized set utility, independently of the planner's posterior moments."""
    hits = [cards[k] for k in selection if k in world]
    evidence = [set(h["evidence_ids"]) for h in hits]
    return (
        sum(h["quality"] for h in hits)
        - plan.false_cost * (len(selection) - len(hits))
        - plan.read_cost * len(selection)
        + plan.coverage * bool(hits)
        + plan.diversity * len({h["stance"] for h in hits})
        - plan.redundancy
        * sum(len(a & b) / len(a | b) for a, b in combinations(evidence, 2))
    )


def evaluate(law, leaves, cards=CARDS):
    """Integrate each realized leaf over the eight worlds, charging unknowns too."""
    instruments = {q.id: q for q in law.instruments}
    mass = gross = cost = queries = 0.0
    for bits in product((False, True), repeat=len(instruments)):
        world = {k for k, bit in zip(instruments, bits, strict=True) if bit}
        prior = world_mass(law, world)
        for leaf in leaves:
            p = prior * prod(
                likelihood(instruments[k], a, world) for k, a in leaf.history
            )
            mass += p
            gross += p * payoff(law, leaf.selection, world, cards)
            cost += p * sum(instruments[k].cost for k, _ in leaf.history)
            queries += p * len(leaf.history)
    if not isclose(mass, 1, rel_tol=1e-12):
        raise AssertionError("Incomplete policy tree")
    return {"gross": gross, "cost": cost, "net": gross - cost, "queries": queries}


def protocol(cards):
    results = {r: [] for r in REGIMES}
    for plan in designs():
        trees, predicted = policies(plan, cards)
        for regime in REGIMES:
            law = truth(plan, regime)
            row = {name: evaluate(law, leaves, cards) for name, leaves in trees.items()}
            if regime == "matched" and abs(predicted - row["voi_2"]["net"]) > 1e-10:
                raise AssertionError("Planner and realized expectation disagree")
            results[regime].append(row)

    summary = {}
    for regime, rows in results.items():
        summary[regime] = {}
        for name, metrics in rows[0].items():
            gains = [r[name]["net"] - r["prior"]["net"] for r in rows]
            gaps = [r["voi_2"]["net"] - r[name]["net"] for r in rows]
            summary[regime][name] = {
                **{k: round(fmean(r[name][k] for r in rows), 9) for k in metrics},
                "gain_over_prior": round(fmean(gains), 9),
                "losses_to_prior": sum(g < -1e-10 for g in gains),
                "voi_2_wins": sum(g > 1e-10 for g in gaps),
                "voi_2_losses": sum(g < -1e-10 for g in gaps),
            }
    return {"cases": len(results["matched"]), "regimes": summary}


def audit():
    return {**protocol(CARDS), "same_event": protocol(SAME_EVENT)}


if __name__ == "__main__":
    actual = audit()
    if json.loads(ARCHIVE.read_text(encoding="utf-8")) != actual:
        raise SystemExit("Utility audit differs from the checked-in result")
    print(json.dumps(actual, indent=2))
