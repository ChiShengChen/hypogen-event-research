"""Sharp design-only intervals for changes with bounded reporting noise.

Matched differences constrain potential outcome differences. No sparsity or
parametric response assumptions are needed. Observational associations with
unmeasured background are deliberately not used as randomized measurements.
"""

from itertools import product
from math import inf, isfinite

from .intervention_discovery import vector


def bounds(trials, start, end, z, bound=1):
    if (
        type(bound) not in (int, float)
        or not isfinite(bound)
        or bound < 0
        or z not in ("0", "1")
    ):
        raise ValueError("bad bound or context")
    vector(start + z)
    vector(end + z)
    labels = ["".join(b) + z for b in product("01", repeat=4)]
    d = [[0.0 if i == j else inf for j in range(16)] for i in range(16)]
    for left, right, change in trials:
        vector(left)
        vector(right)
        if (
            left[-1] != right[-1]
            or type(change) not in (int, float)
            or not isfinite(change)
        ):
            raise ValueError("invalid paired contrast")
        if left[-1] != z:
            continue
        i, j = labels.index(left), labels.index(right)
        d[i][j] = min(d[i][j], change + bound)
        d[j][i] = min(d[j][i], -change + bound)
    for m in range(16):
        for i in range(16):
            if d[i][m] == inf:
                continue
            for j in range(16):
                d[i][j] = min(d[i][j], d[i][m] + d[m][j])
    if any(d[i][i] < -1e-8 for i in range(16)):
        return {"status": "inconsistent", "interval": None}
    i, j = labels.index(start + z), labels.index(end + z)
    if d[i][j] == inf:
        # Adding a common offset to this whole component leaves every measured
        # contrast unchanged but shifts the target contrast by the same offset.
        return {
            "status": "unbounded",
            "interval": None,
            "free_component": [labels[m] for m in range(16) if d[j][m] != inf],
            "next_test": [start + z, end + z],
        }
    lo, hi = -d[j][i], d[i][j]
    return {
        "status": "positive" if lo > 0 else "nonpositive" if hi <= 0 else "ambiguous",
        "interval": [lo, hi],
    }


def sensitivity(p, q):
    """At most q arbitrary replacement probability. This is not a learned drift rate."""
    if not (0 <= p <= 1 and 0 <= q <= 1):
        raise ValueError("invalid probability")
    lo = (1 - q) * p
    hi = lo + q
    return {
        "interval": [lo, hi],
        "decision": "high" if lo > 0.5 else "low" if hi < 0.5 else "defer",
    }
