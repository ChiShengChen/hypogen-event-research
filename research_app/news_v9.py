"""Same-quarter event comparisons for previously unseen issuers. No I/O in this module."""

import re
import unicodedata
from datetime import date
from statistics import median
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator

from .analyst_numbers import Period, month_end
from .news_gap import Closed
from .news_v8 import Label, current, quarter
from .tw_earnings import check_link

PATH = "/api/hypogen/v9/event"
Code = Annotated[str, Field(pattern=r"^[0-9]{4}$")]
Positive = Annotated[float, Field(strict=True, gt=0, le=1e10)]
Url = Annotated[str, Field(max_length=2048, min_length=10)]


def host(url):
    check_link(url)
    domain = urlsplit(url)
    if (
        domain.port not in (None, 443)
        or not domain.hostname
        or "." not in domain.hostname
    ):
        raise ValueError("invalid origin")
    return domain.hostname


def publisher(url):
    """Conservative domain grouping. Two publications can still quote the same source."""
    domain = host(url)
    n = (
        3
        if domain.endswith((".com.tw", ".org.tw", ".gov.tw", ".net.tw", ".edu.tw"))
        else 2
    )
    return ".".join(domain.split(".")[-n:])


class Fact(Closed):
    number: Positive
    published: date
    url: Url


class ParentShare(Closed):
    parent: Label
    low: float = Field(ge=0, le=100, strict=True)
    high: float = Field(gt=0, le=100, strict=True)
    published: date
    url: Url


class Exposure(Fact):
    number: float = Field(ge=0, le=1e10, strict=True)
    high: Positive | None = None
    within: ParentShare | None = None
    component: Label
    period: Period
    unit: Literal["million", "percent"]
    basis: Literal["revenue", "cogs"]
    scope: Literal["parent", "consolidated", "other"]


class Book(Closed):
    code: Code
    period: Period
    sales: Fact | None = None
    cogs: Fact | None = None
    exposure: Exposure | None = None
    # These must be the actually observed result URLs, never free-form model citations.
    observed: list[Url] = Field(max_length=9)

    @model_validator(mode="after")
    def validate_links(self):
        for url in self.observed:
            host(url)
        for fact in (
            self.sales,
            self.cogs,
            self.exposure,
            self.exposure.within if self.exposure else None,
        ):
            if fact and fact.url not in self.observed:
                raise ValueError("unretrieved citation")
        e = self.exposure
        if e:
            hi = e.high or e.number
            if hi < e.number or hi <= 0 or (e.unit == "percent" and hi > 100):
                raise ValueError("unordered or invalid interval")
            if e.within and (e.unit != "percent" or e.within.low > e.within.high):
                raise ValueError("nested share requires two valid percentages")
        return self


class Candidate(Closed):
    code: Code
    name: Label
    role: Label
    path: Label
    rival: Label
    test: Label
    url: Url
    books: list[Book] = Field(max_length=5)

    @model_validator(mode="after")
    def check(self):
        host(self.url)
        if any(b.code != self.code for b in self.books):
            raise ValueError("issuer mismatch")
        return self


def normalize(s):
    return unicodedata.normalize("NFKC", s).replace("臺", "台").replace(" ", "")


def shock(q, n):
    """Only accept a single signed percentage with an explicit direction."""
    text = normalize(q)
    if not isinstance(n, (int, float)) or isinstance(n, bool) or not -100 <= n <= 100:
        return None
    vals = re.findall(r"(?<![.0-9])([0-9]+(?:[.][0-9]+)?)%", text)
    if len(vals) != 1 or abs(n) != float(vals[0]):
        return None
    if re.search(r"未必|不會|沒有|不再|並非|[0-9][~到至-][0-9]", text):
        return None
    before = text[: text.index(vals[0] + "%")][-10:]
    sign = re.findall(
        r"上升|增加|上調|調升|升值|提高|成長|減少|調低|調降|下滑|下降|下調|貶值|降低|[增減漲跌少多+-]",
        before,
    )
    if not sign or (
        sign[-1]
        in (
            "減少",
            "調低",
            "調降",
            "下滑",
            "下降",
            "下調",
            "貶值",
            "降低",
            "減",
            "跌",
            "少",
            "-",
        )
    ) != (n < 0):
        return None
    return n


