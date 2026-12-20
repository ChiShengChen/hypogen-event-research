"""Dated cross-company hypotheses. Each path is a separate conditional scenario."""

from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .. import analyst_numbers as fin
from .. import tw_earnings as tw
from ..schema import Schema
from ..supply_signals import signals

Actor = Annotated[str, Field(pattern=r"^[A-Z0-9][A-Z0-9._-]{0,15}$")]
Pct = Annotated[float, Field(strict=True, ge=-100, le=100)]
QUESTION = {
    "orders": "客戶訂單是否轉成同產品出貨，還是由通路庫存吸收？",
    "capacity": "供應變化是否影響交付，還是安全庫存與替代料已補足？",
    "substitution": "另一家是否已取得同一客戶認證、可交付產能與轉單紀錄？",
}


class Receipt(Schema):
    published: date
    obtained: date
    source: tw.Url
    locator: fin.Locator

    @model_validator(mode="after")
    def dated(self):
        tw.check_link(self.source)
        if self.obtained < self.published:
            raise ValueError("資料取得日早於公告。")
        return self


class Shock(Receipt):
    actor: Actor
    event_day: date
    change_pct: Pct
    description: str = Field(min_length=2, max_length=400)


class Link(Receipt):
    origin: Actor
    destination: Actor
    product: str = Field(min_length=1, max_length=80)
    kind: Literal["orders", "capacity", "substitution"]
    lag_days: int = Field(ge=0, le=365, strict=True)
    exposure: float | None = Field(default=None, strict=True, ge=0, le=1)


class Chain(Schema):
    event: Shock
    links: list[Link] = Field(min_length=1, max_length=24)
    incremental_net_pct: Pct | None = None

    @model_validator(mode="after")
    def unique(self):
        seen = set()
        for edge in self.links:
            key = edge.origin, edge.destination, edge.kind, edge.product
            if edge.origin == edge.destination or key in seen:
                raise ValueError("重複或自我指向的傳導關係。")
            seen.add(key)
        return self


def paths(chain, code):
    """All simple one- and two-hop paths ending at the requested issuer."""
    start = chain.event.actor
    for a in chain.links:
        if a.origin != start:
            continue
        if a.destination == code:
            yield [a]
        else:
            for b in chain.links:
                if (
                    b.origin == a.destination
                    and b.destination == code
                    and code != start
                ):
                    yield [a, b]


def review(chain, packet, report):
    if not chain:
        return {"status": "no_event", "published": False, "paths": []}
    event = chain.event
    first = packet.sales.brief.first
    end = fin.month_end(tw.ym(first + 2))
    start = date.fromisoformat(tw.ym(first) + "-01")
    cases = []
    for route in paths(chain, packet.code):
        day = event.event_day
        shock = event.change_pct
        hops = []
        for edge in route:
            day += timedelta(days=edge.lag_days)
            if shock is not None:
                shock = (
                    None
                    if edge.exposure is None
                    else (
                        shock
                        * edge.exposure
                        * (-1 if edge.kind == "substitution" else 1)
                    )
                )
            hops.append(
                {
                    **edge.model_dump(mode="json"),
                    "arrival": day.isoformat(),
                    "change_pct": shock,
                    "check": QUESTION[edge.kind],
                }
            )
        status = (
            "outside_quarter"
            if not start <= day <= end
            else "unknown_exposure"
            if shock is None
            else "scenario"
        )
        revenue = report["v3"]["revenue_m"]
        delta = revenue * shock / 100 if status == "scenario" else None
        margin = chain.incremental_net_pct
        shares = report["shares_m"]
        eps = (
            delta * margin / (100 * shares)
            if delta is not None and margin is not None and shares
            else None
        )
        cases.append(
            {
                "actors": [event.actor] + [e.destination for e in route],
                "status": status,
                "arrival": day.isoformat(),
                "hops": hops,
                "revenue_delta_m": delta,
                "eps_delta": eps,
                "revenue_midpoint_m": None if delta is None else revenue + delta / 2,
                "favors_shock": "above"
                if delta and delta > 0
                else "below"
                if delta
                else None,
            }
        )
    return {
        "status": "research" if cases else "no_path",
        "published": False,
        "event": event.model_dump(mode="json"),
        "signals": signals(event.description),
        "incremental_net_pct": chain.incremental_net_pct,
        "paths": cases,
        "period": report["period"],
    }


class Consensus(Receipt):
    code: str = Field(pattern=r"^[0-9]{4}$")
    fiscal_year: int = Field(strict=True, ge=2000, le=2099)
    eps: fin.Amount
    basis: fin.Basis
    analysts: int = Field(strict=True, ge=3, le=1000)


class MarketSnapshot(Receipt):
    """Listed equity statistics through the month-end session."""

    month: fin.Month
    breadth: float = Field(strict=True, ge=0, le=1)
    prior_breadth: float = Field(strict=True, ge=0, le=1)
    turbulence: float = Field(strict=True, ge=0, le=1000)
    n: int = Field(strict=True, ge=600, le=100000)

    @model_validator(mode="after")
    def check_month(self):
        end = fin.month_end(self.month)
        if (
            self.published.weekday() >= 5
            or not 0 <= (end - self.published).days <= 10
            or self.obtained > end
        ):
            raise ValueError("請使用當月最後交易日的收盤快照，且月底前已取得。")
        return self


class Options(Schema):
    stopping: Literal["v12", "v13"] = "v12"
    chain: Chain | None = None
    consensus: Consensus | None = None
    market: MarketSnapshot | None = Field(default=None, exclude_if=lambda x: x is None)

    def receipts(self):
        if self.chain:
            yield "event_shock", self.chain.event
            for i, link in enumerate(self.chain.links):
                yield f"link/{i}", link
        if self.consensus:
            yield "consensus", self.consensus
        if self.market:
            yield "market_breadth", self.market

    def validate_for(self, packet):
        if any(item.obtained > packet.as_of for _, item in self.receipts()):
            raise ValueError("研究來源晚於截止日。")
        if self.chain:
            event = self.chain.event
            if event.actor == packet.code or event.event_day > packet.as_of:
                raise ValueError("須提供截止日前已發生的外部公司事件。")
        if self.market and fin.month_end(self.market.month) != packet.as_of:
            raise ValueError("市場快照月份須與月底研究基準日一致。")
        q = self.consensus
        if q and (
            (q.code, q.fiscal_year, q.basis)
            != (packet.code, packet.as_of.year, packet.eps_basis)
            or q.obtained >= packet.as_of
            or not 1 <= (packet.as_of - q.published).days <= 60
        ):
            raise ValueError(
                "共識須為同公司、同年度、同口徑，且在截止日前 60 天內發布並事先取得。"
            )
