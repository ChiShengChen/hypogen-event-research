"""Sharp depth-five frontier. All certificate arithmetic is integral."""

import json
from pathlib import Path
from itertools import product

from functools import lru_cache

# K -> (slope of the bound in absolute value, worst-case depth).
# Only K=10 also has a matching impossibility certificate on the line.
FRONTIERS = {10: (2, 5), 41: (2, 7), 82: (11, 8)}


@lru_cache(maxsize=1)
def slopes():
    return json.loads((Path(__file__).parent / "results/slopes.json").read_text())


def below(K, B, gap, eps):
    return K in FRONTIERS and B + FRONTIERS[K][0] * (eps - gap) < (K + 1) * gap


def policy(ask, tree, gap, eps, K):
    from policies import Query

    slope = slopes()[str(K)]
    i = 1
    while isinstance(tree, list):
        j, t, yes, no = tree
        cut = gap * t + slope[str(i)] * (eps - gap)
        high = ask(Query(j, cut))
        tree = yes if high else no
        i = 2 * i + int(high)
    return tree


def verify_upper(K=10):
    m, d = FRONTIERS[K]
    slope = slopes()[str(K)]
    tree = json.loads(Path("results/base_trees.json").read_text())[str(K)]

    def failures(w, box, r):
        (l, u), (a, A), (c, C) = (box[j % 3] for j in range(w, w + 3))
        return [a >= A, c >= C] + [
            x >= y for x in (l, a + m, c + m, a + c - r) for y in (u, A + C + r)
        ]

    def visit(node, i, boxes):
        if type(node) is int:
            if node not in range(3) or i >= 1 << (d + 1):
                raise ValueError("bad label or depth")
            for w in set(range(3)) - {node}:
                lo, hi = (failures(w, box, r) for box, r in zip(boxes, (m, m + 1)))
                if not any(a and b for a, b in zip(lo, hi)):
                    raise ValueError(("no shared affine inequality", w, i))
            return 1
        j, t, yes, no = node
        children = [[], []]
        for box, v in zip(boxes, (m * t, m * t + slope[str(i)])):
            low, high = box[j]
            if not low <= v <= high:
                raise ValueError("cut outside parent")
            for child, pair in zip(children, ((low, v), (v, high))):
                new = box.copy()
                new[j] = pair
                child.append(new)
        return visit(no, 2 * i, children[0]) + visit(yes, 2 * i + 1, children[1])

    return visit(tree, 1, [[(0, m * (K + 1))] * 3, [(0, m * K)] * 3])


def hard_rows():
    # Affine magnitudes represented by their two endpoints in half units.
    levels = [(0, 0)] + [
        (2 * i, 2 * i + j)
        for i in range(1, 12)
        for j in (-2, -1, 0)
        if 0 <= 2 * i + j <= 20
    ]
    if len(levels) != 32 or levels != sorted(levels, key=lambda x: x[1]):
        raise ValueError("levels must be weakly ordered at both endpoints")
    for a, b, c in product(range(len(levels)), repeat=3):
        if not all(
            x >= max(y, z) + 2 and abs(x - y - z) <= r
            for x, y, z, r in zip(levels[a], levels[b], levels[c], (2, 3))
        ):
            continue
        for sign in (1, -1):
            t = (a * sign, -b * sign, -c * sign)
            for label in range(3):
                yield t, label
                t = (t[2], t[0], t[1])


def verify_lower(path=Path("results/diagonal.proof")):
    from verify_obstruction import check

    worlds, labels = [], [0] * 3
    for x, label in hard_rows():
        labels[label] |= 1 << len(worlds)
        worlds.append(tuple(map(abs, x)) + x)
    if len(worlds) != 16452:
        raise ValueError("wrong support size")
    return check(path, worlds, labels, 5)


if __name__ == "__main__":
    print("Verified leaves", {k: verify_upper(k) for k in FRONTIERS})
    print("Verified hard states", verify_lower())
