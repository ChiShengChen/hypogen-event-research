"""Shared eligibility and initial plan for the frozen shortlist and interactive decision."""

from .joint import MAX_ACTIVE, Instrument, Optimizer, Plan, moments


def card_quality(c):
    """Structural completeness is reward conditional on truth, never a probability."""
    return (
        sum(
            bool(c.get(k, "").strip())
            for k in (
                "condition",
                "mechanism",
                "prediction",
                "invalidation",
                "baseline",
                "financial_effect",
                "public_check",
            )
        )
        / 7
    )


def initial_plan(cards):
    # Use one per stance before filling from the original order. Never hide the rest.
    first = {}
    for c in cards:
        first.setdefault(c["stance"], c["id"])
    identifiers = list(dict.fromkeys([*first.values(), *(c["id"] for c in cards)]))
    return Plan(instruments=[Instrument(id=i) for i in identifiers[:MAX_ACTIVE]])


def has_contrast(card):
    return bool(card["prediction"] and card["invalidation"]
                and card["prediction"] != card["invalidation"])


def joint_selection(candidates):
    cards = [{**c, "quality": card_quality(c)} for c in candidates if has_contrast(c)]
    model = Optimizer(initial_plan(cards), cards)
    return model.best(moments(model.prior))["selected_ids"]
