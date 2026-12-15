"""Exact Bayesian inference and set-valued decisions for a bounded research session.

No model or network calls. Bits represent nonexclusive claims. Probability inputs
are scenario assumptions, never inferred from source count or language-model prose.
"""

from itertools import combinations
from math import exp, fsum, log, log1p
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .schema import Schema

MAX_ACTIVE = 12
EPS = 1e-12
Id = Annotated[str, Field(min_length=1, max_length=100)]
Price = Annotated[float, Field(strict=True, ge=0, le=100)]
ANSWERS = ("support", "contradict", "unknown")


class Instrument(Schema):
    id: Id
    prior: float = Field(default=0.5, strict=True, ge=0.001, le=0.999)
    reliability: float = Field(default=0.8, strict=True, ge=0.5, le=0.999)
    availability: float = Field(default=0.9, strict=True, ge=0, le=1)
    cost: Price = 0.04


class Influence(Schema):
    parent: Id
    child: Id
    odds_ratio: float = Field(strict=True, ge=0.01, le=100)


class Plan(Schema):
    instruments: list[Instrument] = Field(max_length=MAX_ACTIVE)
    edges: list[Influence] = Field(default_factory=list, max_length=66)
    budget: Price = 0.12
    depth: int = Field(default=1, strict=True, ge=1, le=2)
    size: int = Field(default=3, strict=True, ge=1, le=3)
    false_cost: Price = 0.8
    read_cost: Price = 0.05
    coverage: Price = 0.4
    diversity: Price = 0.2
    redundancy: Price = 0.35

    @model_validator(mode="after")
    def validate_graph(self):
        ids = [v.id for v in self.instruments]
        if len(ids) != len(set(ids)):
            raise ValueError("同一張卡只能啟用一次")
        incoming = {i: set() for i in ids}
        for e in self.edges:
            if e.child not in incoming or e.parent not in incoming:
                raise ValueError("依賴兩端都必須是啟用中的假說")
            if e.parent in incoming[e.child]:
                raise ValueError("同方向的依賴不可重複")
            incoming[e.child].add(e.parent)
        done = set()
        while len(done) < len(ids):
            ready = {i for i, parents in incoming.items() if parents <= done} - done
            if not ready:
                raise ValueError("依賴不可包含自我連結或迴圈")
            done.update(ready)
        return self


class Observation(Schema):
    id: Id
    outcome: Literal["support", "contradict", "unknown"]
    source: str = Field(min_length=1, max_length=500)
    note: str = Field(min_length=1, max_length=1500)


def normalize(weights):
    z = fsum(weights)
    if z <= 0:
        raise ValueError("觀察結果在這組設定下不可能出現")
    return [w / z for w in weights]


def prior_distribution(plan):
    """The DAG factorization is order independent. Bit positions follow the request."""
    where = {x.id: j for j, x in enumerate(plan.instruments)}
    edges = [[] for _ in where]
    for e in plan.edges:
        edges[where[e.child]].append((1 << where[e.parent], log(e.odds_ratio)))
    weights = []
    logits = [log(q.prior) - log1p(-q.prior) for q in plan.instruments]
    for world in range(1 << len(where)):
        mass = 1.0
        for i, base in enumerate(logits):
            odds = base + fsum(w for bit, w in edges[i] if world & bit)
            # Calculate the small tail directly for near-deterministic factors.
            mass /= 1 + exp(-odds if world & (1 << i) else odds)
        weights.append(mass)
    return normalize(weights)


def likelihood(q, outcome):
    if outcome == "unknown":
        return 1 - q.availability, 1 - q.availability
    hit = q.availability * q.reliability
    miss = q.availability * (1 - q.reliability)
    if outcome == "support":
        return miss, hit
    if outcome == "contradict":
        return hit, miss
    raise ValueError("無法識別的觀察結果")


