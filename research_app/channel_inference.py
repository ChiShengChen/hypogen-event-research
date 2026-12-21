"""Stock-flow reconciliation under mutually inconsistent same-period field reports."""

from itertools import product
from math import fsum, prod


def account(b, h, s):
    """h = premium orders, s = premium retail units. A net allowance is unobserved."""
    l, p = b["prices"]
    w = b["units"]
    change = b["inventory"]
    q1 = b["net"]
    gross = l * (w - h) + p * h
    allowance = gross - q1
    retail = l * (w - change - s) + p * s
    inventory = gross - retail
    return {
        "allowance": allowance,
        "inventory": inventory,
        "retail": retail,
        "q2": retail - inventory,
        "delta": inventory,
    }


def feasible(b):
    w, i = b["units"], b["inventory"]
    if len(b["prices"]) != 2 or not 0 < b["prices"][0] < b["prices"][1] or w <= 0:
        raise ValueError("invalid channel terms")
    if any(len(set(g)) != 4 or len(g) != 4 for g in b["ranges"]):
        raise ValueError("each grid must have four distinct values")
    return [
        (h, s)
        for h, s in product(*b["ranges"])
        if 0 <= h <= w
        and 0 <= s <= w - i
        and 0 <= 2 * s - h <= w - 2 * i
        and 0 <= account(b, h, s)["allowance"] <= b["cap"]
    ]


def reconcile(b):
    unique = {}
    for name, field, value, accuracy in b["reports"]:
        if name in unique and unique[name] != (field, value, accuracy):
            raise ValueError("conflicting copies")
        if (
            field not in ("h", "s")
            or value not in b["ranges"]["hs".index(field)]
            or not 0 < accuracy < 1
        ):
            raise ValueError("invalid report")
        unique[name] = (field, value, accuracy)
    return list(unique.values())


def likelihood(h, s, signal):
    field, value, accuracy = signal
    return accuracy if (h if field == "h" else s) == value else (1 - accuracy) / 3


def posterior(b):
    claims = reconcile(b)
    rows = [(h, s, prod(likelihood(h, s, c) for c in claims)) for h, s in feasible(b)]
    z = fsum(m for _, _, m in rows)
    if not z:
        raise ValueError("no feasible allocation")
    return [(h, s, m / z) for h, s, m in rows]


def worksheet(b):
    """No forecast, realized amounts or directional decisions."""
    rows = posterior(b)
    hs = sorted({h for h, _, _ in rows})
    return {
        "unique": reconcile(b),
        "h_allowance_s_grid": [
            [h, account(b, h, 0)["allowance"], [s for a, s, _ in rows if a == h]]
            for h in hs
        ],
        "h_s_mass": [[h, s, round(m, 7)] for h, s, m in rows],
    }
