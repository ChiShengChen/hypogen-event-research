"""Verify upper-bound certificates using unclipped bin triples, without search."""

from itertools import product
import json
from pathlib import Path


def verify(path=Path("results/base_trees.json")):
    trees = json.loads(path.read_text())
    counts = {}
    for cap, depth, radius in [
        (5, 4, 2),
        (9, 5, 2),
        (10, 5, 1),
        (20, 6, 2),
        (40, 7, 2),
        (41, 7, 1),
        (81, 8, 2),
        (82, 8, 1),
    ]:
        total = 0
        for bins in product(range(2 * cap + 4), range(cap + 1), range(cap + 1)):
            top, second, last = sorted(bins, reverse=True)
            if top == second:
                if last > 1:
                    continue
            elif top - second - last not in range(-radius, radius + 2):
                continue
            tree = trees[str(cap)]
            cost = 0
            while isinstance(tree, list):
                j, t, high, low = tree
                if type(j) is not int or j not in range(3) or type(t) is not int:
                    raise ValueError("invalid bin query")
                tree = high if bins[j] >= t else low
                cost += 1
            if (
                type(tree) is not int
                or tree not in range(3)
                or cost > depth
                or bins[tree] != top
            ):
                raise ValueError((cap, bins, tree, cost))
            total += 1
        counts[cap] = total
    return counts


if __name__ == "__main__":
    print("Verified bin triples by cap", verify())
