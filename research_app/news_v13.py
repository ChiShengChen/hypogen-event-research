"""Deterministic two-segment scenarios from settled guidance errors."""

from statistics import median

from pydantic import Field, model_validator

from .news_gap import Closed
from .news_v12 import Filing, checked, prepare

PATH = "/api/hypogen/v13/scenarios"


class Request(Closed):
    filings: list[Filing] = Field(min_length=5, max_length=80)

    @model_validator(mode="after")
    def ordered(self):
        if any(a.date >= b.date for a, b in zip(self.filings, self.filings[1:])):
            raise ValueError("chronological filings required")
        return self


def generate(rows, count):
    """Group paired sales surprises and segment odds changes by surprise rank."""
    def odds(row):
        return row["dc"] / (row["sales"] - row["dc"])

    last = rows[-1]
    pairs = sorted(
        (b["sales"] / a["guide"], b["date"], odds(b) / odds(a))
        for a, b in zip(rows, rows[1:])
    )
    n = len(pairs)

    scenarios, sources = [], []
    for i in range(count):
        lo, hi = round(i * n / count), round((i + 1) * n / count)
        group = pairs[lo:hi]
        weight = round(100 * hi / n) - round(100 * lo / n)
        ratio = median(x[0] for x in group)
        mix = odds(last) * median(x[2] for x in group)
        total = 100 * last["guide"] / last["sales"] * ratio
        other = total / (1 + mix)
        dc = total - other
        reason = (
            f"若重現這 {len(group)} 季的中位偏差，營收相對財測 {ratio - 1:+.2%}，"
            f"資料中心占比 {mix / (1 + mix):.2%}。"
        )
        scenarios.append([weight, dc, other, "其他", reason])
        sources.append([x[1] for x in group])
    order = sorted(range(count), key=lambda j: sum(scenarios[j][1:3]))
    return checked([scenarios[j] for j in order], count), [sources[j] for j in order]


def forecast(req: Request):
    rows = [f.model_dump() for f in req.filings]
    trace = prepare(rows)
    count = min(len(rows) - 1, trace["H"])
    scenarios, sources = generate(rows, count)
    guide = rows[-1]["guide"]
    empirical = [
        dict(date=b["date"], probability=1 / (len(rows) - 1),
             sales=guide * (b["sales"] / a["guide"]))
        for a, b in zip(rows, rows[1:])
    ]
    return dict(
        research_only=True,
        method="empirical_guidance_errors_v13",
        as_of=rows[-1]["date"],
        base_sales=rows[-1]["sales"],
        empirical=empirical,
        mean=sum(x["probability"] * x["sales"] for x in empirical),
        raw=scenarios,
        source_dates=sources,
        trace=trace,
    )
