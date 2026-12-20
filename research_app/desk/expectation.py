"""Keep rolling four-quarter, current fiscal-year and price clocks distinct."""

from math import fsum


def implied(projection, market):
    if market["status"] != "available":
        return {"status": market["status"], "direction": None}
    close = market["close"]
    benchmarks = {k: close / market[k] for k in ("history", "peer")}
    low, high = sorted(benchmarks.values())
    eps = projection["totals"]["v6"]
    a, b = projection["band"]
    direction = None
    if a > 0:
        direction = 1 if a > high else -1 if b < low else None
    return {
        "status": "nonpositive_scenario"
        if a <= 0
        else "gap"
        if direction
        else "overlap",
        "direction": direction,
        "implied": benchmarks,
        "low": low,
        "high": high,
        "model_eps": eps,
        "gap_eps": eps - (low + high) / 2,
        "range": [a, b],
        "required_pe": close / eps,
    }


def fiscal(past, projection, quarter, consensus):
    """The forecast begins at target quarter, never in the next full fiscal year."""
    if not 1 <= quarter <= 4 or len(past) != 4:
        raise ValueError("invalid fiscal-year origin")
    realized = fsum(past[5 - quarter :])
    projected = fsum(projection["paths"]["v6"][: 5 - quarter])
    model = realized + projected
    return {
        "model_eps": model,
        "reported_eps": realized,
        "remaining_eps": projected,
        "consensus_eps": consensus,
        "gap_eps": model - consensus if consensus is not None else None,
    }


def review(packet, horizon, quote):
    if horizon["status"] != "research":
        return {"status": horizon["status"], "published": False}
    year = packet.as_of.year
    quarter = int(horizon["periods"][0][-1])
    history = [q.eps for q in packet.quarters[-4:]]
    fy = fiscal(history, horizon, quarter, quote.eps if quote else None)
    return {
        "status": "research",
        "published": False,
        "rolling": implied(horizon, horizon["valuation"]),
        "year": year,
        "fiscal": fy,
        "quote": quote.model_dump(mode="json") if quote else None,
    }
