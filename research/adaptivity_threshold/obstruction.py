"""Generate a checkable six-read impossibility witness. No analytic lower bounds.

Run from the study directory with Python 3.12. Verification uses a separate
implementation in verify_obstruction.py and does not call the optimizer.
"""

from functools import lru_cache
from pathlib import Path
from exact import worlds


def build(K=21, depth=6, gap=1, radius=1):
    rows = list(worlds(3, K, gap, radius))
    return generate(rows, depth)


def generate(rows, depth):
    labels = [
        sum(1 << i for i, (_, label) in enumerate(rows) if j == label) for j in range(3)
    ]
    features = []
    for f in (abs, int):
        for j in range(3):
            values = [f(x[j]) for x, _ in rows]
            start = min(values)
            atoms = [0] * (max(values) - start + 1)
            for i, v in enumerate(values):
                atoms[v - start] |= 1 << i
            cuts = atoms + [0]
            for j_rev in reversed(range(len(atoms))):
                cuts[j_rev] |= cuts[j_rev + 1]
            features.append((start, cuts))

    @lru_cache(maxsize=min(90000, 500000000 // len(rows)))
    def obstruct(mask, r):
        # None means feasible. Otherwise return a pivot per feature (r >= 2).
        active = [mask & m for m in labels if m & mask]
        if len(active) <= 1:
            return None
        if r == 1:
            if len(active) == 3:
                return ()
            a, b = active
            for _, cuts in features:
                lo, hi = 0, len(cuts) - 1
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    if cuts[mid] & a and cuts[mid] & b:
                        lo = mid
                    else:
                        hi = mid
                if cuts[hi] & a == a or cuts[hi] & b == b:
                    return None
            return ()

        pivots = []
        for start, cuts in features:
            # If neither child is hard, the split solves this state.
            # Hard suffixes extend left, hard prefixes extend right.
            lo, hi = 0, len(cuts) - 1
            while hi - lo > 1:
                mid = (lo + hi) // 2
                yes = mask & cuts[mid]
                no = mask ^ yes
                if not no:
                    lo = mid
                elif not yes:
                    hi = mid
                else:
                    for child in sorted((yes, no), key=int.bit_count, reverse=True):
                        if obstruct(child, r - 1) is not None:
                            if child == yes:
                                lo = mid
                            else:
                                hi = mid
                            break
                    else:
                        return None
            pivots.append(start + lo)
        return tuple(pivots)

    # Emit exactly the reachable proof in deterministic preorder. Cache only
    # within this invocation. Terminal nodes are reconstructed by the checker.
    proof, seen = [], set()

    def emit(mask, r):
        if r == 1 or (mask, r) in seen:
            return
        seen.add((mask, r))
        pivots = obstruct(mask, r)
        if pivots is None:
            raise ValueError("A feasible state cannot have an obstruction")
        proof.append(pivots)
        for (start, cuts), v in zip(features, pivots):
            emit(mask & cuts[v - start], r - 1)
            emit(mask & ~cuts[v - start + 1], r - 1)

    emit((1 << len(rows)) - 1, depth)
    obstruct.cache_clear()
    return "".join(" ".join(map(str, row)) + "\n" for row in proof)


if __name__ == "__main__":
    Path("results/k21.proof").write_text(build())
    Path("results/k10_half.proof").write_text(build(20, 5, 2, 3))
    from phase10 import hard_rows

    Path("results/diagonal.proof").write_text(generate(list(hard_rows()), 5))
