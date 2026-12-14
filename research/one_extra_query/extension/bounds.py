"""Computable distribution-specific certificate for the integer two-live domain."""

from math import log2
from collections import defaultdict

from policy import factor, capacity, depth


def profile(n, b, weights):
    if any(x < 0 for x in weights) or sum(weights) <= 0:
        raise ValueError("probability weights required")
    K = len(weights)
    if b < depth(n, K):
        raise ValueError("infeasible")
    den = sum(weights)
    p = [float(w / den) for w in weights]
    k = n - 1
    c = factor(n)
    spare = 2**b - c * K
    s = capacity(n, b) - K
    groups = defaultdict(list)
    for v, z in enumerate(p, 1):
        if z > 0:
            r = b
            while r >= k and capacity(n, r - k) >= v + s:
                r -= k
            assert capacity(n, r - k) < v + s <= capacity(n, r)
            groups[r].append(z)
    L = b - sum(z * log2(1 + spare * z) for z in p if z)
    entropy = -sum(z * log2(z) for z in p if z)
    shell = -1
    G = 0
    for r, group in groups.items():
        total = sum(group)
        shell += sum(z * (b - r + log2(total / z)) for z in group)
        G += 2**r * max(z / (1 + spare * z) for z in group)
    if all(a >= b0 for a, b0 in zip(p, p[1:])):
        assert G <= 2 * 4**k * (1 + 1 / c) + 1e-7
    assert shell >= L - log2(G) - 1 - 1e-7
    return dict(
        L=L,
        lower=max(0, shell, entropy - 1),
        upper=min(b, L + 2 + log2(3 * c + 1)),
        G=G,
    )
