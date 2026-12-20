"""One locked temporal replication. Always ask for the most recent available month first."""

from statistics import mean

from pydantic import Field, PositiveInt, model_validator

from research_app.schema import Schema
from research_app.tw_earnings import check_link

from .replay import archive, encode, prepare, read, strategies, trace
from .score import mark, quarterly, stats


class NineMonths(Schema):
    code: str
    year: int
    scale: int
    source: str
    monthly: list[PositiveInt] = Field(min_length=9, max_length=9)

    @model_validator(mode="after")
    def verify(self):
        check_link(self.source)
        return self


def latest(years, code, brief):
    stages = trace(years, code, brief, first=brief.query_dates[1])
    return {
        "extra": len(stages) == 3,
        "latest_auto": stages[-1]["lead"]["total_m"],
        "outside": bool(stages[1]["outside"]),
        "reason": stages[1]["stop"] or "gain",
    }


def compare(rows):
    n = len(rows)
    extra = sum(r["latest"]["extra"] for r in rows)
    conventional = stats(rows)
    policies = conventional["policies"]
    policies["latest_auto"]["reads"] = n + extra
    policies["latest_random_extra"] = {"reads": n + extra}
    for key, field, denominator in (("mape", "errors", n), ("hits", "hits", 1)):
        policies["latest_random_extra"][key] = round(
            sum(
                r[field]["second"] * (1 - extra / n) + r[field]["both"] * (extra / n)
                for r in rows
            )
            / denominator,
            4,
        )
    advantage = mean(
        (r["errors"]["second"] * (1 - extra / n) + r["errors"]["both"] * (extra / n))
        - r["errors"]["latest_auto"]
        for r in rows
    )
    return {
        "n": n,
        "latest_extra": extra,
        "gain_vs_random_pp": round(advantage, 4),
        "policies": policies,
    }


def evaluate():
    events, years = archive()
    rows = read("2026.json")
    if {row["code"] for row in rows} != set(events) or len(rows) != 4:
        raise ValueError("公司不完整。")
    for row in rows:
        if (
            len(row["monthly"]) != 9
            or row["year"] != 2026
            or row["scale"] != years[row["code"], 2025].scale
        ):
            raise ValueError("期間或單位不符。")
        years[row["code"], 2026] = NineMonths.model_validate(row)
    records = []
    scored = []
    for q in range(1, 4):
        for code in events:
            brief = prepare(years, code, f"2026Q{q}")
            old = strategies(years, code, brief)
            new = latest(years, code, brief)
            old["forecast_m"]["latest_auto"] = new["latest_auto"]
            truth = quarterly(old, years)
            records.append({**old, "latest": new, "actual_m": truth})
            scored.append({**mark(old, truth), "latest": new})
    return {"summary": compare(scored), "records": records}


if __name__ == "__main__":
    print(encode(evaluate()), end="")
