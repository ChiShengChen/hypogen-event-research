"""Twelve-month relative price returns. No benchmark outcomes at inference."""

from math import fsum, isfinite, log

LIMIT = 0.25


def predict(features, weights):
    x = tuple(features)
    if len(x) != 3 or not all(isfinite(z) and abs(z) <= log(2) for z in x):
        raise ValueError("Expected three bounded origin features")

    def estimate(k, values):
        y = fsum(a * b for a, b in zip(weights[k], values, strict=True))
        return min(LIMIT, max(-LIMIT, y))

    market = estimate("market", x)
    peer = estimate("peer", x)
    base = estimate("peer_without_eps", x[1:])
    return {
        "vs_market": market,
        "vs_peers": peer,
        "implied_sector_spread": market - peer,
        "peer_without_eps": base,
        "eps_delta": peer - base,
    }


def review(direct):
    from .excess_weights import WEIGHTS

    if direct["status"] != "research":
        return {"published": False, "status": direct["status"]}
    return {
        "published": False,
        "status": "research",
        "due": direct["due"],
        "basis": "tw_listed_ex_self_median_12m",
        **predict(direct["features"], WEIGHTS),
    }
