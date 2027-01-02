"""Quarterly operating scenarios. Inputs are dated, money in TWD millions."""

import math
import re
from datetime import date
from statistics import median
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .analyst_numbers import Month, month_end
from .news_gap import Closed
from .news_v8 import Label, current, quarter
from .news_v9 import host

PATH = "/api/hypogen/v10/outlook"
Positive = Annotated[float, Field(ge=1e-9, le=1e12, strict=True)]
Pct = Annotated[float, Field(gt=-100, le=1000, strict=True)]


def mi(d):
    return d.year * 12 + d.month - 1


def month(i):
    return f"{i // 12}-{i % 12 + 1:02}"


def qstart(d):
    return (current(d) + 1) * 3


def prior(i):
    return range(i, i + 3)


def sum3(s, i):
    return sum(s[j] for j in prior(i))


def growth(s, end):
    # Median monthly growth is insensitive to one-off shipment spikes.
    yoy = [math.log(s[j] / s[j - 12]) for j in range(end - 5, end + 1)]
    return median(yoy[-3:]), median(yoy)


def estimate(s, end, target):
    """Learn how much of recent YoY momentum survived at the same reporting lag."""
    lag = target - end
    train = []
    for t in range(target - 3, target - 100, -3):
        last = t - lag
        if t + 2 > end or last - 17 < min(s):
            continue
        x, y = growth(s, last)
        train.append((t, (x + y) / 2, math.log(sum3(s, t) / sum3(s, t - 12))))
    # Ridge towards half persistence. Six prior pseudo-observations of a 10% move.
    w = max(
        0,
        min(
            1,
            (0.03 + sum(x * y for _, x, y in train))
            / (0.06 + sum(x * x for _, x, _ in train)),
        ),
    )
    x, y = growth(s, end)
    ref = sum3(s, target - 12)
    base = ref * math.exp(w * (x + y) / 2)
    residuals = []
    for t, signal, actual in train:
        # The training set for this archived error must itself have closed by t-lag.
        hist = [(a, b) for j, a, b in train if j + 2 <= t - lag]
        k = max(
            0,
            min(
                1,
                (0.03 + sum(a * b for a, b in hist))
                / (0.06 + sum(a * a for a, _ in hist)),
            ),
        )
        residuals.append((t, math.expm1(actual - k * signal)))
    absolute = [abs(y) for _, y in residuals]
    scale = median(absolute) if absolute else 0
    return dict(
        reference=ref,
        baseline=base,
        recent_pct=100 * math.expm1(x),
        slow_pct=100 * math.expm1(y),
        persistence=w,
        history_n=len(train),
        typical_error_pct=100 * scale,
    ), residuals


class Market(Closed):
    start: date
    end: date
    stock: Pct
    index: Pct
    short_stock: Pct
    short_index: Pct
    source: Label


class Sample(Closed):
    name: Label
    published: date
    value: Pct
    url: Label


class Consensus(Closed):
    period: str = Field(pattern=r"^20[0-9]{2}Q[1-4]$")
    amount_m: Positive
    observed: date
    url: Label


class Firm(Closed):
    code: str = Field(pattern=r"^[0-9]{4}$")
    name: Label
    role: Label
    sales: dict[Month, Positive] = Field(min_length=24, max_length=120)
    sources: list[Label] = Field(min_length=1, max_length=12)
    market: Market | None = None
    consensus: Consensus | None = None
    basis: Label | None = None
    channel: Literal["ticket", "handset", "other", "indirect", "exposed"] = "other"
    revenue_weight: float | None = Field(default=None, gt=0, le=1)
    link: Label | None = None
    rival: Label | None = None
    check: Label | None = None


class Request(Closed):
    question: str = Field(min_length=2, max_length=4000)
    as_of: date
    firms: list[Firm] = Field(min_length=1, max_length=8)
    samples: list[Sample] = Field(default_factory=list, max_length=60)
    change_pct: Pct | None = None
    direction: Literal[-1, 1] = -1
    measure: Label | None = None

    @model_validator(mode="after")
    def check(self):
        if len({a.code for a in self.firms}) != len(self.firms):
            raise ValueError("duplicate company")
        if len({a.name for a in self.samples}) != len(self.samples):
            raise ValueError("duplicate observation")
        if any(a.published > self.as_of for a in self.samples):
            raise ValueError("late event measurement")
        if self.change_pct is not None and self.direction * self.change_pct < 0:
            raise ValueError("inconsistent direction")
        if (
            len(
                {
                    f.channel
                    for f in self.firms
                    if f.channel not in ("other", "indirect")
                }
            )
            > 1
        ):
            raise ValueError("one measured event per request")
        for link in sources(self):
            host(link)
        for f in self.firms:
            idx = sorted(mi(month_end(m)) for m in f.sales)
            if idx != list(range(idx[0], idx[-1] + 1)) or idx[-1] >= mi(self.as_of):
                raise ValueError("gaps or open months")
            if qstart(self.as_of) - idx[-1] > 6:
                raise ValueError("stale reports")
            if f.market and not f.market.start < f.market.end <= self.as_of:
                raise ValueError("late market quote")
            if f.consensus and (
                f.consensus.observed > self.as_of
                or f.consensus.period != quarter(current(self.as_of) + 1)
            ):
                raise ValueError("different consensus period or future source")
            if f.revenue_weight is not None and not f.basis:
                raise ValueError("explain revenue share")
            if f.channel in ("ticket", "exposed") and f.revenue_weight is None:
                raise ValueError("revenue exposure required")
            if f.channel == "indirect" and not (f.link and f.check):
                raise ValueError("explain the second-order path")
        return self


