"""Auditable decomposition of a shared cost shock, without transferring company effects."""

from math import isfinite

from .cross_source import _valid


def price_volume(price, quantity):
    """Both pairs ordered current, base. Contributions split the interaction equally."""
    p, p0 = price
    q, q0 = quantity
    if not all(isfinite(x) and x > 0 for x in (p, p0, q, q0)):
        raise ValueError("invalid factor")
    return {
        "price": (p - p0) * (q + q0) / 2,
        "volume": (q - q0) * (p + p0) / 2,
        "change": p * q - p0 * q0,
        "interaction": (p - p0) * (q - q0),
        "price_delta": p - p0,
        "quantity_delta": q - q0,
    }


def cost_panel(records, cutoff):
    """Check index direction and compare the price and quantity explanations.

    This evaluates a common direction across separate firm-level observations,
    not equality of prices, or the effect on an individual issuer.
    """
    if not records:
        raise ValueError("empty panel")
    series = records[0]["series"]
    if not series or any(not x for x in series):
        raise ValueError("need a named series")
    origins = set()
    seen = []
    out = []
    for x in records:
        c = x["firm"]
        group = x["origin"]
        if (
            not group
            or group in origins
            or x["series"] != series
            or c["end"] != series[-1]
        ):
            raise ValueError("dependent or incomparable panel")
        for r in [x["p"], x["q"]]:
            _valid(c, r, cutoff)
            # Standardized table labels repeat. Compare the numeric row and document,
            # rather than discarding the numbers as for copied narrative.
            if any(
                any(a[k] == r[k] for k in ("issuer", "accession", "sha256", "id"))
                for a in seen
            ):
                raise ValueError("copied or same source")
        if x["p"]["id"] == x["q"]["id"]:
            raise ValueError("need separate observations")
        origins.add(group)
        seen.extend([x["p"], x["q"]])
        parts = price_volume(x["price"], x["quantity"])
        out.append(dict(issuer=c["cik"], **parts))
    for i, r in enumerate(out):
        others = out[:i] + out[i + 1 :]
        pos = sum(t["price_delta"] > 0 for t in others)
        neg = sum(t["price_delta"] < 0 for t in others)
        r["other_positive"] = pos
        r["other_negative"] = neg
        r["consistent"] = len(others) >= 2 and (
            (pos == len(others) and r["price_delta"] > 0)
            or (neg == len(others) and r["price_delta"] < 0)
        )
        r["larger_price_component"] = abs(r["price"]) > abs(r["volume"])
    return out


def reference_check(current, base, decompositions):
    """External index sensitivity. Calendar-month averages, not transaction prices."""
    from statistics import mean

    if len(current) != 3 or len(base) != 3 or not decompositions:
        raise ValueError("need two complete quarters and observed changes")
    if not all(isfinite(v) and v > 0 for v in (*current, *base)):
        raise ValueError("invalid market series")
    delta = [a - b for a, b in zip(current, base, strict=True)]
    change = mean(delta)
    drops = [mean(delta[:i] + delta[i + 1 :]) for i in range(3)]
    observations = [r["price_delta"] for r in decompositions]
    if not all(isfinite(v) for v in observations):
        raise ValueError("invalid firm change")
    return {
        "index_change": round(change, 6),
        "index_growth_pct": round(100 * change / mean(base), 6),
        "exclude_month_change": [round(d, 6) for d in drops],
        "stable_direction": all(d * change > 0 for d in drops),
        "sign_matches": sum(change * x > 0 for x in observations),
        "independent_index_series": 1,
        "identifies_pass_through": False,
    }
