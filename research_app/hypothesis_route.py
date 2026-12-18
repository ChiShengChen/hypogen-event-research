"""Plan one falsifiable check on an original question or a versioned causal ledger.

An unpriced draft is a structural checklist. Only a registered plan defines the
distribution required to compare expected information gains. No external reads.
"""

import re
from datetime import datetime
from decimal import Decimal as D
from decimal import localcontext
from math import fsum

from pydantic import Field, model_validator

from . import active_forecast, joint, risk_budget
from . import causal_graph as graph
from . import causal_model as model
from . import causal_session as ledger
from .earnings import EarningsError
from .earnings_baseline import fmt
from .enrichment import digest
from .schema import Nonempty, Schema


class Route(Schema):
    card_id: Nonempty | None = None
    key: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    version: int | None = Field(default=None, strict=True, ge=0)
    budget: int = Field(default=2, strict=True, ge=0, le=24)
    max_cost_eps: model.Nonnegative | None = None

    @model_validator(mode="after")
    def source(self):
        if (self.card_id is None) == (self.key is None):
            raise ValueError("請指定一張原題或一筆登記")
        if self.key and self.version is None:
            raise ValueError("已登記的假說須提供最新查證版本")
        if self.card_id and (self.version is not None or self.max_cost_eps is not None):
            raise ValueError("未登記的原題尚無查證版本與費用假設")
        return self


def candidate(n, reason, *, gain=None, net=None, cost=None, eligible=True):
    return {
        "node_id": n.id,
        "role": n.role,
        "claim": n.claim,
        "question": n.check,
        "metric": n.metric,
        "unit": n.unit,
        "falsifier": n.falsifier,
        "reason": reason,
        "gain_brier": gain,
        "net_eps": net,
        "cost_eps": cost,
        "eligible": eligible,
        "parents": n.parents,
    }


def result(card, budget, candidates, *, used=0, spent=None, stop=None, **extra):
    remaining = max(0, budget - used)
    if not stop and not remaining:
        stop = "查證名額已用完"
    if stop:
        for row in candidates:
            row["eligible"] = False
    choice = next((row for row in candidates if row["eligible"]), None)
    if choice is None and not stop:
        stop = "剩下的項目已查過、超出費用上限或無法降低不確定性"
    data = dict(
        card_id=card["id"],
        original_sha256=digest(card),
        question=card["question"],
        period=card.get("period"),
        public_check=card.get("public_check"),
        rival=card.get("rival"),
        budget=budget,
        used=used,
        remaining=remaining,
        spent_eps=fmt(spent) if spent is not None else None,
        action="ask" if choice else "stop",
        stop=stop,
        next=choice,
        candidates=candidates,
        **extra,
    )
    return dict(**data, fingerprint=digest(data))


def original_graph(card):
    """Preserve the author's observable, comparison and falsifier before trying keyword templates."""
    question = card["question"]
    rival = card.get("rival") or "既有趨勢即可解釋同樣的變化"
    scope = card.get("scope") or "與原題一致的對象及口徑"
    period = card.get("period") or "原題指定期間"
    baseline = card.get("baseline") or "假設事件未發生，其餘條件相同"
    check = card["public_check"].strip()
    # Legacy hypothesis cards use the catalyst field as a timing hint, not a proposed test.
    if card.get("origin") == "hypothesis" or check.startswith(("https://", "http://")):
        gap = active_forecast.gaps(card)
        check = f"{gap['question']} 核對{gap['inputs']}。原題線索為「{check}」。"
    effect = card.get("falsifier") or "若同口徑增量被其他成本抵銷，主張不成立"
    metric = card.get("stance") or question
    return graph.Graph(
        nodes=[
            graph.Claim(
                id="observable",
                role="main",
                parents=[],
                claim=("原題的必要觀察成立 · " + question)[:1600],
                mechanism=card["mechanism"][:1600],
                metric=metric[:1600],
                unit="依原題",
                check=check[:1600],
                falsifier=(
                    "若相同範圍的直接觀測與原題前提相反，推翻此前提。未披露時保留未知。"
                ),
                rival=rival[:1600],
            ),
            graph.Claim(
                id="effect",
                role="main",
                parents=["observable"],
                claim="扣除替代解釋後，原題的財務影響仍成立",
                mechanism=card["mechanism"][:1600],
                metric="相對基準的損益增量",
                unit="依財報",
                check=f"按同口徑重算增量。比較基準為「{baseline}」。"[:1600],
                falsifier=effect[:1600],
                rival=rival[:1600],
            ),
            graph.Claim(
                id="rival",
                role="alternative",
                parents=[],
                claim=rival[:1600],
                mechanism="即使主因成立，另一種原因也可能同時存在",
                metric="相同口徑的對照差異",
                unit="依原題",
                check=f"在「{scope}」與「{period}」下找未受影響的可比對照，核對「{rival}」。"[
                    :1600
                ],
                falsifier="對照未出現相同變化，且能將變化逐筆連結至原事件",
                rival=question[:1600],
            ),
        ]
    )


