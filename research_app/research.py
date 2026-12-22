import re
from datetime import timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, localcontext

from .adapters import AdapterError
from . import competing, auto_questions, forecast_translation, enrichment, causal_graph
from .business_linkage import LinkedHypotheses, validate_linkages
from .earnings import complete_plan, render_earnings, validate_plan
from .hypothesis_tree import selected_context
from .hypothesis_shortlist import build_shortlist
from .scenario_research import ScenarioHypotheses, scenario_lines, verify_stance_cases
from .schema import CompanyExposure, TradeOpportunity

FORMULA_VERSION = 2
REPORT_VERSION = 9
MAX_TRADE_OPPORTUNITIES = 4

SUPPLY_ROLES = {
    "upstream": "上游關鍵供應商",
    "downstream": "下游客戶與需求",
    "alternative": "替代供應商與同業",
}
RELATION_STATUSES = {
    "disclosed_relationship": "已揭露產品關係",
    "candidate": "待確認的曝險對象",
    "comparable_only": "同業對照",
}
TRADE_DIRECTIONS = {"long_if": "條件式偏多", "short_if": "條件式偏空", "watch": "觀察"}


def company_key(name):
    return "".join(character for character in name.casefold() if character.isalnum())


def trade_opportunities(assessment, report, evidence):
    mentioned = company_key(report["event_text"])
    target = company_key(report["target"])
    eligible = {
        company_key(item.company): item for item in assessment.supply_chain
        if company_key(item.company) not in mentioned and company_key(item.company) != target
        and "匿名" not in item.company and "anonymous" not in item.company.casefold()
    }
    results = {}
    for idea in assessment.trade_opportunities:
        name = company_key(idea.company)
        if name not in eligible:
            continue
        exposure = eligible[name]
        claimed = set(idea.evidence_ids)
        if claimed - evidence.keys() or not claimed.intersection(exposure.evidence_ids):
            raise AdapterError("延伸交易機會須引用已驗證的供應鏈關係")
        if idea.direction != "watch" and exposure.status != "disclosed_relationship":
            raise AdapterError("待確認曝險或同業對照只能列為觀察")
        symbol, ref = idea.ticker, idea.listing_evidence_id
        if symbol or ref:
            source = evidence.get(ref)
            quoted = source and re.search(
                rf"(?<![A-Za-z0-9]){re.escape(symbol or '')}(?![A-Za-z0-9])", source["quote"]
            )
            if not symbol or not quoted or name not in company_key(source["quote"]):
                raise AdapterError("交易代號缺少同時列出公司與代號的可見證據")
        results.setdefault(name, idea)

    for name, exposure in eligible.items():
        if len(results) == MAX_TRADE_OPPORTUNITIES:
            break
        if name in results:
            continue
        results[name] = TradeOpportunity(
            company=exposure.company, direction="watch", earnings_path=exposure.transmission,
            catalyst=exposure.public_check, trigger="待公開資料確認受影響產品與規模後，再評估方向。",
            invalidation="若公開資料確認事件未影響該公司的對應產品，移出事件觀察清單。",
            evidence_gap=f"{exposure.materiality} {exposure.gap}",
            ticker=None, listing_evidence_id=None, evidence_ids=exposure.evidence_ids,
        )
    gap = None
    if not results:
        gap = (
            "目前的公司證據只涵蓋已點名或未具名的對象。需要其他具名供應鏈公司的公開來源。"
            if assessment.supply_chain else "缺少截止時點可用、可連結研究標的與其他具名公司的產品關係證據。"
        )
    return {
        "trade_opportunities": [idea.model_dump() for idea in results.values()],
        "trade_opportunities_gap": gap,
    }


def complete_supply_chain(assessment, report, cited_text):
    known = {company_key(item.company) for item in assessment.supply_chain}
    target = company_key(report["target"])
    for edge in report["supply_edges"]:
        if len(assessment.supply_chain) == 6:
            break
        parties = (company_key(edge["supplier"]), company_key(edge["customer"]))
        ref = edge["evidence_id"]
        if target not in parties or edge["status"] != "evidenced" or ref not in cited_text:
            continue
        downstream = parties[0] == target
        side = edge["customer"] if downstream else edge["supplier"]
        company = side.removeprefix("虛構")
        key = company_key(company)
        if not key or key in known or key not in cited_text[ref]:
            continue
        assessment.supply_chain.append(CompanyExposure(
            company=company, role="downstream" if downstream else "upstream", status="candidate",
            product_scope=edge["product"],
            relationship=f"輸入資料的供應路徑為 {edge['supplier']} → {edge['customer']}，來源可核對公司名稱。",
            transmission="若事件影響這項產品的訂單或交付，可能沿買賣關係影響收入或成本。",
            materiality="待確認訂單規模與公司營收占比。",
            public_check="查雙方財報或公告是否揭露對應產品的訂單及交付。",
            gap="供應方向、涉案料號與實際交付仍待確認。", evidence_ids=[ref],
        ))
        known.add(key)


