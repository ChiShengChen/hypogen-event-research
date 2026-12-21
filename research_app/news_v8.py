"""Future, conditional financial hypotheses. No network, arbitrary expressions or trade orders."""

from datetime import date
from statistics import mean, median
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .analyst_numbers import Month, Period, month_end
from .causal_research import bridge
from .news_gap import Closed
from .tw_earnings import check_link

PATH = "/api/hypogen/v8/event"
Number = Annotated[float, Field(strict=True, ge=-1e12, le=1e12)]
Label = Annotated[str, Field(min_length=1, max_length=500)]
Tag = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{1,48}$")]
Sources = Annotated[list[Label], Field(min_length=1, max_length=32)]


def qid(q):
    return int(q[:4]) * 4 + int(q[-1]) - 1


def quarter(i):
    return f"{i // 4}Q{i % 4 + 1}"


def current(d):
    return d.year * 4 + (d.month - 1) // 3


class Factor(Closed):
    values: dict[Month, Annotated[float, Field(strict=True, gt=0, le=1e9)]] = Field(
        min_length=30, max_length=600
    )
    sources: Sources


class Disclosure(Closed):
    change: Number
    margin_pp: Number
    revenue_pct: Number
    published: date


class Segment(Closed):
    share_pct: float = Field(gt=0, le=100)
    year: int
    published: date


class Local(Closed):
    share_pct: float = Field(gt=0, le=100)
    pp_per_pct: tuple[Number, Number]
    published: date


class Line(Closed):
    """For other accounts, e.g. supplier advances, freight expense or receivables."""

    name: Label
    unit: Label
    history: dict[Period, Number] = Field(min_length=4, max_length=80)
    change: Number
    response: Number
    published: date


class Actor(Closed):
    code: str = Field(pattern=r"^[A-Za-z0-9.-]{1,16}$")
    name: Label
    role: Label
    driver: Tag
    mode: Literal["historical", "disclosed", "segment", "line", "inventory"]
    path: list[Label] = Field(min_length=2, max_length=8)
    when_up: Label | None = None
    when_down: Label | None = None
    rival: Label
    observe: Label
    sources: Sources
    income: dict[Period, tuple[Number, Number, Number]] = Field(
        default_factory=dict, max_length=80
    )
    margins: dict[Period, tuple[Number, Number]] = Field(
        default_factory=dict, max_length=200
    )
    inventory_days: dict[Period, Annotated[float, Field(ge=0, le=1000)]] = Field(
        default_factory=dict, max_length=120
    )
    disclosure: Disclosure | None = None
    segment: Segment | None = None
    line: Line | None = None
    local: Local | None = None


class Panel(Closed):
    as_of: date
    factors: dict[Tag, Factor] = Field(default_factory=dict, max_length=30)
    actors: list[Actor] = Field(min_length=1, max_length=60)

    @model_validator(mode="after")
    def check(self):
        end = current(self.as_of) - 1
        pairs = set()
        for f in self.factors.values():
            for url in f.sources:
                check_link(url)
            if any(month_end(m) >= self.as_of for m in f.values):
                raise ValueError("unclosed factor month")
        for a in self.actors:
            for url in a.sources:
                check_link(url)
            if (a.code, a.driver) in pairs:
                raise ValueError("duplicate actor / factor")
            pairs.add((a.code, a.driver))
            for key, mode in (
                ("local", "inventory"),
                ("segment", "segment"),
                ("disclosure", "disclosed"),
                ("line", "line"),
            ):
                spec = getattr(a, key)
                if (spec is not None) != (a.mode == mode):
                    raise ValueError("inconsistent exposure")
                if spec and spec.published > self.as_of:
                    raise ValueError("late evidence")
            if (a.disclosure and abs(a.disclosure.change) < 1e-9) or (
                a.line and abs(a.line.change) < 1e-9
            ):
                raise ValueError("zero sensitivity denominator")
            if a.local and (
                a.driver != "USDTWD"
                or not a.inventory_days
                or a.local.pp_per_pct[0] > a.local.pp_per_pct[1]
            ):
                raise ValueError(
                    "inventory path requires USDTWD, duration and ordered sensitivities"
                )
            if a.segment and a.segment.year != (end + 2) // 4:
                raise ValueError("segment estimate is for another year")
            if a.mode == "historical" and a.driver not in self.factors:
                raise ValueError("driver series missing")
            for series in (
                a.income,
                a.margins,
                a.inventory_days,
                a.line.history if a.line else {},
            ):
                ids = sorted(map(qid, series))
                if ids and ids != list(range(end - len(ids) + 1, end + 1)):
                    raise ValueError("late, stale or non-contiguous accounts")
            if a.mode != "line" and (
                len(a.income) < 7
                or any(r < 1e-6 or g > r for r, g, _ in a.income.values())
            ):
                raise ValueError("seven reconciled revenue periods required")
            if a.mode in ("historical", "disclosed") and len(a.margins) < 4:
                raise ValueError("insufficient margins")
            for p in set(a.margins) & set(a.income):
                r, g, o = a.income[p]
                if (
                    max(abs(100 * v / r - w) for v, w in zip((g, o), a.margins[p]))
                    > 0.025
                ):
                    raise ValueError("income and margin histories disagree")
        return self


