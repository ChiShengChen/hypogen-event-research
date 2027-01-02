"""V16 analyst interface, with optional product-level reconciliation."""

from datetime import date
from statistics import mean
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .news_gap import Closed
from .news_v14 import midpoint, mix
from .news_v16 import forecast as predict, menu, retrieve, condition

PATH = "/api/hypogen/v16/scenarios"
Amount = Annotated[float, Field(ge=0, le=1e9, strict=True)]
Index = Annotated[float, Field(gt=0.00001, le=10000, strict=True)]
Rate = Annotated[float, Field(ge=0, le=1, strict=True)]
Name = Annotated[str, Field(min_length=1, max_length=48)]
Gain = Annotated[float, Field(ge=-10000, le=10000, strict=True)]


class Record(Closed):
    published: date
    key: Literal["stable-similar", "stable-distant", "shift-similar", "shift-distant"]
    gains: tuple[Literal[0], Gain, Gain]


class Product(Closed):
    name: Name
    units: Amount
    unit_price: Amount
    unit_cost: Amount
    delivered: Rate
    recognized: Rate
    discount: Rate = 0
    evidence: Annotated[str, Field(min_length=1, max_length=300)]

    def bridge(self):
        volume = self.units * self.delivered * self.recognized
        sales = volume * self.unit_price * (1 - self.discount)
        cost = volume * self.unit_cost
        return dict(
            name=self.name,
            evidence=self.evidence,
            recognized_units=volume,
            sales=sales,
            cost=cost,
            gross=sales - cost,
        )


Choice = tuple[
    Annotated[int, Field(strict=True, gt=0, lt=100)],
    Annotated[int, Field(strict=True, ge=1, le=8)],
    Annotated[str, Field(min_length=1, max_length=2000)],
]


class Request(Closed):
    as_of: date
    sector: Name
    field: Name
    history: list[tuple[Index, Index, Index, Index, Amount]] = Field(
        min_length=5, max_length=5
    )
    reply: list[Choice] | None = Field(default=None, min_length=3, max_length=3)
    counterfactual: list[Choice] | None = Field(
        default=None, min_length=3, max_length=3
    )
    records: list[Record] = Field(default_factory=list, max_length=2000)
    products: list[Product] = Field(default_factory=list, max_length=60)
    evidence_pool: dict[Name, tuple[Amount, Amount, Amount, Amount, Amount]] = Field(
        default_factory=dict, max_length=24
    )

    @model_validator(mode="after")
    def check(self):
        if self.history[-1][0] != 100 or any(
            lo > hi or c >= y or c / y < 0.001 for y, lo, hi, c, x in self.history
        ):
            raise ValueError(
                "expected base 100, positive gross margin and ordered guidance"
            )
        if any(r.published >= self.as_of for r in self.records):
            raise ValueError("unsettled record")
        if self.counterfactual and not self.reply:
            raise ValueError("full reply required")
        if len(set(p.name for p in self.products)) != len(self.products):
            raise ValueError("duplicate product")
        if any(max(row[2] / row[0], row[0] / row[1]) > 50 for row in self.history):
            raise ValueError("check common units")
        if any(
            self.history[i + 1][3]
            * midpoint(self.history[-1])
            / midpoint(self.history[i])
            >= 1e6
            for i in range(4)
        ):
            raise ValueError("unsupported cost scale")
        return self


def rank_fields(h, pool):
    """Analyst-only retrieval ranking, using four settled pairs and no current metric."""
    errors = [100 * (b[0] / midpoint(a) - 1) for a, b in zip(h, h[1:])]
    ranking = []
    for k, values in pool.items():
        levels = [values[i] / h[i][0] for i in range(4)]
        # Two expanding validation origins with at least two older observations.
        gains = []
        for j in (2, 3):
            nearest = min(range(j), key=lambda i: abs(levels[i] - levels[j]))
            gains.append(
                abs(mean(errors[:j]) - errors[j]) - abs(errors[nearest] - errors[j])
            )
        ranking.append(dict(field=k, gain=mean(gains), validation_n=2))
    return sorted(ranking, key=lambda r: (-r["gain"], r["field"]))


def forecast(req: Request):
    f = dict(history=req.history, sector=req.sector, field=req.field)
    records = [r.model_dump(mode="json") for r in req.records]
    cutoff = req.as_of.isoformat()
    choices = menu(f)
    out = dict(
        research_only=True,
        as_of=cutoff,
        regime_key=condition(f),
        comparable=retrieve(f),
        options=[dict(id=i, **r) for i, r in enumerate(choices, 1)],
        field_ranking=rank_fields(req.history, req.evidence_pool),
    )
    if out["field_ranking"] and out["field_ranking"][0]["gain"] > 0:
        field = out["field_ranking"][0]["field"]
        other = [
            [*row[:4], value]
            for row, value in zip(req.history, req.evidence_pool[field])
        ]
        out["retrieved"] = dict(
            field=field, latest=other[-1][4], comparable=retrieve(dict(history=other))
        )
    if req.products:
        parts = [p.bridge() for p in req.products]
        totals = {k: sum(part[k] for part in parts) for k in ("sales", "cost", "gross")}
        out["products"] = dict(
            parts=parts,
            totals=totals,
            margin=totals["gross"] / totals["sales"] if totals["sales"] else None,
        )
    if req.reply is not None:
        base = predict(f, [list(r) for r in req.reply], cutoff, records)
        out["forecast"] = base
        if req.counterfactual:
            alt = predict(f, [list(r) for r in req.counterfactual], cutoff, records)
            masked = mix(base["stat"], alt["ai"], base["selection"]["weight"])

            def expected(d):
                return sum(p * x for p, x in d)

            out["counterfactual"] = dict(
                masked=masked,
                invalid=alt["invalid"],
                full_minus_masked=expected(base["final"]) - expected(masked),
            )
    return out
