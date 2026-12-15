"""Point-in-time statement anchors. Match the firm and fiscal key before combining any values."""

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, localcontext, ROUND_HALF_UP
import os
from pathlib import Path
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AwareDatetime, Field, ValidationError, model_validator

from .auto_finance import _visible
from .earnings import EarningsError
from .schema import Amount, Currency, Nonempty, Rate, Schema


class History(Schema):
    """Same fiscal period last year. Tax is the assumed marginal rate, not necessarily cash tax."""

    period_end: date
    revenue: Annotated[Amount, Field(gt=0)]
    gross_margin: Annotated[Amount, Field(le=1)]
    opex: Annotated[Amount, Field(ge=0)]
    net_income: Amount
    diluted_shares: Annotated[Amount, Field(gt=0)]
    tax_rate: Rate


class Panel(Schema):
    """A surveyed *mean* with a separately reported median, not a low/high range."""

    count: Annotated[int, Field(strict=True, gt=0)]
    median: Amount
    release_date: date | None = None
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class NineMonths(Schema):
    """Calendar year-to-date, consolidated. Use the diluted EPS numerator, not rounded EPS."""

    period_end: date
    revenue: Annotated[Amount, Field(gt=0)]
    diluted_numerator: Amount
    diluted_shares: Annotated[Amount, Field(gt=0)]


class ProductRange(Schema):
    low: Annotated[Amount, Field(ge=0)]
    high: Annotated[Amount, Field(ge=0)]

    @model_validator(mode="after")
    def ordered(self):
        if self.low > self.high:
            raise ValueError("產品區間上下限錯置")
        return self


class Product(Schema):
    name: Nonempty
    unit: Nonempty
    recognized: ProductRange
    net_price: ProductRange
    unit_cogs: ProductRange
    other_gross_profit: Amount


class Record(Schema):
    issuer: Nonempty
    period_end: date
    duration: Literal["quarter", "year"]
    scope: Literal["consolidated"]
    currency: Currency
    basis: Literal["US_GAAP", "IFRS", "adjusted"]
    published_at: AwareDatetime
    obtained_at: AwareDatetime
    source: Nonempty
    provider: Nonempty
    kind: Literal["history", "issuer_guidance", "consensus", "nine_months", "product"]
    product: Product | None = None
    panel: Panel | None = None
    nine_months: NineMonths | None = None
    history: History | None = None
    metric: Literal["revenue", "gross_margin", "eps"] | None = None
    low: Amount | None = None
    high: Amount | None = None

    @model_validator(mode="after")
    def consistent(self):
        link = urlsplit(self.source)
        if link.scheme != "https" or not link.hostname or link.username or link.password:
            raise ValueError("來源須為無登入資訊的 HTTPS 網址")
        if self.obtained_at < self.published_at:
            raise ValueError("取得時間不得早於公開時間")
        if self.panel and (
            (self.panel.release_date and self.panel.release_date > self.published_at.date())
            or self.kind != "consensus"
            or self.high != self.low
            or (self.metric == "revenue" and self.panel.median <= 0)
            or (self.metric == "gross_margin" and self.panel.median > 1)
        ):
            raise ValueError("樣本數與中位數限用於單點平均共識")
        if self.kind == "product":
            if not self.product or any(
                item is not None
                for item in (self.nine_months, self.history, self.metric, self.low, self.high)
            ):
                raise ValueError("產品範圍需單獨列出量價成本與其餘產品毛利")
            return self
        if self.product:
            raise ValueError("產品範圍須獨立提供")
        if self.kind == "nine_months":
            if (
                not self.nine_months
                or self.history
                or self.duration != "year"
                or self.period_end != date(self.period_end.year, 12, 31)
                or self.nine_months.period_end != date(self.period_end.year, 9, 30)
                or self.published_at.date() < self.nine_months.period_end
                or any(x is not None for x in (self.metric, self.low, self.high))
            ):
                raise ValueError("前三季實績須為同一曆年的九月底累計數")
            return self
        if self.nine_months:
            raise ValueError("前三季實績須獨立提供")
        if self.kind == "history":
            if not self.history or any(x is not None for x in (self.metric, self.low, self.high)):
                raise ValueError("歷史基準須有獨立的同期財報")
            if (
                not 350 <= (self.period_end - self.history.period_end).days <= 380
                or self.history.period_end > self.published_at.date()
            ):
                raise ValueError("須對應前一年同期且在報告期後公開")
        elif self.history or not self.metric or self.low is None or self.high is None or self.low > self.high:
            raise ValueError("指引或共識須為同一指標的有序區間")
        elif (self.metric == "revenue" and self.low <= 0) or (
            self.metric == "gross_margin" and self.high > 1
        ):
            raise ValueError("營收或毛利率超出範圍")
        return self