def ramp_weight(days, j):
    """Average recognition of a shock that builds linearly from zero over 90 days."""

    def integrated(t):
        if t <= 0:
            return 0
        return t * t / 2 if t < 1 else t - 0.5

    start = j - days / 90
    return integrated(start + 1) - integrated(start)


class Request(Closed):
    question: str = Field(min_length=2, max_length=12000)
    event: Label
    driver: Tag
    change_pct: float = Field(strict=True, ge=-100, le=100)
    panel: Panel
    timing: Literal["step", "gradual"] = "step"


def slope(pairs):
    x, y = zip(*pairs)
    a, b = mean(x), mean(y)
    den = sum((i - a) ** 2 for i in x)
    if den < 1e-10:
        raise ValueError("insufficient variation")
    return sum((i - a) * (j - b) for i, j in pairs) / den


def estimate(margins, values, inventory, end):
    """One-quarter pass-through kernel, with delay fixed before each observation.
    Estimate the response of changes in gross margin, not an identified causal effect.
    """

    def avg(i):
        return mean(values[f"{i // 4}-{3 * (i % 4) + j:02}"] for j in (1, 2, 3))

    def delta(i):
        return 100 * (avg(i) / avg(i - 1) - 1)

    def lag(i):
        if not inventory:
            return 0
        # Two quarters back, like the reporting gap at forecast time.
        return min(1, inventory[quarter(i - 2)] / 90)

    pairs = []
    for i in range(min(map(qid, margins)) + 2, end + 1):
        try:
            z = lag(i)
            x = (1 - z) * delta(i) + z * delta(i - 1)
            pairs.append((x, margins[quarter(i)][0] - margins[quarter(i - 1)][0]))
        except KeyError:
            continue
    if len(pairs) < 8:
        raise ValueError("not enough dated response pairs")
    z = lag(end + 2)
    beta = slope(pairs)
    checks = [slope(pairs[:j] + pairs[j + 1 :]) for j in range(len(pairs))]
    return {
        "n": len(pairs),
        "beta": beta,
        "delay": z,
        "first": beta * (1 - z),
        "loo": [min(checks) * (1 - z), max(checks) * (1 - z)],
        "unstable": min(checks) <= 0 <= max(checks),
        "range": [min(i for i, j in pairs), max(i for i, j in pairs)],
    }


def totals(r, g, o):
    return {
        "revenue": r,
        "cogs": r - g,
        "gross": g,
        "margin": 100 * g / r,
        "opex": g - o,
        "operating": o,
    }


def financial(r, gm, om):
    return totals(r, r * gm / 100, r * om / 100)


def identity(v):
    return {"R": v["revenue"], "C": v["cogs"], "E": v["opex"], "O": v["operating"]}