class Request(Closed):
    question: str = Field(min_length=2, max_length=3000)
    as_of: date
    factor: Label
    segment: Label
    mechanism: Literal["input_price", "volume", "sale_price", "unknown"]
    change: float | None = Field(default=None, ge=-100, le=100, strict=True)
    candidates: list[Candidate] = Field(max_length=2)
    observed: list[Url] = Field(max_length=2)

    @model_validator(mode="after")
    def check(self):
        if len({a.code for a in self.candidates}) != len(self.candidates):
            raise ValueError("duplicate issuer")
        for u in self.observed:
            host(u)
        for a in self.candidates:
            if a.url not in self.observed:
                raise ValueError("missing company link")
        if self.change is not None and shock(self.question, self.change) is None:
            raise ValueError("a single signed shock matching the question is required")
        return self


def sources(req):
    return sorted(
        set(req.observed).union(*(b.observed for a in req.candidates for b in a.books))
    )


def agreement(rows, tolerance, label):
    """No outlier deletion. Require two publishing sites, not just two model calls."""
    by_host = {}
    for v, u in rows:
        by_host.setdefault(publisher(u), []).append(v)
    vals = [median(sorted(set(values))) for values in by_host.values()]
    if not vals:
        return None, f"缺少可用的{label}"
    if max(v for v, u in rows) - min(v for v, u in rows) > tolerance * median(vals):
        return None, f"{label}跨來源數值不一致"
    if len({publisher(u) for _, u in rows}) < 2:
        return None, f"{label}只有單一網站可核對"
    return median(vals), None


def same_component(segment, component):
    def clean(s):
        return re.sub(
            r"[\W_]|營收|收入|成本|占比|項目|產品|業務",
            "",
            unicodedata.normalize("NFKC", s).lower(),
        )

    one, two = clean(segment), clean(component)
    for exact in ("ai", "dram", "nand", "hbm"):
        if exact in one and exact not in two:
            return False
    return any(one[i : i + 2] in two for i in range(len(one) - 1))