class Book(Schema):
    rows: list[Record] = Field(min_length=1, max_length=10000)


def configured():
    name = os.getenv("RESEARCH_BASELINE_FILE", "").strip()
    if not name:
        return None
    try:
        return Book.model_validate_json(Path(name).read_bytes())
    except (OSError, ValidationError) as exc:
        raise EarningsError("財報基準檔無法讀取或格式不符，請檢查 RESEARCH_BASELINE_FILE") from exc


def instant(value):
    return datetime.fromisoformat(value)


def matches(issuer, text):
    return bool(re.search(r"(?<![\w])" + re.escape(issuer) + r"(?![A-Za-z0-9_])", text, re.I))


def eligible(book, text, target, cutoff):
    """Pre-filter locally before hashing. Private data never enters model prompts."""
    if not book:
        return []
    return [
        r.model_dump(mode="json", exclude_none=True)
        for r in book.rows
        if r.period_end >= cutoff.date()
        and r.obtained_at < cutoff
        and (r.issuer.casefold() == (target or "").casefold() or matches(r.issuer, text))
    ]


def bind(report, candidates, cutoff, *, explicit):
    target = report["target"].strip()
    issuers = {
        r["issuer"]
        for r in candidates
        if re.match(re.escape(r["issuer"]) + r"(?:$|[\s,，。:：、(（])", target, re.I)
    }
    if len(issuers) != 1:
        return False
    issuer = issuers.pop()
    rows = [
        row
        for row in candidates
        if row["issuer"] == issuer
        and instant(row["obtained_at"]) < cutoff
        and row["period_end"] >= report["as_of"][:10]
    ]
    if not rows:
        return False
    report["baseline_feed"] = {
        "cutoff": cutoff.isoformat(),
        "timing": "pre_event" if explicit else "as_of",
        "issuer": issuer,
        "rows": rows,
    }
    return True


def fmt(value):
    with localcontext() as ctx:
        ctx.prec = max(64, value.adjusted() + 12)
        rounded = value.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
        return format(rounded.normalize(), "f") if rounded else "0"


def statement(model):
    r, g = model["revenue"], model["gross_margin"]
    result = dict(revenue=r, gross_margin=g, gross_profit=r * g)
    if "opex" in model:
        op = r * g - model["opex"]
        net = op * (1 - model["tax_rate"]) + model["other_after_tax"]
        result.update(
            opex=model["opex"], operating_income=op, net_income=net, eps=net / model["diluted_shares"]
        )
    return {k: fmt(v) for k, v in result.items()}


def carry(h):
    values = {k: Decimal(v) for k, v in h.items() if k != "period_end"}
    op = values["revenue"] * values["gross_margin"] - values["opex"]
    values["other_after_tax"] = values.pop("net_income") - op * (1 - values["tax_rate"])
    return values


