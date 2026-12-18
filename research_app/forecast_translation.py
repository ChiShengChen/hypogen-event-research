"""Bridge research questions to falsifiable statement estimates without another model call."""

from datetime import date, datetime
from decimal import Decimal, localcontext
import re
from typing import Annotated, Literal
from unicodedata import normalize

from pydantic import AwareDatetime, Field, ValidationError, model_validator

from . import earnings_baseline, reverse_consensus
from .earnings_baseline import fmt as number
from .auto_finance import _MARGIN, _REVENUE, _num, _unit, _visible
from .earnings import EarningsError, calculate_earnings, operating_numbers
from .schema import (
    Amount,
    Document,
    EarningsPlan,
    ForecastRegistration,
    IssuerForecastKey,
    Nonempty,
    Rate,
    Schema,
)

VERSION = 4
NOTICE = "先比同公司、同期間與同口徑的數字，再查機制。命中財報區間不能單獨證明因果。"
LABELS = {
    "revenue": "營收",
    "gross_margin": "毛利率",
    "gross_profit": "毛利",
    "opex": "營業費用",
    "operating_income": "營業利益",
    "net_income": "淨利",
    "eps": "稀釋 EPS",
}
SCENARIOS = {"bear": "空方", "base": "中性", "bull": "多方"}
ROUTES = {
    "equipment": (
        "operating_income",
        "直線折舊下，當期折舊節省 = 資本化採購折讓 ÷ 耐用期數 × 當期使用比例",
        "買方合約折讓、資本化金額、可使用日與折舊年限，不能把設備降價全算成當季獲利",
    ),
    "attach_rate": (
        "revenue",
        "配套營收 = 已認列系統數 × 每套配件數 × 採用率 × 配件淨價",
        "同機型採用率、配件數、單價和認列量，排除已含在系統售價的部分",
    ),
    "inventory": (
        "revenue",
        "受限量 = max(0, 補貨前需求量 − 可用庫存 − 合格到貨量)，再扣除季內可追回的出貨",
        "各廠日耗用、可用庫存、首批足量到貨日與季內補交量，分開計算車廠及零件廠",
    ),
    "margin": ("gross_margin", "毛利 = 認列營收 × 毛利率", "同期間營收、毛利率與產品組合"),
    "price": (
        "gross_profit",
        "毛利 = 認列量 × (折讓後淨售價 − 單位銷貨成本)",
        "認列量、折讓後淨價與單位成本",
    ),
    "cost": ("operating_income", "營業利益變動 = 毛利變動 − 營業費用變動", "成本歸屬、可轉嫁金額與當期費用"),
    "volume": (
        "revenue",
        "營收變動 = 新認列量 × 新淨價 − 原認列量 × 原淨價",
        "當期已認列數量與淨價，扣除替代及取消量",
    ),
    "timing": (
        "revenue",
        "當期營收變動 = (提前認列量 − 遞延認列量) × 淨價",
        "驗收條件、跨期數量、淨價與轉入期",
    ),
    "other": (
        "operating_income",
        "營業利益 = 認列營收 × 毛利率 − 營業費用",
        "可歸因的營收、毛利率或費用變化",
    ),
}


def route(text):
    for key, pattern in (
        ("equipment", r"購買.{0,18}設備.{0,50}(續約|議價|折讓|折扣|採購價)"),
        ("attach_rate", r"每(?:種|套).{0,20}(?:合格配置|必須採用)|配套率|attach rate"),
        ("inventory", r"庫存.{0,36}(?:起算日|補貨日|耗用量|互調|日耗)"),
        ("margin", r"毛利率|gross margin"),
        ("price", r"售價|單價|折讓|降價|議價|折扣|報價|price|discount"),
        ("cost", r"成本|費用|減值|賠償|cost|expense"),
        ("timing", r"延後|遞延|驗收|認列|提前|delay|recognition"),
        ("volume", r"轉單|取代|訂單|移轉|供貨|出貨|銷量|產能|替代|交貨|volume|shipment"),
    ):
        if re.search(pattern, text, re.I):
            return key
    return "other"


def bridge(before, after):
    rows = {}
    for key in LABELS:
        if key in before and key in after:
            a, b = number(Decimal(before[key])), number(Decimal(after[key]))
            rows[key] = {"baseline": a, "revised": b, "delta": number(Decimal(b) - Decimal(a))}
    return rows


