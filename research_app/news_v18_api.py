"""Stateless V18 research endpoint. No tools, outcome lookups or side effects."""

import json
from pydantic import Field, model_validator
from .news_gap import Closed
from .news_v16_api import Index, Name
from .news_v17_api import Reply, parse_replies
from .news_v18 import PROMPT, forecast as predict, anchor, project

PATH = "/api/hypogen/v18/scenarios"


class Request(Closed):
    sector: Name
    # Nine quarterly sales, cost and ending inventory observations on the same scale.
    quarters: list[tuple[Index, Index, Index]] = Field(min_length=9, max_length=9)
    replies: tuple[Reply, Reply] | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.quarters[-1][0] != 100:
            raise ValueError("normalize latest sales to 100")
        if any(
            not 0.001 <= c / y <= 2 or not 0.001 <= i / y <= 20
            for y, c, i in self.quarters
        ):
            raise ValueError("check units")
        if any(
            not 0.1 < b[0] / a[0] < 10 for a, b in zip(self.quarters, self.quarters[1:])
        ):
            raise ValueError("check sales scale")
        return self


def forecast(req: Request):
    rows = req.quarters
    h = []
    for j in range(4, 9):
        y, c, i = rows[j]
        a = y * rows[j - 3][0] / rows[j - 4][0]
        h.append([round(v, 5) for v in (y, a, a, c, i)])
    f = dict(sector=req.sector, field="庫存", history=h)
    prompt = (
        "匿名單題，禁工具。五季由舊到新，每列[營收,下季季節基準,相同基準,營業成本,期末庫存]，當季營收100。基準=本季營收×去年下季營收/去年本季營收，非公司財測。預測下季，最小化CRPS。只回三列JSON二維陣列，機率正整數合計100。"
        + PROMPT
        + "\n"
        + json.dumps(f, ensure_ascii=False)
    )
    out = dict(research_only=True, prompt=prompt, prior=project(anchor(f)))
    if req.replies is not None:
        out["forecast"] = predict(f, parse_replies(req.replies))
    return out
