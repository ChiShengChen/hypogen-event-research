"""V27.9. Compare buying a new field to reweighting the last already observed proposal."""

from decimal import Decimal as D
from decimal import localcontext

from . import risk_budget as rb
from .earnings_baseline import fmt
from .evidence_update import combine

NOTICE = (
    "歷史批次試算，美元／股。每家先查營收，再比較停手、重估或查新欄位。"
    "只有追加查證扣除成本後，仍優於不查新欄位的最佳方案，才分配名額。"
    "重估不讀新資料，調整一次後結束。追加最多兩次，失敗也計一次並保留原估。"
    "成本以 EPS 誤差表示，並非實際收費。不會搜尋或修改報告。"
)


def stop(eps, reason):
    return dict(action="stop", reason=reason, before_eps=eps, eps=eps, net_eps="0", opportunity_eps="0")


def decide(eps, candidates, rethink_cost, *, compete=True):
    """Stable ordering within a tie. Zero net benefit leaves the estimate unchanged."""
    decision = stop(eps, "keep" if candidates else "unsupported")
    if not candidates:
        return decision
    best = max(candidates, key=lambda item: D(item["gain_eps"]))
    net = D(best["gain_eps"]) - rethink_cost
    decision.update(candidate=best)
    if net > 0:
        decision.update(
            action="rethink",
            reason="reweight",
            eps=best["eps"],
            net_eps=fmt(net),
            opportunity_eps=fmt(net) if compete else "0",
        )
    return decision


def menu(reader, prior):
    """Every scenario uses the same paid prefix, training mask and scale as an ask."""
    paid = rb.seq.scaled(prior.paid, reader.previous.revenue) if prior else None
    replay = reader.replay
    observed, before, samples = rb.prefix_samples(replay, reader.growth, paid=paid)
    if len(samples) < 3:
        return []
    if prior:
        # The current estimate is halfway to the first extra proposal. Move halfway back or onward.
        driver = prior.answer["driver"]
        earlier, full = reader.inputs, prior.proposal
        endpoints = (
            (D(".25"), replay.predictions(["revenue"]), D(".5")),
            (D(".75"), replay.predictions(observed), D(".5")),
        )
    else:
        driver = "revenue"
        earlier, full = rb.active.baseline(reader.base), reader.inputs
        seasonal = [s.season.base.net / s.season.base.shares for s in replay.rows]
        endpoints = ((D(".75"), seasonal, D(".25")), (D(".5"), seasonal, D(".5")))
    current = fmt(rb.seq.eps(prior.inputs if prior else reader.inputs))
    choices = []
    for weight, endpoint, distance in endpoints:
        estimate = fmt(rb.seq.eps(combine(earlier, full, weight)))
        if estimate == current:
            continue
        gain, support = rb.expected_gain(before, samples, endpoint, distance, rb.econ.scale(reader.base))
        if support >= 3:
            choices.append(
                dict(
                    driver=driver,
                    label=rb.seq.DRIVERS[driver][0],
                    weight=fmt(weight),
                    gain_eps=fmt(gain),
                    support=support,
                    eps=estimate,
                )
            )
    return choices


def choices(cards, readers, rethink_cost, *, mode="joint"):
    """Only the joint rule is exposed in the product. Other modes isolate research effects."""
    if mode not in ("joint", "after_first", "terminal") or not rethink_cost.is_finite() or rethink_cost < 0:
        raise ValueError("Invalid rethinking policy")

    def fallback(issuer, prior):
        card = cards[issuer]
        eps = prior.answer["eps"] if prior else card["anchor_eps"]
        if not card["anchor_applied"]:
            return stop(eps, "no_anchor")
        if prior and not prior.answer["applied"]:
            return stop(eps, "failed")
        if prior and len(prior.paid) == 2:
            return stop(eps, "limit")
        if prior is None and mode == "after_first":
            return stop(eps, "disabled")
        with localcontext() as ctx:
            ctx.prec = 60
            return decide(eps, menu(readers[issuer], prior), rethink_cost, compete=mode != "terminal")

    return fallback