def sources(req):
    return sorted(
        set(
            [a.url for a in req.samples]
            + [u for f in req.firms for u in f.sources]
            + [f.market.source for f in req.firms if f.market]
            + [f.consensus.url for f in req.firms if f.consensus]
        )
    )


def relative(stock, index):
    return (1 + stock / 100) / (1 + index / 100) - 1


def scenarios(f, as_of, samples, change=None, direction=-1):
    t = qstart(as_of)
    series = {mi(month_end(m)): v for m, v in f.sales.items()}
    hist, errors = estimate(series, max(series), t)
    base = hist["baseline"]
    out = dict(
        code=f.code,
        name=f.name,
        role=f.role,
        channel=f.channel,
        history=hist,
        target=quarter(current(as_of) + 1),
        link=f.link,
        rival=f.rival,
        check=f.check,
        basis=f.basis,
    )
    if f.consensus:
        c = f.consensus.amount_m
        out["expectation"] = dict(
            published_m=c,
            preexisting_m=base - c,
            as_of=str(f.consensus.observed),
            structural_break=not hist["history_n"]
            or abs(c / base - 1) * 100 > hist["typical_error_pct"],
        )
    if f.market:
        m = f.market
        p = relative(m.stock, m.index)
        short = relative(m.short_stock, m.short_index)
        out["market"] = dict(
            close=str(m.end),
            relative_pct=100 * p,
            short_pct=100 * short,
            implied_m=base * (1 + p),
            alternate_m=base * (1 + short),
        )
    if f.channel == "indirect":
        # Do not manufacture a share of group sales for a newly identified route.
        out.update(status="watch", hurdle_m=base * 0.01)
        if f.market:
            out["to_meet_proxy_m"] = base * p
        return out
    analogues = [s.value for s in samples if s.value * direction > 0]
    if f.channel in ("handset", "ticket", "exposed") and (
        len(analogues) >= 3 or change is not None
    ):
        event = median(analogues) if change is None else change
        if f.channel in ("ticket", "exposed"):
            elasticity = f.revenue_weight
            method = (
                "constant_passengers" if f.channel == "ticket" else "direct_exposure"
            )
        else:
            matched = []
            for a in samples:
                if not re.fullmatch(r"20\d\dQ[1-4]", a.name):
                    continue
                j = int(a.name[:4]) * 12 + (int(a.name[-1]) - 1) * 3
                if j - 12 >= min(series) and j + 2 <= max(series):
                    matched.append(
                        (a.value / 100, sum3(series, j) / sum3(series, j - 12) - 1)
                    )
            if len(matched) < 3:
                return dict(out, status="insufficient")

            # Observational sensitivity through the origin, shrunk towards zero.
            def beta(pairs):
                return sum(x * y for x, y in pairs) / (
                    0.01 + sum(x * x for x, y in pairs)
                )

            raw = beta(matched)
            loo = [beta(matched[:j] + matched[j + 1 :]) for j in range(len(matched))]
            out["fit"] = dict(n=len(matched), raw=raw, removed_one=[min(loo), max(loo)])
            if raw <= 0 or min(loo) <= 0:
                return dict(out, status="unstable")
            elasticity = min(
                f.revenue_weight if f.revenue_weight is not None else 1, raw
            )
            method = "historical_response"
        out.update(
            status="conditional",
            driver_pct=event,
            elasticity=elasticity,
            method=method,
            analogue_pct=sorted(analogues),
            origin="user" if change is not None else "conditional_history",
        )
        delta = event / 100 * elasticity
        out["stress_m"] = [
            base * (1 + x / 100 * elasticity)
            for x in (min(analogues or [event]), max(analogues or [event]))
        ]
        if min(out["stress_m"]) < 0 or delta <= -1:
            raise ValueError("negative projection")
        out.update(
            point_m=base * (1 + delta),
            increment_m=base * delta,
            offset_pct=-100 * delta / (1 + delta),
        )
        if f.consensus:
            # Isolate the news effect from the baseline disagreement. For sensitivity,
            # also hold all unrelated business at the consensus residual.
            out["expectation"].update(
                gap_m=out["point_m"] - c,
                news_only_m=base * delta,
                consensus_plus_news_m=c + base * delta
                if c + base * delta > 0
                else None,
                gap_pct=100 * (out["point_m"] / c - 1),
                already_in_estimate_unknown=True,
            )
        if f.market:
            out.update(
                gap_pct=100 * (delta - p),
                short_gap_pct=100 * (delta - short),
                residual_vs_error=bool(hist["history_n"])
                and abs(100 * (delta - p)) > hist["typical_error_pct"],
            )
    else:
        # Reference sizes for a writer to use when no physical driver is identified.
        out["status"] = "reference"
        out["conditional_m"] = {
            k: base * (1 + median(rows)) if len(rows) >= 2 else None
            for k, rows in (
                ("down", [a for _, a in errors if a < 0]),
                ("up", [a for _, a in errors if a > 0]),
            )
        }
    return out


def forecast(payload: Request):
    return dict(
        schema_id="hypogen.news.v10",
        as_of=str(payload.as_of),
        question=payload.question,
        measure=payload.measure,
        target=quarter(current(payload.as_of) + 1),
        research_only=True,
        cards=[
            scenarios(
                a, payload.as_of, payload.samples, payload.change_pct, payload.direction
            )
            for a in payload.firms
        ],
        assumption="market 假設相對股價全由營收改變、股價營收比固定。expectation 另用同季外部預估，未知是否已含事件。",
    )
