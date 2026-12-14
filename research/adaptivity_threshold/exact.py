"""Independent integer checks. Neither optimizer uses a predicted bound."""

from functools import lru_cache
from itertools import product, combinations


def worlds(n, B, g, e):
    for x in product(range(-B, B + 1), repeat=n):
        if abs(sum(x)) <= e:
            m = sorted(map(abs, x), reverse=True)
            if m[0] - m[1] >= g:
                yield x, list(map(abs, x)).index(m[0])


def masks(rows, n, B):
    full = (1 << len(rows)) - 1
    # Enumerate signed and magnitude cuts on the entire integer grid.
    columns = set()
    for i in range(n):
        for absolute in [False, True]:
            for t in range(1 if absolute else 1 - B, B + 1):
                yes = sum(
                    1 << k
                    for k, (x, _) in enumerate(rows)
                    if (abs(x[i]) if absolute else x[i]) >= t
                )
                if yes and yes != full:
                    columns.add(min(yes, full ^ yes))
    labels = [sum(1 << k for k, (_, y) in enumerate(rows) if y == i) for i in range(n)]
    return sorted(columns), labels, full


def cover(rows, columns):
    # Each cross-label pair imposes one set-cover constraint. Supersets
    # are redundant. Branch on the smallest still unsatisfied constraint.
    ids = [
        sum(1 << j for j, col in enumerate(columns) if col >> i & 1)
        for i in range(len(rows))
    ]
    diff = {
        ids[i] ^ ids[j]
        for i, j in combinations(range(len(rows)), 2)
        if rows[i][1] != rows[j][1]
    }
    minimal = []
    for d in sorted(diff, key=lambda m: (m.bit_count(), m)):
        if not any((v & d) == v for v in minimal):
            minimal.append(d)

    @lru_cache(None)
    def visit(left):
        if not left:
            return 0
        choice, best = left[0], len(columns)
        while choice:
            t = choice & -choice
            choice ^= t
            best = min(best, 1 + visit(tuple(d for d in left if not d & t)))
        return best

    return visit(tuple(minimal))


def depth(columns, labels, full):
    # D <= d iff some first cut leaves two subproblems of depth <= d-1.
    @lru_cache(None)
    def feasible(m, d):
        k = sum(bool(m & label) for label in labels)
        if k <= 1:
            return True
        if k > 1 << d:
            return False
        choices = set()
        for col in columns:
            left = col & m
            if left and left != m:
                choices.add(min(left, left ^ m))
        size = m.bit_count()
        for left in sorted(choices, key=lambda a: (abs(size - 2 * a.bit_count()), a)):
            right = left ^ m
            if left.bit_count() < right.bit_count():
                right, left = left, right
            if feasible(left, d - 1) and feasible(right, d - 1):
                return True
        return False

    for d in range(len(columns) + 1):
        if feasible(full, d):
            feasible.cache_clear()
            return d
    raise ValueError("inseparable labels")


def solve(n, B, g, e):
    rows = list(worlds(n, B, g, e))
    if not rows:
        return 0, None, None
    columns, labels, full = masks(rows, n, B)
    return len(rows), cover(rows, columns), depth(columns, labels, full)


if __name__ == "__main__":
    import csv
    from pathlib import Path

    Path("results").mkdir(exist_ok=True)
    with open("results/optima.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("n B gamma epsilon worlds fixed depth".split())
        for n, cap in [(3, 5), (4, 3)]:
            for b in range(1, cap + 1):
                for g in range(1, b + 1):
                    for e in sorted({0, g - 1, g, g + 1}):
                        record = n, b, g, e, *solve(n, b, g, e)
                        print(*record, flush=True)
                        out.writerow(record)
                        f.flush()