def draft(report, card_id, budget):
    card = graph.original(report, card_id)
    saved = next(
        (
            v
            for v in report.get("v25", {}).get("items", [])
            if v["original_sha256"] == digest(card) and v["card_id"] == card_id
        ),
        None,
    )
    alternate = None
    if saved and saved["method"] == "model":
        dag = graph.Graph.model_validate(saved["graph"])
        source = "model"
    elif (card.get("public_check") or "").strip():
        dag = original_graph(card)
        source = "original"
        alternate = {
            "card_id": card_id,
            "question": card["question"],
            "mechanism": card["mechanism"],
            "period": card.get("period"),
            "original_sha256": digest(card),
            "context_ids": [],
            "method": source,
            "calls": 0,
            "fallback": None,
            "graph": dag.model_dump(mode="json"),
        }
    else:
        dag = graph.local(card)
        source = "local"
    nodes = dag.ordered()
    # Inspect the transition immediately before the terminal financial effects.
    # Keep graph order within each tier and expose the rival even with one slot.
    parents = {p for n in nodes if n.role == "main" for p in n.parents}
    frontier = {
        p for n in nodes if n.role == "main" and n.id not in parents for p in n.parents
    }

    def tier(n):
        return 0 if n.id in frontier else 1 if n.role == "alternative" else 2

    reasons = (
        "先核對直接影響損益的必要前提",
        "用另一種解釋檢查同一現象",
        "核對其餘前提或最終影響",
    )
    rows = [candidate(n, reasons[tier(n)]) for n in sorted(nodes, key=tier)]
    return result(
        card,
        budget,
        rows,
        mode="draft",
        graph_source=source,
        draft=alternate,
        notice="依原題的因果順序選一項，尚無機率與費用估計。僅列待查問題，未讀取新資料。",
        audit=None,
    )


STATES = ("neither", "main_only", "alternative_only", "both")


def joint_states(nodes, weights):
    """Main requires the whole chain. An alternative holds if any rival leaf holds."""
    parents = {p for n in nodes for p in n.parents}
    main = sum(1 << i for i, n in enumerate(nodes) if n.role == "main")
    rivals = sum(
        1 << i
        for i, n in enumerate(nodes)
        if n.role == "alternative" and n.id not in parents
    )
    bins = [[] for _ in STATES]
    for mask, prob in enumerate(weights):
        bins[int(mask & main == main) + 2 * bool(mask & rivals)].append(prob)
    return dict(zip(STATES, map(fsum, bins)))


def information(nodes, weights, prior, i, instrument):
    """Expected squared movement of the four-category probability vector (Brier reduction)."""
    branch = {}
    gain = 0.0
    for answer in joint.ANSWERS:
        likelihood = joint.likelihood(instrument, answer)
        mass = fsum(
            w * likelihood[bool(mask & (1 << i))] for mask, w in enumerate(weights)
        )
        posterior = prior
        if mass and answer != "unknown":
            posterior = joint_states(
                nodes, joint.posterior(weights, i, instrument, answer)
            )
            gain += mass * fsum((posterior[k] - prior[k]) ** 2 for k in STATES)
        branch[answer] = {"probability": round(mass, 12), "states": rounded(posterior)}
    return round(gain, 12), branch


def rounded(states):
    return {key: round(value, 12) for key, value in states.items()}


def registered(card, entry, request):
    from .mechanism_audit import audit

    if request.key != entry["id"]:
        raise EarningsError("查證紀錄與指定的登記不符")
    if entry["version"] != request.version:
        raise ledger.Stale("已加入其他查證，請先重新載入")
    plan = model.Plan.model_validate(entry["plan"])
    if plan.original_sha256 != digest(card) or plan.card_id != card["id"]:
        raise EarningsError("登記與原題不符")
    observations = [
        model.Finding.model_validate(e["finding"])
        for e in entry["events"]
        if e.get("finding")
    ]
    # Canonical summation order for the decision, preserving actual ledger order for audit.
    observations.sort(key=lambda item: (item.node_id, item.source, item.quote))
    with localcontext() as ctx:
        ctx.prec = 60
        nodes, tests, weights, _, _, _ = model.evidence_state(plan, observations)
        spent = sum((plan.assumptions[f.node_id].cost_eps for f in observations), D(0))
    attempted = {item.node_id for item in observations}
    states = joint_states(nodes, weights)
    stats = {row["id"]: row for row in entry["current"]["nodes"]}
    rows = []
    for i, n in enumerate(nodes):
        gain, branches = information(nodes, weights, states, i, tests[i])
        cost = plan.assumptions[n.id].cost_eps
        blocked = None
        if n.id in attempted:
            blocked = "已有查證紀錄，未揭露也計一次"
        elif request.max_cost_eps is not None and spent + cost > request.max_cost_eps:
            blocked = "超過累計費用上限"
        elif gain <= 0:
            blocked = "預期無法區分機制"
        reason = blocked or (
            "檢驗競爭解釋" if n.role == "alternative" else "檢驗主因成立的必要條件"
        )
        row = candidate(
            n,
            reason,
            gain=gain,
            net=stats[n.id]["net_eps"],
            cost=fmt(cost),
            eligible=blocked is None,
        )
        rows.append(dict(**row, outcomes=branches))
    rows.sort(
        key=lambda r: (
            not r["eligible"],
            -r["gain_brier"],
            D(r["cost_eps"]),
            r["node_id"],
        )
    )
    return result(
        card,
        request.budget,
        rows,
        used=len(observations),
        spent=spent,
        stop="實績已登記，僅顯示事後核對" if entry["actual"] else None,
        mode="registered",
        key=entry["id"],
        version=entry["version"],
        states=rounded(states),
        max_cost_eps=fmt(request.max_cost_eps)
        if request.max_cost_eps is not None
        else None,
        audit=audit(entry),
        notice="依已登記假設估計四種主因與其他解釋組合的 Brier 誤差降幅。費用限制與 EPS 淨改善分開列示。",
    )