def select(rows, gaps, label):
    if not rows:
        return None
    # Latest *published* vintage wins. Downloading an old release again cannot supersede a newer one.
    latest = max(instant(r["published_at"]) for r in rows)
    same = [r for r in rows if instant(r["published_at"]) == latest]

    def signature(r):
        if r.get("history"):
            return History.model_validate(r["history"])
        if r.get("product"):
            return Product.model_validate(r["product"])
        if r.get("nine_months"):
            return NineMonths.model_validate(r["nine_months"])
        panel = r.get("panel")
        return (
            Decimal(r["low"]),
            Decimal(r["high"]),
            (panel["count"], Decimal(panel["median"])) if panel else None,
        )

    if any(signature(r) != signature(same[0]) for r in same[1:]):
        gaps.append(label + "同一時點有衝突，暫不使用")
        return None
    return max(same, key=lambda r: instant(r["obtained_at"]))


def band(row):
    lo, hi = Decimal(row["low"]), Decimal(row["high"])
    return {
        "low": fmt(lo),
        "high": fmt(hi),
        "mid": fmt((lo + hi) / 2),
        **{
            k: row[k]
            for k in ("provider", "source", "published_at", "obtained_at", "evidence_ids", "panel")
            if k in row
        },
    }


def gap(eps, reference):
    eps = Decimal(eps)
    low, high, mid = (Decimal(reference[k]) for k in ("low", "high", "mid"))
    return dict(
        model_eps=fmt(eps),
        consensus=reference,
        vs_mid=fmt(eps - mid),
        **({"vs_median": fmt(eps - Decimal(reference["panel"]["median"]))} if reference.get("panel") else {}),
        vs_low=fmt(eps - low),
        vs_high=fmt(eps - high),
        relation="above" if eps > high else "below" if eps < low else "within",
    )


def thresholds(model, eps, consensus):
    """Hold the remaining P&L fixed. No divide by zero when all operating income goes to tax."""
    after_tax = 1 - model["tax_rate"]
    result = {
        "eps_per_margin_point": fmt(model["revenue"] * Decimal(".01") * after_tax / model["diluted_shares"])
    }
    if consensus and after_tax:
        needed = (Decimal(consensus["mid"]) - Decimal(eps)) * model["diluted_shares"] / after_tax
        result["operating_income_to_consensus"] = fmt(needed)
        result["margin_to_consensus"] = fmt(model["gross_margin"] + needed / model["revenue"])
        result["margin_points_to_consensus"] = fmt(100 * needed / model["revenue"])
    return result


KEY = ("period_end", "duration", "scope", "basis", "currency")


def groups(report, issuer, cutoff):
    buckets = defaultdict(list)
    plan = (report.get("earnings") or {}).get("inputs", {})
    visible = {r["id"]: r for r in report.get("evidence", []) if _visible(r, report["as_of"])}

    def add(key, row):
        if key["period_end"] >= report["as_of"][:10] and key["scope"] == "consolidated":
            buckets[tuple(key[k] for k in KEY)].append(row)

    for r in report.get("baseline_feed", {}).get("rows", []):
        if r["issuer"] == issuer and instant(r["published_at"]) <= instant(r["obtained_at"]) < cutoff:
            add(r, r)

    def seen(ids, when):
        return bool(ids) and all(i in visible and instant(visible[i]["obtained_at"]) <= when for i in ids)

    for q in plan.get("quarters", []):
        when = instant(q["available_at"])
        if when < cutoff and seen(q["evidence_ids"], when):
            add(
                dict(
                    period_end=q["period_end"],
                    duration="quarter",
                    scope="consolidated",
                    basis=plan["basis"],
                    currency=plan["currency"],
                ),
                dict(kind="internal", quarter=q),
            )
    for category in ("references", "event_values"):
        for ref in plan.get(category, []):
            key = ref["key"]
            when = instant(ref["available_at"])
            event = category == "event_values"
            kind = ref["kind"]
            if (
                kind not in ("consensus", "issuer_guidance", "issuer_outlook")
                or key["metric"] not in ("revenue", "gross_margin", "eps")
                or not seen(ref["evidence_ids"], when)
                or (event and kind != "issuer_guidance")
                or (not event and when >= cutoff)
                or when > instant(report["as_of"])
            ):
                continue
            if kind == "consensus" and not ref.get("provider"):
                continue
            if (key["metric"] == "revenue" and Decimal(ref["low"]) <= 0) or (
                key["metric"] == "gross_margin" and Decimal(ref["high"]) > 1
            ):
                continue
            src = visible[ref["evidence_ids"][0]]
            add(
                key,
                dict(
                    kind="event_guidance" if event else kind,
                    metric=key["metric"],
                    low=ref["low"],
                    high=ref["high"],
                    provider=ref.get("provider") or ref["label"],
                    source=src["source"],
                    evidence_ids=ref["evidence_ids"],
                    published_at=ref["available_at"],
                    obtained_at=src["obtained_at"],
                ),
            )
    return buckets


