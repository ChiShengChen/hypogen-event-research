"""Unseen warehouse settings. Draw a full potential-outcome table before actions."""

from random import Random

SHAPES = ("bypass", "fork", "island", "two_chains", "loop")
LAWS = ("queue", "synergy", "lookup", "ceiling")
STATES = [f"{i:04b}" for i in range(16)]


def surface(rng, law):
    costs = rng.sample([2, 4, 6, -4, -7, 8, -2], 4)
    base = rng.choice([-1, 1])
    f = {}
    for s in STATES:
        a, b, c, d = map(int, s)
        static = sum(t * int(x) for x, t in zip(s, costs, strict=True))
        for z in (0, 1):
            v = static + 3 * z * (a - d)
            if law == "queue":
                v += base * 14 * int(2 * a + b + c - d + z >= 3)
            elif law == "synergy":
                v += base * 9 * (-1) ** (a + c + d + z) + 7 * b * d
            elif law == "ceiling":
                v = max(-9, min(14, v + 9 * c * z)) + base * 6 * b * (1 - z)
            else:
                v = rng.randint(-20, 20)
            f[s + str(z)] = v
    return f


def network(rng, z, endpoints, shape, f):
    labels = rng.sample([s for s in STATES if s not in endpoints], 8)
    labels.insert(0, endpoints[0])
    labels.insert(3, endpoints[1])
    labels = [s + z for s in labels]

    def edge(i, j, e):
        a, b = labels[i], labels[j]
        if rng.randrange(2):
            a, b = b, a
        return [a, b, f[b] - f[a] + rng.randint(-e, e), e]

    observed = [
        edge(i, j, rng.choice([0, 1, 1, 2, 3]))
        for i, j in [(0, 1), (2, 1), (3, 4), (5, 4), (6, 7), (7, 8)]
    ]
    if shape in ("wide", "loop"):
        observed.append(edge(2, 5, 4))
    if shape == "loop":
        observed.extend([edge(0, 2, 2), edge(1, 4, 5)])
    offered = [(1, 6), (0, 2), (3, 5), (7, 9), (8, 9)]
    if shape != "blocked":
        offered[3] = (8, 4)
    if shape in ("wide", "short", "loop"):
        offered[4] = (2, 3)
    if shape in ("short", "loop"):
        offered[0] = (0, 5)
    if shape == "short":
        offered[2] = (1, 4)
    return observed, [edge(a, b, rng.choice([0, 1, 2, 3])) for a, b in offered]


def make(seed):
    rng = Random(seed)
    cases, hidden = {}, {}
    for batch in (0, 1):
        cells = [(g, l) for g in SHAPES for l in LAWS]
        rng.shuffle(cells)
        for i, (g, l) in enumerate(cells):
            k = f"W{1 + i + 20 * batch:02}"
            deploy = rng.sample(STATES, 2)
            f = surface(rng, l)
            pair = {
                "bypass": ["chain", "wide"],
                "fork": ["short", "short"],
                "island": ["blocked", "loop"],
                "two_chains": ["chain", "chain"],
                "loop": ["loop", "short"],
            }[g]
            rng.shuffle(pair)
            seen = []
            actions = []
            for z, shape in zip("01", pair, strict=True):
                x, y = network(rng, z, deploy, shape, f)
                seen.extend(x)
                actions.extend(y)
            rng.shuffle(seen)
            rng.shuffle(actions)
            cuts = [rng.randint(0, 5), rng.randint(0, 5), rng.randint(-4, 5)]
            u, v = deploy
            a, b = [f[v + z] - f[u + z] for z in "01"]
            cases[k] = {
                "deploy": deploy,
                "cuts": cuts,
                "seen": seen,
                "menu": [[x, y, e] for x, y, _, e in actions],
            }
            hidden[k] = {
                "law": l,
                "shape": g,
                "surface": f,
                "effects": [a, b, b - a],
                "responses": [y for _, _, y, _ in actions],
            }
    return cases, hidden
