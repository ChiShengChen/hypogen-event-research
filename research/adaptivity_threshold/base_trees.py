"""Synthesize magnitude-only trees on conservative bin domains with a free axis."""

from functools import lru_cache
from itertools import product
import json
from pathlib import Path

# (two bounded competitors' cap, depth, bin slack)
CASES = [(5, 4, 2), (9, 5, 2), (10, 5, 1), (20, 6, 2)]


def support(K, radius):
    # First bin saturates at K+1. The gap forces a strictly largest bin.
    # Also retain ties possible on the separate integer grid of radius one.
    for x in product(range(K + 2), range(K + 1), range(K + 1)):
        h, p, q = sorted(x, reverse=True)
        if h == p:
            if q <= 1:
                yield x
        elif h - p - q <= radius + 1 and (h == K + 1 or h - p - q >= -radius):
            yield x


def synthesize(K, depth, radius):
    rows = list(support(K, radius))
    allowed = [
        sum(1 << i for i, x in enumerate(rows) if x[j] == max(x)) for j in range(3)
    ]
    tests = [
        [sum(1 << i for i, x in enumerate(rows) if x[j] >= t) for t in range(1, K + 2)]
        for j in range(3)
    ]

    @lru_cache(None)
    def search(mask, r):
        for j, correct in enumerate(allowed):
            if not mask & ~correct:
                return j
        if not r:
            return None
        for j, menu in enumerate(tests):
            left, right = 0, len(menu) - 1
            while left <= right:
                mid = (left + right) // 2
                high = mask & menu[mid]
                low = mask ^ high
                if not low:
                    left = mid + 1
                    continue
                if not high:
                    right = mid - 1
                    continue
                for part in sorted((low, high), key=int.bit_count, reverse=True):
                    if search(part, r - 1) is None:
                        if part == low:
                            right = mid - 1
                        else:
                            left = mid + 1
                        break
                else:
                    return [j, mid + 1, search(high, r - 1), search(low, r - 1)]
        return None

    tree = search((1 << len(rows)) - 1, depth)
    if tree is None:
        raise ValueError("no tree at this depth")
    search.cache_clear()
    return tree


def generate():
    import subprocess, tempfile

    trees = {str(k): synthesize(k, d, r) for k, d, r in CASES}
    # The larger bases use interval DP. Their verification replays all
    # admissible bins without using the optimizer or its pruning rules.
    with tempfile.TemporaryDirectory() as work:
        binary = Path(work) / "bases"
        subprocess.run(
            ["g++", "-O3", "-std=c++17", "interval_dp.cpp", "-o", str(binary)],
            check=True,
        )
        for k, d, r in [(40, 7, 2), (41, 7, 1), (81, 8, 2), (82, 8, 1)]:
            trees[str(k)] = json.loads(
                subprocess.check_output([str(binary), str(k), str(d), str(r)])
            )
    return json.dumps(trees, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    Path("results/base_trees.json").write_text(generate())