def remaining_quarter(key, actual, eps, sales):
    """Translate a fixed FY target to the remaining diluted numerator. Do not add per-period EPS."""
    ytd = actual["nine_months"]
    shares = Decimal(ytd["diluted_shares"])
    earned = Decimal(ytd["diluted_numerator"])

    def needed(k):
        return fmt(Decimal(eps[k]) * shares - earned)

    amount = needed("mid")
    value = {
        "source": actual,
        "assumed_fy_diluted_shares": fmt(shares),
        "target_eps": eps["mid"],
        "required_diluted_numerator": amount,
        "required_at_low": needed("low"),
        "required_at_high": needed("high"),
        "predates_interim": instant(eps["published_at"]) < instant(actual["published_at"]),
        "per_million_shares": fmt(Decimal(eps["mid"]) * 1000000),
    }
    if sales and all(sales[k] == eps[k] for k in ("provider", "source", "published_at")):
        revenue = Decimal(sales["mid"]) - Decimal(ytd["revenue"])
        if revenue > 0:
            value["required_revenue"] = fmt(revenue)
    unit = key["currency"]
    year = key["period_end"][:4]
    value["question"] = (
        f"{key['issuer']} {year} 年若沿用前三季稀釋加權平均股數 {shares:,f} 股，"
        f"第四季對稀釋 EPS 分子的貢獻能否達 {Decimal(amount):,f} {unit}，使全年 EPS 達到 {eps['mid']} {unit}？"
    )
    return value