def project(a, factor, end, shock, timing="step"):
    """Hold the baseline fixed when changing the shock. The open quarter has no actuals."""
    q = quarter(end)
    full_shock = shock
    if timing == "gradual":
        shock /= 2
    if a.line:
        t = a.line
        b = median(t.history[quarter(end - i)] for i in range(4))
        value = b + shock * t.response / t.change
        if abs(value) > 1e18:
            raise ValueError("account response outside numeric domain")
        return (
            {"account": t.history[q]},
            {"account": b},
            {"account": value},
            {
                "account": t.name,
                "unit": t.unit,
                "method": "documented_line",
                "response": t.response,
                "change": t.change,
            },
        )
    hist = a.income
    actual = totals(*hist[q])
    growth = median(
        hist[quarter(end - i)][0] / hist[quarter(end - i - 4)][0] for i in range(3)
    )
    revenue = hist[quarter(end - 2)][0] * growth
    gm, om = [
        median(
            100 * hist[quarter(end - i)][j] / hist[quarter(end - i)][0]
            for i in range(4)
        )
        for j in (1, 2)
    ]
    base = financial(revenue, gm, om)
    info = {
        "growth": growth - 1,
        "method": a.mode,
        "unit": "TWD_m",
        "account": "毛利率",
    }
    if a.segment:
        # One segment delivery scenario; do not pretend its profitability is known.
        info.update(account="營業收入", segment_pct=a.segment.share_pct)
        delta = revenue * a.segment.share_pct * shock / 10000
        return (
            {"revenue": actual["revenue"]},
            {"revenue": revenue},
            {"revenue": revenue + delta},
            info,
        )
    if a.local:
        # Step shock at the start of the target quarter, held through the next.
        # Approximate stock rotation as a fixed delay, NOT a contractual lock.
        days = a.inventory_days[q]
        share = a.local.share_pct / 100
        full = sorted(-full_shock * x * share for x in a.local.pp_per_pct)
        weights = [min(1, max(0, 1 + j - days / 90)) for j in (0, 1)]
        if timing == "gradual":
            weights = [ramp_weight(days, j) for j in (0, 1)]
        effect = mean(full) * weights[0]
        r = revenue
        next_base = hist[quarter(end - 1)][0] * growth
        later = mean(full) * weights[1]
        info.update(
            days=days,
            local_pct=a.local.share_pct,
            weights=weights,
            timing_cases={
                k: [mean(full) * v for v in vals]
                for k, vals in (
                    ("step", [min(1, max(0, 1 + j - days / 90)) for j in (0, 1)]),
                    ("gradual", [ramp_weight(days, j) for j in (0, 1)]),
                )
            },
            pp_per_pct=a.local.pp_per_pct,
            sensitivity_pp=[x * weights[0] for x in full],
            alternative_relative_pp=effect * gm / 100,
            followup={
                "period": quarter(end + 3),
                "baseline_margin": gm,
                "margin": gm + later,
                "increment_pp": later,
                "range_pp": [x * weights[1] for x in full],
                "gross_change_m": next_base * later / 100,
                "baseline_revenue": next_base,
                "concession_local_pct": later / share,
                "gross_after_local_cut_m": {
                    str(cut): next_base * (later - share * cut) / 100
                    for cut in (0, 0.25, 0.5, 0.75, 1)
                },
            },
        )
    elif a.disclosure:
        d = a.disclosure
        info.update(change=d.change, margin_pp=d.margin_pp, revenue_pct=d.revenue_pct)
        r = revenue * (1 + shock * d.revenue_pct / d.change / 100)
        effect = shock * d.margin_pp / d.change
    else:
        model = estimate(a.margins, factor.values, a.inventory_days, end)
        info.update(
            fit=model,
            sensitivity_pp=sorted(shock * x for x in model["loo"]),
            extrapolation=not model["range"][0]
            <= shock * (1 - model["delay"])
            <= model["range"][1],
        )
        r = revenue
        effect = shock * model["first"]
    if not 0 < r <= 1e18 or not -100 <= gm + effect <= 100:
        raise ValueError("shock outside accounting domain")
    gross = r * (gm + effect) / 100
    event = totals(r, gross, gross - base["opex"])
    if not shock:
        event = base.copy()
    if a.mode == "historical" and shock < 0 and a.driver == "USDTWD":
        # For a one-point GM expansion, what share of total costs must actually
        # benefit after hedging and concessions? This is a hurdle, not an estimate.
        cap = (100 - gm) * (-shock / 100) * (1 - model["delay"])
        info["max_first_pp"] = cap
        info["share_for_one_pp"] = 1 / cap if cap > 0 else None
        info["usd_offset_pct"] = (
            100 * (1 / (1 + shock / 100) - 1) if shock > -100 else None
        )
    info["bridge"] = bridge(identity(base), identity(event))
    info["price_offset_pct"] = 100 * (event["operating"] - base["operating"]) / r
    return actual, base, event, info


