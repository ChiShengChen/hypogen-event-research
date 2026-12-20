"""Archive adapter. Only the host can access the original year tables."""

import json
from pathlib import Path
from typing import Literal

from pydantic import Field, PositiveInt, model_validator

from research_app.schema import Schema
from research_app.tw_earnings import (
    Brief,
    Event,
    Observation,
    Request,
    analogs,
    best,
    check_link,
    forecast,
    update,
    ym,
)

ROOT = Path(__file__).resolve().parent
TARGET = "2025Q3"


class Year(Schema):
    code: str
    year: int
    scale: Literal[1000, 1000000]
    source: str
    monthly: list[PositiveInt] = Field(min_length=12, max_length=12)
    annual: PositiveInt

    @model_validator(mode="after")
    def validate_total(self):
        check_link(self.source)
        if abs(sum(self.monthly) - self.annual) > (1 if self.scale == 1000000 else 0):
            raise ValueError("全年合計不符")
        return self


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def encode(data):
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def archive():
    events = [Event.model_validate(r) for r in read("events.json")]
    years = [Year.model_validate(r) for r in read("monthly.json")]
    items = {(r.code, r.year): r for r in years}
    companies = {e.code: e for e in events}
    if (
        len(items) != len(years)
        or len(companies) != len(events)
        or len(companies) != 4
        or set(items) != {(c, y) for c in companies for y in range(2021, 2026)}
    ):
        raise ValueError("公司或期間缺漏、重複。")
    return companies, items


def amount(years, code, index):
    r = years[code, index // 12]
    return r.monthly[index % 12] * r.scale / 1_000_000


def prepare(years, code, target, event=None):
    if event and event.code != code:
        raise ValueError("公司不符。")
    first = 12 * int(target[:4]) + 3 * (int(target[-1]) - 1)
    history = {ym(i): amount(years, code, i) for i in range(2021 * 12, first)}
    return Brief(target=target, history=history, event=event)


def reveal(years, code, brief, month):
    # The query interface contains neither cumulative fields nor the unrequested months.
    i = brief.first + brief.query_dates.index(month)
    return Observation(
        month=month,
        sales_m=amount(years, code, i),
        source=years[code, i // 12].source,
        available=brief.cutoff,
    )


def trace(years, code, brief, limit=2, first=None):
    observations = []
    stages = []
    while True:
        current = forecast(Request(brief=brief, observations=observations))
        stages.append(current)
        query = first if not observations and first else current["next_month"]
        if not query or len(observations) >= limit:
            return stages
        observations.append(reveal(years, code, brief, query))


def strategies(years, code, brief):
    """Each policy gets a fresh information set. Never call the scorer from here."""
    stages = trace(years, code, brief)
    initial, one = stages[:2]
    choice = brief.query_dates.index(initial["next_month"])
    picked = one["observations"][0]["sales_m"]
    prior = analogs(brief)
    narrow = best(update(prior, {choice: picked}, expand=False)[0])
    other = trace(years, code, brief, 1, brief.query_dates[1 - choice])[1]
    fixed = [one, other] if choice == 0 else [other, one]
    both = forecast(
        Request(brief=brief, observations=[s["observations"][0] for s in fixed])
    )
    forecasts = {
        "flat": initial["previous_m"],
        "zero": initial["lead"]["total_m"],
        "first": fixed[0]["lead"]["total_m"],
        "second": fixed[1]["lead"]["total_m"],
        "active": one["lead"]["total_m"],
        "no_expand": round(narrow.total, 3),
        "run_rate": round(picked * 3, 3),
        "auto": stages[-1]["lead"]["total_m"],
        "both": both["lead"]["total_m"],
    }
    return {
        "code": code,
        "target": brief.target,
        "base_m": initial["previous_m"],
        "month": initial["next_month"],
        "read_m": picked,
        "gains_m": initial["gains_m"],
        "extra": len(stages) == 3,
        "outside": bool(one["outside"]),
        "reranked": one["lead"]["reference"] != initial["lead"]["reference"],
        "previous_lead": initial["lead"]["reference"],
        "new_lead": one["lead"]["reference"],
        "forecast_m": forecasts,
    }


def freeze(events, years):
    cases = []
    for code, event in events.items():
        original = prepare(years, code, TARGET, event)
        case = strategies(years, code, original)
        stages = trace(years, code, original)
        case["reports"] = stages
        cases.append(case)
    panel = [
        strategies(years, code, prepare(years, code, f"{y}Q{q}"))
        for y in range(2023, 2026)
        for q in range(1, 5)
        for code in events
    ]
    return {"cases": cases, "panel": panel}


if __name__ == "__main__":
    print(encode(freeze(*archive())), end="")
