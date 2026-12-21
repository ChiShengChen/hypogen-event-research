"""Exact bounded V25 scenarios. A prerequisite is shared, never counted twice on a diamond."""

import re
from datetime import UTC, datetime
from decimal import Decimal as D
from decimal import localcontext
from math import fsum
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, ValidationError, model_serializer, model_validator

from . import joint
from .causal_bridge import explain
from .causal_graph import Graph, NodeID, Text
from .earnings import EarningsError
from .earnings_baseline import fmt
from .forecast_translation import Model, Units, model_rows
from .schema import Amount, IssuerForecastKey, Nonempty, Rate, Schema

Nonnegative = Annotated[Amount, Field(ge=0)]
Driver = Literal["recognized", "net_price", "unit_cogs", "opex", "revenue", "gross_margin"]


class Baseline(Schema):
    key: IssuerForecastKey
    source: Text
    revenue: Annotated[Amount, Field(gt=0)]
    gross_margin: Annotated[Amount, Field(le=1)]
    opex: Nonnegative
    diluted_shares: Annotated[Amount, Field(gt=0)]
    tax_rate: Rate
    other_after_tax: Amount
    product: Units | None = None

    @model_validator(mode="after")
    def valid(self):
        if (self.key.metric, self.key.duration, self.key.scope) != ("eps", "quarter", "consolidated"):
            raise ValueError("基準須為單季合併稀釋 EPS")
        return self


class Assumption(Schema):
    prior: float = Field(strict=True, ge=0.001, le=0.999)
    reliability: float = Field(default=0.8, strict=True, ge=0.5, le=0.999)
    availability: float = Field(default=0.9, strict=True, gt=0, le=1)
    cost_eps: Nonnegative = D(0)
    threshold: Amount | None = None
    test: Literal["ge", "le"] = "ge"
    effects: dict[Driver, Amount] = Field(default_factory=dict)
    rationale: Text


class Plan(Schema):
    card_id: Nonempty
    original_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    graph: Graph
    assumptions: dict[NodeID, Assumption]
    baseline: Baseline
    tolerance: Nonnegative
    purpose: Literal["historical_replay", "live"] = "historical_replay"
    active_id: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def complete(self):
        if self.assumptions.keys() != {n.id for n in self.graph.nodes}:
            raise ValueError("每個節點都須有明示假設，不得包含其他節點")
        leaves = {n.id for n in self.graph.nodes if n.role == "main"} - {
            p for n in self.graph.nodes if n.role == "main" for p in n.parents
        }
        for key, a in self.assumptions.items():
            if key in leaves and not any(a.effects.values()):
                raise ValueError("每個主因路徑的末端都須連到損益")
            allowed = (
                {"recognized", "net_price", "unit_cogs", "opex"}
                if self.baseline.product
                else {"revenue", "gross_margin", "opex"}
            )
            if not set(a.effects) <= allowed:
                raise ValueError("產品量價成本和合併營收毛利率不可混用")
        return self


class Citation(Schema):
    source: Text
    quote: Text
    published_at: AwareDatetime
    obtained_at: AwareDatetime

    def require_number(self, value):
        # Require an explicit number, without inferring units, scale or fiscal identity.
        from .contrast import quoted

        if not quoted(self.quote, value):
            raise EarningsError("原文須包含所填數字，請確認正負號及單位")

    @model_validator(mode="after")
    def dated(self):
        if not self.published_at <= self.obtained_at <= datetime.now(UTC):
            raise ValueError("須符合公開時間不晚於取得時間，且不得晚於現在")
        return self


class Finding(Citation):
    node_id: NodeID
    judgment: Literal["support", "contradict", "unknown"] | None = None
    value: Amount | None = None
    unit: Nonempty | None = None
    note: Text
    credibility: float | None = Field(default=None, strict=True, ge=0, le=1)

    @model_serializer(mode="wrap")
    def historic_form(self, handler):
        # Omit the optional field in older, fingerprinted V25 observations.
        data = handler(self)
        if self.credibility is None:
            data.pop("credibility", None)
        return data

    @model_validator(mode="after")
    def measured(self):
        if (self.judgment is None) == (self.value is None) or (self.value is None) != (self.unit is None):
            raise ValueError("請提供判讀，或提供觀測數字及單位，兩者擇一")
        return self


class Actual(Citation):
    key: IssuerForecastKey
    eps: Amount


def classify(plan, item):
    node = next((n for n in plan.graph.nodes if n.id == item.node_id), None)
    if node is None:
        raise EarningsError("查證必須對應已封存的節點")
    a = plan.assumptions[node.id]
    if item.judgment is not None:
        if a.threshold is not None and item.judgment != "unknown":
            raise EarningsError("數值門檻須以相同單位的觀測值核對")
        return item.judgment
    if a.threshold is None or item.unit != node.unit:
        raise EarningsError("指標缺少門檻或觀測單位不一致")
    item.require_number(item.value)
    passed = item.value >= a.threshold if a.test == "ge" else item.value <= a.threshold
    return "support" if passed else "contradict"


