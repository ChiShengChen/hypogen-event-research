"""Analyst endpoint for processing a supplied raw CLI response."""
import json
from typing import Annotated

from pydantic import Field, model_validator

from fastapi import HTTPException

from .news_v14_audit import arithmetic
from .news_gap import Closed
from .news_v14 import hybrid

PATH = "/api/hypogen/v14/scenarios"
Index = Annotated[float, Field(gt=0, le=10000, strict=True)]


class Request(Closed):
    history: list[tuple[Index, Index, Index]] = Field(min_length=5, max_length=5)
    reply: str = Field(max_length=12000)

    @model_validator(mode="after")
    def check(self):
        if self.history[-1][0] != 100 or any(lo > hi for _, lo, hi in self.history):
            raise ValueError("base or guidance range")
        return self


def forecast(req: Request):
    try:
        result = hybrid(req.history, req.reply)
    except RecursionError as exc:
        raise HTTPException(422, "response nesting") from exc
    if "error" not in result:
        result["arithmetic"] = arithmetic(req.history, json.loads(req.reply))
    return dict(research_only=True, **result)
