"""Independent simulated campaign. No estimator imports or fitted coefficients."""

from itertools import product
from random import Random

LAWS = ("four_way", "threshold", "saturation", "table")
GRAPHS = ("two_routes", "detour", "blocked", "precision")
SOURCES = ("steady", "persistent_break", "silent_break", "noisy")
STATES = ["".join(b) for b in product("01", repeat=4)]


def response(rng, kind):
    w = rng.sample([2, -4, 5, -3, 1], 5)
    shift = rng.choice([-6, -3, 3, 6])
    result = {}
    for u in STATES:
        for z in "01":
            bits = [int(x) for x in u + z]
            v = sum(a * b for a, b in zip(bits, w, strict=True))
            if kind == "four_way":
                v += shift * (-1) ** sum(bits[i] for i in (0, 1, 3, 4))
            elif kind == "threshold":
                v = 2 * v + shift * 3 * (v > 1)
            elif kind == "saturation":
                v = round(24 * v / (3 + abs(v))) + shift * bits[1] * bits[4]
            else:
                v = rng.randint(-17, 17)
            result[u + z] = v
    return result


def news(rng, kind):
    y = "".join(rng.choices("01", k=19))
    forecasts = {}
    names = rng.sample("abcde", 5)
    for i, k in enumerate(names):
        v = ""
        for j, t in enumerate(y):
            p = [0.69, 0.9, 0.77, 0.62, 0.8][i]
            if (kind == "persistent_break" and j >= 12) or (
                kind == "silent_break" and j == 18
            ):
                p = 1 - p
            if kind == "noisy":
                p = 0.55
            v += t if rng.random() < p else str(1 - int(t))
        forecasts[k] = v
    forecasts[names[-1]] = "".join(
        t if rng.random() < 0.94 else str(1 - int(t)) for t in forecasts[names[0]]
    )
    return y[:-1], forecasts, int(y[-1])


def network(rng, z, deploy, kind, law):
    # Four small experimental components with anonymous nonconsecutive labels.
    states = rng.sample([u for u in STATES if u not in deploy], 10)
    states.insert(0, deploy[0])
    states.insert(3, deploy[1])
    states = [s + z for s in states]
    seen = []
    possible = []

    def edge(i, j, noise):
        if rng.randrange(2):
            i, j = j, i
        a, b = states[i], states[j]
        return [a, b, law[b] - law[a] + rng.randint(-noise, noise), noise]

    for offset in (0, 3, 6, 9):
        seen.extend(
            [
                edge(offset, offset + 1, rng.randint(1, 2)),
                edge(offset + 1, offset + 2, rng.randint(1, 2)),
            ]
        )
    if kind == "wide":
        seen.append(edge(2, 5, 4))
    # Common distractors plus either a one-link or a two-link route, or no route.
    rows = [(0, 2), (3, 5), (6, 10), (4, 11), (1, 7), (8, 9)]
    if kind in ("single", "wide"):
        rows[0] = (rng.choice([0, 1]), rng.choice([4, 5]))
        rows[3] = (6, 3)
    if kind == "chain":
        rows[3] = (8, 4)
    # Blocked condition: no candidate touches the target component from outside.
    if kind == "none":
        rows[3] = (9, 11)
    for i, j in rows:
        a, b, y, n = edge(i, j, rng.choice([1, 1, 2, 3]))
        possible.append(([a, b, n], y))
    return seen, possible


def case(rng, kind, graph, market):
    law = response(rng, kind)
    start, end = rng.sample(STATES, 2)
    deploy = [start, end]
    truth = [law[end + z] - law[start + z] for z in "01"]
    modes = {
        "two_routes": ["single", "single"],
        "detour": ["chain", "wide"],
        "blocked": ["chain", "none"],
        "precision": ["wide", "single"],
    }[graph].copy()
    rng.shuffle(modes)
    seen = []
    menu = []
    for z, shape in zip("01", modes, strict=True):
        current, probes = network(rng, z, deploy, shape, law)
        seen.extend(current)
        menu.extend(probes)
    rng.shuffle(menu)
    rng.shuffle(seen)
    closed, reports, z = news(rng, market)
    return (
        {
            "deploy": deploy,
            "seen": seen,
            "menu": [p for p, _ in menu],
            "closed": closed,
            "reports": reports,
        },
        {
            "kind": kind,
            "graph": graph,
            "market": market,
            "responses": [v for _, v in menu],
            "truth": truth,
            "context": z,
            "gain": truth[z],
            "surface": law,
        },
    )


def make(seed):
    rng = Random(seed)
    public = {}
    private = {}
    for b in range(2):
        assignments = [list(names) * 4 for names in (LAWS, GRAPHS, SOURCES)]
        for group in assignments:
            rng.shuffle(group)
        for i, args in enumerate(zip(*assignments, strict=True)):
            k = f"S{i + 16 * b + 1:02}"
            public[k], private[k] = case(rng, *args)
    return public, private
