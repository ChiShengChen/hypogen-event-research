"""V33. Price the option to buy one more field after an as-yet unseen answer."""

from collections import defaultdict
from decimal import Decimal as D
from decimal import localcontext
from functools import lru_cache

from . import voi_calibration as voi
from .earnings_baseline import fmt

NOTICE = (
    " V33 用事件申報日前已公布實績的其他公司，估計第一項查證後再查一項的價值。"
    "各組不足 12 家時以零計。後續價值已扣下一項成本，現在只扣第一項成本。"
    "有兩個名額才計入後續價值，先為同一家公司保留下一個名額。"
    "首查成功後按實際答案重排，未過門檻則釋出名額。剩一個名額時沿用 V32。"
)


def transitions(rows, rethink_cost):
    """Learn menu frequencies. Second answers, their success flags and realized losses are excluded."""
    groups = defaultdict(list)
    for row in rows:
        unit = D(row["unit"])
        roots, children = {}, defaultdict(list)
        for prefix, field, gain, ok, before, _ in row["paths"]:
            _, _, opportunity = voi.terminal(before, rethink_cost)
            band = voi.band(D(gain) - opportunity, unit)
            if prefix:
                children[prefix].append((2, field, band))
            else:
                roots[field] = (band, ok)
        for field, (band, ok) in roots.items():
            menu = tuple(children[field]) if ok else ()
            groups[(field, band)].append((row["filed"], row["cik"], menu))
    return {key: tuple(sorted(entries)) for key, entries in groups.items()}


@lru_cache(maxsize=8)
def menu_index(rethink_cost):
    with localcontext() as ctx:
        ctx.prec = 60
        return transitions(voi.archive(), rethink_cost)


def option(entries, *, cik, cutoff, cost, estimate):
    """Take the positive part *inside* each menu, then average menus within each issuer."""
    values = []
    available = positive = 0
    for filed, issuer, menu in entries:
        if filed >= cutoff:
            break
        if cik == issuer:
            continue
        best = max((estimate(cell) for cell in menu), default=D(0))
        net = max(D(0), best - cost)
        values.append((filed, issuer, net))
        available += bool(menu)
        positive += net > 0
    # Already denominated in today's USD per share. Reuse V32's equal-issuer prior.
    stats = voi.estimate(values, cik, cutoff, D(1))
    return dict(**stats, available=available, positive=positive)


def plan(menu, *, cik, cutoff, scale, mode, cost, rethink_cost, common_bonus=False):
    """Reprice each first action using only its pre-read V32 estimate and archived menus."""
    with localcontext() as ctx:
        ctx.prec = 60
        groups = menu_index(rethink_cost)
        values = voi.index(mode, rethink_cost)
        cache = {}

        def forecast(cell):
            if cell not in cache:
                stats = voi.estimate(values.get(cell, ()), cik, cutoff, scale)
                cache[cell] = D(stats["value_eps"])
            return cache[cell]

        plans = []
        for i, row in enumerate(menu, 1):
            cal = row["calibration"]
            if cal["stage"] != 1 or cal["cutoff"] != cutoff:
                raise ValueError("Continuation requires a first-stage card at this cutoff")
            stats = option(
                groups.get((row["driver"], cal["band"]), ()),
                cik=cik,
                cutoff=cutoff,
                cost=cost,
                estimate=forecast,
            )
            if any(cal[k] != stats[k] for k in ("issuers", "paths", "latest_filed", "supported")):
                raise ValueError("Mismatched calibration and transition populations")
            plans.append(dict(row, v32_rank=i, continuation=stats))
        largest = max((D(r["continuation"]["value_eps"]) for r in plans), default=D(0))
        for row in plans:
            # Only the research ablation distributes an identical subsidy to all fields.
            credit = largest if common_bonus else D(row["continuation"]["value_eps"])
            total = D(row["calibration"]["value_eps"]) + credit
            row.update(credit_eps=fmt(credit), total_value_eps=fmt(total), surplus_eps=fmt(total - cost))
        return sorted(plans, key=lambda r: D(r["total_value_eps"]), reverse=True)
