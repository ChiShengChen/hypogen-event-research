"""Continuous financial scenarios and outcome-gated mixing. No outcome reader."""

from math import isfinite
from statistics import mean

from .news_v11 import crps
from .news_v14 import mix, midpoint, verify
from .news_v15 import route
from .news_v16 import history, ledger

PROMPT = """每個劇本恰四欄[機率,下季營業成本指數,下季毛利率百分數,繁中解釋字串]。只輸出成本與毛利率兩個驅動數字，營收由成本/(1-毛利率/100)反推，據此由低到高嚴格排列。自行選擇連續數值，毛利率例如42.5代表42.5%。以財測及歷史成本率校準，區分售價、銷量、履約組合，勿把輔助存量直接加到收入，解釋中指出可觀察的反證。"""


def decode(rows):
    if type(rows) != list or len(rows) != 3:
        raise ValueError("three scenarios required")
    ledgers = []
    points = []
    for row in rows:
        if type(row) != list or len(row) != 4:
            raise ValueError("four fields required")
        p, c, m, why = row
        if (
            any(type(x) not in (int, float) or not -10000 < x < 10000 for x in (c, m))
            or not -100 < m < 100
        ):
            raise ValueError("invalid drivers")
        book = ledger(c, m / 100)
        points.append([p, book["sales"], why])
        ledgers.append(book)
    d = verify(points)
    return dict(
        sales=d,
        cost=[(p, l["cost"]) for (p, _), l in zip(d, ledgers)],
        margin=[(p, 100 * l["margin"]) for (p, _), l in zip(d, ledgers)],
    )


def reliability(f):
    # Predict each of the last two settled misses using only earlier misses.
    rows = f["history"]
    levels = [r[4] / r[0] for r in rows]
    errors = [100 * (b[0] / midpoint(a) - 1) for a, b in zip(rows, rows[1:])]
    differences = []
    for j in (2, 3):
        nearest = min(range(j), key=lambda i: abs(levels[j] - levels[i]))
        differences.append(
            abs(errors[j] - mean(errors[:j])) - abs(errors[j] - errors[nearest])
        )
    return dict(
        proxy=mean(differences),
        validation=differences,
        reliable=mean(differences) > 0
        and min(abs(x - levels[4]) for x in levels[:4]) <= 0.10,
    )


def combine(ds):
    return [(p / len(ds), x) for d in ds for p, x in d]


def assemble(f, replies):
    if not replies:
        raise ValueError("missing draws")
    h = history(f)
    base = route(h, "", [])
    stat = base["statistical"]
    a = reliability(f)
    state = "shift" if base["regime"]["alert"] else "stable"
    draws = []
    for rows in replies:
        try:
            draws.append(decode(rows))
        except (ValueError, TypeError, ArithmeticError):
            draws.append(None)
    ds = [v["sales"] if v else stat for v in draws]
    return dict(
        stat=stat,
        ai=combine(ds),
        draws=draws,
        reliability=a,
        key=state + ("-supported" if a["reliable"] else "-weak"),
    )


def choose(key, cutoff, records):
    # CRPS(w) - CRPS(0) = B*w*w - A*w. Shrink conditional
    # coefficients to global and both toward a neutral half mixture.
    past = [x for x in records if x["published"] < cutoff]
    group = [x for x in past if x["key"] == key]

    def coef(name):
        center = (sum(r[name] for r in past) + 2) / (len(past) + 4)
        return (sum(r[name] for r in group) + 8 * center) / (len(group) + 8)

    a, b = coef("a"), coef("b")
    w = min(1.0, max(0.0, a / (2 * b)))
    return dict(
        key=key,
        n=len(past),
        local=len(group),
        weight=w,
        gain=w * (a - b * w),
        a=a,
        b=b,
        last=max((r["published"] for r in past), default=None),
    )


def forecast(f, replies, cutoff, records):
    x = assemble(f, replies)
    sel = choose(x["key"], cutoff, records)
    return dict(**x, selection=sel, final=mix(x["stat"], x["ai"], sel["weight"]))


def settle(x, y, published):
    stat, ai = x["stat"], x["ai"]
    s = crps(stat, y)
    gain = s - crps(ai, y)
    half = s - crps(mix(stat, ai, 0.5), y)
    b = max(0.0, 4 * half - 2 * gain)
    return dict(key=x["key"], published=published, a=gain + b, b=b)