def calculate(key, rows, cutoff, timing):
    gaps = []
    refs = {}
    for kind in ("consensus", "issuer_guidance", "issuer_outlook", "event_guidance"):
        for metric in ("revenue", "gross_margin", "eps"):
            chosen = select(
                [r for r in rows if r["kind"] == kind and r["metric"] == metric],
                gaps,
                kind + " " + metric + " ",
            )
            if chosen:
                refs.setdefault(kind, {})[metric] = band(chosen)
    # Never use consensus as an independent estimate of the same EPS it is being tested against.
    q = next((r["quarter"] for r in rows if r["kind"] == "internal"), None)
    h = select([r for r in rows if r["kind"] == "history"], gaps, "去年同期")
    source = None
    model = {}
    if q:
        model = {
            k: Decimal(q[k])
            for k in ("gross_margin", "opex", "tax_rate", "diluted_shares", "other_after_tax")
        }
        model["revenue"] = sum(Decimal(x) for x in q["segment_revenue"].values())
        source = {
            "kind": "internal",
            "method": q["method"],
            "available_at": q["available_at"],
            "evidence_ids": q["evidence_ids"],
        }
    elif h:
        model = carry(h["history"])
        source = {**h, "method": "沿用去年同期營收、毛利率、營業費用、股數與稅後其他損益。稅率為模型假設。"}
    original = statement(model) if model else {}
    drivers = {}
    for metric in ("revenue", "gross_margin"):
        for kind in ("issuer_guidance", "issuer_outlook"):
            if ref := refs.get(kind, {}).get(metric):
                model[metric] = Decimal(ref["mid"])
                drivers[metric] = kind
                break
        if metric in model and metric not in drivers:
            drivers[metric] = source["kind"]
    values = (
        statement(model)
        if "gross_margin" in model and "revenue" in model
        else {k: fmt(v) for k, v in model.items()}
    )
    eps_ref = refs.get("consensus", {}).get("eps")
    out = dict(
        key=key,
        cutoff=cutoff.isoformat(),
        timing=timing,
        source=source,
        inputs={k: fmt(v) for k, v in model.items()},
        drivers=drivers,
        original=original,
        values=values,
        references=refs,
        gaps=gaps,
    )
    if eps_ref:
        products = [r for r in rows if r["kind"] == "product"]
        if len({(r["product"]["name"], r["product"]["unit"]) for r in products}) > 1:
            gaps.append("同一期間含不同品項或計量單位，請分開試算。")
        elif item := select(products, gaps, "量價成本"):
            out["product_source"] = item
        interim = select([r for r in rows if r["kind"] == "nine_months"], gaps, "前三季實績")
        if interim:
            out["remaining_quarter"] = remaining_quarter(
                key, interim, eps_ref, refs["consensus"].get("revenue")
            )
            if out["remaining_quarter"]["predates_interim"]:
                gaps.append("全年共識早於前三季實績，僅供檢驗原目標，須另查更新後的市場預期。")
        if eps_ref.get("panel"):
            prev = select(
                [
                    r
                    for r in rows
                    if r["kind"] == "consensus"
                    and r["metric"] == "eps"
                    and r.get("panel")
                    and r["provider"] == eps_ref["provider"]
                    and instant(r["published_at"]) < instant(eps_ref["published_at"])
                ],
                gaps,
                "前次 EPS 共識",
            )
            if prev:
                out["consensus_change"] = {
                    "previous": band(prev),
                    "delta": fmt(Decimal(eps_ref["mid"]) - Decimal(prev["low"])),
                }
    for kind in ("event_guidance", "issuer_guidance"):
        direct = refs.get(kind, {}).get("eps")
        if direct and eps_ref:
            out["issuer_eps_gap"] = {"kind": kind, "guidance": direct, **gap(direct["mid"], eps_ref)}
            break
    if "eps" in values and model["revenue"] > 0:
        out["sensitivity"] = thresholds(model, values["eps"], eps_ref)
        if eps_ref:
            out["eps_gap"] = gap(values["eps"], eps_ref)
    else:
        gaps.append("缺少完整的損益、稅率或股數基準，無法推算 EPS")
    if not eps_ref:
        gaps.append("無同口徑的具名 EPS 共識，不能判斷與市場預期的差額")
    return out


def event_update(row, anchor):
    """Event changes remain a separate column, including unverified news sensitivities."""
    inputs = {k: Decimal(v) for k, v in row["inputs"].items()}
    for metric in ("revenue", "gross_margin"):
        if metric in anchor:
            inputs[metric] = Decimal(anchor[metric]["mid"])
    if not {"revenue", "gross_margin"} <= inputs.keys():
        return
    values = statement(inputs)
    update = {
        "source": anchor,
        "values": values,
        "deltas": {
            k: fmt(Decimal(v) - Decimal(row["values"][k])) for k, v in values.items() if k in row["values"]
        },
    }
    eps_ref = row["references"].get("consensus", {}).get("eps")
    if "eps" in values:

        def bounds(key):
            ref = anchor.get(key)
            return (Decimal(ref["low"]), Decimal(ref["high"])) if ref else (inputs[key],)

        # All four corners matter for negative margins. This is not a probability interval.
        corners = [
            Decimal(statement(dict(inputs, revenue=r, gross_margin=g))["eps"])
            for r in bounds("revenue")
            for g in bounds("gross_margin")
        ]
        lo, hi = min(corners), max(corners)
        update["stress_eps"] = {"low": fmt(lo), "high": fmt(hi)}
        if eps_ref:
            update["eps_gap"] = gap(values["eps"], eps_ref)
            update["stress_eps"]["relation"] = (
                "above"
                if lo > Decimal(eps_ref["high"])
                else "below" if hi < Decimal(eps_ref["low"]) else "overlap"
            )
        if inputs["revenue"] > 0:
            update["sensitivity"] = thresholds(inputs, values["eps"], eps_ref)
    row["event_update"] = update


