"""Operating hypotheses on a common index. No outcome reads or model calls."""

from math import isfinite
from statistics import median

from pydantic import Field, model_validator

from .news_gap import Closed

PATH = "/api/hypogen/v11/scenarios"
ROUTES = ("需求", "供給", "轉換", "政策", "價格", "替代", "其他")


def baseline(hist, guide):
    # rows are [data center, residual, then-current next-quarter guidance]
    if len(hist) < 5 or any(min(r) <= 0 or len(r) != 3 for r in hist):
        raise ValueError("bad history")
    growth = []
    for k in range(2):
        rates = [b[k] / a[k] - 1 for a, b in zip(hist[-5:-1], hist[-4:])]
        growth.append(hist[-1][k] * (1 + median(rates) * 0.5))
    prior = [sum(b[:2]) / a[2] - 1 for a, b in zip(hist, hist[1:])]
    drift = median(prior)
    # keep the non-core projection fixed; test the implied core ramp
    bridge = guide * (1 + 0.5 * drift) - growth[1]
    return dict(
        trend=[round(x, 4) for x in growth],
        implicit_core=round(guide - growth[1], 4),
        median_surprise=round(drift * 100, 3),
        adjusted_core=round(bridge, 4),
        spread=round(median(abs(x - drift) for x in prior) * 100, 3),
    )


def validate(rows, multi, *, count=None):
    if not isinstance(rows, list) or len(rows) != (count if count is not None else (3 if multi else 1)):
        raise ValueError("scenario count")
    for r in rows:
        if not isinstance(r, list) or len(r) != 5:
            raise ValueError("row shape")
        p, a, b, k, why = r
        if (
            type(p) != int
            or not 0 < p <= 100
            or any(
                type(x) not in (int, float) or not 0 < x <= 10000 or not isfinite(x)
                for x in [a, b]
            )
        ):
            raise ValueError("probability or revenue")
        if k not in ROUTES or not isinstance(why, str) or not why.strip():
            raise ValueError("mechanism")
    if sum(r[0] for r in rows) != 100:
        raise ValueError("probability sum")
    return rows


def distribution(rows):
    return [(p / 100, a + b) for p, a, b, *_ in rows]


def crps(dist, y):
    return (
        sum(p * abs(x - y) for p, x in dist)
        - sum(p * q * abs(x - z) for p, x in dist for q, z in dist) / 2
    )


class Request(Closed):
    history: list[tuple[float, float, float]] = Field(min_length=5, max_length=80)
    scenarios: list[list] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def check(self):
        validate(self.scenarios, len(self.scenarios) > 1)
        if abs(sum(self.history[-1][:2]) - 100) > 0.001:
            raise ValueError("last reported total must equal 100")
        if any(min(r) < 1e-8 or max(r) > 10000 for r in self.history):
            raise ValueError("index range")
        return self


def forecast(req: Request):
    dist = distribution(req.scenarios)
    guide = req.history[-1][2]
    return dict(
        **baseline(req.history, guide),
        mean=sum(p * x for p, x in dist),
        above=sum(p for p, x in dist if x > guide),
        scenarios=req.scenarios,
        research_only=True,
    )