def unique(refs):
    return list(dict.fromkeys(ref for ref in refs if ref))


def questions(report):
    auto = report.get("auto_questions") or {}
    for item in auto.get("selected", []):
        yield "selected", item
    for pending in auto.get("pending", []):
        if pending.get("lead"):
            yield "pending", pending["lead"]
    for item in (report.get("supply_research") or {}).get("paths", []):
        yield "supply", item
    refs = {c["id"]: c.get("evidence_id") for c in report.get("claims", [])}
    for item in report.get("hypotheses", []):
        yield "hypothesis", {
            **item,
            "question": item["prediction"],
            "period": item["horizon"],
            "scope": item["target"],
            "source": item["catalyst"],
            "flip": item["invalidation"],
            "evidence_ids": unique(refs.get(key) for key in item["claim_ids"]),
        }

def question_card(origin, item):
    driver = route(" ".join([item.get("driver", ""), item["question"], item["mechanism"]]))
    metric, formula, inputs = ROUTES[driver]
    return dict(
        origin=origin,
        question=item["question"],
        mechanism=item["mechanism"],
        **({"baseline": item["baseline"]} if item.get("baseline") else {}),
        rival=item.get("rival"),
        stance=item.get("stance"),
        scope=item.get("scope") or item.get("affected"),
        period=item.get("period") or item.get("when"),
        evidence_ids=item.get("evidence_ids", []),
        public_check=item.get("source") or item.get("check"),
        falsifier=item.get("flip") or item.get("profit_flip") or item.get("counter_question"),
        driver=driver,
        metric=metric,
        formula=formula,
        status="needs_inputs",
        missing=["同公司、同口徑的財報基準及期末日", inputs],
    )


def guidance(report):
    """A narrow, unambiguous annual or dated quarterly range in one sentence. Never promote pasted text to evidence."""
    sources = [
        (row["id"], row["quote"]) for row in report.get("evidence", []) if _visible(row, report.get("as_of"))
    ]
    sources.append((None, report.get("event_text", "")))
    for ref, raw in sources:
        text = re.sub(r"\s+", " ", normalize("NFKC", raw))
        for m in _REVENUE.finditer(text):
            lead = re.search(
                r"(?:^|[。!?】]) *([\w.&-]{2,36}?) *指引 *(?:截至 *)?(20[0-9]{2})"
                r"(?: *年 *(?:全年 *)?|(-[01][0-9]-[0-3][0-9]) *(?:止 *)?(?:的 *)?單季 *)$",
                text[: m.start()],
            )
            margin = _MARGIN.match(text, m.end())
            if not (
                lead and margin and margin["kind"] == "毛利率" and margin["high"] and m["n2"] and _unit(m)
            ):
                continue
            issuer, year, end = lead.groups()
            if end:
                try:
                    if date.fromisoformat(year + end) < date.fromisoformat(report["as_of"][:10]):
                        continue
                except ValueError:
                    continue
            if not re.match(re.escape(issuer) + r"(?:$|[\s,，。:：、(（])", report["target"], re.I) or int(
                year
            ) < int(report["as_of"][:4]):
                continue
            currency = {"美元": "USD", "歐元": "EUR", "新台幣": "TWD", "新臺幣": "TWD", "日圓": "JPY"}.get(
                m["u2"]
            )
            scale = {None: 1, "百萬": 10**6, "億": 10**8, "兆": 10**12}.get(m["m2"])
            if not currency or not scale or m["p1"] or m["p2"]:
                continue
            lo, hi = _num(m["n1"]) * scale, _num(m["n2"]) * scale
            low, high = _num(margin["low"]) / 100, _num(margin["high"]) / 100
            if not (0 < lo <= hi and 0 <= low <= high <= 1):
                continue
            yield dict(
                issuer=issuer,
                year=year,
                quarter_end=year + end if end else None,
                currency=currency,
                revenue_bounds=(lo, hi),
                margin_bounds=(low, high),
                revenue=(lo + hi) / 2,
                gross_margin=(low + high) / 2,
                evidence_id=ref,
                excerpt=text[lead.start(1) : margin.end()],
            )


