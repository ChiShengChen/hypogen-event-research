"""Joint quarterly scenarios on normalized, point-in-time financial data."""

from math import exp, log
from statistics import median
from .news_v14 import midpoint
from .news_v17 import decode

PROMPT = """每個劇本五欄[機率,下季營業成本指數,下季毛利率百分數,下季期末庫存指數,繁中說明]。營收=成本/(1-毛利率/100)，依反推營收遞增。聯合推算庫存去化、成本及毛利，考慮去年同期季節性與偏離基準的尾部。不可把庫存直接加到收入。說明指出機制及可用下季庫存或毛利推翻的條件。"""


def anchor(f):
    """Pair sales surprises with contemporaneous cost share and inventory shocks."""
    h = f["history"]
    g = midpoint(h[-1])
    shocks = [log(b[0] / midpoint(a)) for a, b in zip(h, h[1:])]
    center = median(shocks)
    scale = max(0.025, 1.4826 * median(abs(x - center) for x in shocks))

    def ratio(i, j):
        return log(h[i][j] / h[i][0])

    def expected(j):
        return 0.5 * ratio(1, j) + 0.5 * ratio(4, j)

    def point(p, z, dc, di):
        sales = g * exp(0.25 * center + z)
        return (p, sales, sales * exp(expected(3) + dc), sales * exp(expected(4) + di))

    atoms = []
    for i, e in enumerate(shocks, 1):

        def change(j):
            return 0.5 * (ratio(i, j) - ratio(i - 1, j))

        atoms.append(
            point(
                0.2,
                max(-2 * scale, min(2 * scale, 0.65 * (e - center))),
                change(3),
                change(4),
            )
        )
    for side in (-1, 1):
        atoms.append(
            point(0.1, side * 2.1 * scale, -side * 0.4 * scale, -side * 0.8 * scale)
        )
    return atoms


def parse(rows):
    if (
        type(rows) != list
        or len(rows) != 3
        or any(
            type(x) != list
            or len(x) != 5
            or type(x[3]) not in (int, float)
            or not 0 < x[3] <= 10000
            for x in rows
        )
    ):
        raise ValueError("invalid inventory scenarios")
    d = decode([[p, c, m, why] for p, c, m, i, why in rows])
    return [(w, y, c, i) for (w, y), (_, c, _, i, _) in zip(d["sales"], rows)]


def project(atoms):
    return dict(
        sales=[(p, y) for p, y, c, i in atoms],
        cost=[(p, c) for p, y, c, i in atoms],
        margin=[(p, 100 * (1 - c / y)) for p, y, c, i in atoms],
        inventory=[(p, i) for p, y, c, i in atoms],
        turn=[(p, c / i) for p, y, c, i in atoms],
    )


def forecast(f, replies):
    if len(replies) != 2:
        raise ValueError("two replies required")
    prior = anchor(f)
    draws = []
    invalid = []
    for x in replies:
        try:
            draws.append(parse(x))
            invalid.append(False)
        except (ValueError, TypeError, ArithmeticError):
            invalid.append(True)
            draws.append(prior)
    unpooled = [(p / 2, *row) for d in draws for p, *row in d]
    atoms = [(p / 2, *row) for d in (prior, unpooled) for p, *row in d]
    return dict(
        atoms=atoms,
        prior=prior,
        ai=unpooled,
        invalid=invalid,
        distribution=project(atoms),
    )