def compare(req, a):
    target = quarter(current(req.as_of) + 1)
    period = quarter(current(req.as_of) - 3)
    close = month_end(f"{period[:4]}-{int(period[-1]) * 3:02}")
    cost = req.mechanism == "input_price"
    basis = "cogs" if cost else "revenue"
    rows = {"sales": [], "cogs": [], "exposure": []}
    gaps = []
    rejected = []
    components = []
    for b in a.books:
        if b.period != period:
            rejected.append("非目標季的去年同期")
            continue
        for field, bucket in rows.items():
            fact = getattr(b, field)
            if fact is None:
                continue
            if not close < fact.published <= req.as_of:
                rejected.append("公告日期不在可用區間")
                continue
            if field != "exposure":
                bucket.append((fact.number, fact.url))
    sales, err = agreement(rows["sales"], 0.002, "合併營收")
    if err:
        gaps.append(err)
    cogs = None
    if cost:
        cogs, err = agreement(rows["cogs"], 0.004, "合併營業成本")
        if err:
            gaps.append(err)
    denom = cogs if cost else sales
    bands = []
    scopes = []
    for b in a.books:
        e = b.exposure
        if not e or b.period != period or not close < e.published <= req.as_of:
            continue
        if e.period != period or e.scope == "other" or e.basis != basis:
            rejected.append("細項期間、合併範圍或分母不符")
            continue
        if e.scope == "parent" and e.unit != "million":
            rejected.append("個體占比不可乘合併總額")
            continue
        low, high = e.number, e.high or e.number
        urls = {e.url}
        if e.within:
            w = e.within
            if not close < w.published <= req.as_of:
                rejected.append("上層業務公告日期不在可用區間")
                continue
            low *= w.low / 100
            high *= w.high / 100
            urls.add(w.url)
        if e.unit == "percent":
            if not denom:
                continue
            low, high = denom * low / 100, denom * high / 100
        if e.scope == "consolidated" and denom and high > denom:
            rejected.append("細項大於對應總額")
            continue
        bands.append((low, high, {publisher(u) for u in urls}))
        rows["exposure"].append(((low + high) / 2, e.url))
        scopes.append(e.scope)
        components.append(e.component)

    parent = "parent" in scopes
    if parent:
        # A stand-alone, absolute line can be compared to itself, never to group sales.
        gaps = []
        if len(set(scopes)) > 1:
            gaps.append("不可混用不同報表範圍")
    if not bands:
        gaps.append("缺少可核對的業務細項")
    elif not any(x[2].isdisjoint(y[2]) for x in bands for y in bands):
        gaps.append("缺少兩組不同網站的細項證據")
    else:
        floor = max(x[0] for x in bands)
        ceiling = min(x[1] for x in bands)
        if floor - ceiling > 0.02 * max(ceiling, 1e-9):
            gaps.append("細項數值互相矛盾")
    # Require linguistic overlap with the requested business. Avoid e.g. substituting
    # total servers for AI servers, or a similarly sized different corporate segment.
    if components and any(not same_component(req.segment, c) for c in components):
        gaps.append("細項名稱與事件範圍待核實")
    if req.mechanism == "unknown":
        gaps.append("尚無明確的直接傳導途徑")
    sensitivity = None
    if req.change is None:
        if not gaps:
            low = min(x[0] for x in bands)
            high = max(x[1] for x in bands)
            sensitivity = [low / 100, high / 100]
        gaps.append("未取得可直接套用的單一變動幅度")
    out = {
        "code": a.code,
        "actor": a.name,
        "perspective": a.role,
        "mechanism": a.path,
        "rival": a.rival,
        "test": a.test,
        "reference_period": period,
        "target": target,
        "gaps": gaps,
        "rejected": sorted(set(rejected)),
        "components": components,
        "evidence": {
            k: [{"value_m": v, "url": u} for v, u in data] for k, data in rows.items()
        },
        "status": "needs_evidence",
    }
    if sales:
        out["reference_sales_m"] = sales
    if sensitivity is not None:
        out["unit_sensitivity_m"] = sensitivity
        if not any(l < h for l, h, _ in bands):
            amount_m = median(sorted({v for v, u in rows["exposure"]}))
            out["unit_example"] = {
                "component": components[0],
                "scope": "parent" if parent else "consolidated",
                "baseline_m": amount_m,
                "down_one_m": 0.99 * amount_m,
                "up_one_m": 1.01 * amount_m,
            }
    if gaps:
        return out
    low = min(x[0] for x in bands)
    high = max(x[1] for x in bands)
    exposure = median(sorted({v for v, u in rows["exposure"]}))
    ranged = any(l < h for l, h, _ in bands)
    # For ranges there is no justified central estimate. Include both endpoints.
    base = exposure if parent else sales - cogs if cost else sales
    line = (
        ("母公司個體" + components[0])
        if parent
        else ("合併營業毛利" if cost else "合併營業收入")
    )
    direction = -1 if cost and not parent else 1

    def outcomes(p):
        return sorted(
            (v if parent else base) + direction * v * req.change * p / 10000
            for v in (low, high)
        )

    out.update(
        status="interval" if ranged else "conditional",
        metric=line,
        scope="parent" if parent else "consolidated",
        exposure_range_m=[low, high],
        event_range_m=outcomes(100),
        baseline_range_m=[low, high] if parent else [base, base],
        transmission=[
            {"affected_pct": p, "range_m": outcomes(p)} for p in (0, 25, 50, 75, 100)
        ],
    )
    if ranged:
        return out
    delta = exposure * req.change / 100
    if cost and not parent:
        out["cost_m"] = {"base": cogs, "event": cogs + delta}
        out["gross_margin_pct"] = {
            "base": 100 * base / sales,
            "event": 100 * (base - delta) / sales,
        }
        out["offset_sales_pct"] = -100 * delta / sales
    if not parent:
        out["share_pct"] = 100 * exposure / denom
    if not cost and req.change > -100:
        out["offset_pct"] = 100 * (1 / (1 + req.change / 100) - 1)
    increment = direction * delta
    out.update(
        baseline_m=base,
        event_m=base + increment,
        increment_m=increment,
        exposure_m=exposure,
        per_pct_m=exposure / 100,
    )
    return out


def amount(n):
    return f"{n / 100:,.2f} 億元"


