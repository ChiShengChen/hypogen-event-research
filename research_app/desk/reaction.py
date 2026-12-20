"""Post-disclosure research only. No annual forecast, workspace or settlement inputs."""

from datetime import date, datetime, time, timedelta
from math import log
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import Response
from pydantic import AwareDatetime, Field, model_validator

from .. import analyst_numbers as fin
from .. import tw_earnings as tw
from ..schema import Schema

PATH = "/api/hypogen/v1/reaction"
VERSION = "hypogen.reaction.v1"
TAIPEI = ZoneInfo("Asia/Taipei")
Code = Annotated[str, Field(pattern=r"^[0-9]{4}$")]


class Prior(Schema):
    code: Code
    period: fin.Period
    eps_basis: fin.Basis
    eps: fin.Amount
    published: date
    source: tw.Url


class Close(Schema):
    date: date
    issuer: fin.Positive
    taiex: fin.Positive


def quarter_end(period):
    return fin.month_end(f"{period[:4]}-{3 * int(period[-1]):02d}")


class ReactionRequest(Schema):
    kind: Literal["hypogen.reaction.v1"]
    code: Code
    period: fin.Period
    eps_basis: fin.Basis
    eps: fin.Amount
    source: tw.Url
    published_at: AwareDatetime
    obtained_at: AwareDatetime
    as_of: AwareDatetime
    precision: Literal["time", "date"]
    prior: Prior
    market_source: tw.Url
    bars: list[Close] = Field(min_length=21, max_length=21)

    @model_validator(mode="after")
    def validate_clock(self):
        for link in (self.source, self.prior.source, self.market_source):
            tw.check_link(link)
        ts = self.published_at
        day = ts.date()
        if any(
            t.utcoffset() != timedelta(hours=8) or t.date() != day
            for t in (ts, self.obtained_at, self.as_of)
        ):
            raise ValueError("請提供同一台北交易日的 +08:00 時戳。")
        if not ts <= self.obtained_at <= self.as_of <= datetime.now(
            TAIPEI
        ) or ts.time() <= time(13, 30):
            raise ValueError("限盤後已取得的公告，請核對時間順序。")
        if self.precision == "date" and ts.time() != time(23, 59, 59):
            raise ValueError("只有日期的公告請設為當日 23:59:59。")
        prev = self.prior
        if (
            prev.code != self.code
            or prev.eps_basis != self.eps_basis
            or prev.period != str(int(self.period[:4]) - 1) + self.period[4:]
            or not quarter_end(prev.period) < prev.published < day
            or quarter_end(self.period) >= day
        ):
            raise ValueError("限同一公司及 EPS 口徑的去年同期已知財報。")
        dates = [b.date for b in self.bars]
        if (
            dates != sorted(set(dates))
            or dates[-1] != day
            or any(d.weekday() >= 5 for d in dates)
        ):
            raise ValueError("需按交易日排列的 21 筆同步收盤，末筆為公告當日。")
        return self


def forecast(x: ReactionRequest):
    first, last = x.bars[0], x.bars[-1]
    signal = 4 * (x.eps - x.prior.eps) / last.issuer
    runup = log((last.issuer / first.issuer) / (last.taiex / first.taiex))
    score = signal - 0.25 * runup
    return {
        "schema_id": VERSION,
        "core_version": "1.3",
        "published": False,
        "code": x.code,
        "period": x.period,
        "eps_basis": x.eps_basis,
        "as_of": x.as_of.isoformat(),
        "precision": x.precision,
        "status": "research" if x.precision == "time" else "sensitivity",
        "benchmark": "TAIEX",
        "sessions": 5,
        "eps_signal": signal,
        "relative_runup": runup,
        "score": score,
        "direction": None if score == 0 else (1 if score > 0 else -1),
    }


def endpoint(payload: ReactionRequest, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return forecast(payload)
