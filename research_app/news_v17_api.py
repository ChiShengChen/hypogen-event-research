"""Read-only Core and Desk endpoint for two independent accounting replies."""

import json
from datetime import date
from typing import Annotated, Literal
from pydantic import Field, model_validator

from .news_gap import Closed
from .news_v16_api import Index, Amount, Name
from .news_v17 import PROMPT, assemble, forecast as predict, reliability
from .news_v14 import mix

PATH = "/api/hypogen/v17/scenarios"


class Feedback(Closed):
    published: date
    key: Literal["shift-supported", "shift-weak", "stable-supported", "stable-weak"]
    a: float = Field(ge=-100000, le=100000)
    b: float = Field(ge=0, le=100000)


Reply = Annotated[str, Field(max_length=12000)]


class Request(Closed):
    as_of: date
    sector: Name
    field: Name
    history: list[tuple[Index, Index, Index, Index, Amount]] = Field(
        min_length=5, max_length=5
    )
    replies: tuple[Reply, Reply] | None = None
    masked_replies: tuple[Reply, Reply] | None = None
    records: list[Feedback] = Field(default_factory=list, max_length=2000)

    @model_validator(mode="after")
    def check(self):
        if self.history[-1][0] != 100 or any(
            low > high or not 0.001 <= cost / y < 2 or max(high / y, y / low) > 50
            for y, low, high, cost, metric in self.history
        ):
            raise ValueError("expected ordered guidance, consistent units and base 100")
        if any(r.published >= self.as_of for r in self.records):
            raise ValueError("future or same-day feedback")
        if self.masked_replies and not self.replies:
            raise ValueError("full responses required")
        return self


def parse_replies(replies):
    out = []
    for text in replies:
        try:
            out.append(json.loads(text))
        except (ValueError, RecursionError):
            out.append(None)
    return out


def forecast(req: Request):
    f = dict(sector=req.sector, field=req.field, history=req.history)
    task = (
        "匿名單題，只用提供的五季資料，禁工具。歷史每列依序為營收、下一季財測下限、上限、營業成本、輔助數值。當季營收=100，共同尺度，null 是未知。"
        "預測下一季，最小化CRPS。只回三列的JSON二維陣列，營收遞增，正整數百分點合計100。"
        + PROMPT
    )
    prompts = []
    for masked in (False, True):
        rows = [list(row) for row in req.history]
        if masked:
            rows[-1][-1] = None
        prompts.append(
            task
            + "\n"
            + json.dumps(
                dict(產業=req.sector, 輔助=req.field, 歷史=rows), ensure_ascii=False
            )
        )
    out = dict(
        research_only=True,
        prompt=prompts[0],
        masked_prompt=prompts[1],
        proxy=reliability(f),
    )
    if req.replies:
        x = predict(
            f,
            parse_replies(req.replies),
            req.as_of.isoformat(),
            [row.model_dump(mode="json") for row in req.records],
        )
        out["forecast"] = x
        if req.masked_replies:
            z = assemble(f, parse_replies(req.masked_replies))
            out["counterfactual"] = dict(
                invalid=[not d for d in z["draws"]],
                fixed_weight=mix(x["stat"], z["ai"], x["selection"]["weight"]),
            )
    return out
