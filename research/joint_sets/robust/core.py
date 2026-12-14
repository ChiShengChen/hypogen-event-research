"""Exact, deterministic, finite-horizon decisions for a four-claim hypothesis tree.

A policy is planned without access to the actual world. Its per-world payoff table
integrates all possible observations and can subsequently be scored under any prior.
"""

from dataclasses import dataclass
from itertools import combinations
import numpy as np

from research_app.joint import EPS, overlap

BITS = ((np.arange(16)[:, None] >> np.arange(4)) & 1).astype(bool)
FLIPS = ((np.arange(8)[:, None] >> np.arange(2, -1, -1)) & 1).astype(bool)
METRICS = ("net", "hits", "false", "any", "questions", "cost")


def intercept(a, b, odds):
    """Conditional child probability when parent is false, given two marginals."""
    if not (0 < a < 1 and 0 < b < 1 and 0 < odds < np.inf):
        raise ValueError("Interior marginals and finite positive odds required")
    lo, hi = 0.0, 1.0
    for _ in range(55):
        u = (lo + hi) / 2
        if (1 - a) * u + a * odds * u / (1 - u + odds * u) < b:
            lo = u
        else:
            hi = u
    return (lo + hi) / 2


def family(p, parents, odds):
    """Return the eight joint priors and independent product, all with marginals p."""
    p = np.asarray(p, dtype=float)
    if p.shape != (4,) or len(parents) != 3 or len(odds) != 3:
        raise ValueError("Expected four nodes and three edges")
    independent = np.where(BITS, p, 1 - p).prod(axis=1)
    weight = np.broadcast_to(np.where(BITS[:, 0], p[0], 1 - p[0]), (8, 16)).copy()
    for child, (parent, r) in enumerate(zip(parents, odds), 1):
        if not 0 <= parent < child:
            raise ValueError("Each parent must precede its child")
        for flipped, ratio in [(False, r), (True, 1 / r if r else 0)]:
            u = intercept(p[parent], p[child], ratio)
            prob = np.where(BITS[:, parent], ratio * u / (1 - u + ratio * u), u)
            weight[FLIPS[:, child - 1] == flipped] *= np.where(
                BITS[:, child], prob, 1 - prob
            )
    assert np.max(abs(weight.sum(axis=1) - 1)) < 1e-11
    assert np.max(abs(weight @ BITS - p)) < 1e-11
    return weight, independent


def beliefs(graphs, independent, rho=0.30):
    if not 0 <= rho <= 1:
        raise ValueError("Invalid contamination weight")
    return {
        "I": independent[None, :],
        "N": graphs[:1],
        "S": (1 - rho) * graphs[:1] + rho * independent,
        "R": (1 - rho) * graphs[:1] + rho * graphs,
    }


@dataclass(frozen=True)
class Check:
    node: int
    reliability: float
    availability: float
    price: float

    def likelihood(self):
        if not (
            0 <= self.node < 4
            and 0.5 <= self.reliability <= 1
            and 0 <= self.availability <= 1
            and np.isfinite(self.price)
            and self.price >= 0
        ):
            raise ValueError("Invalid check")
        hit = np.where(BITS[:, self.node], self.reliability, 1 - self.reliability)
        a = self.availability
        choices = np.array([a * hit, a * (1 - hit), np.full(16, 1 - a)])
        return {y: vector for y, vector in enumerate(choices) if vector.max() > 0}


def rewards(cards, targets):
    """Rows are sets, columns are worlds. Matches the joint.Plan defaults."""
    groups = [g for k in range(4) for g in combinations(targets, k)]
    scores = np.zeros((len(groups), 16, len(METRICS)))
    for j, chosen in enumerate(groups):
        hits = BITS[:, chosen].sum(axis=1)
        false = len(chosen) - hits
        utility = 0.4 * (hits > 0) - 0.8 * false - 0.05 * len(chosen)
        for i in chosen:
            utility += cards[i]["quality"] * BITS[:, i]
        for stance in {cards[i]["stance"] for i in chosen}:
            members = [i for i in chosen if cards[i]["stance"] == stance]
            utility += 0.2 * BITS[:, members].any(axis=1)
        for a, b in combinations(chosen, 2):
            utility -= 0.35 * overlap(cards[a], cards[b]) * (BITS[:, a] & BITS[:, b])
        scores[j, :, :4] = np.column_stack([utility, hits, false, hits > 0])
    return groups, scores