def sensitivity(card, anchors):
    if card["driver"] != "margin" or card["origin"] != "selected":
        return
    matches = [
        a
        for a in anchors
        if not a["quarter_end"]
        and a["year"] in (card["period"] or "")
        and re.match(re.escape(a["issuer"]) + r" *(全公司|合併)", card["scope"] or "", re.I)
    ]
    if len({(a["currency"], a["revenue"], a["gross_margin"]) for a in matches}) != 1:
        return
    a = matches[0]
    r, g = a["revenue"], a["gross_margin"]
    if g < Decimal(".01"):
        return
    card.update(
        status="sensitivity",
        issuer=a["issuer"],
        currency=a["currency"],
        period_end_label=a["year"] + " 年",
        assumption="合用兩個指引中點，固定營收，毛利率下調 1 個百分點。僅作壓力測試。",
        source_excerpt=a["excerpt"],
        evidence_ids=unique([*card["evidence_ids"], a["evidence_id"]]),
        reference_kind="disclosure" if a["evidence_id"] else "unverified_text",
        rows=bridge(
            dict(revenue=r, gross_margin=g, gross_profit=r * g),
            dict(revenue=r, gross_margin=g - Decimal(".01"), gross_profit=r * (g - Decimal(".01"))),
        ),
        missing=["確認來源與會計口徑", "另定可驗證的假說幅度與容許誤差"],
    )


def without_link(report, skip):
    """Hold all inputs except this link fixed, including EPS assumptions and other links."""
    plan = EarningsPlan.model_validate(report["earnings"]["inputs"])
    plan = plan.model_copy(update={"driver_links": [l for l in plan.driver_links if l.id != skip["id"]]})
    other = calculate_earnings(
        plan,
        datetime.fromisoformat(report["as_of"]),
        report["evidence"],
        hypotheses=report["hypotheses"],
        claims=report["claims"],
    )
    result = {}
    for q in other["quarters"]:
        period = q["period_end"]
        if entry := q["scenarios"].get(skip["scenario"]):
            result[period] = entry["revised"]
        else:
            base = next(row for row in plan.quarters if row.period_end.isoformat() == period)
            profile = next((row for row in plan.eps_assumptions if row.period_end == base.period_end), None)
            with localcontext() as ctx:
                ctx.prec = 50
                result[period] = operating_numbers(base, profile=profile)
    return result


def primary(rows):
    return next(
        (
            key
            for key in ("revenue", "gross_margin", "operating_income", "eps", "gross_profit")
            if rows[key]["delta"] != "0"
        ),
        "revenue",
    )


