"""Sensitivity of two paid half-updates to order. No additional event reader or policy run."""

from decimal import Decimal as D
from decimal import localcontext

from .adaptive_routing import eps
from .earnings_baseline import fmt


def reverse_pair(anchor, paid, project):
    """No event access. Only apply the model to permutations of the same two observed signals."""
    if len(paid) != 2 or "revenue" in paid:
        raise ValueError("Need two distinct paid fields")
    a, b = paid
    with localcontext() as ctx:
        ctx.prec = 60
        first, reverse = project({a: paid[a]}), project({b: paid[b]})
        joint = project(paid)
        reverse_joint = project({b: paid[b], a: paid[a]})
        if None in (first, joint, reverse, reverse_joint):
            return None
        if fmt(joint) != fmt(reverse_joint):
            return None
        ab = (anchor + first) / 4 + joint / 2
        ba = (anchor + reverse) / 4 + reverse_joint / 2
        return dict(
            pair=[a, b],
            anchor=fmt(anchor),
            first=fmt(first),
            reverse_first=fmt(reverse),
            joint=fmt(joint),
            forward=fmt(ab),
            reverse=fmt(ba),
            symmetric=fmt((ab + ba) / 2),
        )


def evaluate(reader, paid):
    """Reproject the exact paid deltas. Do not re-read the event or any unpurchased signal."""
    with localcontext() as ctx:
        ctx.prec = 60

        def project(changes):
            pred = reader.replay.predict(
                reader.base, reader.previous.revenue, {"revenue": reader.growth, **changes}, reader.beta
            )
            return eps(pred["inputs"]) if pred else None

        return reverse_pair(eps(reader.inputs), paid, project)


def adjusted(check, shift):
    # As in the main product, round the pre-correction EPS before the common shift.
    return dict(check, **{k: fmt(D(check[k]) + shift) for k in ("forward", "reverse", "symmetric")})
