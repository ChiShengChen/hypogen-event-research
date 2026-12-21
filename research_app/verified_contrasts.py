"""Checkable bounds for a deployment and its load interaction, in integer units."""

from math import isfinite

from .active_contrasts import evaluate
from .contrast_review import path

STATES = tuple(f"{i:05b}" for i in range(32))


def integer(v):
    return type(v) is int and abs(v) <= 10**6


def validate(rows, deploy, cuts):
    if len(cuts) != 3 or not all(map(integer, cuts)):
        raise ValueError("three integer thresholds required")
    if (
        len(deploy) != 2
        or deploy[0] == deploy[1]
        or any(s + "0" not in STATES for s in deploy)
    ):
        raise ValueError("invalid endpoints")
    for a, b, y, e in rows:
        if a not in STATES or b not in STATES or a[-1] != b[-1] or a == b:
            raise ValueError("invalid paired settings")
        if not integer(y) or not integer(e) or e < 0:
            raise ValueError("measurements and radii must be bounded integers")


def statuses(intervals, cuts):
    return [
        "U" if r is None else "P" if r[0] > c else "N" if r[1] <= c else "?"
        for r, c in zip(intervals, cuts, strict=True)
    ]


def interaction(a, b):
    return None if a is None or b is None else [b[0] - a[1], b[1] - a[0]]


def surface(rows):
    # Super-source at zero, followed by relaxation. A feasible witness must
    # satisfy ALL readings, including components unrelated to the deployment.
    f = dict.fromkeys(STATES, 0)
    for _ in STATES:
        old = f.copy()
        for a, b, y, e in rows:
            f[b] = min(f[b], f[a] + y + e)
            f[a] = min(f[a], f[b] - y + e)
        if old == f:
            return f
    raise ValueError("no feasible response surface")


def component(rows, start):
    found = {start}
    while True:
        old = len(found)
        for a, b, _, _ in rows:
            if a in found or b in found:
                found.update([a, b])
        if len(found) == old:
            return sorted(found)


def check_surface(rows, f):
    if (
        set(f) != set(STATES)
        or any(type(v) is not int for v in f.values())
        or any(abs(f[b] - f[a] - y) > e for a, b, y, e in rows)
    ):
        raise ValueError("infeasible witness")


def verify(rows, deploy, cuts, proof):
    """No shortest-path routine here. Validate paths, attainable endpoints and cuts."""
    validate(rows, deploy, cuts)
    check_surface(rows, proof["feasible"])
    bounds = []
    for z, w in zip("01", proof["witnesses"], strict=True):
        start, end = [u + z for u in deploy]
        if "cut" in w:
            group = set(w["cut"])
            if (
                start not in group
                or end in group
                or not group <= set(STATES)
                or any((a in group) != (b in group) for a, b, _, _ in rows)
            ):
                raise ValueError("invalid separating cut")
            bounds.append(None)
            continue
        limits = []
        for side, key in [(-1, "lower"), (1, "upper")]:
            v = w[key]
            cur = start
            total = 0
            for i in v["path"]:
                if type(i) is not int or not 1 <= abs(i) <= len(rows):
                    raise ValueError("bad signed index")
                a, b, y, e = rows[abs(i) - 1]
                if i < 0:
                    a, b, y = b, a, -y
                if cur != a:
                    raise ValueError("broken signed path")
                total += y + side * e
                cur = b
            f = v["surface"]
            check_surface(rows, f)
            if cur != end or f[end] - f[start] != total:
                raise ValueError("bound not attained")
            limits.append(total)
        bounds.append(limits)
    bounds.append(interaction(*bounds))
    if proof["intervals"] != bounds or proof["status"] != statuses(bounds, cuts):
        raise ValueError("unsupported interval or threshold claim")
    return True


def certify(rows, deploy, cuts):
    validate(rows, deploy, cuts)
    feasible = surface(rows)
    bounds = []
    witnesses = []
    for z, r in zip("01", evaluate(rows, deploy), strict=True):
        start, end = [u + z for u in deploy]
        if r["interval"] is None:
            witnesses.append({"cut": component(rows, start)})
            bounds.append(None)
            continue
        lo, hi = map(int, r["interval"])
        bounds.append([lo, hi])
        witnesses.append(
            {
                "lower": {
                    "path": [-k for k in reversed(path(rows, end, start, -lo))],
                    "surface": surface([*rows, [start, end, lo, 0]]),
                },
                "upper": {
                    "path": path(rows, start, end, hi),
                    "surface": surface([*rows, [start, end, hi, 0]]),
                },
            }
        )
    bounds.append(interaction(*bounds))
    proof = {
        "witnesses": witnesses,
        "feasible": feasible,
        "intervals": bounds,
        "status": statuses(bounds, cuts),
    }
    verify(rows, deploy, cuts, proof)
    return proof


def inspect_claim(proof, labels, points):
    if len(labels) != 3 or any(s not in ("N", "P", "?", "U") for s in labels):
        raise ValueError("three claims required")
    if len(points) != 2 or any(
        type(v) not in (int, float) or not isfinite(v) or abs(v) > 1e6 for v in points
    ):
        raise ValueError("two estimates required")
    return {
        "conflicts": [
            i + 1
            for i, (a, b) in enumerate(zip(labels, proof["status"], strict=True))
            if a != b
        ],
        "outside": [
            i + 1
            for i, (v, r) in enumerate(zip(points, proof["intervals"][:2], strict=True))
            if r and not r[0] <= v <= r[1]
        ],
        "unbounded": [i + 1 for i, r in enumerate(proof["intervals"]) if not r],
    }
