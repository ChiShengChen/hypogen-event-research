"""Shrink scenario dependence toward independent cost and margin marginals."""

from math import log
from statistics import median
from .news_v14 import midpoint, mix
from .news_v18 import parse, anchor

PROMPT = """每劇本五欄[機率,下季成本指數,下季毛利率百分數,下季期末庫存指數,說明]。營收=成本/(1-毛利率/100)，依反推營收遞增。聯合評估基準偏差、組合、去庫及反例。說明含下季可查驗條件。"""


def dependence(h):
    # Retain a fraction of pairing only when cost and margin moves show consistent direction.
    changes = [
        (log(b[3] / a[3]), log((a[3] / a[0]) / (b[3] / b[0]))) for a, b in zip(h, h[1:])
    ]
    concordance = sum((a * b > 0) - (a * b < 0) for a, b in changes) / len(changes)
    return concordance


def shrink(atoms, history):
    paired = [(p, y) for p, y, c, i in atoms]
    product = [(p * q, c * z / d) for p, y, c, i in atoms for q, z, d, u in atoms]
    center_c = sum(p * c for p, y, c, i in atoms)
    center_m = sum(p * (1 - c / y) for p, y, c, i in atoms)
    cov = sum(p * (c - center_c) * (1 - c / y - center_m) for p, y, c, i in atoms)
    retain = 0.35 * max(0, dependence(history) * ((cov > 0) - (cov < 0)))
    return dict(
        paired=paired,
        product=product,
        weight=retain,
        final=mix(product, paired, retain),
    )


def prior(f):
    h = f["history"]
    bag = anchor(f)
    # Adjust stress mass in the direction of recent signed seasonal misses.
    miss = median(log(b[0] / midpoint(a)) for a, b in zip(h, h[1:]))
    tilt = max(-0.05, min(0.05, miss))
    for j, delta in [(-2, -tilt), (-1, tilt)]:
        p, y, c, i = bag[j]
        bag[j] = (p + delta, y, c, i)
    return bag


def forecast(f, answers=()):
    stats = prior(f)
    draws = []
    invalid = []
    for rows in answers:
        try:
            draws.append(parse(rows))
            invalid.append(False)
        except (ValueError, TypeError, ArithmeticError):
            draws.append(stats)
            invalid.append(True)
    if draws:
        bag = [(w * 0.5, *x) for w, *x in stats] + [
            (w * 0.5 / len(draws), *x) for d in draws for w, *x in d
        ]
    else:
        bag = stats
    return dict(**shrink(bag, f["history"]), invalid=invalid, atoms=bag)
