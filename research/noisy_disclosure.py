"""Exact one-bit decisions under symmetric report error. Contributions in integer ticks.

A, D are hidden. Only A can be queried. K is the larger visible magnitude.
Neither the true hidden pair nor its target enters fit().
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import numpy as np

A, D, K = 1, 2, 0
ACTIONS = "KAD"
PAIRS = np.array(list(product(range(3), repeat=2)))
LEFT, RIGHT = PAIRS.T
TOL = 1e-12


@dataclass(frozen=True)
class View:
    b: int
    lo: int
    hi: int
    limit: int
    scale: int = 1

    def __post_init__(self):
        if (
            self.lo > self.hi
            or self.b < 0
            or self.limit < 1
            or self.scale < 1
            or max(self.lo, -2 * self.limit) > min(self.hi, 2 * self.limit)
        ):
            raise ValueError("invalid observable view")


@dataclass(frozen=True)
class Rule:
    kind: str
    threshold: int
    no: int
    yes: int

    def reply(self, a):
        if self.kind == "skip":
            return False
        if self.kind == "abs":
            return abs(a) >= self.threshold
        if self.kind == "signed":
            return a >= self.threshold
        raise ValueError(self.kind)

    def credit(self, a, leaders, eta):
        b = self.reply(a)
        i, j = (self.yes, self.no) if b else (self.no, self.yes)
        return (1 - eta) * int(i in leaders) + eta * int(j in leaders)

    def text(self):
        if self.no == self.yes:
            return "skip:" + ACTIONS[self.no]
        return f"{self.kind}>={self.threshold}:{ACTIONS[self.no]}{ACTIONS[self.yes]}"


def prior_rule(x):
    """The earlier signed threshold. For a negative total reverse query and labels."""
    if x.lo > 2 * x.b:
        return Rule("signed", (x.lo + 1) // 2, D, A)
    if x.hi < -2 * x.b:
        return Rule("signed", x.hi // 2 + 1, A, D)
    return Rule("abs", x.b, K, A)


def states(x):
    """All feasible (a,d) pairs, packed in ascending a order."""
    n = x.limit
    a = np.arange(-n, n + 1, dtype=np.int64)
    low = np.maximum(-n, x.lo - a)
    high = np.minimum(n, x.hi - a)
    size = np.maximum(0, high - low + 1)
    idx = np.repeat(np.arange(len(a)), size)
    d = low[idx] + np.arange(len(idx)) - (np.cumsum(size) - size)[idx]
    a = a[idx]
    mag = np.column_stack((np.full(len(a), x.b), abs(a), abs(d)))
    h = (mag == mag.max(axis=1, keepdims=True)).astype(np.int8)
    return a, d, h


def table(x):
    """Rows ordered by priority: constant, fixed, then signed/absolute cuts."""
    n = x.limit
    signed = np.arange(-n + 1, n + 1)
    absolute = np.arange(1, n + 1)
    t = np.r_[0, x.b, signed, absolute]
    is_abs = np.r_[
        False, True, np.zeros(len(signed), bool), np.ones(len(absolute), bool)
    ]
    return t, is_abs


def valid_thresholds(x, a, h):
    """No-loss feasibility at both noise endpoints and all-world identification."""
    t, ab = table(x)
    ref = h[np.arange(len(a)), (abs(a) >= x.b).astype(int)].astype(bool)
    # At eta=1/2, both decoders ignore the realized bit in expectation.
    # The pair must contain at least as many right actions as (K,A) in every state.
    patterns = np.unique(h @ np.array([1, 2, 4]))
    labels = ((patterns[:, None] & (1 << np.arange(3))) > 0).astype(np.int8)
    half = (
        labels[:, LEFT] + labels[:, RIGHT] >= (labels[:, K] + labels[:, A])[:, None]
    ).all(axis=0)

    def correct_on(use):
        mask = np.empty((len(t), len(PAIRS)), bool)
        for absolute in (False, True):
            u = abs(a) if absolute else a
            bad = use[:, None] & (h == 0)
            lo = np.min(np.where(bad, u[:, None], 2 * x.limit + 1), axis=0)
            hi = np.max(np.where(bad, u[:, None], -2 * x.limit - 1), axis=0)
            z = t[ab == absolute, None]
            mask[ab == absolute] = (z <= lo[LEFT]) & (z > hi[RIGHT])
        mask[0] &= LEFT == RIGHT
        return mask

    return correct_on(ref) & half, correct_on(np.ones_like(ref))


def weights(x, a, d, sigma):
    if sigma is None:
        return np.full(len(a), 1 / len(a))
    if sigma <= 0:
        raise ValueError("sigma must be positive")
    logw = -(a * a + d * d) / (2 * (sigma * x.scale) ** 2)
    w = np.exp(logw - logw.max())
    return w / w.sum()


def bins(x, a, h, w):
    n = x.limit
    by_a = np.column_stack(
        [np.bincount(a + n, weights=w * h[:, k], minlength=2 * n + 1) for k in range(3)]
    )
    by_abs = by_a[n:].copy()
    by_abs[1:] += by_a[n - 1 :: -1]

    def prefix(z):
        return np.vstack((np.zeros((1, 3)), z.cumsum(axis=0)))

    # Table entry stores mass with queried quantity strictly below each cut.
    p = prefix(by_abs)
    below = np.vstack(
        [np.zeros((1, 3)), p[min(x.b, n + 1)], prefix(by_a)[1:-1], p[1:-1]]
    )
    above = np.maximum(0.0, by_a.sum(axis=0) - below)
    good = below[:, LEFT] + above[:, RIGHT]
    bad = below[:, RIGHT] + above[:, LEFT]
    return by_a, good, bad


def limits(h, w, by_a):
    """Affine-in-noise endpoints for every action pair after optimal encoding."""
    # Compress the seven possible sets of tied leaders before comparing pairs.
    code = h @ np.array([1, 2, 4])
    mass = np.bincount(code, weights=w, minlength=8)
    labels = (np.arange(8)[:, None] & (1 << np.arange(3))) > 0
    union = mass @ (labels[:, LEFT] | labels[:, RIGHT])
    both = mass @ (labels[:, LEFT] & labels[:, RIGHT])
    first = np.maximum(by_a[:, LEFT], by_a[:, RIGHT]).sum(axis=0)
    second = np.minimum(by_a[:, LEFT], by_a[:, RIGHT]).sum(axis=0)
    return first, second, union, both


def identify(x, a, d, h, exact):
    """Universal certificates depend on support, never on rounded posterior masses."""
    ids, offsets = np.unique(a, return_index=True)
    shared = np.minimum.reduceat(h, offsets, axis=0).astype(bool)
    grouped = (shared[:, LEFT] | shared[:, RIGHT]).all(axis=0).any()
    full = (h[:, LEFT] | h[:, RIGHT]).all(axis=0).any()
    assert int(exact.any()) <= int(grouped) <= int(full)
    # A single fixed A can already be incompatible with one correct action.
    witness = None
    for pos in np.flatnonzero(~shared.any(axis=1)):
        s = offsets[pos]
        length = (offsets[pos + 1] if pos + 1 < len(ids) else len(a)) - s
        pairs = np.argwhere((h[s : s + length] @ h[s : s + length].T) == 0)
        if len(pairs):
            i, j = pairs[0]
            witness = (int(ids[pos]), int(d[s + i]), int(d[s + j]))
            break
    return bool(exact.any()), bool(grouped), bool(full), witness


def choose(values, allowed, t, ab):
    peak = values[allowed].max()
    candidates = allowed & (values >= peak - TOL)
    ix = np.argmax(candidates)
    r, j = divmod(int(ix), len(PAIRS))
    i, k = map(int, PAIRS[j])
    if i == k:
        return Rule("skip", 0, i, k), float(peak)
    return Rule("abs" if ab[r] else "signed", int(t[r]), i, k), float(peak)


@dataclass(frozen=True)
class Decision:
    rules: dict
    objective: dict
    certainty: tuple
    count: int


RATES = (0, 0.05, 0.1, 0.2, 0.3, 0.5)


@lru_cache(maxsize=4096)
def fit(x, sigma=2, rates=RATES):
    if any(not 0 <= e <= 0.5 for e in rates) or not rates:
        raise ValueError("noise outside [0,0.5]")
    a, d, h = states(x)
    t, ab = table(x)
    safe, exact = valid_thresholds(x, a, h)
    cert = identify(x, a, d, h, exact)
    w = weights(x, a, d, sigma)
    by_a, clean, flipped = bins(x, a, h, w)
    first, second, union, both = limits(h, w, by_a)
    allowed = np.ones_like(safe)
    allowed[0] = LEFT == RIGHT
    fixed = allowed.copy()
    fixed[2:] = False
    skip = fixed.copy()
    skip[1] = False
    plain, _ = choose(clean, allowed, t, ab)
    result = {}
    for eta in rates:
        v = (1 - eta) * clean + eta * flipped
        rules = {
            "fixed": Rule("abs", x.b, K, A),
            "previous": prior_rule(x),
            "ignore_noise": plain,
        }
        obj = {
            "arbitrary_a": float(((1 - eta) * first + eta * second).max()),
            "full_bit": float(((1 - eta) * union + eta * both).max()),
        }
        for key, mask in (
            ("skip", skip),
            ("recode", fixed),
            ("free", allowed),
            ("safe", safe),
        ):
            rules[key], obj[key] = choose(v, mask, t, ab)
        obj["fixed"] = float(v[1, 1])  # (K, A)
        if (
            obj["skip"] > obj["recode"] + TOL
            or obj["recode"] > obj["free"] + TOL
            or obj["fixed"] > obj["safe"] + TOL
            or obj["safe"] > obj["free"] + TOL
            or obj["free"] > obj["arbitrary_a"] + TOL
            or obj["arbitrary_a"] > obj["full_bit"] + TOL
        ):
            raise ArithmeticError((x, eta, obj))
        result[eta] = Decision(rules, obj, cert, len(a))
    return result
