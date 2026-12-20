"""Commercial pilot forecaster. Pure functions, no IO, peer identities or outcome lookup."""

from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from math import ceil, exp, log
from statistics import mean, median
from typing import Literal

from pydantic import Field, model_validator

from . import analyst_numbers as v1
from . import analyst_v2 as v2
from . import tw_earnings as tw
from .schema import Schema

VERSION = "3.0-pilot.1"
FIELDS = (
    "volume_ratio",
    "price_ratio",
    "unit_cost_ratio",
    "gross_pct",
    "below_delta_m",
)


class Evidence(Schema):
    code: str = Field(pattern=r"^[0-9]{4}$")
    period: v1.Period
    field: Literal[
        "volume_ratio", "price_ratio", "unit_cost_ratio", "gross_pct", "below_delta_m"
    ]
    value: v1.Amount
    source: tw.Url
    locator: v1.Locator
    published: date
    obtained: date

    @model_validator(mode="after")
    def usable(self):
        tw.check_link(self.source)
        if self.published > self.obtained:
            raise ValueError("取得時間早於發布時間。")
        if self.field.endswith("_ratio") and not 0.001 <= self.value <= 1000:
            raise ValueError("請填相對上季的正倍數。")
        if self.field == "gross_pct" and not -100 <= self.value <= 100:
            raise ValueError("毛利率請填百分點。")
        return self


class Input(Schema):
    packet: v1.Packet
    sector: str = Field(min_length=1, max_length=40)
    evidence: list[Evidence] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def check_cutoff(self):
        p = self.packet
        if p.market is not None:
            raise ValueError("本服務只接受營運資料，請移除 market。")
        seen = set()
        for e in self.evidence:
            if (e.code, e.period) != (
                p.code,
                p.sales.brief.target,
            ) or e.obtained > p.as_of:
                raise ValueError("補充證據的公司、期間或截止日不符。")
            if e.field in seen:
                raise ValueError("同一欄位有多個值，請先核實來源。")
            seen.add(e.field)
        return self


@dataclass(frozen=True)
class Feedback:
    code: str
    sector: str
    target: str
    available: date
    budget: int
    incremental_better: bool
    error_rate: float | None


@dataclass(frozen=True)
class OperatingRow:
    revenue_m: float
    gross_m: float
    operating_m: float
    eps: float


def regime(past, readings):
    """Single recent change vs stable year-on-year dynamics in monthly sales."""
    values = list(past) + list(readings)
    yoy = [log(a / b) for a, b in zip(values[12:], values)][-18:]
    if len(yoy) < 8:
        return {"status": "insufficient", "change_weight": None, "months": 0}
    # A robust noise floor and a broad prior over a common level shift.
    scale = max(0.05, 1.4826 * median(abs(x - median(yoy)) for x in yoy))
    odds = []
    for n in range(2, min(6, len(yoy) - 4) + 1):
        gap = mean(yoy[-n:]) - mean(yoy[:-n])
        var = scale**2 * (1 / n + 1 / (len(yoy) - n))
        ratio = (2 * scale) ** 2 / var
        log_bf = 0.5 * (gap**2 / var * ratio / (1 + ratio) - log(1 + ratio))
        odds.append((exp(min(60, log_bf)), n, gap))
    _, n, gap = max(odds)
    # 1:4 prior odds of one change, uniformly spread over candidate breakpoints.
    weight = mean(x[0] for x in odds) / (4 + mean(x[0] for x in odds))
    status = ("acceleration" if gap > 0 else "slowdown") if weight >= 0.5 else "steady"
    return {"status": status, "change_weight": weight, "months": n, "log_gap": gap}


def screen(rows, sales, reg, extra_eps=0.0):
    """A classification-only head. It also works without a usable share count."""
    last = rows[-1]
    anchor = last.revenue_m
    y = log(sales / anchor)
    costs = [r.revenue_m - r.gross_m for r in rows]
    changes = [log(b / a) for a, b in pairwise(costs) if min(a, b) > 0]
    cap = max(0.025, median(abs(v) for v in changes)) if changes else 0.025
    # Robust through-origin response from changes in operating profit to EPS.
    slopes = [
        (b.eps - a.eps) / (b.operating_m - a.operating_m)
        for a, b in pairwise(rows)
        if abs(b.operating_m - a.operating_m) >= 0.01 * anchor
        and (b.eps - a.eps) * (b.operating_m - a.operating_m) > 0
    ]
    if not slopes or min(costs) <= 0:
        return {"call": None, "reason": "insufficient_operating_history", "votes": []}
    # Variable and sticky cost cases. Center on an equal combination unless
    # seasonally adjusted sales have changed or cost shares are very stable.
    scale = median(slopes)
    expense = median([r.gross_m - r.operating_m for r in rows[-3:]])
    noise = median(abs(r.gross_m / r.revenue_m - last.gross_m / anchor) for r in rows)
    stickiness = min(1.0, noise / 0.05 + (reg["change_weight"] or 0) / 2)
    bounded = min(cap, max(-cap, 0.5 * y))
    votes = []
    for mix in (0, stickiness, 1):
        op = sales - costs[-1] * exp(mix * bounded + (1 - mix) * y) - expense
        votes.append(last.eps + scale * (op - last.operating_m) + extra_eps)
    center = median(votes)
    return {
        "call": v2.transition(last.eps, center),
        "votes": votes,
        "sign": tw.sign(round(center, 2)),
        "disagreement": len({tw.sign(round(x, 2)) for x in votes}) > 1,
        "slope_n": len(slopes),
        "reason": "operating_change",
    }


