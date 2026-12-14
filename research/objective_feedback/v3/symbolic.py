"""Descriptive syntax search. Enumerate by operator count and select on support only."""

from tasks import cases, values, GRID
from score import save, assess
import numpy as np

OPS = ["+", "-", "*", "//", "%", "&", "^", "|", "min", "max"]
COMM = set(["+", "*", "&", "^", "|", "min", "max"])


def formulas():
    terms = ["x", "y", "0", "1", "2", "3"]
    yield 0, terms
    pool = [terms]
    for k in range(1, 3):
        new = []
        for arg in pool[k - 1]:
            new.extend(["abs(" + arg + ")", "(-" + arg + ")"])
        for a in range(k):
            b = k - 1 - a
            for lhs in pool[a]:
                for rhs in pool[b]:
                    for op in OPS:
                        if op in COMM and (a > b or (a == b and lhs > rhs)):
                            continue
                        if op in ("min", "max"):
                            new.append(op + "(" + lhs + "," + rhs + ")")
                        else:
                            new.append("(" + lhs + op + rhs + ")")
        pool.append(new)
        yield k, new


def run():
    # Generate expressions without reading target strings. Ties retain earlier formulas.
    deck = [(size, e) for size, block in formulas() for e in block]
    tokens = [e for size, e in deck]
    assert len(tokens) == len(set(tokens))
    table = np.stack([values(e) for e in tokens])
    print(len(deck), "candidates")
    policy = []
    for t in cases():
        i = t["tr"]
        target = values(t["expr"])[i]
        loss = ((table[:, i] - target) ** 2).sum(1)
        loss[~np.isfinite(loss)] = np.inf
        idx = int(loss.argmin())
        size, e = deck[idx]
        fits = np.flatnonzero(loss == 0)
        # Query comparisons below are strictly after selection.
        if len(fits):
            alternatives = table[fits]
            agree = np.isclose(
                alternatives, alternatives[0], rtol=0, atol=1e-9, equal_nan=True
            )
            ambiguous = int(not agree.all())
        else:
            ambiguous = 0
        policy.append(
            dict(
                task=t["idx"],
                rule=t["rule"],
                group=t["group"],
                expr=e,
                ops=size,
                exact_fits=len(fits),
                ambiguous=ambiguous,
                **assess(t, e)
            )
        )
    save("symbolic", policy)
    print({k: sum(r[k] for r in policy) for k in ("fit", "exact", "ambiguous")})


if __name__ == "__main__":
    run()
