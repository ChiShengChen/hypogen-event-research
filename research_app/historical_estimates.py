"""Conditional historical evidence for V25 graphs. No labels are inferred from EPS."""

from datetime import UTC, datetime
from decimal import Decimal as D
from decimal import localcontext
from math import sqrt
from typing import Annotated, Literal

from pydantic import Field, StrictBool, ValidationError, model_validator

from . import causal_graph as graph
from . import causal_model as model
from .earnings import EarningsError
from .earnings_baseline import fmt
from .enrichment import digest
from .schema import Amount, Nonempty, Schema

Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
NOTICE = (
    "只計所有前提成立且可判讀的歷史案例。機率採加一平滑，區間描述歷史頻率，"
    "增量分位數只看成立案例。估計未校準，不能替本案提供直接證據。"
)


def proportion(k, n):
    """Uniform beta prior mean, and the Wilson interval for the *observed* proportion."""
    if n < 3:
        return None, None
    z = 1.959963984540054
    p = k / n
    midpoint = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
    return round((k + 1) / (n + 2), 10), [
        round(max(0, midpoint - half), 8),
        round(min(1, midpoint + half), 8),
    ]


def distribution(values):
    ordered = sorted(values)
    result = {"n": len(values)}
    if len(values) >= 2:
        for q in (10, 50, 90):
            i, f = divmod((len(values) - 1) * q, 100)
            result[f"p{q}"] = fmt(ordered[i] + D(f) / 100 * (ordered[i + 1] - ordered[i]))
    return result


def summarize(parents, drivers, rows):
    """Rows are (case_id, observations, signed effects). Missing is never False or zero."""
    nodes, gaps, ancestors = {}, [], {}
    for key, required in parents.items():  # topological order
        ancestors[key] = set(required).union(*(ancestors[p] for p in required))
        eligible, positives, blocked, missing = [], [], [], []
        effects = {k: [] for k in drivers.get(key, [])}
        for case_id, states, deltas in rows:
            if any(states.get(p) is not True for p in ancestors[key]):
                blocked.append(case_id)
            elif states.get(key) is None:
                missing.append(case_id)
            else:
                eligible.append(case_id)
                if states[key]:
                    positives.append(case_id)
                    for k, values in effects.items():
                        if k in deltas.get(key, {}):
                            values.append(deltas[key][k])
        count, hits = len(eligible), len(positives)
        prior, interval = proportion(hits, count)
        if prior is None:
            gaps.append(f"{key} 可判讀 {count} 筆，至少需要 3 筆")
        bands = {k: distribution(values) for k, values in effects.items()}
        for k, band in bands.items():
            if band["n"] < 2:
                gaps.append(f"{key} 的 {k} 成立增量只有 {band['n']} 筆，至少需要 2 筆")
        nodes[key] = dict(
            parents=required,
            n=count,
            k=hits,
            prior=prior,
            wilson95=interval,
            effects=bands,
            eligible=eligible,
            positives=positives,
            blocked=blocked,
            missing=missing,
        )
    return nodes, gaps


class Observation(model.Citation):
    case_id: Annotated[str, Field(min_length=1, max_length=100)]
    states: dict[graph.NodeID, StrictBool | None] = Field(min_length=1, max_length=8)
    effects: dict[graph.NodeID, dict[model.Driver, Amount]] = Field(default_factory=dict, max_length=8)


class Check(Schema):
    threshold: Amount | None = None
    test: Literal["ge", "le"] = "ge"
    reliability: float = Field(default=0.8, strict=True, ge=0.5, le=0.999)
    availability: float = Field(default=0.9, strict=True, gt=0, le=1)
    cost_eps: model.Nonnegative = D(0)