def calculate(inputs):
    with localcontext() as ctx:
        ctx.prec = 50
        contribution = inputs.price_per_lot - inputs.variable_cost_per_lot
        revenue = inputs.price_per_lot * inputs.lots
        total_contribution = contribution * inputs.lots
        operating_profit = total_contribution - inputs.fixed_cost
        taxable = operating_profit if inputs.full_tax_shield else max(operating_profit, 0)
        net_income = operating_profit - taxable * inputs.tax_rate
        eps = net_income / inputs.diluted_shares
        break_even = 0 if inputs.fixed_cost == 0 else None
        min_profitable = None
        if contribution > 0:
            ratio = inputs.fixed_cost / contribution
            break_even = int(ratio.to_integral_value(rounding=ROUND_CEILING))
            min_profitable = int(ratio.to_integral_value(rounding=ROUND_FLOOR)) + 1
        return {
            "formula_version": FORMULA_VERSION,
            "incremental_revenue": str(revenue),
            "incremental_gross_profit": str(total_contribution),
            "incremental_contribution": str(total_contribution),
            "incremental_tax": str(taxable * inputs.tax_rate),
            "incremental_operating_profit": str(operating_profit),
            "incremental_net_income": str(net_income),
            "incremental_eps": format(eps.normalize(), "f"),
            "break_even_lots": break_even,
            "min_profitable_lots": min_profitable,
            "operating_impact": (
                "增加" if operating_profit > 0 else "減少" if operating_profit < 0 else "持平"
            ),
        }


def document_evidence(doc):
    return [
        {
            "id": f"{doc.id}:{paragraph}", "document_id": doc.id, "paragraph": paragraph,
            "source": doc.source, "quote": quote, "synthetic": doc.synthetic, "kind": doc.kind,
            "text_format": doc.text_format, "availability_basis": doc.availability_basis,
            "published_at": doc.published_at.isoformat(), "obtained_at": doc.obtained_at.isoformat(),
        }
        for paragraph, quote in sorted(doc.paragraphs.items())
    ]


