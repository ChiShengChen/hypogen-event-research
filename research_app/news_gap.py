"""Point-in-time research on reported changes in annual EPS consensus."""
import re
import math
from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

PATH = "/api/hypogen/v1/news-gap"
TW = timezone(timedelta(hours=8))


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Close(Closed):
    day: date
    issuer: float = Field(ge=0.000001, le=1e8)
    taiex: float = Field(ge=0.000001, le=1e8)


class News(Closed):
    code: str = Field(pattern=r"^[0-9]{4}$")
    fy: int = Field(ge=2000, le=2100)
    prior: float = Field(ge=0.000001, le=1e5)
    eps: float = Field(ge=0.000001, le=1e5)
    n: int = Field(ge=3, le=1000)
    source: str = Field(pattern=r"^https://news\.cnyes\.com/news/(id|print)/[0-9]{5,12}(\?embed=1)?$")
    published: AwareDatetime
    received: AwareDatetime
    as_of: AwareDatetime
    closes: list[Close] = Field(min_length=7, max_length=7)

    @model_validator(mode="after")
    def validate_window(self):
        days = [b.day for b in self.closes]
        pub, seen, cutoff = [t.astimezone(TW) for t in (self.published, self.received, self.as_of)]
        if not (pub <= seen <= cutoff and pub.year == self.fy):
            raise ValueError("Check annual period or availability")
        if days != sorted(set(days)) or any(d.weekday() > 4 for d in days):
            raise ValueError("Expected distinct ascending sessions")
        if not (datetime.combine(days[-2], time(13,30), TW) < pub
                and days[-1] > seen.date() and days[-1] == cutoff.date()
                and cutoff.time() >= time(13,30)):
            raise ValueError("Price window crosses the information boundary")
        return self


def parse_article(text):
    """Parse a single FactSet paragraph. Never infer the publication time from EPS years."""
    compact = re.sub(r"\s+", "", text[:12001]).replace(",", "")
    matches = re.findall(
        r"共([0-9]+)位分析師[^。]{0,80}?([0-9]{4})-TW[^。]{0,40}?([0-9]{4})年EPS預估[：:]"
        r"中位數由([0-9.]+)元(上修|下修|調升|調降|調高|調低)至([0-9.]+)元", compact)
    if len(text) > 12000 or len(matches) != 1:
        raise ValueError("請貼一段含股號、年度、人數及中位數前後值的 FactSet 調查")
    (n, code, fy, old, verb, new), = matches
    if (float(new)-float(old)) * (1 if verb in ("上修","調升","調高") else -1) <= 0:
        raise ValueError("修正方向矛盾")
    return dict(code=code, fy=int(fy), n=int(n), prior=float(old), eps=float(new))


def analyze(item: News):
    start, pre, close = item.closes[0], item.closes[-2], item.closes[-1]

    def relative(a, b):
        return math.log(b.issuer/a.issuer) - math.log(b.taiex/a.taiex)

    revision = math.log(item.eps/item.prior)
    runup, reaction = relative(start, pre), relative(pre, close)
    gap = revision - runup - reaction
    side = 0
    reason = "修正幅度低於 35 bp，或股價已反映修正"
    if abs(revision) >= .0035 and abs(gap) >= .0035 and gap*revision > 0:
        side = 1 if gap > 0 else -1
        reason = "共識上修且相對價格落後" if side > 0 else "共識下修且相對價格尚未跌足"
    direction = {1:"跑贏", -1:"落後", 0:"觀望"}[side]
    return dict(schema_id="hypogen.news_gap.v1", code=item.code, fy=item.fy,
                source=item.source, as_of=item.as_of.isoformat(), sessions=5,
                revision=revision, runup=runup, reaction=reaction, gap=gap,
                implied_eps=item.prior*math.exp(runup+reaction),
                direction=side, reason=reason,
                hypothesis=(f"若相對本益比不變且預期差收斂，次日起五日可能{direction}加權指數。"
                            if side else "訊號不足，等待新調查。"),
                alternative="相對本益比改變、其他消息或分析師追價也能解釋差距。",
                falsifier=("下一開盤至第五日收盤的相對報酬未呈預測方向即未命中。"
                           if side else "下一次共識修正後重算。"),
                published=False)


def endpoint(payload: News, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return analyze(payload)
    except ArithmeticError as exc:
        raise HTTPException(422, "Invalid numeric range") from exc


DIAGNOSTIC_PATH = "/api/hypogen/v2/news-gap"


def diagnose(item: News):
    """Separate EPS changes from revaluation. Never read outcomes here."""
    base = analyze(item)
    revision, reaction = base["revision"], base["reaction"]
    sign = lambda x: (x > 0) - (x < 0)
    agreement = sign(revision) * sign(reaction)
    label = {1: "同向", -1: "反向", 0: "無方向"}[agreement]
    # Change in relative P/E that would explain the entire full-window gap.
    revaluation = math.expm1(-base["gap"])
    event_gap = revision - reaction
    stable = sign(event_gap) == sign(base["gap"]) != 0
    if agreement < 0:
        question = "核對調查涵蓋日期、同日其他公告及同業走勢，辨別分析師追價與估值重估。"
    elif agreement > 0:
        question = "查核最新訂單或毛利指引，判斷同向走勢能否由獲利變動支持。"
    else:
        question = "確認前後中位數與報價是否有足夠精度。"
    if not stable:
        question += "移除事前五日走勢會改變差距方向，需先確認前值日期。"
    return dict(schema_id="hypogen.news_gap.v2", baseline=base,
                agreement=agreement, label=label, reaction_direction=sign(reaction),
                event_gap=event_gap, stable_sign=stable, relative_pe_change=revaluation,
                question=question, research_only=True)


def diagnostic_endpoint(payload: News, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return diagnose(payload)