def describe(req, c):
    role = c["perspective"].strip("。")
    headline = f"{c['actor']}（{c['code']}）｜{role}"
    if c["status"] == "needs_evidence":
        msg = "、".join(c["gaps"]) + "。"
        if "unit_sensitivity_m" in c:
            l, h = c["unit_sensitivity_m"]
            spread = (
                amount(l) if amount(l) == amount(h) else f"{amount(l)} 至 {amount(h)}"
            )
            msg += (
                f"假設其他條件維持不變，{req.factor}每變動 1%，該細項約變動 {spread}。"
            )
            if c.get("unit_example"):
                unit = c["unit_example"]
                scope = "母公司個體" if unit["scope"] == "parent" else "合併"
                msg += (
                    f"以 {c['reference_period']} 同季為基準，若下調 1%，"
                    f"{c['target']} {scope}{unit['component']}約從 {amount(unit['baseline_m'])}變為 {amount(unit['down_one_m'])}。"
                    "1% 僅供試算，實際幅度待查。"
                )
        return headline + "\n" + c["mechanism"] + "\n" + msg + c["test"]
    rate = req.change
    verb = (
        ("增加" if rate > 0 else "減少")
        if req.mechanism == "volume"
        else ("上漲" if rate > 0 else "下跌")
    )
    change = f"{verb} {abs(rate):g}%" if rate else "持平"
    factor = re.sub(r"相對原計畫的假設變動$|的變動幅度$", "", req.factor)
    condition = f"若{factor}{change}"
    half = c["transmission"][2]["range_m"]
    account = c["target"] + " " + c["metric"]
    assumption = f"無事件基準採 {c['reference_period']} 同季金額。"
    if c["status"] == "interval":
        lo, hi = c["event_range_m"]
        base = c["baseline_range_m"]
        b = (
            amount(base[0])
            if base[0] == base[1]
            else amount(base[0]) + " 至 " + amount(base[1])
        )
        result = (
            f"{condition}，且公司也出現同幅變化，{account}可能從 {b} 變為 {amount(lo)} 至 {amount(hi)}。"
            f"若只傳導一半，則為 {amount(half[0])} 至 {amount(half[1])}。"
        )
        if c["scope"] == "consolidated" and req.mechanism != "input_price":
            l, h = c["exposure_range_m"]
            assumption += f"依公開比例推算，該業務占合併營收的可能範圍為 {100 * l / base[0]:.1f}% 至 {100 * h / base[0]:.1f}%。這是資料能限定的範圍。"
    else:
        if c["scope"] == "parent":
            condition += (
                "，且降幅涵蓋全部相關業務" if rate < 0 else "，且全數業務都受到影響"
            )
        result = f"{condition}，{account}估從 {amount(c['baseline_m'])}變為 {amount(c['event_m'])}。"
        if "cost_m" in c:
            cost = c["cost_m"]
            result += (
                f"以同期{c['components'][0]} {amount(c['exposure_m'])}估算，若用量、匯率、其他成本及售價不變，營業成本從 {amount(cost['base'])}降至 {amount(cost['event'])}。"
                if rate < 0
                else f"假設用量、匯率、其他成本及售價不變，營業成本可能達 {amount(cost['event'])}。"
            )
            if rate < 0:
                result += (
                    f"若讓利使營收減少 {amount(c['increment_m'])}，新增毛利就會消失。"
                )
        else:
            result += f"若只有一半業務受影響，則約為 {amount(median(half))}。"
            if c.get("offset_pct"):
                lever = "銷售量" if req.mechanism == "sale_price" else "實收單價"
                direction = "減少" if c["offset_pct"] < 0 else "增加"
                result += f"若{lever}{direction} {abs(c['offset_pct']):.2f}%，就能抵銷全面變動時的營收差額。"
    if c["scope"] == "parent":
        assumption += "只估母公司細項，未推算集團合併營收。"
    return (
        headline
        + "\n"
        + result
        + "\n"
        + c["mechanism"]
        + assumption
        + "\n"
        + c["rival"]
        + c["test"]
    )


def forecast(payload: Request):
    cards = [compare(payload, a) for a in payload.candidates]
    for c in cards:
        c["thesis"] = describe(payload, c)
    cards.sort(
        key=lambda c: (c["status"] == "needs_evidence", "unit_sensitivity_m" not in c)
    )
    text = (
        "\n\n".join(c["thesis"] for c in cards)
        or "未核對到與事件直接相關的公司，暫不估計財報變動。"
    )
    ready = [c for c in cards if c["status"] != "needs_evidence"]
    return {
        "schema_id": "hypogen.news.v9",
        "research_only": True,
        "as_of": str(payload.as_of),
        "question": payload.question,
        "mechanism": payload.mechanism,
        "change_pct": payload.change,
        "factor": payload.factor,
        "segment": payload.segment,
        "target": quarter(current(payload.as_of) + 1),
        "cards": cards,
        "text": text,
        "status": "conditional" if ready else "needs_evidence",
        "convention": "以去年同季金額作無事件基準，僅改變指定因素。整個細項同步變動為完整傳導情境，另列部分傳導。",
    }