def describe(payload, a, primary, b, e, info, status, target):
    """Keep the counterfactual legible even when there is no language model."""
    unit = {"margin": "%", "revenue": " 百萬元"}.get(primary, info["unit"])
    suffix = " 個百分點" if primary == "margin" else unit
    effect = e[primary] - b[primary]
    qualifier = {
        "fragile": "移除單季樣本後方向會翻轉，僅供壓力測試。",
        "extrapolation": "超出歷史變動範圍，僅供壓力測試。",
        "no_contrast": "此情境在目標季沒有增量。",
    }.get(status, "")
    direction = a.when_down if payload.change_pct < 0 else a.when_up
    transmission = (direction if payload.change_pct else None) or "，".join(a.path)
    text = (
        f"{qualifier}若{payload.event}，{a.name}身為{a.role}，{transmission}。"
        f"{target} {info['account']}估由無事件時的 {b[primary]:,.2f}{unit} 變為 {e[primary]:,.2f}{unit}"
        f"（{effect:+,.4f}{suffix}）。"
    )
    if a.local:
        follow = info["followup"]
        text += (
            f"假設售價不變，按約 {info['days']:.0f} 天存貨週轉估算，"
            f"{follow['period']} 毛利率可能達 {follow['margin']:.2f}%。"
        )
        if follow["increment_pp"] > 0:
            text += f"若本地售價調降 {follow['concession_local_pct']:.3f}%，這一季多出的毛利將被抵銷。"
    return text


def forecast(payload: Request):
    panel = payload.panel
    end = current(panel.as_of) - 1
    cards = []
    missing = []
    for a in panel.actors:
        if a.driver != payload.driver:
            continue
        factor = panel.factors.get(a.driver)
        try:
            actual, b, e, info = project(
                a, factor, end, payload.change_pct, payload.timing
            )
        except ValueError as err:
            missing.append({"actor": a.name, "reason": str(err)})
            continue
        primary = {"line": "account", "segment": "revenue"}.get(a.mode, "margin")
        delta = {k: e[k] - b[k] for k in b}
        cutoff = (e[primary] + b[primary]) / 2
        status = "conditional"
        if info.get("fit", {}).get("unstable"):
            status = "fragile"
        if info.get("extrapolation"):
            status = "extrapolation"
        if delta[primary] == 0:
            status = "no_contrast"
        cards.append(
            {
                "actor": a.name,
                "code": a.code,
                "perspective": a.role,
                "mechanism": a.path,
                "thesis": describe(
                    payload, a, primary, b, e, info, status, quarter(end + 2)
                ),
                "primary": primary,
                "actual": actual,
                "baseline": b,
                "event": e,
                "increment": delta,
                "details": info,
                "status": status,
                "rival": a.rival,
                "check": a.observe,
                "test": {
                    "metric": primary,
                    "midpoint": cutoff,
                    "prefer_event_if": "above"
                    if delta[primary] > 0
                    else "below"
                    if delta[primary] < 0
                    else "tie",
                },
                "sources": list(
                    dict.fromkeys(
                        a.sources
                        + (factor.sources if factor and a.mode == "historical" else [])
                    )
                ),
            }
        )
    if not missing and not cards:
        missing.append({"actor": None, "reason": "尚無此事件對應的已查證公司曝險。"})
    return {
        "schema_id": "hypogen.news.v8",
        "question": payload.question,
        "as_of": str(panel.as_of),
        "last_reported": quarter(end),
        "target": quarter(end + 2),
        "driver": payload.driver,
        "timing": payload.timing,
        "change_pct": payload.change_pct,
        "scenario": payload.event,
        "research_only": True,
        "status": "conditional" if cards else "needs_evidence",
        "cards": cards,
        "missing": missing,
    }