@dataclass
class Policy:
    value: float
    by_world: np.ndarray
    decisions: dict

    def replay(self, answers):
        """Follow only paid answers. Answers use 0 for support, 1 for contradiction, 2 for unknown."""
        h = ()
        while True:
            action = self.decisions[h]
            if isinstance(action, tuple):
                return h, action
            h = tuple(sorted((*h, (action, answers[action]))))


class Problem:
    def __init__(self, cards, checks, budget=0.28, targets=(0, 1, 2, 3)):
        if (
            not np.isfinite(budget)
            or budget < 0
            or len(cards) != 4
            or len(set(targets)) != len(targets)
            or not set(targets) <= set(range(4))
        ):
            raise ValueError("Invalid eligibility or budget")
        self.groups, self.scores = rewards(cards, targets)
        self.budget = budget
        self.checks = {q.node: q for q in checks}
        if len(checks) != len(self.checks):
            raise ValueError("A check may appear only once")
        kernels = {q.node: q.likelihood() for q in checks}
        # Histories are unordered sets of node-answer pairs. Each node is queried at most once.
        self.hist = [()]
        where = {(): 0}
        likelihoods = [np.ones(16)]
        self.options = {}
        for j, h in enumerate(self.hist):
            if len(h) == 2:
                break
            spent = sum(self.checks[i].price for i, _ in h)
            options = []
            for i, q in self.checks.items():
                if any(n == i for n, _ in h) or spent + q.price > budget + EPS:
                    continue
                children = []
                for y, likelihood in kernels[i].items():
                    after = tuple(sorted((*h, (i, y))))
                    if after not in where:
                        where[after] = len(self.hist)
                        self.hist.append(after)
                        likelihoods.append(likelihoods[j] * likelihood)
                    children.append(where[after])
                options.append(
                    (i, np.array(children), np.array(list(kernels[i].values())))
                )
            self.options[j] = options
        self.likelihood = np.array(likelihoods)

    def solve(self, priors):
        """Nature chooses the worst posterior *before* each random answer.

        Stopping wins ties. Equal positive query values prefer greater one-step
        benefit and then input order, as in research_app.joint. No truth input.
        """
        prior = np.atleast_2d(np.asarray(priors, dtype=float))
        if (
            prior.shape[1:] != (16,)
            or not len(prior)
            or np.any(prior <= 0)
            or not np.all(np.isfinite(prior))
            or np.max(abs(prior.sum(axis=1) - 1)) > 1e-9
        ):
            raise ValueError("Each prior must be positive and sum to one")
        weighted = self.likelihood[:, None, :] * prior[None, :, :]
        prob = weighted.sum(axis=2)
        posterior = weighted / prob[:, :, None]
        utility = (posterior @ self.scores[:, :, 0].T).min(axis=1)
        choice = (utility >= utility.max(axis=1, keepdims=True) - EPS).argmax(axis=1)
        stop = utility[np.arange(len(choice)), choice]
        v = stop.copy()
        picked = [self.groups[k] for k in choice]
        realized = self.scores[choice].copy()
        for j in reversed(self.options):
            tie = -np.inf
            for i, children, kernel in self.options[j]:
                price = self.checks[i].price
                transition = prob[children].T / prob[j, :, None]
                value = (transition @ v[children]).min() - price
                immediate = (transition @ stop[children]).min() - price
                if value > v[j] + EPS or (
                    value > stop[j] + EPS
                    and abs(value - v[j]) <= EPS
                    and immediate > tie + EPS
                ):
                    picked[j] = i
                    v[j] = value
                    tie = immediate
                    realized[j] = (kernel[:, :, None] * realized[children]).sum(axis=0)
                    realized[j, :, 0] -= price
                    realized[j, :, 4] += 1
                    realized[j, :, 5] += price
        # Every fixed scenario is admissible under the rectangular adversary.
        assert np.min(prior @ realized[0, :, 0]) >= v[0] - 1e-9
        return Policy(float(v[0]), realized[0].copy(), dict(zip(self.hist, picked)))