def disclosed_calculations(event, visible):
    # A visible ID is not evidence that the claimed operand is in its paragraph.
    # Use the same exact amount/unit matcher as the downstream analyst note.
    from .analyst_note import canonical, mentioned

    results = []
    for calculation in event.reported_calculations:
        value, baseline = calculation.value, calculation.baseline
        refs = list(dict.fromkeys((value.evidence_id, baseline.evidence_id)))
        if set(refs) - visible.keys() or value.unit != baseline.unit:
            continue
        if any(canonical(item.value, item.unit) not in mentioned(visible[item.evidence_id]["quote"])
               for item in (value, baseline)):
            continue
        if calculation.operation != "difference" and not baseline.value:
            continue
        first, second = f"{value.value:,f}", f"{baseline.value:,f}"
        difference = f"({first} − {second})"
        with localcontext() as ctx:
            ctx.prec = 50
            if calculation.operation == "difference":
                amount = value.value - baseline.value
                formula, unit = difference, value.unit
            else:
                numerator = value.value if calculation.operation == "share" else value.value - baseline.value
                amount = (numerator / baseline.value * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                left = first if calculation.operation == "share" else difference
                formula, unit = f"{left} ÷ {second} × 100%", "%"
        approximate = value.approximate or baseline.approximate
        results.append({
            "id": calculation.id, "label": calculation.label, "value": format(amount, "f"),
            "unit": unit, "formula": formula, "approximate": approximate,
            "operands": [value.model_dump(mode="json"), baseline.model_dump(mode="json")],
            "evidence_ids": refs,
        })
    return results


def build_context(event, inputs=None):
    evidence = [
        item for doc in event.documents
        if max(doc.published_at, doc.obtained_at) <= event.as_of
        for item in document_evidence(doc)
    ]
    visible = {item["id"] for item in evidence}
    edges = []
    for edge in event.supply_edges:
        if edge.valid_from and event.as_of < edge.valid_from:
            continue
        if edge.valid_until and event.as_of >= edge.valid_until:
            continue
        if edge.evidence_id in visible:
            edges.append({**edge.model_dump(mode="json"), "status": "evidenced"})
        else:
            edges.append({
                "supplier": edge.supplier, "customer": edge.customer, "product": edge.product,
                "status": "unknown", "evidence_id": None,
            })

    inputs = inputs if inputs is not None else event.financial_inputs
    if inputs and (
        inputs.evidence_id not in visible
        or (event.research_target and inputs.target != event.research_target)
        or (event.research_horizon and inputs.quarter != event.research_horizon)
    ):
        inputs = None
    claims = []
    for item in evidence:
        is_scenario = item["kind"] == "scenario"
        claim_id = f"{'scenario' if is_scenario else 'fact'}:{item['id']}"
        claim = {
            "id": claim_id, "kind": "assumption" if is_scenario else "fact",
            "text": item["quote"], "evidence_id": item["id"],
        }
        if is_scenario:
            claim["assumption_id"] = claim_id
        claims.append(claim)
    claims.append({
        "id": "unverified_impact", "kind": "assumption", "assumption_id": "impact_mechanism",
        "text": "事件的傳導機制與獲利影響待查。",
    })
    for index, edge in enumerate(edges, 1):
        if edge["status"] == "unknown":
            claims.append({
                "id": f"supply:{index}", "kind": "assumption", "assumption_id": f"supply:{index}",
                "text": f"{edge['supplier']} → {edge['customer']}（{edge['product']}）的供應關係待查。",
            })

    report = {
        "event_text": event.event_text, "as_of": event.as_of.astimezone(timezone.utc).isoformat(),
        "target": inputs.target if inputs else event.research_target or "由事件與可見證據識別",
        "horizon": inputs.quarter if inputs else event.research_horizon or "依事件與可見證據識別",
        "evidence": evidence, "supply_edges": edges, "claims": claims,
        "disclosed_calculations": disclosed_calculations(
            event, {item["id"]: item for item in evidence if item["kind"] == "disclosure"},
        ),
        "valuation": {"gaps": [
            "缺少截止時點的股價、可比基準及市場共識，無法判斷市場已反映多少。",
            "估值仍需基準獲利與可辯護的估值倍數。",
        ]},
    }
    return apply_financial_scenario(report, inputs)


def apply_financial_scenario(report, inputs):
    outputs = calculate(inputs) if inputs else None
    claims = [claim for claim in report["claims"] if claim["id"] not in {"lots", "eps"}]
    if inputs:
        claims.extend([
            {"id": "lots", "kind": "assumption", "assumption_id": "lots",
             "text": f"假設 {inputs.lots:,} 批在本季交付並全數認列。"},
            {"id": "eps", "kind": "model_result", "calculation_id": "incremental_eps",
             "text": f"單季稀釋 EPS 增量 {Decimal(outputs['incremental_eps']):+f} {inputs.currency}。"},
        ])
    return {
        **report, "claims": claims, "model_inputs": inputs.model_dump(mode="json") if inputs else None,
        "model_outputs": outputs,
    }


def build_report(event, adapter, inputs=None, *, discovery=None, memory=None):
    report = build_context(event, inputs)
    if event.earnings_plan is not None:
        validate_plan(event.earnings_plan, event.as_of, report["evidence"])
    populate_hypotheses(event, report, adapter)
    return finish_report(event, adapter, report, discovery, memory=memory)


def populate_hypotheses(event, report, adapter, *, rejected=None):
    """Fill the hypothesis sections using the same evidence and validation on each pass."""
    context = {key: report[key] for key in ("event_text", "as_of", "target", "horizon", "supply_edges")}
    context["evidence"] = [item for item in report["evidence"] if item["kind"] != "scenario"]
    visible = {item["id"] for item in context["evidence"]}
    context["claims"] = [
        claim for claim in report["claims"]
        if claim["id"] not in {"lots", "eps"} and claim.get("evidence_id", "") in visible | {""}
    ]
    if event.industry:
        context["industry"] = True
    if rejected:
        context["rejected_proposals"] = rejected
    reviewed = getattr(adapter, "prompt_version", None) in (17, 18, 19, 20)
    if reviewed:
        generated, report["competition"] = competing.collect(adapter, context)
        if not event.research_target and not report["model_inputs"]:
            report["target"] = report["competition"]["target"]
    else:
        generated = adapter.hypotheses(context)
    hypotheses = generated.hypotheses
    ids = {claim["id"] for claim in context["claims"]}
    for hypothesis in hypotheses:
        if set(hypothesis.claim_ids) - ids:
            raise AdapterError("模型假說使用了不存在或不可見的主張引用")
        if (
            (event.research_target or report["model_inputs"]) and hypothesis.target != report["target"]
        ) or (
            (event.research_horizon or report["model_inputs"]) and hypothesis.horizon != report["horizon"]
        ):
            raise AdapterError("模型假說的標的或期間與研究範圍不符")
    limits = [entry.evidence_id for entry in generated.assessment.evidence_limits]
    if set(limits) - visible or len(set(limits)) != len(limits):
        raise AdapterError("模型摘要使用了不存在、不可見或重複的證據引用")
    if visible and not limits and not reviewed:
        raise AdapterError("模型摘要須說明對核心證據的判讀")
    if any(set(check.evidence_ids) - visible for check in generated.assessment.public_checks):
        raise AdapterError("公開查核點使用了不存在或不可見的證據引用")
    cited_text = {item["id"]: company_key(item["quote"]) for item in context["evidence"]}
    for exposure in generated.assessment.supply_chain:
        if set(exposure.evidence_ids) - visible:
            raise AdapterError("供應鏈公司使用了不存在或不可見的證據引用")
        name = company_key(exposure.company)
        if not name or not any(name in cited_text[ref] for ref in exposure.evidence_ids):
            raise AdapterError(f"供應鏈公司未見於所引來源：{exposure.company}")
    by_stance = {hypothesis.stance: hypothesis for hypothesis in hypotheses}
    if len(by_stance) != len(hypotheses) or (not reviewed and not {"bull", "bear"} <= by_stance.keys()):
        raise AdapterError("模型必須分別提供一項多方及空方假說")
    for field in ("target", "horizon"):
        values = {getattr(hypothesis, field) for hypothesis in hypotheses}
        if reviewed and not values:
            continue
        if len(values) != 1:
            raise AdapterError("多空假說須使用相同的研究標的與期間")
        report[field] = values.pop()
    for field in ("mechanism", "prediction"):
        if ("bull" in by_stance and "bear" in by_stance and
                getattr(by_stance["bull"], field) == getattr(by_stance["bear"], field)):
            raise AdapterError("多方與空方必須提出可區分的機制及預測")
    report["hypotheses"] = [hypothesis.model_dump() for hypothesis in hypotheses]
    complete_supply_chain(generated.assessment, report, cited_text)
    report["assessment"] = generated.assessment.model_dump()
    report["assessment"].update(trade_opportunities(
        generated.assessment, report, {item["id"]: item for item in context["evidence"]},
    ))
    if isinstance(generated, LinkedHypotheses):
        evidence = {item["id"]: item for item in context["evidence"]}
        report["business_linkages"], report["business_linkage_gap"] = validate_linkages(
            generated, report, evidence, company_key,
        )
    if isinstance(generated, ScenarioHypotheses):
        report["stance_cases"] = verify_stance_cases(generated, report, context["evidence"], company_key)
    report["adapter"] = adapter.identity
    report["report_version"] = REPORT_VERSION


def finish_report(event, adapter, report, discovery, *, memory=None):
    if discovery is not None:
        report["discovery"] = discovery
    if event.earnings_plan is not None:
        report["earnings"] = complete_plan(event.earnings_plan, event.as_of, report, adapter)
    competing.attach(report)
    hints = []
    if getattr(adapter, "prompt_version", None) in (18, 19, 20):
        if memory:
            hints = memory.hints(report["target"], report["event_text"])
        auto_questions.attach(
            report, adapter, event.perspective_count, guidance=hints,
            industry_mode=event.industry, economic_selection=event.economic_selection,
        )
    report["hypothesis_shortlist"] = build_shortlist(report)
    if "auto_questions" not in report and event.perspective_count and report.get("competition", {}).get("calls") != 0:
        if not hasattr(adapter, "perspective_questions"):
            raise AdapterError("主動多立場提問需要模型模式；離線範例請將組數設為 0。")
        question_context = selected_context(report, []) | {"perspective_count": event.perspective_count}
        report["perspective_questions"] = adapter.perspective_questions(question_context).model_dump()["groups"]
    forecast_translation.attach(report)
    if event.v21_enrichment:
        enrichment.attach(report, adapter)
    if memory:
        # Attach source-bearing material after question generation and enrichment.
        report["world_memory"] = memory.select(report["target"], report["horizon"], prompt_guidance=hints)
        forecast_translation.attach(report)
    if (mode := causal_graph.configured()) != "off":
        causal_graph.attach(report, adapter, mode)
    report["markdown"] = render(report)
    return report


def financial_lines(inputs, outputs, source):
    if not inputs:
        return ["缺少相符且有時點可見來源的財務輸入，維持定性判斷。"]
    currency = inputs["currency"]
    rows = [
        ("增量營收", "交付認列批數 × 每批售價", "incremental_revenue"),
        ("變動成本", "交付認列批數 × 每批變動成本", None),
        ("增量貢獻利益", "增量營收 − 變動成本", "incremental_contribution"),
        ("增量營業利益", "增量貢獻利益 − 新增固定支出", "incremental_operating_profit"),
        ("增量所得稅", "依增量營業利益及上述稅盾假設計算", "incremental_tax"),
        ("增量稅後盈餘", "增量營業利益 − 增量所得稅", "incremental_net_income"),
        ("稀釋 EPS 增量", "增量稅後盈餘 ÷ 稀釋流通股數", "incremental_eps"),
    ]
    tax_rate = Decimal(inputs["tax_rate"]) * 100
    tax_shield = "虧損稅盾可全額使用" if inputs["full_tax_shield"] else "虧損情境不認列稅盾"
    variable_cost = Decimal(inputs["variable_cost_per_lot"]) * inputs["lots"]
    lines = [
        f"- 數量假設為 {inputs['lots']:,} 批，本季全數交付並認列。參數來源為 {source}。",
        f"- 每批售價 {Decimal(inputs['price_per_lot']):,f}、每批變動成本 "
        f"{Decimal(inputs['variable_cost_per_lot']):,f}、"
        f"季內新增固定支出 {Decimal(inputs['fixed_cost']):,f}，均以 {currency} 計。",
        f"- 稅率 {tax_rate.normalize():f}%，稀釋流通股數 {inputs['diluted_shares']:,} 股，{tax_shield}。",
        "- 此模型只橋接事件的增量影響。公司全季基準 EPS、產品組合、營運資金及資本支出未納入。",
        "", "| 項目 | 計算口徑 | 情境結果 |", "|---|---|---:|",
    ]
    for label, formula, key in rows:
        value = Decimal(outputs[key]) if key else variable_cost
        unit = f"{currency}/股" if key == "incremental_eps" else currency
        lines.append(f"| {label} | {formula} | {value:+,f} {unit} |")
    return lines


def shortlist_lines(report, cite):
    shortlist = report.get("hypothesis_shortlist")
    if shortlist is None:
        return []
    labels = {"business_linkages": "連動業務", "hypotheses": "主假說", "stance_cases": "多立場情境"}
    stances = {"bull": "多方", "base": "基準", "bear": "空方", "wait": "觀望"}
    candidates = {item["id"]: item for item in shortlist["candidates"]}
    selected = [candidates[key] for key in shortlist["selected_ids"] if key in candidates]
    remaining = [item for key, item in candidates.items() if key not in shortlist["selected_ids"]]
    note = ("V16 依預設先驗與查核前的聯合效用選取，允許保留判斷。查核後的選擇請見聯合決策。"
            if shortlist["selection_method"] == "joint_prior" else
            "依原稿欄位順序整理，先列至多三項；完整候選與原始假說保留。引用可追溯，推論待覆核。")
    if "competition" in report:
        note = "V17 僅列已覆核的假說。間接指標無法單獨判定成因。"
    lines = ["", "## 跨欄假說清單", "", note, ""]

    def card_lines(item):
        source = labels.get(item["source_field"], item["source_field"])
        title = item["title"] or f"{source} · {stances.get(item['stance'], item['stance'])}"
        lines = [f"**{title}**（`{item['id']}`）", "",
                 f"- 原稿位置　{source}，" + "、".join(f"`{path}`" for path in item["source_paths"]),
                 f"- 標的／期間　{item['target']}／{item['horizon']}"]
        for key, label in (("mechanism", "傳導機制"), ("condition", "條件／查核時機"),
                           ("baseline", "比較基準"), ("financial_effect", "財務影響"),
                           ("public_check", "公開查核"), ("prediction", "可驗證預測"),
                           ("invalidation", "推翻條件")):
            if item.get(key):
                lines.append(f"- {label}　{item[key]}")
        if "flip" in item:
            for k, label in (("rival", "競爭解釋"), ("discriminator", "判別觀察"), ("flip", "損益翻轉"),
                             ("check_now", "立即查核"), ("reason", "覆核意見")):
                lines.append(f"- {label}　{item[k]}")
            tag = "代理指標" if item["proxy"] else "直接指標"
            lines.append(f"- {tag}　{competing.rule_label(item['test'])}，覆核日 {item['review_by']}")
        if item["assumption_ids"]:
            lines.append("- 待查假設　" + "、".join(f"`{key}`" for key in item["assumption_ids"]))
        lines.extend(["- 引文　" + "、".join(cite(ref) for ref in item["evidence_ids"]), ""])
        return lines

    for item in selected:
        lines.extend(card_lines(item))
    if not candidates:
        lines.extend(["本版本沒有具備可解析點時揭露引文的候選；請查閱原假說與待查事項。", ""])
    if remaining:
        lines.extend(["### 其餘候選", ""])
        for item in remaining:
            lines.extend(card_lines(item))
    if shortlist["gaps"]:
        lines.extend(["### 待查事項", ""])
        lines.extend(f"- {item['text']}" for item in shortlist["gaps"])
        lines.append("")
    return lines


def render(report):
    inputs, outputs = report["model_inputs"], report["model_outputs"]
    assessment = report["assessment"]
    model = report["adapter"]
    generator = f"`{model['mode']}`"
    if model.get("model"):
        generator += f"（`{model['model']}`）"
    anchor_ids = {
        item["id"]: f"evidence-{index}" for index, item in enumerate(report["evidence"], 1)
    }
    claim_anchors = {
        claim["id"]: f"claim-{index}" for index, claim in enumerate(report["claims"], 1)
    }

    def cite(ref):
        return f"[`{ref}`](#{anchor_ids[ref]})"

    lines = [
        "# 事件研究報告", "",
        f"- 標的／研究期間為 **{report['target']}／{report['horizon']}**。",
        f"- 截止時點為 {report['as_of']}，生成模式為 {generator}。",
        "- **研究結論為觀望**。待確認事件對公司營運的傳導與現價隱含預期。",
        f"- **核心判斷**　{assessment['thesis']}",
        f"- **首要待證**　{assessment['key_gap']}",
        f"- **下一個查核點**　{assessment['next_check']}",
    ]
    if bridge := report.get("earnings", {}).get("revenue_bridge"):
        quarter = next(row for row in report["earnings"]["quarters"] if row["period_end"] == bridge["period_end"])
        value = quarter["scenarios"]["base"]["revised"]
        currency = report["earnings"]["inputs"]["currency"]
        lines.append(f"- **第二預測季財務影響**　截至 {bridge['period_end']} 的基準營收 "
                     f"{Decimal(value['revenue']) / 1_000_000:,.1f} 百萬 {currency}，"
                     f"稀釋 EPS 為 {Decimal(value['eps']):,.2f} {currency}／股。")
        material = sorted(bridge["adjustments"], key=lambda item: abs(Decimal(item["value"])), reverse=True)[:2]
        for item in material:
            refs = "、".join(cite(ref) for ref in item["evidence_ids"])
            lines.append(f"  - {item['segment']}　查核 {item['public_check']}。反證 {item['falsifier']}。{refs}")
    if inputs:
        eps = Decimal(outputs["incremental_eps"])
        positive = outputs["min_profitable_lots"]
        threshold = (
            f"認列至少 {positive:,} 批才會產生正的增量營業利益"
            if positive is not None else "此成本結構無法產生正的增量營業利益"
        )
        lines.append(
            f"- **情境結果**　假設本季交付並認列 {inputs['lots']:,} 批，"
            f"稀釋 EPS 增量 **{eps:+f} {inputs['currency']}/股**。其他假設固定時，{threshold}。"
        )
        no_loss = outputs["break_even_lots"]
        if no_loss is not None:
            lines.append(f"- 最低不虧損量為 **{no_loss:,} 批**。")
    if branch := report.get("branch_summary"):
        lines.append(
            f"- 相對母版 {branch['parent_revision']}，認列量 {branch['prior_lots']:,} → "
            f"{inputs['lots']:,} 批，稀釋 EPS 增量差 **"
            f"{Decimal(report['incremental_eps_delta']):+f} {inputs['currency']}/股**。"
        )
    if supply := report.get("supply_research"):
        from . import supply_research
        lines.extend(supply_research.lines(supply, cite))
    if report.get("auto_questions"):
        lines.extend(auto_questions.lines(report["auto_questions"]))
    else:
        lines.extend(competing.summary_lines(report))
        lines.extend(shortlist_lines(report, cite))
    if memory := report.get("world_memory"):
        from . import world_memory
        lines.extend(world_memory.lines(memory))
    if active := report.get("v27") or report.get("v24") or report.get("v23") or report.get("v22"):
        from . import active_forecast
        lines.extend(active_forecast.lines(active))
    lines.extend(enrichment.lines(report.get("v21")))
    lines.extend(forecast_translation.lines(report.get("forecast_translation")))
    lines.extend(causal_graph.lines(report))
    if checks := assessment["public_checks"]:
        lines.extend(["", "## 公開查核點", ""])
        for check in checks:
            refs = "、".join(cite(ref) for ref in check["evidence_ids"])
            lines.append(
                f"- **{check['metric']}**　從{check['source_to_watch']}查核（{check['window']}）。"
                f"{check['impact_on_thesis']} {refs}"
            )
    lines.extend(["", "## 供應鏈公司分析", ""])
    for role, label in SUPPLY_ROLES.items():
        exposures = [item for item in assessment["supply_chain"] if item["role"] == role]
        lines.extend([f"### {label}", ""])
        if not exposures:
            lines.extend(["目前可見來源未提供足以列名的公司。", ""])
        for item in exposures:
            refs = "、".join(cite(ref) for ref in item["evidence_ids"])
            lines.extend([
                f"- **{item['company']}**（{RELATION_STATUSES[item['status']]}，{item['product_scope']}）",
                f"  - 來源支持的關係　{item['relationship']} {refs}",
                f"  - 事件傳導　{item['transmission']}",
                f"  - 財務重要性　{item['materiality']}",
                f"  - 公開查核與缺口　{item['public_check']} {item['gap']}",
                "",
            ])
    lines.extend(["## 延伸交易機會", ""])
    lines.append("以下為未在收件敘述中點名的供應鏈公司。方向取決於觸發條件，估值、行情與可執行性仍需查核。")
    if assessment.get("trade_opportunities_gap"):
        lines.extend(["", assessment["trade_opportunities_gap"], ""])
    for idea in assessment["trade_opportunities"]:
        security = f"{idea['ticker']} {cite(idea['listing_evidence_id'])}" if idea["ticker"] else "上市工具待確認"
        refs = "、".join(cite(ref) for ref in idea["evidence_ids"])
        lines.extend([
            "", f"### {idea['company']}｜{TRADE_DIRECTIONS[idea['direction']]}", "",
            f"- 交易標的　{security}",
            f"- 財務傳導　{idea['earnings_path']} {refs}",
            f"- 公開催化劑　{idea['catalyst']}",
            f"- 觸發條件　{idea['trigger']}",
            f"- 失效條件　{idea['invalidation']}",
            f"- 交易前待查　{idea['evidence_gap']}",
        ])
    lines.extend(["", "## 事件與證據判讀", "", f"收件敘述（待核）　{report['event_text']}", ""])
    if (discovery := report.get("discovery")) and "supply_research" not in report:
        actions = sum(stage["web_actions"] for stage in discovery["rounds"])
        accepted = sum(stage["accepted"] for stage in discovery["rounds"])
        if discovery["mode"] == "historical_replay":
            lines.extend(["搜尋為事後歷史回放。日期級來源以 UTC 日末作為可得時點代理。", ""])
        completed = sum(s.get("status") != "failed" for s in discovery["rounds"])
        if completed < len(discovery["rounds"]):
            lines.append("產業關係補查未完成，僅保留先前取得的來源。")
        lines.extend([
            f"完成 {completed} 輪來源搜尋，記錄 {actions} 項工具操作，納入 {accepted} 份來源。",
            "",
        ])
    limits = assessment["evidence_limits"]
    if not limits:
        lines.append("截止時點缺乏可判讀的來源。")
    for item in limits:
        lines.append(f"- {cite(item['evidence_id'])} {item['limit']}")
    if report["supply_edges"]:
        lines.extend(["", "### 供應關係", ""])
        for edge in report["supply_edges"]:
            source = cite(edge["evidence_id"]) if edge["evidence_id"] else "待查"
            lines.append(f"- {edge['supplier']} → {edge['customer']}（{edge['product']}）　{source}")
    lines.extend([
        "", "## 多空假說與查核", "",
        "推翻假說需要相反證據。必要紀錄未取得時，假說仍待驗證。", "",
    ])
    for h in report["hypotheses"]:
        refs = "、".join(f"[`{ref}`](#{claim_anchors[ref]})" for ref in h["claim_ids"])
        lines.extend([
            "### " + {"bull": "多方", "bear": "空方", "wait": "觀望"}[h["stance"]], "",
            f"- 傳導機制　{h['mechanism']}", f"- 查核時機　{h['catalyst']}",
            f"- 可驗證預測　{h['prediction']}", f"- 推翻條件　{h['invalidation']}",
            f"- 依據　{refs}", "",
        ])
    lines.extend(scenario_lines(report, cite))
    if "business_linkages" in report:
        lines.extend(["## 連動業務假說", ""])
        for path in report["business_linkages"]:
            origin_refs = "、".join(cite(ref) for ref in path["origin_evidence_ids"])
            affected_refs = "、".join(cite(ref) for ref in path["affected_evidence_ids"])
            stance = {"bull": "多方", "bear": "空方"}[path["linked_stance"]]
            lines.extend([
                f"### {path['origin_business']} → {path['affected_company']} · {path['affected_business']}", "",
                f"- 關聯假說　{stance}",
                *([f"- 排序理由　{path['ranking_reason']}"] if path.get("ranking_reason") else []),
                f"- 起點證據　{origin_refs}", f"- 受影響業務證據　{affected_refs}",
                f"- 傳導與必要條件　{path['mechanism']} {path['condition']}",
                f"- 基準與財務影響　{path['baseline']} {path['financial_effect']}",
                f"- 其他解釋　{path['alternative_explanation']}",
                f"- 公開查核　{path['public_source']}，{path['observation_period']}的{path['metric']}。"
                f"預測：{path['prediction']} 覆核期限 {path['deadline']}。",
                f"- 推翻條件　{path['invalidation']}", "",
            ])
        if gap := report.get("business_linkage_gap"):
            lines.extend([f"**待查**　{gap}", ""])
    lines.extend(["## 財務橋接", "", *financial_lines(
        inputs, outputs, cite(inputs["evidence_id"]) if inputs else None,
    ), ""])
    if "earnings" in report:
        lines.extend(render_earnings(report["earnings"], cite))
    else:
        lines.extend(["## 市場預期與估值", ""])
        baselines = report.get("forecast_translation", {}).get("baselines", [])
        if any(b["references"].get("consensus") for b in baselines):
            lines.append("- 具名共識只反映獲利或營運預期。判斷股價已反映多少，仍需當時股價與可辯護的估值倍數。")
        else:
            lines.extend(f"- {gap}" for gap in report["valuation"]["gaps"])
    lines.extend(["", "## 主張索引", ""])
    summaries = {item["id"] for item in report["evidence"] if item["text_format"] == "summary"}
    for claim in report["claims"]:
        identifier = claim["id"]
        label = {"fact": "來源原句", "assumption": "待查假設", "model_result": "情境計算"}[claim["kind"]]
        if identifier == "lots" or identifier.startswith("scenario:"):
            label = "情境假設"
        elif claim.get("evidence_id") in summaries:
            label = "來源摘要"
        source = f"（{cite(claim['evidence_id'])}）" if claim.get("evidence_id") else ""
        lines.append(f'- <a id="{claim_anchors[identifier]}"></a> `{identifier}` {label}　{claim["text"]}{source}')
    lines.extend(["", "## 來源與時點", ""])
    for item in report["evidence"]:
        identifier = item["id"]
        label = "虛構，" if item["synthetic"] else ""
        label += {"scenario": "情境假設", "disclosure": "來源揭露", "unspecified": "提供的資料"}[item["kind"]]
        text_label = "來源摘要" if item["text_format"] == "summary" else "原文"
        basis = item["availability_basis"]
        if basis == "replay_day_end":
            timing = f'歷史可得時點代理 {item["obtained_at"]}。'
        elif basis == "vendor_point_in_time":
            timing = f'提供者共識快照時點 {item["published_at"]}。實際匯入時點另存於報告版本。'
        elif basis == "search_observed":
            timing = f'公開日期（依搜尋摘要）{item["published_at"][:10]}，搜尋取得 {item["obtained_at"]}。'
        elif basis == "search_undated":
            timing = f'文件未標示發布日期，搜尋取得 {item["obtained_at"]}。'
        else:
            timing = f'公開 {item["published_at"]}，取得 {item["obtained_at"]}。'
        lines.extend([
            f'- <a id="{anchor_ids[identifier]}"></a> `{identifier}` {item["source"]} '
            f'第 {item["paragraph"]} 段（{label}）',
            f'  - {timing}',
            f'  - {text_label}　{item["quote"]}',
        ])
    if report.get("perspective_questions") and "auto_questions" not in report:
        lines.extend(["", "## 多立場研究問題"])
        for group in report["perspective_questions"]:
            check = group["check"]
            lines.extend(["", f"### {group['stance']}", f"- 待驗前提：{group['premise']}",
                          f"- 主問：{group['question']}", f"- 反問：{group['counter_question']}",
                          f"- 查核：{check['source']}／{check['metric']}／{check['period']}",
                          "- 依據：" + ("、".join(group["evidence_ids"]) or "僅依事件描述，前提待查")])
            for row in group["expectations"]:
                lines.append(f"- {row['explanation']}：若觀察到{row['expected']}，判斷更新為{row['update']}")
    return "\n".join(lines) + "\n" + render_followups(report)


def render_followups(report):
    lines = []
    evidence = {item["id"]: item for item in report["evidence"]}
    for followup in report.get("evidence_followups", []):
        answer = followup["answer"]
        heading = "追問補搜" if followup.get("added_evidence_ids") else "業務連動追問"
        lines.extend(["", f"## {heading}", "", followup["question"], "", answer["answer"], ""])
        for ref in answer["evidence_ids"]:
            item = evidence[ref]
            label = f"[{ref}]({item['source']})" if item["source"].startswith("https://") else f"`{ref}`"
            lines.append(f"- {label}　{item['quote']}")
        if answer["gaps"]:
            lines.extend(f"- 待查　{gap}" for gap in answer["gaps"])
    return "\n".join(lines) + "\n" if lines else ""