def plan_cards(report):
    """Keep original scenario numbers. Marginal link effects are already included in the totals."""
    plan = report.get("earnings")
    if not plan:
        return
    inputs = plan["inputs"]
    removed = {}
    failures = {}
    for l in plan.get("driver_audit", []):
        try:
            removed[l["id"]] = without_link(report, l)
        except (EarningsError, ValidationError) as error:
            # Other adjustments can depend on this one, e.g. a cost offset needed to keep opex nonnegative.
            failures[l["id"]] = str(error)
    for q in plan["quarters"]:
        period = q["period_end"]
        base = next(b for b in inputs["quarters"] if b["period_end"] == period)
        for name, values in q["scenarios"].items():
            drivers = [d for d in inputs["drivers"] if d["period_end"] == period and d["scenario"] == name]
            links = [
                {**link, "effect": effect}
                for link in plan.get("driver_audit", [])
                if link["scenario"] == name
                for effect in link["effects"]
                if effect["period_end"] == period
            ]
            other_sources = []
            for profile in inputs.get("eps_assumptions", []):
                if profile["period_end"] == period:
                    for item in [
                        profile["tax_rate"],
                        profile["diluted_shares"],
                        profile["recurring_nonoperating"],
                        *profile["one_offs"],
                    ]:
                        other_sources.extend(item["evidence_ids"])
            if inputs.get("calibrate_guidance") or inputs.get("revenue_bridge"):
                for event in inputs.get("event_values", []):
                    if event["key"]["period_end"] == period:
                        other_sources.extend(event["evidence_ids"])
            if (revenue_bridge := inputs.get("revenue_bridge")) and revenue_bridge["period_end"] == period:
                for category in ("history", "adjustments", "operating_signals", "residual_inputs"):
                    for item in revenue_bridge.get(category, []):
                        other_sources.extend(item["evidence_ids"])
            refs = unique(
                [
                    *base["evidence_ids"],
                    *(ref for d in drivers + links for ref in d["evidence_ids"]),
                    *other_sources,
                ]
            )
            common = dict(
                status="scenario",
                scenario=name,
                scope="consolidated",
                period=period,
                period_end=period,
                duration="quarter",
                currency=inputs["currency"],
                basis=inputs["basis"],
                evidence_ids=refs,
                formula="毛利 = 營收 × 毛利率，營業利益 = 毛利 − 營業費用，稀釋 EPS = 淨利 ÷ 稀釋股數",
            )
            for link in links:
                if link["id"] in failures:
                    continue
                rows = bridge(removed[link["id"]][period], values["revised"])
                yield dict(
                    **common,
                    origin="link",
                    link_id=link["id"],
                    stance=link["hypothesis_stance"],
                    question=link["hypothesis_summary"],
                    mechanism=link["assumption"],
                    baseline_method=f"同一{SCENARIOS[name]}情境移除 {link['id']}，其他輸入保持不變",
                    assumption="只切換此假說。各假說可能交互影響，差額不可相加。",
                    public_check=link["public_check"],
                    falsifier=link["falsifier"],
                    metric=primary(rows),
                    rows=rows,
                    missing=[],
                )
            rows = bridge(q["baseline"], values["revised"])
            yield dict(
                **common,
                origin="plan",
                question=f"{report['target']} {period} {SCENARIOS[name]}情境",
                mechanism=" / ".join([*(l["assumption"] for l in links), *(d["rationale"] for d in drivers)])
                or "依季度模型重算",
                public_check="同季度合併損益表及收入認列附註",
                falsifier="實績落在修正區間外，重新核對各驅動假設。",
                baseline_method=base["method"],
                baseline_at=base["available_at"],
                assumption="整體情境，已含各項連結影響。" if links else "整體情境，尚未歸因到單一假說。",
                metric=primary(rows),
                rows=rows,
                missing=[
                    f"無法單獨移除 {l['id']}，{failures[l['id']]}" for l in links if l["id"] in failures
                ],
            )


def build(report):
    cards = list(plan_cards(report))
    seen = set()
    anchors = list(guidance(report))
    for origin, item in questions(report):
        key = (item["question"], item.get("stance") if origin == "hypothesis" else None)
        if key in seen:
            continue
        seen.add(key)
        card = question_card(origin, item)
        sensitivity(card, anchors)
        if origin == "hypothesis":
            card["scenario_ids"] = [
                f"F{i}"
                for i, c in enumerate(cards, 1)
                if c["origin"] == "link" and c["stance"] == item["stance"]
            ]
            if card["scenario_ids"]:
                card.update(status="linked", missing=[])
        cards.append(card)
    baselines = earnings_baseline.build(report, anchors)
    for baseline in baselines:
        if checks := reverse_consensus.automatic(baseline):
            baseline["reverse_checks"] = checks
    for card in cards:
        if card["status"] == "scenario":
            reference = earnings_baseline.scenario_gap(
                baselines, dict(card, issuer=report["target"]), card["rows"]
            )
            if reference:
                card["eps_gap"] = reference
    return {
        "baselines": baselines,
        "version": VERSION,
        "notice": NOTICE,
        "cards": [{"id": f"F{i}", **c} for i, c in enumerate(cards, 1)],
    }


def attach(report):
    report["forecast_translation"] = build(report)
    if "v21" in report:
        from .enrichment import refresh
        refresh(report)
    # Append only after optional V21 cards, preserving their identifiers and digests.
    cards = report["forecast_translation"]["cards"]
    seen = {card.get("question") for card in cards}
    for item in (report.get("world_memory") or {}).get("leads", []):
        if item["question"] not in seen:
            cards.append(dict(id=f"F{len(cards)+1}", **question_card("memory", item)))
            seen.add(item["question"])


def display(key, value, delta=False):
    n = Decimal(value)
    if key == "gross_margin":
        return number(n * 100) + (" 個百分點" if delta else "%")
    return format(n, ",f")


