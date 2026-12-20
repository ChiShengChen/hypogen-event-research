"""V8 single historical lookup, independent from ledger decisions."""

from statistics import median

NAMES = ("毛利率", "營業費用率", "稅後淨調整率")
SIGNS = (1, -1, 1)


def ratios(q):
    return [
        100 * x / q.revenue_m
        for x in (q.gross_m, q.gross_m - q.operating_m, q.net_m - q.operating_m)
    ]


def features(q, f, shadow, shares):
    return {
        "scale": f["revenue_m"] / shares,
        "eps": shadow["eps"],
        "base": [shadow["gross_pct"], f["cost_pct"], f["below_pct"]],
        "lastyear": ratios(q[-4]),
    }


def impact(row, i):
    return SIGNS[i] * (row["lastyear"][i] - row["base"][i]) * row["scale"] / 100


def cell(row, i):
    a = abs(impact(row, i))
    return i * 3 + int(a >= 0.05) + int(a >= 0.2)


def plan(row, weights):
    values = [weights[cell(row, i)]["gain"] for i in range(3)]
    i = max(range(3), key=values.__getitem__)
    return i if values[i] > 0 else None


def revise(row, i, answer):
    if i is None or answer is None:
        return row["eps"]
    x = median((row["base"][i], row["lastyear"][i], answer))
    return row["eps"] + SIGNS[i] * (x - row["base"][i]) * row["scale"] / 100


def review(data, r, *, opened=None):
    from .inquiry_weights import WEIGHTS

    p = data.packet
    rep = {"status": "skip", "period": r["period"], "cutoff": str(p.as_of)}
    reason = r["turn_v7"]["status"]
    if not r["shares_m"]:
        return rep | {"reason": "股數不足"}
    row = features(p.quarters, r["v3"], r["v6_shadow"], r["shares_m"])
    gap = -100 * row["eps"] / row["scale"]
    gm = row["base"][0]
    candidates = [gm, row["lastyear"][0], ratios(p.quarters[-1])[0]]
    low, high = min(candidates), max(candidates)
    rep.update(
        gross=gm,
        breakeven=gm + gap,
        low=low,
        high=high,
        eps_low=row["eps"] + (low - gm) * row["scale"] / 100,
        eps_high=row["eps"] + (high - gm) * row["scale"] / 100,
        unit=row["scale"] / 100,
        previous=p.quarters[-1].period,
    )
    if reason != "research":
        return rep | {"reason": "只列情境，未符合 V7 排名條件"}
    target = str(int(r["period"][:4]) - 2) + r["period"][4:]
    i = plan(row, WEIGHTS)
    rep.update(
        target=target,
        options=[
            dict(name=NAMES[j], swing=impact(row, j), **WEIGHTS[cell(row, j)])
            for j in range(3)
        ],
    )
    if i is None:
        return rep | {"reason": "三項預期收益均不為正，停止查詢"}
    if opened is not None and i not in opened:
        return rep | {
            "status": "deferred",
            "reason": "未在共用額度內查核",
            "name": NAMES[i],
        }
    q = next(
        (q for q in p.quarters if q.period == target and q.published <= p.as_of), None
    )
    answer = opened[i] if opened is not None else (ratios(q)[i] if q else None)
    return rep | {
        "status": "answered" if q else "missing",
        "name": NAMES[i],
        "answer": answer,
        "source": q.source if q else None,
        "published": str(q.published) if q else None,
        "eps": revise(row, i, answer),
    }
