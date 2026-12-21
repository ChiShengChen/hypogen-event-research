"""Stateless single-case V19 research interface."""

import json
from pydantic import Field, model_validator
from .news_gap import Closed
from .news_v16_api import Index, Name
from .news_v17_api import Reply, parse_replies
from .news_v19 import PROMPT, forecast as predict

PATH = "/api/hypogen/v19/scenarios"


class Request(Closed):
    sector: Name
    history: list[tuple[Index, Index, Index, Index]] = Field(min_length=5, max_length=5)
    replies: list[Reply] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def validate_history(self):
        if self.history[-1][0] != 100 or any(
            not (0.001 < c / y < 2 and 0.0001 < i / y < 100 and 0.05 < g / y < 20)
            for y, g, c, i in self.history
        ):
            raise ValueError("inconsistent units")
        return self


def forecast(req: Request):
    f = dict(
        sector=req.sector,
        field="庫存",
        history=[[y, g, g, c, i] for y, g, c, i in req.history],
    )
    task = (
        "匿名單題，禁工具，五季由舊至新，依序是營收、下季季節基準、成本、期末庫存。當季營收100。只回三列JSON二維陣列，營收嚴格遞增，正整數機率百分點合計100。"
        + PROMPT
    )
    result = predict(f, parse_replies(req.replies))
    return dict(
        research_only=True,
        prompt=task
        + "\n"
        + json.dumps(dict(產業=req.sector, 歷史=req.history), ensure_ascii=False),
        forecast=result,
    )