class Direct(Schema):
    kind: Literal["direct"]
    card_id: Nonempty
    original_sha256: Hash
    graph: graph.Graph
    baseline: model.Baseline
    tolerance: model.Nonnegative
    purpose: Literal["historical_replay", "live"] = "historical_replay"
    active_id: Hash | None = None
    comparability: graph.Text
    drivers: dict[graph.NodeID, list[model.Driver]]
    checks: dict[graph.NodeID, Check] = Field(default_factory=dict)
    cases: list[Observation] = Field(min_length=1, max_length=400)

    @model_validator(mode="after")
    def valid(self):
        ids = {n.id for n in self.graph.nodes}
        leaves = {n.id for n in self.graph.nodes if n.role == "main"} - {
            p for n in self.graph.nodes for p in n.parents
        }
        allowed = (
            {"recognized", "net_price", "unit_cogs", "opex"}
            if self.baseline.product
            else {"revenue", "gross_margin", "opex"}
        )
        if not self.drivers.keys() <= ids or not self.checks.keys() <= ids:
            raise ValueError("查證設定或增量含未知節點")
        if any(not self.drivers.get(key) for key in leaves):
            raise ValueError("每條主因的末端須指定損益欄位")
        for keys in self.drivers.values():
            if not set(keys) <= allowed or len(keys) != len(set(keys)):
                raise ValueError("增量欄位重複或不符合基準口徑")
        seen_ids, seen_quotes = set(), set()
        for row in self.cases:
            name, quote = ("".join(s.casefold().split()) for s in (row.case_id, row.quote))
            if name in seen_ids or quote in seen_quotes:
                raise ValueError("不可重複使用案例或相同引文")
            seen_ids.add(name)
            seen_quotes.add(quote)
            if not row.states.keys() <= ids:
                raise ValueError("案例包含圖上不存在的節點")
            for key, delta in row.effects.items():
                if row.states.get(key) is not True or not delta.keys() <= set(self.drivers.get(key, [])):
                    raise ValueError("增量必須對應成立節點及事先指定的欄位")
        return self


def estimate_direct(report, req):
    card = graph.original(report, req.card_id)
    if digest(card) != req.original_sha256:
        raise EarningsError("原題與版次不符")
    allowed = graph.eligible(report, card)
    if any(set(n.evidence_ids) - allowed.keys() for n in req.graph.nodes):
        raise EarningsError("節點引用超出原題可用範圍")
    cutoff = datetime.fromisoformat(report["as_of"])
    if cutoff > datetime.now(UTC) or req.baseline.key.period_end < cutoff.astimezone(UTC).date():
        raise EarningsError("原稿截點或基準季末不符")
    if any(c.obtained_at > cutoff for c in req.cases):
        raise EarningsError("直接觀測必須在原稿截點前公開並取得")
    parents = {n.id: n.parents for n in req.graph.ordered()}
    rows = [(c.case_id, c.states, c.effects) for c in req.cases]
    with localcontext() as ctx:
        ctx.prec = 60
        nodes, gaps = summarize(parents, req.drivers, rows)
        result = dict(
            kind="direct",
            notice=NOTICE,
            question=card["question"],
            n_cases=len(rows),
            nodes=nodes,
            gaps=gaps,
            plan=None,
            forecast=None,
        )
        if gaps:
            return result
        assumptions = {}
        for key, node in nodes.items():
            assumptions[key] = dict(
                prior=node["prior"],
                effects={k: band["p50"] for k, band in node["effects"].items()},
                rationale=f"V26 歷史案例 {node['k']}/{node['n']} 成立，機率採加一平滑，增量採中位數。",
                **req.checks.get(key, Check()).model_dump(),
            )
        try:
            plan = model.Plan(
                **req.model_dump(exclude={"kind", "drivers", "checks", "cases", "comparability"}),
                assumptions=assumptions,
            )
            result["forecast"] = model.evaluate(plan)
            result["plan"] = plan.model_dump(mode="json")
        except (ValidationError, EarningsError):
            gaps.append("歷史中位數無法形成有效的損益情境，請檢查末端增量、單位及基準。")
        return result