def _feedback(p, sector, observed):
    # Only one observation per issuer/quarter and evidence budget. No automatic
    # preference for the most favorable revision or a different forecast horizon.
    visible = {}
    for item in observed:
        if (
            item.target >= p.sales.brief.target
            or item.available > p.as_of
            or item.budget != len(p.sales.observations)
        ):
            continue
        key = (item.code, item.target)
        if key in visible:
            raise ValueError("重複的校準樣本。")
        visible[key] = item
    return list(visible.values())


def _pooling(items, code, sector):
    # Empirical Bayes partial pooling of past wins vs last-reported GM.
    global_rate = (2 + sum(i.incremental_better for i in items)) / (4 + len(items))
    peers = [i for i in items if i.sector == sector and i.code != code]
    sector_rate = (4 * global_rate + sum(i.incremental_better for i in peers)) / (
        4 + len(peers)
    )
    own = [i for i in items if i.code == code]
    rate = (4 * sector_rate + sum(i.incremental_better for i in own)) / (4 + len(own))
    return {
        "incremental_weight": rate,
        "global_n": len(items),
        "peer_n": len(peers),
        "issuer_n": len(own),
    }


def _interval(items, row, shares, sector):
    if not shares:
        return {"status": "no_shares", "n": 0}
    scores = [x.error_rate for x in items if x.error_rate is not None]
    peers = [
        x.error_rate for x in items if x.error_rate is not None and x.sector == sector
    ]
    use_peers = len(peers) >= 20
    if use_peers:
        scores = peers
    n = len(scores)
    rank = ceil(0.9 * (n + 1))
    if rank > n:
        return {"status": "cold_start", "n": n}
    radius = sorted(scores)[rank - 1] * row["revenue_m"] / shares
    return {
        "status": "empirical",
        "n": n,
        "pool": "sector" if use_peers else "all",
        "target": 0.9,
        "lower": row["eps"] - radius,
        "upper": row["eps"] + radius,
    }


def _reconcile(last, base, extras, has_guide):
    """Resolve log quantity with independent evidence or retain the conditional split."""
    old_cost = last.revenue_m - last.gross_m
    sales = base["revenue_m"]
    relative = sales / last.revenue_m
    gm = extras.get("gross_pct", base["gross_pct"])
    if has_guide and "gross_pct" in extras:
        raise ValueError("毛利指引已存在，請先整合重複的假設。")
    volume = extras.get("volume_ratio")
    if "price_ratio" in extras:
        implied = relative / extras["price_ratio"]
        if volume is not None and abs(volume / implied - 1) > 0.005:
            raise ValueError("量乘價與預估營收不符，須釐清匯率、產品組合與口徑。")
        if volume is None:
            volume = implied
    unit = extras.get("unit_cost_ratio")
    if unit is not None and old_cost <= 0:
        raise ValueError("前期成本不足，無法採用單位成本。")
    if unit is not None and volume is not None:
        implied = 100 * (1 - old_cost * volume * unit / sales)
        if (has_guide or "gross_pct" in extras) and abs(implied - gm) > 0.5:
            raise ValueError("單位成本與毛利率口徑矛盾。")
        if not has_guide and "gross_pct" not in extras:
            gm = implied
    return gm, volume


def _drivers(rows, row, extras, volume):
    unconstrained = v2._split(rows, row, "")
    last = rows[-1]
    before = last.revenue_m - last.gross_m
    after = row["revenue_m"] - row["gross_m"]
    if volume is None and "unit_cost_ratio" in extras and before > 0 and after > 0:
        volume = after / before / extras["unit_cost_ratio"]
    if volume is None:
        return {
            "status": "unresolved",
            "lead": unconstrained["lead"],
            "alternatives": unconstrained["paths"][1:],
            "question": unconstrained.get("question"),
        }
    if before <= 0 or after <= 0:
        raise ValueError("沒有正的銷貨成本可驗證量價。")
    lead = {
        "volume_ratio": volume,
        "price_ratio": row["revenue_m"] / last.revenue_m / volume,
        "cost_ratio": after / before / volume,
    }
    return {
        "status": "conditional_on_evidence",
        "lead": lead,
        "alternatives": [],
        "question": "確認獨立營運資料與合併報表涵蓋相同產品及期間。",
    }