def matches_period(anchor, key):
    return (
        key["issuer"].casefold() == anchor["issuer"].casefold()
        and key["currency"] == anchor["currency"]
        and (
            (key["duration"] == "quarter" and anchor["quarter_end"] == key["period_end"])
            or (
                key["duration"] == "year"
                and not anchor["quarter_end"]
                and key["period_end"] == anchor["year"] + "-12-31"
            )
        )
    )


def excerpt_only(report, anchors, existing):
    """A labelled midpoint is still useful without a fiscal end, basis or EPS denominator."""
    grouped = defaultdict(list)
    for a in anchors:
        if not any(matches_period(a, k) for k in existing):
            grouped[(a["issuer"], a["year"], a["currency"], a["quarter_end"])].append(a)
    for (issuer, year, currency, quarter_end), items in grouped.items():
        if len({(a["revenue_bounds"], a["margin_bounds"]) for a in items}) != 1:
            continue
        a = items[0]
        model = {k: a[k] for k in ("revenue", "gross_margin")}
        yield dict(
            key=dict(
                issuer=issuer,
                period_end=None,
                period_label=quarter_end or year + " 年",
                duration="quarter" if quarter_end else "year",
                scope="consolidated",
                currency=currency,
                basis=None,
            ),
            timing="as_of",
            cutoff=report["as_of"],
            unverified=not a["evidence_id"],
            source=dict(
                kind="excerpt",
                method="同句指引兩個中點相乘，只作試算。",
                excerpt=a["excerpt"],
                evidence_ids=[a["evidence_id"]] if a["evidence_id"] else [],
            ),
            drivers={k: "excerpt" for k in model},
            inputs={k: fmt(v) for k, v in model.items()},
            original={},
            values=statement(model),
            references={},
            gaps=["須補期末、會計口徑、費用、稅率、股數與同口徑共識，才能比對 EPS。"],
        )


def build(report, anchors):
    feed = report.get("baseline_feed", {})
    plan = (report.get("earnings") or {}).get("inputs", {})
    issuer = feed.get("issuer", report["target"])
    cutoff = instant(plan.get("event_at") or feed.get("cutoff") or report["as_of"])
    timing = "pre_event" if plan.get("event_at") else feed.get("timing", "as_of")
    result = []
    with localcontext() as ctx:
        ctx.prec = 60
        buckets = groups(report, issuer, cutoff)
        for parts, rows in sorted(buckets.items()):
            key = dict(issuer=issuer, **dict(zip(KEY, parts)))
            record = calculate(key, rows, cutoff, timing)
            explicit = record["references"].get("event_guidance", {})
            if "revenue" in explicit or "gross_margin" in explicit:
                event_update(record, explicit)
            elif timing == "pre_event" and key["basis"] != "adjusted":
                candidates = [
                    a
                    for a in anchors
                    if not a["evidence_id"]
                    and matches_period(a, key)
                    and sum(matches_period(a, dict(issuer=issuer, **dict(zip(KEY, p)))) for p in buckets) == 1
                ]
                if len({(a["revenue_bounds"], a["margin_bounds"]) for a in candidates}) == 1:
                    a = candidates[0]
                    event_update(
                        record,
                        dict(
                            unverified_excerpt=a["excerpt"],
                            revenue={
                                "mid": fmt(a["revenue"]),
                                "low": fmt(a["revenue_bounds"][0]),
                                "high": fmt(a["revenue_bounds"][1]),
                            },
                            gross_margin={
                                "mid": fmt(a["gross_margin"]),
                                "low": fmt(a["margin_bounds"][0]),
                                "high": fmt(a["margin_bounds"][1]),
                            },
                        ),
                    )
            selected = record.get("event_update", record)
            sensitivity = selected.get("sensitivity", {})
            if "margin_to_consensus" in sensitivity:
                margin = fmt(100 * Decimal(sensitivity["margin_to_consensus"]))
                record["question"] = (
                    f"{issuer} {key['period_end']} 若營收為 {Decimal(selected['values']['revenue']):,f} {key['currency']}，"
                    f"其餘假設固定，毛利率能否達到 {margin}%，使稀釋 EPS 達到共識中點 "
                    f"{selected['eps_gap']['consensus']['mid']}？"
                )
            result.append(record)
        result.extend(excerpt_only(report, anchors, [r["key"] for r in result]))
    return result