def statement(plan, enabled):
    """All signed amounts are additive changes to the same no-event baseline."""
    base = plan.baseline

    def shift(driver):
        return sum((a.effects.get(driver, D(0)) for k, a in plan.assumptions.items() if k in enabled), D(0))

    data = base.model_dump(exclude={"key", "source", "product"})
    if base.product:
        data.update(
            before=base.product, after={k: v + shift(k) for k, v in base.product.model_dump().items()}
        )
    else:
        data.update(revenue_delta=shift("revenue"), margin_delta=shift("gross_margin"))
    try:
        return Model(**data, opex_delta=shift("opex"))
    except ValidationError as exc:
        raise EarningsError("至少一種分支會產生無效的量、價、成本或費用，請檢查假設") from exc


def financial(plan, enabled):
    return model_rows(statement(plan, enabled))[0]


def worlds(plan, nodes):
    """Bernoulli transitions conditional on *all* prerequisites. Disabled nodes have no free bit."""
    index = {n.id: i for i, n in enumerate(nodes)}
    distribution = {0: 1.0}
    for i, n in enumerate(nodes):
        mask = sum(1 << index[k] for k in n.parents)
        p = plan.assumptions[n.id].prior
        for state, mass in list(distribution.items()):
            if state & mask == mask:
                distribution[state] = mass * (1 - p)
                distribution[state | (1 << i)] = mass * p
    eps = {}
    for state in distribution:
        enabled = {n.id for i, n in enumerate(nodes) if state & (1 << i)}
        eps[state] = float(financial(plan, enabled)["eps"]["revised"])
    weights = [distribution.get(m, 0.0) for m in range(1 << len(nodes))]
    return joint.normalize(weights), [eps.get(m, 0.0) for m in range(len(weights))]


def instrument(item, a):
    return joint.Instrument(
        id=item.id, prior=a.prior, availability=a.availability, reliability=a.reliability
    )


def risk(order, eps, w):
    """Bayes risk for absolute EPS loss. The optimal point under this loss is the weighted median."""
    c = 0
    for j in order:
        c += w[j]
        if c >= 0.5:
            return fsum(p * abs(y - eps[j]) for p, y in zip(w, eps))
    raise EarningsError("無法正規化情境權重")


def number(x):
    return fmt(D(str(x)))


def evaluate(plan, findings=()):
    with localcontext() as ctx:
        ctx.prec = 60
        return _evaluate(plan, findings)


def evidence_state(plan, findings):
    """Shared posterior for financial scenarios and hypothesis checks. Caller sets decimal precision."""
    if len(findings) > 24:
        raise EarningsError("單一假說最多記錄 24 份觀測")
    nodes = plan.graph.ordered()
    ids = [n.id for n in nodes]
    weights, eps = worlds(plan, nodes)

    def average(w):
        return fsum(p * y for p, y in zip(w, eps))

    instruments = [instrument(n, plan.assumptions[n.id]) for n in nodes]
    judgments = {n.id: set() for n in nodes}
    citations = set()
    trace = []
    for item in findings:
        verdict = classify(plan, item)
        source = "".join(item.source.casefold().split())
        quote = "".join(item.quote.casefold().split())
        if (item.node_id, source) in citations or quote in citations:
            raise EarningsError("同一來源在同一節點或相同引文不得重複加權")
        citations.update([(item.node_id, source), quote])
        credit = item.credibility if item.credibility is not None else 1.0
        if credit == 1:
            judgments[item.node_id].add(verdict)
        i = ids.index(item.node_id)
        before = average(weights)
        channel = instruments[i]
        extra = {}
        if item.credibility is not None:
            # Mix the planned test with an uninformative coin. Leave the next test unchanged.
            reliability = 0.5 + credit * (channel.reliability - 0.5)
            channel = channel.model_copy(update={"reliability": reliability})
            extra = dict(credibility=credit, effective_reliability=reliability,
                         probability_before=round(joint.moments(weights)[1 << i], 10))
        if verdict != "unknown" and credit:
            weights = joint.posterior(weights, i, channel, verdict)
        if extra:
            extra["probability_after"] = round(joint.moments(weights)[1 << i], 10)
        trace.append(
            {
                "node_id": item.node_id,
                "judgment": verdict,
                "before": number(before),
                "after": number(average(weights)),
                **extra,
            }
        )
    return nodes, instruments, weights, eps, judgments, trace


