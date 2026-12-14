"""Exact depth-two policies for noisy single-component threshold queries.

The action set is K (best visible), A (queried first), D (other hidden),
plus optional R (reject). No historical labels enter optimize().
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import numpy as np

from research.noisy_disclosure import View, states, weights

TOL = 1e-11
ACTIONS = "KADR"
NONE = -1
METHODS = (
    "none",
    "one",
    "fixed2",
    "pre",
    "greedy",
    "same",
    "switch",
    "stop_only",
    "adaptive2",
    "adaptive",
)


@dataclass(frozen=True)
class Policy:
    first: int
    no: int
    yes: int
    leaves: str
    prior: float
    prior_questions: float


@lru_cache(maxsize=128)
def cuts(x):
    # Fixed comparison first, then signed and magnitude cuts. The first query
    # is always about A. At the second step, A precedes D on exact ties.
    return tuple(
        dict.fromkeys(
            [("abs", x.b)]
            + [("signed", t) for t in range(1 - x.limit, x.limit + 1)]
            + [("abs", t) for t in range(1, x.limit + 1)]
        )
    )


def describe(x, q):
    if q == NONE:
        return "-"
    side, idx = divmod(q, len(cuts(x)))
    kind, t = cuts(x)[idx]
    v = "AD"[side]
    return (f"|{v}|" if kind == "abs" else v) + ">=" + str(t)


def answer(x, q, a, d):
    if q == NONE:
        return 0
    side, idx = divmod(q, len(cuts(x)))
    kind, t = cuts(x)[idx]
    v = (a, d)[side]
    return int((abs(v) if kind == "abs" else v) >= t)


def outcomes(x, p, a, d, eta, correlated=False):
    """Enumerate the actual paths. A missing question ignores its flip."""
    first = answer(x, p.first, a, d)
    for e, f in product(range(2), repeat=2):
        prob = eta if e else 1 - eta
        prob *= int(e == f) if correlated else (eta if f else 1 - eta)
        if prob == 0:
            continue
        i = first ^ e if p.first != NONE else 0
        q = (p.no, p.yes)[i]
        j = answer(x, q, a, d) ^ f if q != NONE else 0
        yield prob, int(p.first != NONE) + int(q != NONE), p.leaves[2 * i + j], q


def replay(x, p, a, d, eta, cost, reject=None, correlated=False):
    top = max(x.b, abs(a), abs(d))
    good = {k for k, v in zip("KAD", (x.b, abs(a), abs(d))) if v == top}
    hit = n = defer = second = other = 0.0
    for prob, steps, k, q in outcomes(x, p, a, d, eta, correlated):
        hit += prob * (k in good)
        n += prob * steps
        defer += prob * (k == "R")
        second += prob * (steps == 2)
        other += prob * (q >= len(cuts(x)))
    if defer and reject is None:
        raise ValueError("missing rejection utility")
    return np.array(
        [
            hit,
            1 - defer,
            n,
            hit + (reject or 0) * defer - cost * n,
            second,
            other,
            p.prior,
        ]
    )


def first_max(v):
    return int(np.argmax(v >= v.max() - TOL))


def best_row(value, effort):
    # Break value ties by expected question count, then enumeration order.
    tied = value >= value.max() - TOL
    return int(np.argmax(tied & (effort <= effort[tied].min() + TOL)))


def best_label(m, reject):
    utility = m[:3] if reject is None else np.r_[m[:3], reject * m[3]]
    return ACTIONS[first_max(utility)]


def gain(m, reject):
    # Unnormalized probability of correct classification on this path.
    g = np.maximum(np.maximum(m[0], m[1]), m[2])
    return g if reject is None else np.maximum(g, reject * m[3])


class Mass:
    """Joint masses for all pairs, with no conditioning on observed truth."""

    def __init__(self, x, sigma=2):
        a, d, h = states(x)
        w = weights(x, a, d, sigma)
        self.n = len(cuts(x))
        qs = cuts(x)
        t = np.array([c[1] for c in qs])[:, None]
        absolute = np.array([c[0] == "abs" for c in qs])[:, None]
        bits = np.vstack([np.where(absolute, abs(v), v) >= t for v in (a, d)]).astype(
            float
        )
        m = np.vstack([h.T, np.ones(len(a))]) * w
        self.total = m.sum(axis=1)
        self.single = m @ bits.T
        self.double = np.stack([(bits[: self.n] * r) @ bits.T for r in m])

    def noisy(self, eta):
        if not 0 <= eta <= 0.5:
            raise ValueError("noise outside [0,0.5]")
        z = self.total[:, None, None]
        k = 1 - 2 * eta
        x = self.single[:, : self.n, None]
        y = self.single[:, None, :]
        both = k * k * self.double + eta * k * (x + y) + eta * eta * z
        left = eta * z + k * x
        right = eta * z + k * y
        cells = (z - left - right + both, right - both, left - both, both)
        return cells, ((z - left)[:, :, 0], left[:, :, 0])


def optimize(mass, eta=0.1, costs=(0.02,), reject=None):
    """Return all comparators. Recursion uses masses before normalization."""
    if (
        not costs
        or any(c < 0 for c in costs)
        or (reject is not None and not 0 <= reject <= 1)
    ):
        raise ValueError("invalid utility")
    n = mass.n
    cells, branch = mass.noisy(eta)
    stop = [gain(m, reject) for m in branch]
    # Each entry is a first-question / second-question pair. Optimize
    # leaf actions independently for both outcomes of the second question.
    ask = [gain(cells[i], reject) + gain(cells[i + 1], reject) for i in (0, 2)]
    idx = np.arange(n)
    pair = ask[0] + ask[1]
    fi, fj = divmod(first_max(pair), 2 * n)
    one = first_max(stop[0] + stop[1])
    initial = float(gain(mass.total, reject))
    pool = {}
    for name, lo, hi in [("same", 0, n), ("switch", n, 2 * n), ("all", 0, 2 * n)]:
        pool[name] = []
        for i in range(2):
            mat = ask[i][:, lo:hi]
            col = lo + (mat >= mat.max(axis=1, keepdims=True) - TOL).argmax(axis=1)
            pool[name].append((col, ask[i][idx, col]))
    all_plans = {}
    for cost in costs:

        def plan(root=NONE, q0=NONE, q1=NONE):
            root, q0, q1 = map(int, (root, q0, q1))
            if root == NONE:
                return Policy(
                    NONE, NONE, NONE, best_label(mass.total, reject) * 4, initial, 0.0
                )
            steps = 1.0
            value = 0.0
            labels = ""
            for i, q in enumerate((q0, q1)):
                if q == NONE:
                    value += stop[i][root]
                    labels += best_label(branch[i][:, root], reject) * 2
                else:
                    steps += branch[i][3, root]
                    value += ask[i][root, q]
                    for j in (0, 1):
                        labels += best_label(cells[2 * i + j][:, root, q], reject)
            return Policy(
                root, q0, q1, labels, float(value - cost * steps), float(steps)
            )

        def prefer(*candidates):
            return candidates[
                best_row(
                    np.array([p.prior for p in candidates]),
                    np.array([p.prior_questions for p in candidates]),
                )
            ]

        skip = plan()
        single = prefer(skip, plan(one))
        fixed = plan(fi, fj, fj)
        pre = prefer(single, fixed)

        def adaptive(kind="all", mandatory=False, block=None, greedy=False):
            values = np.zeros(n)
            steps = np.ones(n)
            qs = []
            for i, (q, v) in enumerate(pool[kind]):
                prob = branch[i][3]
                active = (v - cost * prob > stop[i] + TOL) & (i != block)
                if mandatory:
                    active[:] = True
                values += np.where(active, v, stop[i])
                steps += np.where(active, prob, 0.0)
                qs.append(np.where(active, q, NONE))
            r = single.first if greedy else best_row(values - cost * steps, steps)
            if r == NONE:
                return skip
            p = plan(r, qs[0][r], qs[1][r])
            return p if mandatory or greedy else prefer(skip, p)

        # If the same second question must be used after either response,
        # the only other possibilities are skipping one branch or both.
        stop_only = prefer(pre, adaptive(block=0), adaptive(block=1))
        plans = dict(
            none=skip,
            one=single,
            fixed2=fixed,
            pre=pre,
            greedy=adaptive(greedy=True),
            same=adaptive("same"),
            switch=adaptive("switch"),
            stop_only=stop_only,
            adaptive2=adaptive(mandatory=True),
            adaptive=adaptive(),
        )
        for k in plans:
            if plans["adaptive"].prior + 1e-9 < plans[k].prior:
                raise ArithmeticError(k)
        all_plans[cost] = plans
    return all_plans