def forecast(request: Input, observed=()):
    """No ticker rules, hard-coded outcomes or automatic publication."""
    p = request.packet
    previous = p.quarters[-1]
    rows = p.quarters[-8:]
    last_gm = 100 * previous.gross_m / previous.revenue_m
    v2_report = v2.forecast(p)
    ref = v2_report["v2"]
    sales = ref["revenue_m"]
    shares = v2_report["shares_m"]
    by_month = {o.month: o.sales_m for o in p.sales.observations}
    current = []
    for month in p.sales.brief.query_dates:
        if month not in by_month:
            break
        current.append(by_month[month])
    reg = regime(p.sales.brief.past, current)
    history = _feedback(p, request.sector, observed)
    weights = _pooling(history, p.code, request.sector)
    # Avoid erasing large operating leverage in a sudden sales change.
    shock = min(1.0, abs(log(sales / previous.revenue_m)) / 0.3)
    w = weights["incremental_weight"]
    weight = 1 if p.guide else w + (1 - w) * shock
    gm = last_gm + weight * (ref["gross_pct"] - last_gm)
    extras = {e.field: e.value for e in request.evidence}
    gm, volume = _reconcile(
        previous, {**ref, "gross_pct": gm}, extras, p.guide is not None
    )
    extra = extras.get("below_delta_m", 0)
    row = v1.income(
        ref["period"],
        sales,
        (gm, ref["cost_pct"], ref["below_pct"] + 100 * extra / sales),
        shares,
    )
    drivers = _drivers(rows, row, extras, volume)
    point = v2._turn(rows, row, shares)
    classifier = screen(rows, sales, reg, extra / shares if shares else 0)
    interval = _interval(history, row, shares, request.sector)
    triggers = []
    if shares is None:
        triggers.append("no_shares")
    if point["sensitive"]:
        triggers.append("break_even")
    if interval["status"] != "empirical":
        triggers.append("no_calibration")
    elif interval["lower"] <= 0 <= interval["upper"]:
        triggers.append("interval_crosses_zero")
    if (
        classifier["call"] is None
        or point["crossing"] != classifier["call"]
        or classifier.get("disagreement")
    ):
        triggers.append("turn_disagreement")
    if reg["status"] not in ("steady", "insufficient"):
        triggers.append("regime_change")
    tasks = []
    if not shares:
        tasks.append(
            {"field": "shares_m", "check": "補入已發布且與 EPS 口徑一致的股數。"}
        )
    if any(
        t in triggers
        for t in ("break_even", "interval_crosses_zero", "turn_disagreement")
    ):
        if not p.guide and "gross_pct" not in extras:
            tasks.append({"field": "gross_pct", "check": point["question"]})
        if "below_delta_m" not in extras:
            tasks.append(
                {
                    "field": "below_delta_m",
                    "check": "核對處分、稅與匯兌相對基準的稅後增減，避免重複認列。",
                }
            )
    if drivers["status"] == "unresolved":
        tasks.append(
            {
                "field": "volume_ratio",
                "check": drivers["question"] or "查找獨立、同口徑的出貨資料。",
            }
        )
    if (
        drivers["status"] == "conditional_on_evidence"
        and "unit_cost_ratio" not in extras
    ):
        tasks.append(
            {"field": "unit_cost_ratio", "check": "查核同一產品單位成本及稼動率。"}
        )
    return {
        "model": VERSION,
        "code": p.code,
        "issuer": p.sales.brief.event.issuer,
        "as_of": p.as_of.isoformat(),
        "sector": request.sector,
        "period": row["period"],
        "eps_basis": p.eps_basis,
        "budget": len(p.sales.observations),
        "previous": previous.model_dump(mode="json"),
        "v2": ref,
        "v3": row,
        "shares_m": shares,
        "share_method": v2_report["share_method"],
        "weights": {**weights, "applied": weight},
        "regime": reg,
        "drivers": drivers,
        "point_turn": point,
        "screen": classifier,
        "interval": interval,
        "below_delta_m": extra,
        "triggers": triggers,
        "checks": tasks,
        "decision": "blocked" if not shares else "escalate" if triggers else "review",
    }


def settle(report, actual, available):
    if (
        report["period"] != actual.period
        or actual.published > available
        or report["as_of"] >= actual.published.isoformat()
    ):
        raise ValueError("實績或可見日期錯誤。")
    gm = 100 * actual.gross_m / actual.revenue_m
    prev = report["previous"]
    shares = report["shares_m"]
    eps = report["v3"]["eps"]
    return Feedback(
        report["code"],
        report["sector"],
        actual.period,
        available,
        report["budget"],
        abs(report["v2"]["gross_pct"] - gm)
        < abs(100 * prev["gross_m"] / prev["revenue_m"] - gm),
        abs(eps - actual.eps) * shares / report["v3"]["revenue_m"] if shares else None,
    )