def lines(data):
    if not data:
        return []
    result = earnings_baseline.lines(data.get("baselines"))
    if not data["cards"]:
        return result
    result.extend(["", "## 假說與財報預估", "", NOTICE, ""])
    for c in data["cards"]:
        tag = {
            "needs_inputs": "待補數字",
            "linked": "已連結",
            "sensitivity": "敏感度",
            "scenario": "季度情境",
        }[c["status"]]
        if c["origin"] in ("pending", "supply", "memory"):
            tag = "待查線索"
        result.extend([f"### {c['id']} · {tag} · {c['question']}", "", c["formula"]])
        if c.get("baseline"):
            result.append("- 原比較基準　" + c["baseline"])
        if c.get("mechanism"):
            result.append("- 機制　" + c["mechanism"])
        if c.get("rival"):
            result.append("- 另一解釋　" + c["rival"])
        if c.get("evidence_ids"):
            result.append("- 來源段落　" + "、".join(c["evidence_ids"]))
        if c.get("scenario_ids"):
            result.append("對照情境 " + "、".join(c["scenario_ids"]))
        if c.get("rows"):
            result.extend(
                [
                    f"{c.get('period_end_label',c['period'])} · {c['currency']} · {c.get('basis','口徑待核')} · {c['assumption']}"
                ]
            )
            if c.get("baseline_method"):
                result.append("基準　" + c["baseline_method"])
            if c.get("reference_kind") == "unverified_text":
                result.append("來源為貼上文字，待核對。")
            if c.get("source_excerpt"):
                result.append("原文　" + c["source_excerpt"])
            for key, row in c["rows"].items():
                result.append(
                    f"- {LABELS[key]}　{display(key,row['baseline'])} → {display(key,row['revised'])}（差額 {display(key,row['delta'],True)}）"
                )
        if g := c.get("eps_gap"):
            result.append(f"- 修正 EPS 減共識中點　{g['vs_mid']} · {g['consensus']['provider']}")
        if c["missing"]:
            result.append("- 待補　" + "、".join(c["missing"]))
        for key, title in (("public_check", "查核"), ("falsifier", "改判條件")):
            if c.get(key):
                result.append(f"- {title}　{c[key]}")
        result.append("")
    return result


Positive = Annotated[Amount, Field(gt=0)]
Nonnegative = Annotated[Amount, Field(ge=0)]


class Units(Schema):
    recognized: Nonnegative
    net_price: Nonnegative
    unit_cogs: Nonnegative


class Model(Schema):
    """All amounts are in absolute currency, rates are fractions. No implicit zero for omitted inputs."""

    revenue: Positive
    gross_margin: Annotated[Amount, Field(le=1)]
    opex: Nonnegative | None = None
    tax_rate: Rate | None = None
    diluted_shares: Positive | None = None
    other_after_tax: Amount | None = None
    opex_delta: Amount | None = None
    revenue_delta: Amount | None = None
    margin_delta: Amount | None = None
    before: Units | None = None
    after: Units | None = None

    @model_validator(mode="after")
    def validate_inputs(self):
        units = (self.before, self.after)
        changes = (self.revenue_delta, self.margin_delta)
        if not (
            (all(v is not None for v in units) and all(v is None for v in changes))
            or (all(v is None for v in units) and all(v is not None for v in changes))
        ):
            raise ValueError("請填前後兩組量價成本，或同時填營收差額和毛利率變化，兩種不可混用")
        if (self.opex is None) != (self.opex_delta is None):
            raise ValueError("費用和費用差額須一起填寫，假設不變請明填 0")
        eps = [self.tax_rate, self.diluted_shares, self.other_after_tax]
        if any(v is not None for v in eps) and (self.opex is None or any(v is None for v in eps)):
            raise ValueError("EPS 需營業費用、稅率、稀釋股數和其他稅後損益")
        return self


class AnalystCase(Schema):
    key: IssuerForecastKey
    baseline_source: Nonempty
    assumption: Nonempty
    falsifier: Nonempty
    model: Model
    evidence_ids: list[Nonempty] = Field(default_factory=list, max_length=30)
    disclosure: Document | None = None


class Translation(Schema):
    card_id: Nonempty
    metric: Literal["revenue", "gross_margin", "gross_profit", "operating_income", "eps"]
    tolerance: Nonnegative
    case: AnalystCase | None = None


class Freeze(Translation):
    deadline: AwareDatetime
    resolution_source: Nonempty
    purpose: Literal["live", "historical_replay"]


