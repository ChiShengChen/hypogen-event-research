"""Twelve-month research estimates. Origin features and frozen fits only."""

from math import erfc, exp, fsum, log, sqrt

from .joint_weights import MODELS
from .repricing import capped

THRESHOLD = 0.60


def regime(snapshot):
    if snapshot is None:
        return {"published": False, "status": "missing_market", "direction": None}

    def trend(x):
        return "advance" if x >= 0.60 else "decline" if x <= 0.40 else "mixed"

    now, prior = trend(snapshot.breadth), trend(snapshot.prior_breadth)
    flip = {now, prior} == {"advance", "decline"}
    state = "stress" if snapshot.turbulence >= 1.25 else "reversal" if flip else now
    return {
        "published": False,
        "status": "research",
        "state": state,
        "trend": now,
        "prior": prior,
        "direction": {"advance": 1, "decline": -1}.get(state),
        "snapshot": snapshot.model_dump(mode="json"),
    }


def inputs(features, snapshot):
    return (
        *features,
        2 * snapshot.breadth - 1,
        2 * snapshot.prior_breadth - 1,
        capped(log(max(0.5, snapshot.turbulence))),
    )


def mean(x, beta):
    return fsum(a * b for a, b in zip(x, beta, strict=True))


def mixture(x, model, independent=False):
    """Conditional positive-EPS log changes, plus a separate price-only loss branch."""
    g, r = (mean(x, model[k]) for k in ("eps", "pe"))
    ve, cov, vp = model["cov"]
    if independent:
        cov = 0.0
    sd = sqrt(max(1e-12, fsum([ve, vp, 2 * cov])))
    mass, mu0, sd0 = model["loss"]

    def cdf(t):
        return 0.5 * (
            (1 - mass) * erfc((g + r - t) / (sqrt(2) * sd))
            + mass * erfc((mu0 - t) / (sqrt(2) * sd0))
        )

    return cdf, g, r, sd


def quantile(cdf, p):
    if not 0 < p < 1:
        raise ValueError("quantile outside (0,1)")
    lo, hi = -1.0, 1.0
    while cdf(lo) > p:
        lo *= 2
    while cdf(hi) < p:
        hi *= 2
    for _ in range(55):
        mid = (lo + hi) / 2
        if cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def forecast(x, model, close, *, independent=False):
    cdf, g, r, sd = mixture(x, model, independent)
    prob = 1 - cdf(0)
    low, price, high = (close * exp(quantile(cdf, p)) for p in (0.1, 0.5, 0.9))
    ve, cov, vp = model["cov"]
    return {
        "published": False,
        "status": "research",
        "p_up": prob,
        "direction": 1 if prob > 0.5 else -1 if prob < 0.5 else None,
        "price": price,
        "interval80": [low, high],
        "log_eps_growth": g,
        "log_pe_change": r,
        "log_return_sd_positive": sd,
        "loss_mass": model["loss"][0],
        "correlation": 0.0 if independent else cov / sqrt(ve * vp),
    }


def gate(state, prob, folds, threshold=THRESHOLD):
    if len(folds) != 8:
        raise ValueError("expected eight held-out month predictions")
    confidence = max(prob, 1 - prob)
    low, high = min(folds), max(folds)
    stable = (prob > 0.5 and low > 0.5) or (prob < 0.5 and high < 0.5)
    reason = (
        "stress"
        if state == "stress"
        else "unstable"
        if not stable
        else "low_confidence"
        if confidence < threshold
        else "selected"
    )
    return {
        "published": False,
        "status": reason,
        "threshold": threshold,
        "confidence": confidence,
        "fold_range": [low, high],
        "stable": stable,
        "direction": (1 if prob > 0.5 else -1) if reason == "selected" else None,
    }


def review(snapshot, direct, close, models=MODELS):
    market = regime(snapshot)
    if snapshot is None or direct["status"] != "research":
        reason = "missing_market" if snapshot is None else direct["status"]
        skipped = {"status": reason, "published": False, "direction": None}
        return market, skipped, dict(skipped, threshold=THRESHOLD)
    x = inputs(direct["features"], snapshot)
    estimate = forecast(x, models["full"], close)
    estimate["due"] = direct["due"]
    probs = [1 - mixture(x, m)[0](0) for m in models["folds"]]
    return market, estimate, gate(market["state"], estimate["p_up"], probs)
