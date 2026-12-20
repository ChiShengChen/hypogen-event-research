"""Build dateless host tables and point-in-time model packets separately."""

import json
from datetime import date
from pathlib import Path

from research.hypogen2.analyst_numbers import replay as original
from research.hypogen2.tw_earnings import replay as monthly
from research_app import analyst_numbers as v1
from research_app import tw_earnings as tw

ROOT = Path(__file__).resolve().parent
NAMES = {
    "2330": "台積電",
    "2303": "聯電",
    "2408": "南亞科",
    "2454": "聯發科",
    "2409": "友達",
    "2337": "旺宏",
}
DEVELOPMENT = "2025Q3"


def read(filename):
    return json.loads((ROOT / filename).read_text(encoding="utf-8"))


def cohort(code, target):
    if code not in original.CODES:
        return "new_issuer"
    if target < "2024Q3":
        return "earlier_cycle"
    if target == DEVELOPMENT:
        return "development"
    return "later" if target > DEVELOPMENT else "earlier"


def targets():
    for code in NAMES:
        for i in range(-7 if code == "2408" else 0, 9):
            yield code, v1.quarter(12 * 2024 + 6, i)


class Panel:
    """Only the host holds all dates. Return a validated, truncated Packet to either model."""

    def __init__(self):
        self.statements = {}
        self.months = {}
        self.meta = {}
        inputs = original.read("inputs.json")
        following = original.read("outcomes.json")
        for code, rows in read("quarters.json").items():
            if code in inputs:
                if any(
                    inputs[code][k] != following[code][k]
                    for k in ("code", "unit", "eps_basis")
                ):
                    raise ValueError("incompatible statement basis")
                rows = rows + inputs[code]["quarters"] + following[code]["quarters"]
                self.meta[code] = {k: inputs[code][k] for k in ("eps_basis", "locator")}
            else:
                self.meta[code] = {
                    "eps_basis": "basic",
                    "locator": "公司季報綜合損益表，歸屬母公司與基本每股盈餘。",
                }
            for row in rows:
                key = (code, row["period"])
                if key in self.statements:
                    raise ValueError("duplicate statement")
                self.statements[key] = row
        for year in (
            monthly.read("monthly.json")
            + monthly.read("2026.json")
            + read("months.json")
        ):
            if year["scale"] not in (1000, 1000000) or len(year["monthly"]) != (
                9 if year["year"] == 2026 else 12
            ):
                raise ValueError("check scale and coverage")
            for j, amount in enumerate(year["monthly"]):
                key = (year["code"], 12 * year["year"] + j)
                if key in self.months or amount <= 0:
                    raise ValueError("duplicate or invalid monthly sales")
                self.months[key] = (amount * year["scale"] / 1_000_000, year["source"])

    def initial(self, code, target):
        if (code, target) not in set(targets()):
            raise KeyError((code, target))
        if cohort(code, target) == "development":
            return original.packet(code)
        first = 12 * int(target[:4]) + (int(target[-1]) - 1) * 3
        start = 2022 if code not in original.CODES else min(2021, (first - 24) // 12)
        history = {}
        sources = {}
        for i in range(start * 12, first):
            history[tw.ym(i)], sources[str(i // 12)] = self.months[code, i]
        rows = []
        for i in range(-8, 0):
            key = (code, v1.quarter(first, i))
            if key in self.statements:
                rows.append(v1.Statement.model_validate(self.statements[key]))
        snapshot = v1.month_end(tw.ym(first))
        # This clock is the month-end replay snapshot, not the statement release.
        event = tw.Event(
            code=code,
            issuer=NAMES[code],
            published=snapshot,
            source=self.months[code, first - 1][1],
            locator="回放首月月底，前一季三個月營收合計",
            news="回放快照，僅使用已公布的歷史月營收，不採用公司展望。",
            reported_previous_m=sum(list(history.values())[-3:]),
        )
        brief = tw.Brief(target=target, history=history, event=event)
        return v1.Packet(
            code=code,
            as_of=max(snapshot, rows[-1].published),
            unit="TWD_m",
            history_sources=sources,
            sales=tw.Request(brief=brief),
            quarters=rows,
            **self.meta[code],
        )

    def packet(self, code, target, budget):
        if budget not in (0, 1, 2):
            raise ValueError("budget must be 0, 1 or 2")
        p = self.initial(code, target)
        if not budget:
            return p
        b = p.sales.brief
        seen = []
        for j in range(budget):
            amount, source = self.months[code, b.first + j]
            seen.append(
                tw.Observation(
                    month=b.query_dates[j],
                    sales_m=amount,
                    source=source,
                    available=b.cutoff,
                )
            )
        return v1.Packet(
            **{
                **p.model_dump(),
                "as_of": b.cutoff,
                "market": None,
                "sales": tw.Request(brief=b, observations=seen),
            }
        )

    def actual(self, code, target, as_of):
        actual = v1.Statement.model_validate(self.statements[code, target])
        if actual.period != target or actual.published <= date.fromisoformat(as_of):
            raise ValueError("outcome not strictly after forecast")
        first = 12 * int(target[:4]) + (int(target[-1]) - 1) * 3
        total = sum(self.months[code, first + j][0] for j in range(3))
        if abs(total - actual.revenue_m) > max(5, total * 0.001):
            raise ValueError("outcome does not match summed monthly sales")
        return actual