def model_rows(model):
    with localcontext() as ctx:
        ctx.prec = 60
        r0, g0 = model.revenue, model.gross_margin
        gp0 = r0 * g0
        if model.before:
            old, new = model.before, model.after
            sales0 = old.recognized * old.net_price
            sales1 = new.recognized * new.net_price
            if sales0 > r0 or old.recognized * old.unit_cogs > r0 - gp0:
                raise EarningsError("受影響產品的基準營收或銷貨成本超過財報總額")
            r1 = r0 + sales1 - sales0
            gp1 = gp0 + sales1 - sales0 + old.recognized * old.unit_cogs - new.recognized * new.unit_cogs
            formula = "其餘產品固定，替換該產品認列量 × 淨價及認列量 × 單位銷貨成本"
        else:
            r1 = r0 + model.revenue_delta
            gp1 = r1 * (g0 + model.margin_delta)
            formula = "修正毛利 = (基準營收 + 營收差額) × (原毛利率 + 毛利率變化)"
        if r1 <= 0 or gp1 > r1:
            raise EarningsError("修正營收須大於零且毛利率不可高於 100%")
        pair = []
        for revenue, gp, revised in ((r0, gp0, False), (r1, gp1, True)):
            values = dict(revenue=revenue, gross_profit=gp, gross_margin=gp / revenue)
            if model.opex is not None:
                opex = model.opex + (model.opex_delta if revised else 0)
                if opex < 0:
                    raise EarningsError("營業費用不可為負")
                op = gp - opex
                values.update(opex=opex, operating_income=op)
                if model.diluted_shares is not None:
                    net = op * (1 - model.tax_rate) + model.other_after_tax
                    values.update(net_income=net, eps=net / model.diluted_shares)
            pair.append(values)
        if model.diluted_shares is not None:
            formula += "。稅率、股數與稅後其他損益固定，虧損假設可認列完整稅盾"
        return bridge(*pair), formula


def view(report):
    return report.get("forecast_translation") or build(report)