def scenario_gap(baselines, key, rows):
    if "eps" not in rows:
        return None
    for b in baselines:
        if all(b["key"][k] == key.get(k) for k in ("issuer", *KEY)):
            if ref := b["references"].get("consensus", {}).get("eps"):
                return gap(rows["eps"]["revised"], ref)
    return None


class ImportBook(Book):
    event_at: AwareDatetime | None = None


def import_book(store, report_id, revision, request):
    report = store.revision(report_id, revision)
    as_of = instant(report["as_of"])
    fixed = (report.get("earnings") or {}).get("inputs", {}).get("event_at") or report.get(
        "baseline_event_at"
    )
    if not fixed and report.get("baseline_feed", {}).get("timing") == "pre_event":
        fixed = report["baseline_feed"]["cutoff"]
    cutoff = instant(fixed) if fixed else request.event_at or as_of
    if cutoff > as_of or (request.event_at and request.event_at != cutoff):
        raise EarningsError("事件時點不得晚於研究截點或與既有事件時點不同")
    candidates = eligible(request, report["event_text"], report["target"], cutoff)
    if not bind(report, candidates, cutoff, explicit=bool(fixed or request.event_at)):
        raise EarningsError("快照沒有唯一匹配的標的，或在截止前沒有可用的預估期間")
    report["revision_kind"] = "earnings_baseline"
    child = store.save_child(report_id, revision, report)
    return store.revision(report_id, child)


def panel_text(metric, ref):
    panel = ref.get("panel")
    if not panel:
        return f"{metric} {ref['low']} 至 {ref['high']}"
    stamp = f" · {panel['release_date']}" if panel.get("release_date") else ""
    return f"{metric} 平均 {ref['mid']}，中位數 {panel['median']}，{panel['count']} 份估計{stamp}"