def _evaluate(plan, findings):
    nodes, instruments, weights, eps, judgments, trace = evidence_state(plan, findings)
    ids = [n.id for n in nodes]

    def average(w):
        return fsum(p * y for p, y in zip(w, eps))

    order = sorted(range(len(eps)), key=eps.__getitem__)
    loss = risk(order, eps, weights)
    moments = joint.moments(weights)
    stats = []
    for i, n in enumerate(nodes):
        a = plan.assumptions[n.id]
        p = moments[1 << i]

        def conditional(on, bit=i):
            indices = [m for m in order if bool(m & (1 << bit)) == on]
            return fsum(weights[m] * eps[m] for m in indices) / fsum(weights[m] for m in indices)

        yes, no = conditional(True), conditional(False)
        q = instruments[i]
        expected = (1 - q.availability) * loss
        branches = {}
        for response in ("support", "contradict"):
            lo, hi = joint.likelihood(q, response)
            probability = (1 - p) * lo + p * hi
            updated = joint.posterior(weights, i, q, response)
            expected += probability * risk(order, eps, updated)
            branches[response] = number(average(updated))
        answered = judgments[n.id] - {"unknown"}
        state = "conflicting" if len(answered) > 1 else next(iter(answered), "unknown")
        gain = max(0, loss - expected)
        eligible = moments[sum(1 << ids.index(k) for k in n.parents)]
        stats.append(
            {
                "id": n.id,
                "status": state,
                "probability": round(p, 10),
                "conditional": round(p / eligible, 10),
                "eps_if_true": number(yes),
                "eps_if_false": number(no),
                "spread": number(yes - no),
                "after_check": branches,
                "gain_eps": number(gain),
                "net_eps": number(gain - float(a.cost_eps)),
            }
        )
    primary = [r for r, n in zip(stats, nodes) if n.role == "main"]
    states = {x["status"] for x in primary}
    statuses = {r["id"]: r["status"] for r in stats}
    by_id = {n.id: n for n in nodes}

    def supported_path(node, allow_conflict=False):
        accepted = ("support", "conflicting") if allow_conflict else ("support",)
        return statuses[node.id] in accepted and all(
            supported_path(by_id[parent], allow_conflict) for parent in node.parents
        )

    alternative_parents = {
        parent for n in nodes if n.role == "alternative" for parent in n.parents
    }
    leaves = [n for n in nodes if n.role == "alternative" and n.id not in alternative_parents]
    competing = any(supported_path(n, allow_conflict=True) for n in leaves)
    confirmed_alternative = any(supported_path(n) for n in leaves)
    if "contradict" in states:
        mechanism = "refuted"
    elif "conflicting" in states:
        mechanism = "conflicting"
    elif states != {"support"}:
        mechanism = "unverified"
    else:
        mechanism = "competing" if competing else "supported"
    untested = [r for r in stats if not judgments[r["id"]]]
    best = max(untested, key=lambda r: D(r["net_eps"]), default=None)
    recommend = best if best and D(best["net_eps"]) > 0 else None
    mask = sum(1 << ids.index(r["id"]) for r in primary)
    main = {r["id"] for r in primary}
    scenarios = {
        "thesis": financial(plan, main),
        "alternative": financial(plan, set(ids) - main),
        "combined": financial(plan, set(ids)),
    }
    model = statement(plan, main)
    attribution = explain(
        scenarios["thesis"],
        model.tax_rate,
        model.diluted_shares,
        product=(model.before, model.after) if model.before else None,
    )
    return {
        "attribution": attribution,
        "nodes": stats,
        "mechanism": mechanism,
        "alternative_supported": confirmed_alternative,
        "alternative_quantified": any(
            any(plan.assumptions[key].effects.values()) for key in set(ids) - main
        ),
        "steps": trace,
        "expected_eps": number(average(weights)),
        "median_eps": number(
            next(eps[j] for k, j in enumerate(order) if fsum(weights[h] for h in order[: k + 1]) >= 0.5)
        ),
        "risk_eps": number(loss),
        "chain_probability": round(moments[mask], 10),
        "weakest": min(primary, key=lambda r: r["conditional"])["id"],
        "next_check": recommend["id"] if recommend else None,
        "next_question": nodes[ids.index(recommend["id"])].check if recommend else None,
        "stop": None if recommend else "查無正淨改善的未查項目" if untested else "每項皆已查過",
        "scenarios": scenarios,
    }


def score(plan, frozen, current, actual):
    if actual.key != plan.baseline.key:
        raise EarningsError("實績公司、期間、幣別及會計口徑必須與原始試算一致")
    if actual.published_at.date() < actual.key.period_end:
        raise EarningsError("實績公開日不得早於季末")
    actual.require_number(actual.eps)
    original = frozen["scenarios"]["thesis"]["eps"]

    def accuracy(value):
        error = abs(actual.eps - D(value))
        return {"predicted": value, "error": fmt(error), "hit": error <= plan.tolerance}

    return {
        "baseline": accuracy(original["baseline"]),
        "thesis": accuracy(original["revised"]),
        "expected": accuracy(frozen["expected_eps"]),
        "median": accuracy(frozen["median_eps"]),
        "actual": fmt(actual.eps),
        "mechanism": current["mechanism"],
    }