def posterior(weights, i, q, outcome):
    lo, hi = likelihood(q, outcome)
    if lo == hi and lo > 0:
        return weights[:]
    return normalize(
        [p * (hi if mask & (1 << i) else lo) for mask, p in enumerate(weights)]
    )


def moments(weights):
    """Upper zeta transform. M[J] is the probability all claims in bitmask J hold."""
    out = weights[:]
    stride = 1
    while stride < len(out):
        for start in range(0, len(out), stride * 2):
            for j in range(start, start + stride):
                out[j] += out[j + stride]
        stride *= 2
    out[0] = 1.0
    return out


def overlap(a, b):
    x, y = set(a["evidence_ids"]), set(b["evidence_ids"])
    return len(x & y) / len(x | y) if x or y else 0.0


def any_term(coeff, indices, weight):
    """Inclusion-exclusion for the event that at least one selected claim holds."""
    for k in range(1, len(indices) + 1):
        for group in combinations(indices, k):
            mask = sum(1 << j for j in group)
            coeff[mask] = coeff.get(mask, 0) + weight * (1 if k % 2 else -1)


class Optimizer:
    def __init__(self, plan, cards, *, prefer_disagreement=False):
        self.prefer_disagreement = prefer_disagreement
        self.plan = plan
        self.q = plan.instruments
        self.ids = [q.id for q in self.q]
        by_id = {x["id"]: x for x in cards}
        if set(self.ids) - by_id.keys():
            raise ValueError("有假說不屬於這份報告的合格候選")
        self.cards = [by_id[k] for k in self.ids]
        self.models = []
        for size in range(1, plan.size + 1):
            for subset in combinations(range(len(self.q)), size):
                coeff = {0: -size * (plan.false_cost + plan.read_cost)}
                groups = {}
                for i in subset:
                    card = self.cards[i]
                    coeff[1 << i] = card["quality"] + plan.false_cost
                    groups.setdefault(card["stance"], []).append(i)
                any_term(coeff, subset, plan.coverage)
                for members in groups.values():
                    any_term(coeff, members, plan.diversity)
                for i, j in combinations(subset, 2):
                    mask = (1 << i) | (1 << j)
                    coeff[mask] = coeff.get(mask, 0) - plan.redundancy * overlap(
                        self.cards[i], self.cards[j]
                    )
                self.models.append((subset, tuple(coeff.items())))
        self.prior = prior_distribution(plan)

    def best(self, m):
        value, chosen = 0.0, ()
        for subset, coeff in self.models:
            score = sum(c * m[k] for k, c in coeff)
            if score > value + EPS:
                value, chosen = score, subset
        return {
            "utility": value,
            "selected_ids": [self.ids[i] for i in chosen],
            "decision": "select" if chosen else "abstain",
        }

    def branches(self, m, i):
        """Conditional moments. No independence approximation, including for descendants."""
        bit = 1 << i
        for answer in ANSWERS:
            lo, hi = likelihood(self.q[i], answer)
            z = lo * (1 - m[bit]) + hi * m[bit]
            if z <= 0:
                continue
            if lo == hi:
                yield answer, z, m
            else:
                # Entries involving i need no subtraction of almost equal terms.
                out = [
                    (lo * max(0, x - m[k | bit]) + hi * m[k | bit]) / z
                    for k, x in enumerate(m)
                ]
                out[0] = 1.0
                yield answer, z, out

    def policy(self, m, unused, budget, depth=None):
        depth = self.plan.depth if depth is None else depth
        stop = self.best(m)
        scores = []
        for i in unused:
            q = self.q[i]
            affordable = q.cost <= budget + EPS
            expected = immediate = 0.0
            outcomes = []
            for outcome, prob, child in self.branches(m, i):
                next_check = None
                next_stop = self.best(child)
                value = next_stop["utility"]
                if depth > 1 and affordable and len(unused) > 1:
                    rest = tuple(
                        j
                        for j in unused
                        if j != i and self.q[j].cost <= budget - q.cost + EPS
                    )
                    if rest:
                        follow = self.policy(
                            child, rest, max(0, budget - q.cost), depth - 1
                        )
                        value = follow["value"]
                        next_check = follow["next_id"]
                immediate += prob * next_stop["utility"]
                expected += prob * value
                outcomes.append(
                    dict(
                        outcome=outcome,
                        probability=prob,
                        **next_stop,
                        continuation_value=value,
                        next_id=next_check
                    )
                )
            gross = expected - stop["utility"]
            scores.append(
                dict(
                    id=q.id,
                    cost=q.cost,
                    affordable=affordable,
                    gain=gross if affordable else None,
                    net=gross - q.cost if affordable else None,
                    one_step_net=(
                        immediate - stop["utility"] - q.cost if affordable else None
                    ),
                    outcomes=outcomes,
                )
            )
        # The V16 tie break preserves the cost threshold and maximized utility.
        # Measure which choices would change, without treating stances as exclusive.
        if self.prefer_disagreement:
            for row in scores:
                choices = {o["outcome"]: set(o["selected_ids"]) for o in row["outcomes"]}
                row["changed_ids"] = sorted(choices.get("support", set()) ^ choices.get("contradict", set()))
        winner = None
        for row in scores:
            if (
                row["affordable"]
                and row["net"] > EPS
                and (
                    winner is None
                    or row["net"] > winner["net"] + EPS
                    or (
                        abs(row["net"] - winner["net"]) <= EPS
                        and (row["one_step_net"] > winner["one_step_net"] + EPS
                             or (self.prefer_disagreement
                                 and abs(row["one_step_net"] - winner["one_step_net"]) <= EPS
                                 and len(row["changed_ids"]) > len(winner["changed_ids"])))
                    )
                )
            ):
                winner = row
        if winner:
            reason = "positive_net_value"
        elif not self.ids:
            reason = "no_candidates"
        elif not unused:
            reason = "exhausted"
        elif not any(r["affordable"] for r in scores):
            reason = "budget"
        else:
            reason = "no_positive_value"
        return dict(
            stop=stop,
            action="ask" if winner else "stop",
            reason=reason,
            next_id=winner["id"] if winner else None,
            value=stop["utility"] + (winner["net"] if winner else 0.0),
            questions=scores,
        )

    def marginals(self, m):
        return {key: m[1 << i] for i, key in enumerate(self.ids)}

    def state(self, observations):
        weights = self.prior
        prior = moments(weights)
        m = prior
        used = set()
        sources = set()
        costs = []
        trace = []
        for obs in observations:
            if obs.id not in self.ids or obs.id in used:
                raise ValueError("查核項目不存在或已使用")
            source = " ".join(obs.source.split()).casefold()
            if source in sources:
                raise ValueError("同一觀察來源不可重複計入，請核對資料識別碼")
            sources.add(source)
            i = self.ids.index(obs.id)
            used.add(obs.id)
            costs.append(self.q[i].cost)
            if fsum(costs) > self.plan.budget + EPS:
                raise ValueError("超出剩餘查核預算")
            before = m
            weights = posterior(weights, i, self.q[i], obs.outcome)
            m = moments(weights)
            trace.append(
                dict(
                    observation=obs.model_dump(),
                    cost=self.q[i].cost,
                    before=self.marginals(before),
                    after=self.marginals(m),
                    before_set=self.best(before),
                    after_set=self.best(m),
                )
            )
        remaining = max(0, self.plan.budget - fsum(costs))
        decision = self.policy(
            m, tuple(i for i, key in enumerate(self.ids) if key not in used), remaining
        )
        return dict(
            **decision,
            spent=fsum(costs),
            remaining=remaining,
            prior=self.marginals(prior),
            posterior=self.marginals(m),
            trace=trace,
            evaluated_sets=len(self.models) + 1,
            worlds=len(weights)
        )
