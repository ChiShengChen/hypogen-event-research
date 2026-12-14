"""Select a single-coordinate threshold from just the public partial observation."""

from dataclasses import dataclass
import numpy as np

KEYS = "PVF"


@dataclass(frozen=True)
class View:
    known: str
    value: int
    target: str
    center: int
    scale: int
    limit: int

    @property
    def bounds(self):
        return self.center - self.scale, self.center + self.scale

    @property
    def other(self):
        return KEYS.replace(self.known, "").replace(self.target, "")


@dataclass(frozen=True)
class Test:
    factor: str
    absolute: bool
    threshold: int

    def apply(self, x):
        return (abs(x) if self.absolute else x) >= self.threshold


def support(v):
    if (
        v.known not in tuple(KEYS)
        or v.target not in tuple(KEYS)
        or v.target == v.known
        or abs(v.value) > v.limit
        or v.scale < 1
    ):
        raise ValueError("invalid observation")
    left, right = v.bounds
    a, total = np.meshgrid(np.arange(-v.limit, v.limit + 1), np.arange(left, right + 1))
    d = total - a - v.value
    keep = abs(d) <= v.limit
    if not keep.any():
        raise ValueError("empty observation")
    columns = {
        v.known: np.full(keep.sum(), v.value),
        v.target: a[keep],
        v.other: d[keep],
    }
    return np.column_stack([columns[k] for k in KEYS])


def win(x):
    return abs(x) == abs(x).max(axis=1, keepdims=True)


def prior(v, x):
    u = x[:, [KEYS.index(v.target), KEYS.index(v.other)]] / (5.0 * v.scale)
    ll = -0.5 * (u**2).sum(axis=1)
    w = np.exp(ll - ll.max())
    return w / w.sum()


def splits(axis, weights, wins):
    # Each column stores either mass, winning mass, disqualification count
    # or support size. Reverse cumulative sums avoid subtracting tiny tails.
    offset = axis.min()
    idx = axis - offset
    data = np.column_stack(
        [weights, weights[:, None] * wins, ~wins, np.ones(len(wins))]
    )
    hist = np.stack([np.bincount(idx, weights=z) for z in data.T], axis=1)
    left = hist.cumsum(axis=0)[:-1]
    right = hist[::-1].cumsum(axis=0)[::-1][1:]
    correct = sum(s[:, 1:4].max(axis=1) for s in (left, right))
    sure = sum(s[:, 0] * (s[:, 4:7] == 0).any(axis=1) for s in (left, right))
    balance = np.minimum(left[:, 0], right[:, 0])
    for j, rank in enumerate(np.round(np.column_stack([correct, sure, balance]), 12)):
        if left[j, -1] > 0 and right[j, -1] > 0:
            yield int(offset + j + 1), tuple(rank)


def select(v):
    x = support(v)
    weights = prior(v, x)
    wins = win(x)
    a = x[:, KEYS.index(v.target)]
    options = [
        ((*rank, not absolute, -t), Test(v.target, absolute, t))
        for absolute in (False, True)
        for t, rank in splits(abs(a) if absolute else a, weights, wins)
    ]
    if not options:
        return Test(v.known, False, 0)
    return max(options, key=lambda item: item[0])[1]


def menu(v):
    redundant = Test(v.known, False, 0)
    return dict(
        first=redundant,
        repeat=redundant,
        rephrase=redundant,
        sign=Test(v.target, False, 0),
        magnitude=Test(v.target, True, abs(v.value) + 1),
        selected=select(v),
    )


def allowed(x, test, bit):
    return test.apply(x[:, KEYS.index(test.factor)]) == bit


def summarize(v, x):
    wins = win(x)
    weighted = (prior(v, x)[:, None] * wins).sum(axis=0)
    top = KEYS[np.argmax(weighted.round(12))]
    labels = lambda mask: "".join(k for k, b in zip(KEYS, mask) if b)
    return dict(
        states=len(x),
        possible=labels(wins.any(axis=0)),
        certain=labels(wins.all(axis=0)),
        program=top,
    )