def lines(rows):
    if not rows:
        return []
    lines = [
        "",
        "## 自動財報基準",
        "",
        "金額按原幣元，差額為模型 EPS 減共識中點。公司指引與同期財報獨立於市場共識。",
    ]
    for b in rows:
        k = b["key"]
        timing = "事件前" if b["timing"] == "pre_event" else "研究截點"
        lines.extend(
            [
                "",
                f"### {k['issuer']} · {k['period_end'] or k['period_label']} · {k['duration']} · {k['basis'] or '口徑待核'} · {k['currency']}",
                "",
                f"- 可得時點　{timing} · {b['cutoff']}",
            ]
        )
        if b["source"]:
            lines.append("- 基準方法　" + b["source"]["method"])
        for label, values in [("基準", b["values"]), ("事件試算", b.get("event_update", {}).get("values"))]:
            if values:
                summary = "、".join(
                    name
                    + " "
                    + (fmt(Decimal(values[key]) * 100) + "%" if key == "gross_margin" else values[key])
                    for key, name in (
                        ("revenue", "營收"),
                        ("gross_margin", "毛利率"),
                        ("gross_profit", "毛利"),
                        ("eps", "EPS"),
                    )
                    if key in values
                )
                lines.append(f"- {label}　{summary}")
        if b.get("unverified") or b.get("event_update", {}).get("source", {}).get("unverified_excerpt"):
            lines.append("- 事件試算使用待核文字，會計口徑須另查證。")
        for origin, items in b["references"].items():
            name = {
                "issuer_guidance": "公司指引",
                "issuer_outlook": "長期展望",
                "consensus": "具名共識",
                "event_guidance": "本次指引",
            }[origin]
            for metric, v in items.items():
                lines.append(f"- {name}　{panel_text(metric,v)} · {v['provider']} · {v['published_at']}")
        if rev := b.get("consensus_change"):
            lines.append(
                f"- 同來源 EPS 共識較前次 {rev['previous']['mid']} 變動 {rev['delta']}。樣本可能不同。"
            )
        if q := b.get("remaining_quarter"):
            lines.append("- 第四季門檻　" + q["question"])
            if q.get("required_revenue"):
                lines.append("- 達到同次全年營收目標還需 " + q["required_revenue"] + " " + k["currency"])
            lines.append(
                "- 股數每增加一百萬股，所需分子變動 " + q["per_million_shares"] + " " + k["currency"]
            )
            lines.append("- 前三季來源　" + q["source"]["source"])
        if direct := b.get("issuer_eps_gap"):
            lines.append("- 公司 EPS 指引中點減共識中點　" + direct["vs_mid"])
        if g := b.get("eps_gap"):
            lines.append("- 基準 EPS 減共識中點　" + g["vs_mid"])
        if g := b.get("event_update", {}).get("eps_gap"):
            lines.append("- 事件試算 EPS 減共識中點　" + g["vs_mid"])
        if bounds := b.get("event_update", {}).get("stress_eps"):
            lines.append(
                f"- 營收及毛利率區間端點的 EPS 壓力試算　{bounds['low']} 至 {bounds['high']}，不代表機率區間。"
            )
        for group in b.get("reverse_checks", []):
            lines.append("- 共識反推 · " + group.get("product", "合併損益") + "　" + group["notice"])
            if group.get("product"):
                lines.append(
                    f"  - 固定其餘產品毛利 {group['other_gross_profit']} 及營業費用 {group['fixed']['opex']} {group['currency']}。"
                )
            for check in group["checks"]:
                line = "優先查核" if check["priority"] else "查核"
                lines.append("  - " + line + "　" + check.get("question", "") + check["reason"])
                if bounds := check.get("bounds"):
                    lines.append(
                        f"    - 參考範圍 {bounds['low']} 至 {bounds['high']}，對應 EPS {check['eps_min']} 至 {check['eps_max']}。"
                    )
                if "falsifier" in check:
                    lines.append("    - " + check["public_check"] + "。" + check["falsifier"])
            if joint := group.get("joint"):
                lines.append(
                    f"  - 同時改變量價成本，EPS 範圍 {joint['eps_min']} 至 {joint['eps_max']}。"
                    + joint["note"]
                )
            if group.get("input_source"):
                lines.append("  - 產品資料　" + group["input_source"])
        if b.get("question"):
            lines.append("- 查核問題　" + b["question"])
        if s := b.get("sensitivity"):
            lines.append(f"- 毛利率上升 1 個百分點，EPS 增加 {s['eps_per_margin_point']}。")
            if "margin_to_consensus" in s:
                lines.append(
                    f"- 按基準營收，達到共識中點所需的毛利率為 {fmt(Decimal(s['margin_to_consensus'])*100)}%。"
                )
        lines.extend("- " + msg for msg in b["gaps"])
    return lines