def route(store, rid, rev, request):
    report = store.revision(rid, rev)
    if request.card_id:
        return draft(report, request.card_id, request.budget)
    entry = ledger.record(store, rid, rev, request.key)
    return registered(graph.original(report, entry["plan"]["card_id"]), entry, request)


class Allocation(risk_budget.Batch):
    hypothesis_card_id: Nonempty | None = None


def financial_focus(question):
    """An explicitly named consolidated YoY indicator can narrow the SEC cross-check.

    No proxy mapping for a product, a bare price/quantity hypothesis or a mix
    of measures. This never labels a claim as supported or forces spending.
    """
    if not re.search(r"合併|全公司|consolidated", question, re.IGNORECASE):
        return None
    if not re.search(
        r"本季|本季度|當季|this quarter|current quarter", question, re.IGNORECASE
    ):
        return None
    if not re.search(
        r"年增|年減|年差|去年同期|上年同期|同比|yoy|year.over.year",
        question,
        re.IGNORECASE,
    ):
        return None
    if re.search(
        r"下季|下一季|預測|全年|明年|分部|部門|排除|不含|非合併|adjusted|non.gaap|next quarter|unconsolidated",
        question,
        re.IGNORECASE,
    ):
        return None
    indicators = {
        "gross_margin": r"毛利率|gross (?:profit )?margin",
        "opex": r"營業費用(?!率)|營運費用(?!率)|operating expenses?|\bopex\b",
        "tax_rate": r"有效稅率|effective tax rate",
    }
    mentioned = [
        key
        for key, expr in indicators.items()
        if re.search(expr, question, re.IGNORECASE)
    ]
    return mentioned[0] if len(mentioned) == 1 else None


def allocate(report, body):
    """Reserve one pending direct check BEFORE the SEC scheduler sees the remaining slots."""
    cutoff = datetime.fromisoformat(report["as_of"])
    if not body.hypothesis_card_id:
        return risk_budget.run(body, cutoff)
    if body.cutoff is not None and body.cutoff != cutoff:
        raise EarningsError("原題只能搭配報告截點，避免在歷史批次使用較新的問題")
    target = report["target"].strip().casefold()
    matches = [
        b
        for b in body.snapshots
        if target in (b.issuer.casefold(), b.entity.casefold())
    ]
    if len(matches) != 1:
        raise EarningsError("請提供與原報告標的唯一對應的公司快照")
    plan = draft(report, body.hypothesis_card_id, int(body.additional_budget > 0))
    reserve = int(plan["action"] == "ask")
    slots = body.additional_budget - reserve
    financial = body.model_copy(
        update={"hypothesis_card_id": None, "additional_budget": slots}
    )
    indicator = financial_focus(plan["question"])
    focus = (matches[0].issuer, indicator) if indicator else None
    out = risk_budget.run(financial, cutoff, focus=focus)
    # requested, allocated, unused and queries still describe actual SEC work alone.
    out["hypothesis"] = {
        "issuer": matches[0].issuer,
        "focus_driver": indicator,
        "focus_label": risk_budget.seq.DRIVERS[indicator][1] if indicator else None,
        "total_budget": body.additional_budget,
        "reserved": reserve,
        "financial_budget": slots,
        "route": plan,
        "status": "pending" if reserve else "budget",
        "notice": (
            "先保留一個原題查證名額，其餘才分配財報欄位。待查項目未執行，不計入已讀欄位。"
            if reserve
            else "追加額度為零，未保留查證名額。"
        )
        + (
            "此公司只考慮原題明示的合併年差，仍可停手。科目變化不能證明主因。"
            if indicator
            else ""
        ),
    }
    return out
