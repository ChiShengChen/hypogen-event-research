"""Secondary diagnostics. Never used to fit or select forecasts."""

from itertools import product
from statistics import mean
from .trial import packet
from research_app.news_v16 import menu
from research_app.news_v17 import decode


def distance(a, b):
    # Integrated squared CDF gap for two discrete distributions.
    events = sorted([(x, p) for p, x in a] + [(x, -p) for p, x in b])
    gap = area = last = 0.0
    for x, p in events:
        area += (x - last) * gap**2
        gap += p
        last = x
    return area


def contrast(a, b):
    # Two independent pairs give an unbiased estimate of the squared
    # difference in mean CDFs under independent repeat sampling.
    cross = mean(distance(i, j) for i, j in product(a, b))
    within = (distance(*a) + distance(*b)) / 2
    return dict(cross=cross, within=within, excess=cross - within)


def quantile(d, limit):
    total = 0
    for p, x in sorted(d, key=lambda z: z[1]):
        total += p
        if total >= limit - 1e-12:
            return x
    raise ValueError("incomplete mass")


def extra(data, cases, decoded):
    gaps = []
    residual = []
    covered = []
    tail = []
    for r in cases:
        y = r["y"]
        lo, hi = [quantile(r["forecast"], x) for x in (0.1, 0.9)]
        covered.append((lo <= y <= hi, hi - lo))
        options = menu(packet(data[r["symbol"]], r["i"]))
        if (
            not min(z["sales"] for z in options)
            <= y
            <= max(z["sales"] for z in options)
        ):
            tail.append(r)

        def draws(arm):
            return [
                decode(decoded[r["keys"][arm] + "-" + str(i)][r["pos"]]) for i in (0, 1)
            ]

        if not any(r["invalid"]["full"] + r["invalid"]["masked"]):
            a, b = [[d["sales"] for d in draws(k)] for k in ("full", "masked")]
            gaps.append(contrast(a, b))
        if not any(r["invalid"]["full"]):
            # Exact sales error decomposition with actual margin as reference.
            for d in draws("full"):
                for (p, c), (_, m), (_, s) in zip(d["cost"], d["margin"], d["sales"]):
                    dc = (c - r["c"]) / (1 - r["m"] / 100)
                    dm = c * (1 / (1 - m / 100) - 1 / (1 - r["m"] / 100))
                    if abs(dc + dm - (s - y)) > 1e-6:
                        raise ValueError("sales decomposition")
                    residual.append((p / 2, abs(dc), abs(dm), abs(s - y)))
    return dict(
        coverage=mean(z[0] for z in covered),
        width=mean(z[1] for z in covered),
        outside_n=len(tail),
        outside_crps=(
            {
                k: mean(r["scores"][k] for r in tail)
                for k in ("v16", "full", "stat", "v17")
            }
            if tail
            else {}
        ),
        pairs=len(gaps),
        contrast={k: mean(z[k] for z in gaps) for k in gaps[0]} if gaps else {},
        driver_n=round(sum(z[0] for z in residual)),
        absolute=(
            {
                k: sum(z[0] * z[i] for z in residual) / sum(z[0] for z in residual)
                for i, k in enumerate(("cost", "margin", "sales"), 1)
            }
            if residual
            else {}
        ),
    )
