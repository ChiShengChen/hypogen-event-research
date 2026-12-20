"""Taiwan quarterly sales scenarios. The forecaster has no archive or outcome access."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator

from .schema import Schema
from .supply_signals import FOCUS, signals

Sales = Annotated[float, Field(ge=0.000001, le=1e10, strict=True)]
Url = Annotated[str, Field(min_length=10, max_length=2048)]
MIN_GAIN = 0.01
NOISE = 0.05


def check_link(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or any(c.isspace() or ord(c) < 32 or c == "\\" for c in url)
    ):
        raise ValueError("請提供公告的 HTTPS 連結。")


class Range(Schema):
    unit: Literal["USD_bn", "TWD_bn"]
    low: Sales
    high: Sales
    fx: Sales | None = None

    @model_validator(mode="after")
    def check(self):
        if self.low > self.high or (self.fx is not None) != (self.unit == "USD_bn"):
            raise ValueError("美元指引須有換算匯率，新台幣不填匯率。請核對上下界。")
        return self

    def bounds(self):
        return [x * (self.fx or 1) * 1000 for x in (self.low, self.high)]


class Direction(Schema):
    unit: Literal["direction"]
    sign: Literal[-1, 1]


class Event(Schema):
    code: str = Field(pattern=r"^[0-9]{4}$")
    issuer: str = Field(min_length=1, max_length=100)
    published: date
    source: Url
    locator: str = Field(min_length=1, max_length=210)
    news: str = Field(min_length=1, max_length=3000)
    reported_previous_m: Sales
    guide: Range | Direction | None = None

    @model_validator(mode="after")
    def verify(self):
        check_link(self.source)
        return self


class Brief(Schema):
    """All sales figures outside explicit guidance are TWD millions."""

    target: str = Field(pattern=r"^20[0-9]{2}Q[1-4]$")
    history: dict[str, Sales] = Field(min_length=24, max_length=120)
    event: Event | None = None

    @property
    def first(self):
        return int(self.target[:4]) * 12 + (int(self.target[-1]) - 1) * 3

    @property
    def query_dates(self):
        return [ym(self.first + j) for j in range(2)]

    @property
    def cutoff(self):
        return date.fromisoformat(ym(self.first + 2) + "-20")

    @property
    def past(self):
        return [self.history[t] for t in sorted(self.history)]

    @model_validator(mode="after")
    def check_window(self):
        n = len(self.history)
        if n % 3 or sorted(self.history) != [
            ym(i) for i in range(self.first - n, self.first)
        ]:
            raise ValueError("請依序提供截至前季末的完整季度，不能混入目標季。")
        if self.event:
            if self.event.published.strftime("%Y-%m") != ym(self.first):
                raise ValueError("季初事件須在目標季第一個月公告。")
            if abs(sum(self.past[-3:]) - self.event.reported_previous_m) > max(
                5, 0.001 * sum(self.past[-3:])
            ):
                raise ValueError("公告前季營收與月資料不符，請檢查公司、期間及單位。")
        return self


class Observation(Schema):
    month: str = Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")
    sales_m: Sales
    source: Url
    available: date

    @model_validator(mode="after")
    def check_day(self):
        check_link(self.source)
        y, m = map(int, self.month.split("-"))
        if self.available <= date(y, m, monthrange(y, m)[1]):
            raise ValueError("該月結束前不能使用全月營收。")
        return self


class Request(Schema):
    brief: Brief
    observations: list[Observation] = Field(default_factory=list, max_length=2)

    @model_validator(mode="after")
    def check_evidence(self):
        seen = set()
        for r in self.observations:
            if (
                r.month in seen
                or r.month not in self.brief.query_dates
                or r.available > self.brief.cutoff
            ):
                raise ValueError("只能各查一次截止日已可見的首月或次月資料。")
            seen.add(r.month)
        return self


def ym(i):
    return f"{i // 12:04d}-{i % 12 + 1:02d}"


def sign(x):
    return (x > 0) - (x < 0)


@dataclass(frozen=True)
class Scenario:
    reference: str
    sales: tuple[float, ...]
    weight: float

    @property
    def total(self):
        return sum(self.sales)


def analogs(brief):
    """One complete observed quarter-to-quarter transition per hypothesis."""
    history = brief.past
    base = sum(history[-3:])
    guide = brief.event.guide if brief.event else None
    paths = []
    for j in range(3, len(history), 3):
        index = brief.first - len(history) + j
        anchor = sum(history[j - 3 : j])
        profile = tuple(x * base / anchor for x in history[j : j + 3])
        difference = 3 * (history[j - 1] / anchor - history[-1] / base)
        w = (2 if (index - brief.first) % 12 == 0 else 1) / (
            1 + (difference / 0.1) ** 2
        )
        if isinstance(guide, Direction) and sign(sum(profile) - base) == guide.sign:
            w *= 2
        if isinstance(guide, Range):
            lo, hi = guide.bounds()
            gap = max(0, lo - sum(profile), sum(profile) - hi)
            w /= 1 + (gap / (NOISE * base)) ** 2
        paths.append(Scenario(f"{index // 12}Q{index % 12 // 3 + 1}", profile, w))
    return paths


def update(prior, seen, expand=True):
    """Rebuild from the prior each time. Paid evidence is counted once, independent of order."""
    if not seen:
        return prior, []
    outside = [
        j
        for j, x in seen.items()
        if not min(p.sales[j] for p in prior) <= x <= max(p.sales[j] for p in prior)
    ]
    paths = []
    for p in prior:
        scales = [1.0]
        if outside and expand:
            scales.append(sum(seen.values()) / sum(p.sales[j] for j in seen))
        for k, scale in enumerate(scales):
            w = p.weight * (0.5 if k else 1)
            for j, x in seen.items():
                w /= 1 + ((p.sales[j] * scale / x - 1) / NOISE) ** 2
            values = tuple(seen.get(j, v * scale) for j, v in enumerate(p.sales))
            paths.append(
                Scenario(p.reference + (" × 實測比例" if k else ""), values, w)
            )
    return paths, outside


def best(paths):
    """Weighted median is an L1-optimal candidate. Break exact ties by lower total then ID."""
    ranked = sorted(paths, key=lambda p: (p.total, p.reference))
    half = sum(p.weight for p in ranked) / 2
    cumulative = 0.0
    for p in ranked:
        cumulative += p.weight
        if cumulative >= half:
            return p
    raise ValueError("沒有可比較的歷史軌跡。")


def loss(paths, estimate):
    return sum(p.weight * abs(p.total - estimate) for p in paths) / sum(
        p.weight for p in paths
    )


def value(paths, j):
    """Expected absolute deviation reduction under the finite scenario distribution."""
    current = loss(paths, best(paths).total)
    residual = 0.0
    for p in paths:
        posterior, _ = update(paths, {j: p.sales[j]}, expand=False)
        residual += p.weight * loss(posterior, best(posterior).total)
    return current - residual / sum(p.weight for p in paths)


def estimate(prior, base, seen, expand=True):
    paths, outside = update(prior, seen, expand)
    lead = best(paths)
    rival_paths = [
        p for p in paths if sign(p.total - base) * sign(lead.total - base) < 0
    ]
    gains = {j: value(paths, j) for j in (0, 1) if j not in seen}
    choice = max(gains, key=gains.get) if gains else None
    again = bool(len(seen) == 1 and rival_paths and gains[choice] >= MIN_GAIN * base)
    return (
        paths,
        lead,
        best(rival_paths) if rival_paths else None,
        gains,
        choice,
        again,
        outside,
    )


# These links are conditional economic interpretations, not verified firm-to-firm orders.
LENSES = (
    (
        ("DRAM", "記憶體"),
        "記憶體採購 → 位元出貨量 × 平均售價 → 營收",
        "客戶補庫帶動出貨，量增足以抵銷跌價",
        "補庫結束或售價續跌，出貨增加仍難抵銷",
        "核對位元出貨、平均售價和客戶庫存，分辨補庫與終端消費。",
    ),
    (
        ("手機", "智慧型手機"),
        "終端換機 → 手機晶片與其他平台組合 → 營收",
        "其他平台拉貨補上手機晶片缺口",
        "手機通路去庫存的影響大於其他平台成長",
        "比較各平台的營收增量與手機通路庫存，並分開看美元與台幣。",
    ),
    (
        ("先進製程", "高效能運算"),
        "運算需求 → 先進晶圓交付 → 台幣營收",
        "先進製程需求轉為本季交付，抵銷匯率壓力",
        "出貨遞延或台幣升值抵銷接單成長",
        "比較先進節點的出貨、美元營收及實際換匯水準。",
    ),
    (
        ("晶圓", "產能利用率"),
        "下游備貨 → 晶圓出貨量 × 單價 × 匯率 → 營收",
        "客戶拉貨帶來的量增足以抵銷匯率壓力",
        "出貨增幅小於單價或匯率的負面影響",
        "比較晶圓出貨量、美元單價與匯率，避免把稼動率當成入帳金額。",
    ),
)


def hypotheses(event):
    flags = signals(event.news)
    for terms, chain, up, down, test in LENSES:
        match = next((t for t in terms if t in event.news), None)
        if match:
            break
    else:
        chain, up, down = (
            "需求 → 交付 → 入帳",
            "新增需求轉成當季收入",
            "交付延遲或單價下降",
        )
        test = FOCUS[flags[0]["code"]] if flags else "核對出貨與收入認列時點。"
        match = None
    return {
        "trigger": match,
        "chain": chain,
        "up": up,
        "down": down,
        "test": test,
        "signals": flags,
    }


def forecast(request: Request):
    brief = request.brief
    months = brief.query_dates
    seen = {months.index(r.month): r.sales_m for r in request.observations}
    prior = analogs(brief)
    base = sum(brief.past[-3:])
    paths, lead, rival, gains, choice, again, outside = estimate(prior, base, seen)
    remaining = (base - sum(seen.values())) / (3 - len(seen))

    def show(p):
        return {
            "reference": p.reference,
            "months_m": [round(x, 3) for x in p.sales],
            "total_m": round(p.total, 3),
            "qoq_pct": round(100 * (p.total / base - 1), 3),
            "direction": sign(p.total - base),
        }

    # A constructive witness even if the historical library has only one direction.
    witness = None
    if remaining > 0:
        rate = remaining * (0.99 if lead.total > base else 1.01)
        witness = show(
            Scenario("營收方向壓力測試", tuple(seen.get(j, rate) for j in range(3)), 0)
        )
    return {
        "target": brief.target,
        "cutoff": brief.cutoff.isoformat(),
        "previous_m": round(base, 3),
        "event": brief.event.model_dump(mode="json") if brief.event else None,
        "reasoning": hypotheses(brief.event) if brief.event else None,
        "guide_m": brief.event.guide.bounds()
        if brief.event and isinstance(brief.event.guide, Range)
        else None,
        "observations": [r.model_dump(mode="json") for r in request.observations],
        "prior": show(best(prior)),
        "lead": show(lead),
        "rival": show(rival) if rival else None,
        "counterexample": witness,
        "breakeven_per_month_m": round(max(remaining, 0), 3),
        "outside": [months[j] for j in outside],
        "candidate_count": len(paths),
        "gains_m": {months[j]: round(x, 3) for j, x in gains.items()},
        "next_month": months[choice]
        if choice is not None and (not seen or again)
        else None,
        "stop": "budget"
        if not gains
        else "no_opposition"
        if seen and not rival
        else "low_gain"
        if seen and not again
        else None,
        "identification": "unresolved",
    }
