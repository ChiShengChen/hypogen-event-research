"""Distribution-free certificates for sums reported to within one tick."""

from collections import Counter
from math import ceil, log2
from research.noisy_disclosure import View, states, fit
from research.noisy_study import external, examples, save
from research.adaptive_study import ROOT


def fixed_questions(b, s, n):
    """Return (questions, truth table). Bit order 00, 01, 10, 11.
    The second question is selected before either answer is received.
    """
    if b >= n:
        return (), "K"
    if not s:
        raise ValueError("zero sum uses a different protocol")
    t = abs(s)
    side = ">=" if s > 0 else "<="

    def q(k, v):
        return (k, side, v if s > 0 else -v)

    m = t // 2
    if t < 2 * b:
        return (q("A", b), q("D", b)), "KDAA"
    if t % 2:
        return (q("A", m + 1),), "DA"
    if m >= n:
        return (q("A", n),), "DA"
    return (q("A", m), q("D", m + 1)), "DDAD"


def zero_bounds(b, n):
    """Optimal worst-case depth and number of nonadaptive thresholds."""
    if b >= n:
        return 0, 0
    length = n - max(b - 1, 0) + 1
    return ceil(log2(length)), length - 1


def zero_path(b, n, a, d):
    """Alternate the queried variable by cut parity. The root always asks A."""
    lo, hi = max(0, b - 1), n
    pivot = (lo + hi + 1) // 2
    steps = []
    while lo < hi:
        mid = (lo + hi + 1) // 2
        ask_a = (mid - pivot) % 2 == 0
        yes = abs(a if ask_a else d) >= mid
        steps.append(("A" if ask_a else "D", mid, yes))
        if yes:
            lo = mid
        else:
            hi = mid - 1
    return ("K" if lo < b else "AD"[(lo - pivot) % 2]), steps


def solve(b, s, n, a, d):
    """Return answer and number of queries on a noiseless path."""
    if b >= n:
        return "K", 0
    if not s:
        output, path = zero_path(b, n, a, d)
        return output, len(path)
    qs, labels = fixed_questions(b, s, n)
    idx = 0
    for var, sign, threshold in qs:
        z = a if var == "A" else d
        idx = idx * 2 + int(z >= threshold if sign == ">=" else z <= threshold)
    return labels[idx], len(qs)


def verify(b, s, n):
    x = View(b, s - 1, s + 1, n)
    aa, dd, h = states(x)
    depths = Counter()
    for a, d, labels in zip(aa, dd, h):
        output, depth = solve(b, s, n, int(a), int(d))
        if not labels["KAD".index(output)]:
            raise AssertionError((b, s, n, a, d, output))
        depths[depth] += 1
    return len(aa), max(depths)


def inspect():
    verified = {}
    for r, pair, i, j, x in examples(external()):
        if i != pair[0]:
            continue
        s = x.lo + 1
        b = x.b
        n = x.limit
        if x not in verified:
            verified[x] = verify(b, s, n)
        count, upper = verified[x]
        one = fit(x, 2, (0,))[0].certainty[0]
        lower, fixed = zero_bounds(b, n) if s == 0 else ((1, 1) if one else (2, 2))
        if s == 0 and lower <= 2:
            raise ValueError("insufficient lower bound for this panel")
        if lower != upper or (s != 0 and upper > 2):
            raise AssertionError(x)
        _, steps = solve(b, s, n, r["y"][i], r["y"][j])
        yield dict(
            id=r["id"],
            pair=pair,
            B=b,
            s=s,
            states=count,
            one=int(one),
            two=int(lower <= 2),
            fixed_min=fixed,
            lower=lower,
            constructed_max=upper,
            actual_steps=steps,
        )


if __name__ == "__main__":
    out = list(inspect())
    print(Counter((r["one"], r["two"], r["lower"], r["constructed_max"]) for r in out))
    save(ROOT / "certificates.csv", out)
