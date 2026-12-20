"""Point-in-time analyst scenarios. No outcome store, IO or price lookups."""

import itertools
from calendar import monthrange
from datetime import date
from decimal import Decimal
from statistics import median
from typing import Annotated, Literal

from pydantic import Field, model_validator

from . import tw_earnings as tw
from .schema import Schema

Amount = Annotated[float, Field(strict=True, ge=-1e10, le=1e10)]
Positive = Annotated[float, Field(strict=True, ge=1e-6, le=1e10)]
Period = Annotated[str, Field(pattern=r"^20[0-9]{2}Q[1-4]$")]
Month = Annotated[str, Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")]
Basis = Literal["diluted", "basic", "reported"]
Band = tuple[Amount, Amount]
Locator = Annotated[str, Field(min_length=1, max_length=240)]
SCENARIOS = (("lower", 0.25), ("base", 0.50), ("upper", 0.75))


def quarter(first, offset):
    index = first // 3 + offset
    return f"{index // 4}Q{index % 4 + 1}"


def month_end(month):
    y, m = map(int, month.split("-"))
    return date(y, m, monthrange(y, m)[1])


class Statement(Schema):
    period: Period
    published: date
    revenue_m: Positive
    gross_m: Amount
    operating_m: Amount
    net_m: Amount
    eps: Amount
    shares_m: Positive | None = None
    source: tw.Url

    @model_validator(mode="after")
    def validate_row(self):
        tw.check_link(self.source)
        if self.published <= month_end(
            f"{self.period[:4]}-{3 * int(self.period[-1]):02}"
        ):
            raise ValueError("公告日須晚於該季季末。")
        if self.gross_m > self.revenue_m or self.net_m * self.eps < 0:
            raise ValueError("請核對毛利、淨利及 EPS 的金額與正負號。")
        if self.shares_m and abs(self.net_m / self.shares_m - self.eps) > 0.011:
            raise ValueError("淨利、百萬股數與 EPS 不符。")
        return self


class Guidance(Schema):
    """Ranges in percentage points from the same release as the sales event."""

    gross_pct: Band
    operating_pct: Band | None = None
    cost_pct: Band | None = None
    locator: Locator

    @model_validator(mode="after")
    def validate_guide(self):
        if self.operating_pct and self.cost_pct:
            raise ValueError("營益率與費用率擇一，避免重算。")
        for band in (self.gross_pct, self.operating_pct, self.cost_pct):
            if band and not -100 <= band[0] <= band[1] <= 100:
                raise ValueError("指引須以百分點由低到高輸入。")
        if self.cost_pct and self.cost_pct[0] < 0:
            raise ValueError("費用率不能為負。")
        return self


class Market(Schema):
    source: tw.Url
    crosscheck: tw.Url | None = None
    closes: dict[Month, Positive] = Field(max_length=12)

    @model_validator(mode="after")
    def check_sources(self):
        tw.check_link(self.source)
        if self.crosscheck:
            tw.check_link(self.crosscheck)
        return self


class Packet(Schema):
    """One issuer, calendar quarters, TWD millions, TWD per local share."""

    as_of: date
    code: str = Field(pattern=r"^[0-9]{4}$")
    unit: Literal["TWD_m"]
    eps_basis: Basis
    locator: Locator
    sales: tw.Request
    history_sources: dict[str, tw.Url]
    quarters: list[Statement] = Field(min_length=4, max_length=20)
    guide: Guidance | None = None
    market: Market | None = None

    @model_validator(mode="after")
    def check_inputs(self):
        b = self.sales.brief
        e = b.event
        if not e or e.code != self.code or e.published > self.as_of:
            raise ValueError("須提供截止日可見的同公司季初公告。")
        if not tw.ym(b.first) <= self.as_of.isoformat()[:7] <= tw.ym(b.first + 2):
            raise ValueError("研究日須位於待估季。")
        if any(obs.available > self.as_of for obs in self.sales.observations):
            raise ValueError("月營收晚於研究日。")
        if set(self.history_sources) != {k[:4] for k in b.history}:
            raise ValueError("每年月營收都要有來源。")
        for url in self.history_sources.values():
            tw.check_link(url)
        prev = None
        if len(self.quarters) * 3 > len(b.past):
            raise ValueError("月資料未覆蓋財報歷史。")
        for i, row in enumerate(self.quarters, -len(self.quarters)):
            if (
                row.period != quarter(b.first, i)
                or row.published > self.as_of
                or (prev and prev >= row.published)
            ):
                raise ValueError("財報須連續至前季，依公告順序排列且不可晚於研究日。")
            prev = row.published
            sales = sum(b.past[3 * i : 3 * (i + 1) or None])
            if abs(sales - row.revenue_m) > max(5, sales * 0.001):
                raise ValueError(
                    "季度與歷史月營收不一致，請核對期間、公司及百萬元單位。"
                )
        if self.market:
            for month in self.market.closes:
                end = month_end(month)
                if (
                    end > self.as_of
                    or (self.as_of.year - end.year) * 12 + self.as_of.month - end.month
                    >= 12
                ):
                    raise ValueError("只接受截至研究日已結束的近十二個月收盤價。")
        return self


def quantile(values, p):
    """Linear interpolation, including the median for an even sample."""
    values = sorted(values)
    position = (len(values) - 1) * p
    i = int(position)
    return values[i] + (position - i) * (
        values[min(i + 1, len(values) - 1)] - values[i]
    )


def band_value(band, p):
    return band[0] if p < 0.5 else band[1] if p > 0.5 else sum(band) / 2


def trailing_eps(statements):
    # Do not let a binary rounding residue turn break-even into a positive P/E.
    return float(sum(Decimal(str(q.eps)) for q in statements[-4:]))


def valuation(packet):
    """Rebuild the denominator from releases available at each calendar month-end."""
    history = packet.quarters
    trailing = trailing_eps(history)
    market = packet.market
    month = packet.as_of.isoformat()[:7]
    rows = []
    for key, price in sorted(market.closes.items() if market else []):
        available = [s for s in history if s.published <= month_end(key)][-4:]
        eps = trailing_eps(available) if len(available) == 4 else None
        rows.append(
            {
                "month": key,
                "close": price,
                "through": available[-1].period if available else None,
                "ttm_eps": eps,
                "pe": price / eps if eps is not None and eps > 0 else None,
            }
        )
    usable = [r for r in rows if r["pe"] is not None]
    close = market.closes.get(month) if market else None
    reason = None
    if trailing <= 0:
        reason = "nonpositive_trailing_eps"
    elif close is None:
        reason = "missing_month_end_price"
    elif len(usable) < 6 or len({r["through"] for r in usable}) < 3:
        reason = "short_history"
    multiples = (
        {}
        if reason
        else {key: quantile([r["pe"] for r in usable], p) for key, p in SCENARIOS}
    )
    return {
        "status": reason or "available",
        "history": rows,
        "sample_size": len(usable),
        "target_month": f"{packet.as_of.year + 1}-{packet.as_of.month:02}",
        "ttm_eps": trailing,
        "close": close,
        "multiples": multiples,
        "implied_eps": close / multiples["base"] if multiples else None,
    }


def share_base(last):
    if last[-1].shares_m:
        return last[-1].shares_m, "reported"
    # An effective denominator, never presented as a disclosed share count.
    implied = [
        q.net_m / q.eps for q in last if abs(q.eps) >= 0.1 and q.net_m * q.eps > 0
    ]
    if len(implied) < 3 or max(implied) > 1.10 * min(implied):
        return None, "unstable_or_missing"
    return median(implied), "implied_median"


def seasonal_ratios(brief):
    # Use complete historical four-quarter paths with the same starting season.
    sales = brief.past
    totals = [sum(sales[j : j + 3]) for j in range(0, len(sales), 3)]
    anchors = range(len(totals) - 4, -1, -4)
    return [median(totals[i + j] / totals[i] for i in anchors) for j in range(4)]


def sales_cases(request, lead):
    b = request.brief
    seen = {b.query_dates.index(r.month): r.sales_m for r in request.observations}
    paths, _ = tw.update(tw.analogs(b), seen)
    paths.sort(key=lambda r: (r.total, r.reference))
    total = sum(r.weight for r in paths)
    cases = {"base": lead}
    for key, p in (SCENARIOS[0], SCENARIOS[2]):
        acc = 0
        for row in paths:
            acc += row.weight
            if acc >= p * total:
                cases[key] = {
                    "reference": row.reference,
                    "total_m": round(row.total, 3),
                }
                break
    return cases


def rates(history, guide, p):
    gross = quantile([100 * q.gross_m / q.revenue_m for q in history], p)
    cost = quantile(
        [100 * (q.gross_m - q.operating_m) / q.revenue_m for q in history], 1 - p
    )
    below = median(100 * (q.net_m - q.operating_m) / q.revenue_m for q in history)
    if guide:
        gross = band_value(guide.gross_pct, p)
        if guide.operating_pct:
            cost = gross - band_value(guide.operating_pct, p)
        if guide.cost_pct:
            cost = band_value(guide.cost_pct, 1 - p)
    return gross, cost, below


def income(period, revenue, margins, shares):
    gross, cost, below = margins
    gp = revenue * gross / 100
    op = gp - revenue * cost / 100
    net = op + revenue * below / 100
    return {
        "period": period,
        "revenue_m": revenue,
        "gross_pct": gross,
        "cost_pct": cost,
        "operating_pct": gross - cost,
        "below_pct": below,
        "gross_m": gp,
        "operating_m": op,
        "net_m": net,
        "eps": net / shares if shares else None,
    }


def scenario(key, p, anchor, ratios, packet, shares, market):
    last = packet.quarters[-4:]
    rows = [
        income(
            quarter(packet.sales.brief.first, i),
            anchor["total_m"] * ratio,
            rates(last, packet.guide if i == 0 else None, p),
            shares,
        )
        for i, ratio in enumerate(ratios)
    ]
    totals = {
        k: sum(r[k] for r in rows)
        for k in ("revenue_m", "gross_m", "operating_m", "net_m")
    }
    eps = totals["net_m"] / shares if shares else None
    status = market["status"]
    if eps is None:
        status = "no_shares"
    elif eps <= 0:
        status = "nonpositive_forecast_eps"
    pe = market["multiples"].get(key) if status == "available" else None
    return {
        "reference": anchor["reference"],
        "quarters": rows,
        "totals": totals,
        "eps": eps,
        "pe": pe,
        "price": pe * eps if pe else None,
        "price_status": status,
    }


def challenges(packet, scenarios, shares, sales):
    """One-variable checks at the base case. Effects are spreads, not probabilities."""
    base = scenarios["base"]["quarters"][0]
    low, high = [scenarios[k]["quarters"][0] for k in ("lower", "upper")]
    previous = packet.quarters[-1]
    revenue = base["revenue_m"]
    scale = revenue / 100
    if shares is None or revenue <= 0:
        return {
            "status": "no_shares" if shares is None else "revenue_below_precision",
            "questions": [],
            "test": "先查當季加權平均股數與 EPS 口徑。"
            if shares is None
            else "請確認營收金額和百萬元單位。",
        }
    per_point = scale / shares
    change = base["eps"] - previous.eps
    threshold = base["gross_pct"] - change / per_point
    # Same revenue, fixed cost and below-operating ratios, one percentage point across parity.
    stress_gross = threshold + (-1 if change >= 0 else 1)
    witness = None
    if stress_gross <= 100:
        witness = income(
            base["period"],
            revenue,
            (stress_gross, base["cost_pct"], base["below_pct"]),
            shares,
        )
    spread = [
        100 * (q.net_m - q.operating_m) / q.revenue_m for q in packet.quarters[-4:]
    ]
    net_pct = base["operating_pct"] + base["below_pct"]
    checks = [
        (
            "revenue",
            low["revenue_m"],
            high["revenue_m"],
            net_pct / (100 * shares),
            sales["reasoning"]["test"],
        ),
        (
            "gross_pct",
            low["gross_pct"],
            high["gross_pct"],
            per_point,
            "產品組合、售價及單位成本能否支持這一季的毛利率？",
        ),
        (
            "cost_pct",
            high["cost_pct"],
            low["cost_pct"],
            -per_point,
            "營業費用及其他營業收支占營收的比率是否改變？",
        ),
        (
            "below_pct",
            quantile(spread, 0.25),
            quantile(spread, 0.75),
            per_point,
            "核對匯兌、處分、稅負與非控制權益，哪些只發生一次？",
        ),
    ]
    questions = sorted(
        [
            {
                "driver": k,
                "low": lo,
                "high": hi,
                "eps_span": abs((hi - lo) * effect),
                "eps_per_unit": effect,
                "question": question,
            }
            for k, lo, hi, effect, question in checks
        ],
        key=lambda r: -r["eps_span"],
    )
    # Reconcile from the exact reported EPS with a separate denominator/rounding residual.
    old_gross = previous.gross_m / previous.revenue_m
    old_cost = (previous.gross_m - previous.operating_m) / previous.revenue_m
    old_below = (previous.net_m - previous.operating_m) / previous.revenue_m
    bridge = {
        "shares_and_rounding": previous.net_m / shares - previous.eps,
        "revenue": (revenue - previous.revenue_m)
        * previous.net_m
        / previous.revenue_m
        / shares,
        "gross_pct": (base["gross_pct"] - 100 * old_gross) * per_point,
        "cost_pct": (100 * old_cost - base["cost_pct"]) * per_point,
        "below_pct": (base["below_pct"] - 100 * old_below) * per_point,
    }
    return {
        "status": "conditional",
        "previous_eps": previous.eps,
        "eps_delta": change,
        "gross_parity_pct": threshold,
        "gross_breakeven_pct": base["cost_pct"] - base["below_pct"],
        "counterexample": witness,
        "eps_per_pp": per_point,
        "questions": questions,
        "bridge": bridge,
    }


def hypotheses(sales, scenarios, checks, packet):
    """Explicit financial claims, including a rival at exactly the same revenue."""
    previous = packet.quarters[-1]
    reasoning = sales["reasoning"]
    rows = []
    for key, _ in SCENARIOS:
        row = scenarios[key]["quarters"][0]
        sales_change = row["revenue_m"] / previous.revenue_m - 1
        story = (
            reasoning["up" if sales_change > 0 else "down"]
            if sales_change
            else "營收與上季相同"
        )
        eps = row["eps"]
        claim = (
            f"{row['period']} 營收季變動 {sales_change:+.2%}，"
            f"毛利率 {row['gross_pct']:.2f}%，營業利益 {row['operating_m']:,.1f} 百萬元。"
        )
        if eps is not None:
            claim += f"EPS {eps:.2f} 元，較前季 {eps - previous.eps:+.2f} 元。"
        rows.append(
            {
                "case": key,
                "mechanism": story,
                "claim": claim,
                "check": reasoning["test"],
            }
        )
    if rival := checks.get("counterexample"):
        rows.append(
            {
                "case": "same_sales",
                "mechanism": "固定基準營收、營業成本以外的各項比率與股數，只改毛利率",
                "claim": f"毛利率若為 {rival['gross_pct']:.2f}%，EPS 將為 {rival['eps']:.2f} 元。",
                "check": f"相同條件下，毛利率高於 {checks['gross_parity_pct']:.2f}% 才能超過上季 EPS。",
            }
        )
    return rows


def operating_paths(previous, first, trigger):
    """Identify what remains free given sales and gross profit, in relative units.

    A single equivalent unit is a conditional simplification for mixed businesses.
    Revenue ratio = volume ratio × net price ratio. COGS ratio = volume ratio ×
    unit cost ratio. The same projections support multiple operating narratives.
    """
    old_cost = previous.revenue_m - previous.gross_m
    new_cost = first["revenue_m"] - first["gross_m"]
    if old_cost <= 0 or new_cost <= 0 or first["revenue_m"] <= 0:
        return {"status": "missing_positive_cost", "paths": []}
    revenue = first["revenue_m"] / previous.revenue_m
    cost = new_cost / old_cost
    unit = {
        "DRAM": "位元出貨量",
        "記憶體": "位元出貨量",
        "先進製程": "約當晶圓出貨量",
        "高效能運算": "約當晶圓出貨量",
        "晶圓": "約當晶圓出貨量",
        "產能利用率": "約當晶圓出貨量",
        "手機": "同產品組合的晶片出貨量",
        "智慧型手機": "同產品組合的晶片出貨量",
    }.get(trigger, "同口徑認列量")
    paths = []
    for fixed, volume in (("unit_cost", cost), ("volume", 1.0), ("net_price", revenue)):
        if any(abs(volume - r["volume_ratio"]) < 1e-9 for r in paths):
            continue
        paths.append(
            {
                "fixed": fixed,
                "volume_ratio": volume,
                "price_ratio": revenue / volume,
                "cost_ratio": cost / volume,
            }
        )
    ordered = sorted(r["volume_ratio"] for r in paths)
    # With at most three different hypotheses all nontrivial splits tie in
    # worst-case survivors. Prefer the largest gap to tolerate rounding.
    threshold = None
    if len(ordered) > 1:
        a, b = max(itertools.pairwise(ordered), key=lambda pair: pair[1] - pair[0])
        threshold = 100 * ((a + b) / 2 - 1)
    return {
        "status": "conditional",
        "unit": unit,
        "paths": paths,
        "revenue_ratio": revenue,
        "cogs_ratio": cost,
        "split_pct": threshold,
        "question": f"{unit}的季變動率是否高於 {threshold:+.2f}%？"
        if threshold is not None
        else "先核對產品組合、匯率及收入認列範圍。",
    }


def revision_paths(sales, first, shares):
    """Two conditional explanations for a revision, not a replacement forecast.

    At one endpoint only volume moves and gross margin is fixed. At the other,
    only unit price moves and original COGS is fixed. Keep all below-gross
    ratios unchanged so the change in operating leverage can be audited.
    """
    previous = sales["prior"]["total_m"]
    revised = first["revenue_m"]
    if not sales["observations"] or min(previous, revised) <= 0 or previous == revised:
        return None
    cogs = previous * (1 - first["gross_pct"] / 100)
    repriced = income(
        first["period"],
        revised,
        (100 * (1 - cogs / revised), first["cost_pct"], first["below_pct"]),
        shares,
    )
    spread = repriced["net_m"] - first["net_m"]
    boundary = None
    if spread and first["net_m"] * repriced["net_m"] <= 0:
        boundary = -100 * first["net_m"] / spread
    return {
        "revision_m": revised - previous,
        "volume_only": first,
        "price_only": repriced,
        "net_spread_m": spread,
        "zero_profit_price_share_pct": boundary,
        "profit_positive_above": spread > 0 if boundary is not None else None,
        "status": "stress_only",
    }


def forecast(packet: Packet):
    """All numbers depend exclusively on the supplied packet."""
    sales = tw.forecast(packet.sales)
    anchors = sales_cases(packet.sales, sales["lead"])
    ratios = seasonal_ratios(packet.sales.brief)
    shares, method = share_base(packet.quarters[-4:])
    market = valuation(packet)
    scenarios = {
        key: scenario(key, p, anchors[key], ratios, packet, shares, market)
        for key, p in SCENARIOS
    }
    checks = challenges(packet, scenarios, shares, sales)
    guide = sales["guide_m"]
    point = sales["lead"]["total_m"]
    gap = None if not guide else point - min(max(point, guide[0]), guide[1])
    return {
        "version": 1,
        "packet": packet.model_dump(mode="json"),
        "sales": sales,
        "shares_m": shares,
        "share_method": method,
        "seasonal_ratios": ratios,
        "market": market,
        "guide_gap_m": gap,
        "scenarios": scenarios,
        "checks": checks,
        "revision_paths": revision_paths(
            sales, scenarios["base"]["quarters"][0], shares
        ),
        "hypotheses": hypotheses(sales, scenarios, checks, packet),
        "operating_paths": operating_paths(
            packet.quarters[-1],
            scenarios["base"]["quarters"][0],
            sales["reasoning"]["trigger"],
        ),
        "identification": "unresolved",
    }
