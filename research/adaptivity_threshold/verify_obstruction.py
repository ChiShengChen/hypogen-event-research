"""Standalone proof checker. Standard library only. Run even with python -O."""

from collections import Counter
from pathlib import Path


def verify(path=Path("results/k21.proof")):
    # Construct the exact support independently by residual and label.
    worlds, labels = [], [0, 0, 0]
    for a in range(-21, 22):
        for b in range(-21, 22):
            for residual in (-1, 0, 1):
                c = residual - a - b
                m = (abs(a), abs(b), abs(c))
                peak = max(m)
                if peak > 21 or m.count(peak) != 1:
                    continue
                labels[m.index(peak)] |= 1 << len(worlds)
                worlds.append(m + (a, b, c))
    if len(worlds) != 3786:
        raise ValueError("wrong support")
    full = (1 << len(worlds)) - 1
    # Build feature masks from equal-value sets. A prefix and suffix both
    # include their pivot. Any real cut leaves at least one of them intact.
    features, menu = [], []
    for j in range(6):
        atoms = {}
        for i, x in enumerate(worlds):
            atoms[x[j]] = atoms.get(x[j], 0) | (1 << i)
        regions = {}
        prefix = 0
        for v in sorted(atoms):
            suffix = full ^ prefix
            menu.append(suffix)
            prefix |= atoms[v]
            regions[v] = (suffix, prefix)
        features.append(regions)

    rows = path.read_text().splitlines()
    seen, counts = set(), Counter()
    cursor = 0

    def check(mask, r):
        nonlocal cursor
        if (mask, r) in seen:
            return
        seen.add((mask, r))
        counts[r] += 1
        active = [mask & label for label in labels if mask & label]
        if len(active) < 2:
            raise ValueError("constant state")
        if r == 1:
            # Exhaust all nonconstant real cuts on the grid for two labels.
            if len(active) == 2 and any(mask & cut in active for cut in menu):
                raise ValueError("a final threshold separates both labels")
            return
        if cursor == len(rows):
            raise ValueError("truncated proof")
        pivots = tuple(map(int, rows[cursor].split()))
        cursor += 1
        if len(pivots) != 6:
            raise ValueError("expected six pivot values")
        for regions, v in zip(features, pivots):
            if v not in regions:
                raise ValueError("pivot outside the feature range")
            for region in regions[v]:
                check(mask & region, r - 1)

    check(full, 6)
    if cursor != len(rows):
        raise ValueError("unused proof rows")
    return dict(sorted(counts.items()))


if __name__ == "__main__":
    print("Verified hard states by remaining depth", verify())
