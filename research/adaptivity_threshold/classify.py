"""Exact classification for deterministic signed and magnitude thresholds.

Inputs are rationals in units of the margin. The solver path ranges over
continuous worlds and thresholds. No grid or floating point approximation.
"""

from fractions import Fraction as Q
from itertools import product

from policies import bounds
import z3 as z


def rational(x):
    if isinstance(x, float):
        raise TypeError("use a fraction, integer, or a decimal string")
    return Q(x)


def large(a, b):
    return z.If(a >= b, a, b)


def small(a, b):
    return z.If(a <= b, a, b)


def possible(box, w, r):
    # Project a labeled signed orthant onto the winning magnitude t.
    j, k = (w + 1) % 3, (w + 2) % 3
    choices = []
    for neg in product((False, True), repeat=3):
        (l, u), (a, A), (b, C) = [box[i][neg[i]] for i in (w, j, k)]
        valid = [l <= u, a <= A, b <= C]
        floor = large(l, large(a, b) + 1)
        same1 = neg[j] == neg[w]
        same2 = neg[k] == neg[w]
        if same1 and same2:
            valid.extend([floor <= u, floor + a + b <= r])
        elif not same1 and not same2:
            lower = large(floor, a + b - r)
            valid.extend([lower <= u, lower <= r + A + C])
        else:
            v, W = (a, C) if same1 else (b, A)
            valid.extend([floor <= u, v + 1 <= r, floor + v - W <= r])
        choices.append(z.And(*valid))
    return z.Or(*choices)


def formula(B, rho, depth):
    """Quantifier-free linear real arithmetic. SAT iff a depth-d tree exists."""

    B, rho = map(rational, (B, rho))
    if B < 1 or rho < 1 or depth < 0:
        raise ValueError("require normalized B and radius >=1, depth >=0")
    cap, r = z.RealVal(B), z.RealVal(rho)
    solver = z.SolverFor("QF_LRA")
    nodes = {}

    def build(node, d, box):
        if not d:
            flags = [possible(box, i, r) for i in range(3)]
            solver.add(
                *(
                    z.Or(z.Not(flags[i]), z.Not(flags[j]))
                    for i, j in ((0, 1), (1, 2), (0, 2))
                )
            )
            nodes[node] = flags
            return
        t = z.Real(f"t_{node}")
        sel = [z.Bool(f"q_{node}_{f}") for f in range(6)]
        solver.add(z.Or(*sel))
        for i in range(6):
            for j in range(i):
                solver.add(z.Or(z.Not(sel[i]), z.Not(sel[j])))
        if node == 1:
            solver.add(z.Or(sel[0], sel[3]))  # permute root coordinate
        nodes[node] = (t, sel)
        for high in [False, True]:
            child = []
            for i in range(3):
                sides = []
                for s, (lo, hi) in enumerate(box[i]):
                    # Both children include equality. Compactness proves
                    # equivalence to a tree routing equality only to high.
                    x = sel[i]
                    y = sel[i + 3]
                    if high:
                        newlo = z.If(x, large(lo, t), lo)
                        newhi = hi
                    else:
                        newlo = lo
                        newhi = z.If(x, small(hi, t), hi)
                    v = t if s == 0 else -t
                    if high != bool(s):
                        newlo = z.If(y, large(lo, v), newlo)
                    else:
                        newhi = z.If(y, small(hi, v), newhi)
                    sides.append((newlo, newhi))
                child.append(sides)
            build(2 * node + int(high), d - 1, child)

    build(1, depth, [[(z.RealVal(0), cap)] * 2] * 3)
    return solver, nodes


def decide(B, rho, depth, timeout_ms=None):
    """Return (SAT, tree) or (UNSAT, None). Unknown is never a depth verdict."""

    solver, nodes = formula(B, rho, depth)
    if timeout_ms is not None:
        solver.set(timeout=timeout_ms)
    result = solver.check()
    if result == z.unsat:
        return False, None
    if result != z.sat:
        raise RuntimeError("solver did not decide: " + solver.reason_unknown())
    model = solver.model()

    def read(i):
        if isinstance(nodes[i], list):
            return next(
                (j for j, f in enumerate(nodes[i]) if z.is_true(model.eval(f))), 0
            )
        t, sel = nodes[i]
        feature = next(j for j, q in enumerate(sel) if z.is_true(model.eval(q)))
        cut = model.eval(t, model_completion=True).as_fraction()
        return [feature, str(cut), read(2 * i + 1), read(2 * i)]

    return True, read(1)


def classify(B, rho=1, timeout_ms=None):
    """Exact minimum for any rational normalized triple on nonempty support."""
    B, rho = map(rational, (B, rho))
    _, _, lo, hi = bounds(3, B, 1, rho)
    if lo == hi:
        return dict(
            depth=lo, method="diagonal" if int(B) == 10 and 1 <= rho < 2 else "bounds"
        )
    tree = None
    while lo < hi:
        d = (lo + hi) // 2
        ok, candidate = decide(B, rho, d, timeout_ms)
        if ok:
            tree, hi = candidate, d
        else:
            lo = d + 1
    return dict(depth=lo, method="QF_LRA", tree=tree)


if __name__ == "__main__":
    import argparse
    import json

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bound", help="B/gamma")
    p.add_argument("radius", nargs="?", default="1", help="epsilon/gamma")
    p.add_argument(
        "--timeout-ms", type=int, help="per solver call, excluding formula construction"
    )
    p.add_argument(
        "--bounds-only",
        action="store_true",
        help="report certified bounds without SMT search",
    )
    p.add_argument(
        "--emit",
        type=int,
        metavar="DEPTH",
        help="print the exact SMT-LIB decision instance",
    )
    args = p.parse_args()
    if args.bounds_only:
        lo, hi = bounds(3, rational(args.bound), 1, rational(args.radius))[2:]
        print(json.dumps(dict(lower=lo, upper=hi, exact=lo == hi)))
    elif args.emit is None:
        try:
            print(json.dumps(classify(args.bound, args.radius, args.timeout_ms)))
        except RuntimeError as exc:
            p.exit(2, str(exc) + "\n")
    else:
        print(formula(args.bound, args.radius, args.emit)[0].to_smt2())
