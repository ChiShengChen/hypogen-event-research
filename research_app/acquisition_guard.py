"""V31. Price the downside of an extra read against the best currently available alternative."""

from decimal import Decimal as D
from decimal import localcontext

from . import risk_budget as rb
from .earnings_baseline import fmt

NOTICE = (
    " 查證前以已完成的歷史配對模擬。相對停手或重估，取加重誤差最高的兩成權重，"
    "用這部分對平均誤差的貢獻扣減預期改善。這是風險偏好設定，並非未來損失的保證。"
)


def fallback_points(replay, observed, before, alternative):
    """Apply the already-chosen stop or reweighting rule to the historical prefix."""
    if alternative["action"] == "stop":
        return before
    if alternative["action"] != "rethink":
        raise ValueError("Unknown alternative")
    weight = D(alternative["candidate"]["weight"])
    if len(observed) == 1:
        earlier = [s.season.base.net / s.season.base.shares for s in replay.rows]
        full = before
    else:
        earlier = replay.predictions(["revenue"])
        full = replay.predictions(observed)
    return [
        None if x is None or y is None else x + weight * (y - x) for x, y in zip(earlier, full, strict=True)
    ]


def downside(samples, before, free, proposal, scale):
    """Use all prefix weights. A failed attempt keeps the prefix and forgoes rethinking."""
    losses = []
    missing = 0
    for i, residual, unit, weight in samples:
        if free[i] is None:
            raise ValueError("Fallback is unavailable on a valid prefix")
        move = D(0) if proposal[i] is None else (proposal[i] - before[i]) / 2
        missing += proposal[i] is None
        paid_loss = abs(residual - move)
        free_loss = abs(residual - (free[i] - before[i]))
        losses.append((max(D(0), paid_loss - free_loss) / unit, weight))
    tail = rb.tail_mean(losses) * scale
    return dict(
        tail_eps=fmt(tail),
        penalty_eps=fmt(tail / 5),
        history=len(losses),
        missing=missing,
        worse=sum(h > 0 for h, _ in losses),
        worse_mass=fmt(sum((w for h, w in losses if h > 0), D(0)) / sum(w for _, w in losses)),
    )


def rank(replay, growth, scale, paid, candidates, alternative, cost, *, substitute=True):
    """No event object or unobserved event value is passed to the decision rule."""
    if not candidates:
        return []
    with localcontext() as ctx:
        ctx.prec = 60
        observed, before, samples = rb.prefix_samples(replay, growth, paid=paid)
        free = fallback_points(replay, observed, before, alternative)
        minimum = cost + D(alternative["opportunity_eps"])
        menu = []
        for index, candidate in enumerate(candidates, 1):
            driver = candidate["driver"]
            if driver in observed:
                raise ValueError("Candidate has already been purchased")
            stats = downside(samples, before, free, replay.predictions([*observed, driver]), scale)
            if candidate["support"] != len(samples) - stats["missing"] or candidate["support"] < 3:
                raise ValueError("Inconsistent historical support")
            gain = D(candidate["gain_eps"])
            adjusted = gain - D(stats["penalty_eps"])
            menu.append(
                dict(
                    **candidate,
                    original_rank=index,
                    downside=stats,
                    adjusted_gain_eps=fmt(adjusted),
                    raw_surplus_eps=fmt(gain - minimum),
                    surplus_eps=fmt(adjusted - minimum),
                )
            )
    if substitute:
        menu.sort(key=lambda x: D(x["adjusted_gain_eps"]), reverse=True)
    return menu


def describe(menu):
    """A local comparison before sharing budget. A positive bid need not receive a slot."""
    first = menu[0]
    original = next(row for row in menu if row["original_rank"] == 1)
    return dict(
        original=original["driver"],
        proposed=first["driver"],
        raw_surplus_eps=original["raw_surplus_eps"],
        surplus_eps=first["surplus_eps"],
        blocked=D(original["raw_surplus_eps"]) > 0 >= D(first["surplus_eps"]),
        changed=first["original_rank"] != 1,
    )
