"""Unpublished twelve-month estimates. Only lagged positive P/Es enter the anchor."""

from math import exp, fsum, log
from statistics import median

from .repricing_weights import WEIGHTS


def capped(x):
    return min(log(2), max(-log(2), x))


def features(forecast, trailing, spot_pe, prior_pe):
    return tuple(
        capped(log(z)) for z in (forecast / trailing, spot_pe / prior_pe, spot_pe / 20)
    )


def predict(projection, market, history_pe, weights=WEIGHTS):
    def skip(reason):
        return tuple({"published": False, "status": reason} for _ in range(2))

    if "totals" not in projection:
        return skip("no_shares")
    if market["status"] in ("no_market", "basis", "loss", "forecast_loss"):
        return skip(market["status"])
    if market["month"] < "2024-06":
        return skip("before_fit")
    past = [v for k, v in sorted(history_pe.items()) if k < market["month"]]
    if len(past) < 5:
        return skip("short_prior")
    trailing, forward = (projection["totals"][k] for k in ("trailing", "v6"))
    spot = market["spot"]
    x = features(forward, trailing, spot, median(past))

    def change(key):
        return capped(fsum(a * b for a, b in zip(weights[key], x, strict=True)))

    direct, growth, rerate = (change(k) for k in ("direct", "growth", "rerate"))
    eps = trailing * exp(growth)
    pe = spot * exp(rerate)

    def estimate(value):
        delta = value / market["close"] - 1
        return {
            "published": False,
            "status": "research",
            "due": market["due"],
            "price": value,
            "change": delta,
            "direction": None if abs(delta) < 1e-12 else (1 if delta > 0 else -1),
        }

    return (
        dict(
            estimate(market["close"] * exp(direct)),
            prior_months=len(past),
            prior_pe=median(past),
            features=list(x),
            log_return=direct,
        ),
        dict(
            estimate(eps * pe),
            spot_pe=spot,
            dynamic_pe=pe,
            estimated_eps=eps,
            log_growth=growth,
            log_pe_change=rerate,
            eps_only=eps * spot,
            pe_only=trailing * pe,
            raw_eps_dynamic=forward * pe,
        ),
    )


def review(horizon, pricing):
    return predict(
        horizon, horizon.get("valuation", {}), pricing.history_pe if pricing else {}
    )