def preview(report, request):
    data = view(report)
    card = next((c for c in data["cards"] if c["id"] == request.card_id), None)
    if not card:
        raise EarningsError("這個版本沒有指定的假說")
    metric = request.metric
    case = request.case
    evidence = {r["id"]: r for r in report.get("evidence", [])}
    if case:
        if card["origin"] in {"plan", "link"}:
            raise EarningsError("季度情境已綁定財報模型，請先建立盈利修正子版或選研究假說試算")
        key = case.key.model_dump(mode="json")
        if card["status"] == "sensitivity" and (
            key["duration"] != "year"
            or key["period_end"][:4] != card["period_end_label"][:4]
            or key["currency"] != card["currency"]
            or key["scope"] != "consolidated"
            or key["issuer"].casefold() != card["issuer"].casefold()
        ):
            raise EarningsError("全年敏感度只能接同公司、同年度、同幣別的合併預估")
        if key["metric"] != metric:
            raise EarningsError("試算與查核指標須一致")
        if key["period_end"] < report["as_of"][:10]:
            raise EarningsError("財報期末早於研究時點")
        rows, formula = model_rows(case.model)
        refs = list(case.evidence_ids)
        if doc := case.disclosure:
            from .research import document_evidence

            if len(doc.paragraphs) != 1 or any(r.get("document_id") == doc.id for r in evidence.values()):
                raise EarningsError("補充來源須使用新文件編號並指定唯一引用段落")
            (row,) = document_evidence(doc)
            if row["id"] in evidence:
                raise EarningsError("補充來源編號重複")
            evidence[row["id"]] = row
            refs.append(row["id"])
        if any(not _visible(evidence.get(ref, {}), report["as_of"]) for ref in refs):
            raise EarningsError("引用必須是原稿截止時已可取得的真實披露")
        assumption, falsifier = case.assumption, case.falsifier
        source = case.baseline_source
    elif card["status"] == "scenario":
        key = {k: card[k] for k in ("period_end", "duration", "scope", "currency", "basis")}
        key["metric"] = metric
        key["issuer"] = report["target"]
        refs = card["evidence_ids"]
        rows, formula = card["rows"], card["formula"]
        assumption, falsifier = card["mechanism"], card["falsifier"]
        source = card["baseline_method"]
    else:
        raise EarningsError("尚無可登記情境，請補齊基準和修正假設。敏感度及待查線索不能直接登記")
    if metric not in rows:
        raise EarningsError("缺少該指標所需的費用、稅率或股數等假設")
    if metric == "gross_margin" and request.tolerance > 1:
        raise EarningsError("毛利率誤差使用小數，1 個百分點請填 0.01")
    row = rows[metric]
    a, b = Decimal(row["baseline"]), Decimal(row["revised"])
    t = request.tolerance
    if a == b:
        raise EarningsError("兩種情境在該指標預測相同，請改選可區分的指標")

    def interval(x):
        return {"low": number(x - t), "high": number(x + t)}

    break_even = None
    if case and case.model.before and case.model.opex_delta is not None:
        old, new = case.model.before, case.model.after
        if new.net_price > new.unit_cogs:
            with localcontext() as ctx:
                ctx.prec = 60
                needed = old.recognized * (old.net_price - old.unit_cogs) + case.model.opex_delta
                break_even = number(max(Decimal(0), needed / (new.net_price - new.unit_cogs)))
    eps_gap = earnings_baseline.scenario_gap(data.get("baselines", []), key, rows)
    reverse = reverse_consensus.manual(key, case.model, eps_gap["consensus"]) if case and eps_gap else []
    result = dict(
        **({"reverse_checks": reverse} if reverse else {}),
        eps_gap=eps_gap,
        break_even_recognized=break_even,
        version=data["version"],
        target=report["target"],
        card_id=card["id"],
        origin=card["origin"],
        question=card["question"],
        mechanism=card["mechanism"],
        rival=card.get("rival"),
        public_check=card["public_check"],
        original_evidence_ids=card["evidence_ids"],
        key=key,
        formula=formula,
        rows=rows,
        assumption=assumption,
        baseline_source=source,
        falsifier=falsifier,
        evidence_ids=unique(refs),
        inputs=request.model_dump(mode="json", include={"card_id", "case", "metric", "tolerance"}),
        baseline_band=interval(a),
        revised_band=interval(b),
        overlap=abs(a - b) <= 2 * t,
        notice=NOTICE,
    )
    if card.get("v21_id"):
        from .enrichment import financial_fields
        result["v21"] = dict(id=card["v21_id"], **financial_fields(card, card.get("supplement"), result))
    return result


def register(store, report_id, revision, request):
    report = store.revision(report_id, revision)
    result = preview(report, request)
    if request.case:
        issuer = result["key"]["issuer"].casefold()
        sources = {r["id"]: r["quote"] for r in report["evidence"]}
        passages = [sources[k] for k in request.case.evidence_ids]
        if request.case.disclosure:
            passages.extend(request.case.disclosure.paragraphs.values())
        if passages and not any(issuer in text.casefold() for text in passages):
            raise EarningsError("請引述含查核公司名稱的公開段落，避免把其他公司的數字套入假說")
    if not result["evidence_ids"]:
        raise EarningsError("登記前請附一段截止時已可得的公開披露，僅有貼文可先試算")
    try:
        spec = ForecastRegistration(
            key=result["key"],
            **result["revised_band"],
            deadline=request.deadline,
            resolution_source=request.resolution_source,
            evidence_ids=result["evidence_ids"],
            purpose=request.purpose,
        )
    except ValidationError as error:
        raise EarningsError("請檢查截止日與預測區間是否有效") from error
    return store.register_forecast(report_id, revision, spec, translation=result)


def compare(translation, outcome, actual):
    if outcome not in ("hit", "miss"):
        return {"verdict": "not_comparable", "reason": outcome}
    band = translation["baseline_band"]
    in_base = Decimal(band["low"]) <= actual <= Decimal(band["high"])
    in_revised = outcome == "hit"
    verdict = {
        (False, True): "revised_only",
        (True, False): "baseline_only",
        (True, True): "both",
        (False, False): "neither",
    }
    row = translation["rows"][translation["key"]["metric"]]
    return dict(
        verdict=verdict[in_base, in_revised],
        actual=number(actual),
        baseline_error=number(actual - Decimal(row["baseline"])),
        revised_error=number(actual - Decimal(row["revised"])),
        notice=NOTICE,
    )
