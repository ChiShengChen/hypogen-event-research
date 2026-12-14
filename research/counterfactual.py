"""Point-in-time counterfactual research. No transport, stored answers or labels in plan()."""
from __future__ import annotations

import hashlib
import json
import math
import re
from decimal import Decimal, localcontext
from itertools import product
from typing import Annotated, Literal

from pydantic import Field, model_validator

from research_app.schema import Document, Event, Nonempty, Schema

Value = Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=10)]
Probability = Annotated[float, Field(ge=0, le=1)]
Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")]
Kind = Literal["disposal", "refinancing", "supply"]
VARIABLES = {
    "disposal": {"Q": "外購量", "c": "可免除的單位自製成本", "F": "可免除的固定成本",
                 "p": "外購到廠單價", "T": "經常性配套成本"},
    "refinancing": {"D": "發債本金", "r": "新票息率", "R": "確實替換的本金",
                    "s": "被替換的票息率", "A": "年化新增費用"},
    "supply": {"Q": "增量交付量", "P": "單位售價", "v": "單位變動成本", "K": "新增固定成本",
               "L": "被排擠訂單的貢獻損失"},
}
# Each rival is about the same outcome, issuer, period and scope.
MECHANISMS = {
    "disposal": ("持續營業利益", "可免除的自製成本超過外購及配套支出", "外購及配套支出侵蝕原有利潤",
                 "F + Q × (c − p) − T", "Q > 0 時，p* = c + (F − T) / Q"),
    "refinancing": ("年化融資成本", "新債票息與費用高於實際節省的舊債票息", "替換舊債省下的票息足以降低成本",
                    "D × r − R × s + A", "D > 0 時，r* = (R × s − A) / D"),
    "supply": ("增量營業利益", "新增交付的毛貢獻覆蓋新增固定成本與排擠損失", "排擠及固定成本超過新增毛貢獻",
               "Q × (P − v) − K − L", "Q > 0 時，P* = v + (K + L) / Q"),
}


def effect(kind: Kind, x: dict[str, Decimal]) -> Decimal:
    if kind == "disposal":
        return x["F"] + x["Q"] * (x["c"] - x["p"]) - x["T"]
    if kind == "refinancing":
        return x["D"] * x["r"] - x["R"] * x["s"] + x["A"]
    if kind == "supply":
        return x["Q"] * (x["P"] - x["v"]) - x["K"] - x["L"]
    raise ValueError("unknown economic model")


class Bounds(Schema):
    low: Value
    high: Value

    @model_validator(mode="after")
    def ordered(self):
        if self.low > self.high:
            raise ValueError("reversed interval")
        return self


class Input(Bounds):
    # An empty reference always means a scenario assumption, even for a point value.
    reference: Nonempty | None = None


class Query(Schema):
    id: Key
    field: Nonempty
    question: Nonempty
    cost: Annotated[float, Field(gt=0)]
    availability: Probability
    # Elicited BEFORE retrieval. P(x > split | positive), P(x > split | negative).
    split: Value
    high_if_positive: Probability
    high_if_negative: Probability


def has_numbers(text: str, bounds: Bounds) -> bool:
    """Check exact normalized operands. Semantic scope still requires source review."""
    normal = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    numbers = {Decimal(s) for s in re.findall(r"(?<![\w.,+−-])\d+(?:\.\d+)?(?![\w%]|[.,]\d)", normal)}
    return {bounds.low, bounds.high} <= numbers


def visible(event: Event, doc: Document) -> bool:
    return max(doc.published_at, doc.obtained_at) <= event.as_of


class Case(Schema):
    id: Key
    event: Event
    kind: Kind
    period: Nonempty
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    quantity_unit: Nonempty
    baseline: Nonempty
    inputs: dict[str, Input]
    queries: list[Query]
    scale: Annotated[Decimal, Field(gt=0)] | None = None
    budget: Annotated[float, Field(ge=0)]
    prior_positive: Annotated[float, Field(gt=0, lt=1)] = .5
    synthetic: bool = False

    def unit(self, field: str) -> str:
        if field in ("r", "s"):
            return "fraction"
        if field == "Q":
            return self.quantity_unit
        return self.currency + "/" + self.quantity_unit if field in ("P", "v", "c", "p") else self.currency

    @model_validator(mode="after")
    def valid(self):
        if not self.event.research_target or set(self.inputs) - set(VARIABLES[self.kind]):
            raise ValueError("missing issuer or unrecognized formula input")
        if self.queries and (self.scale is None or set(self.inputs) != set(VARIABLES[self.kind])):
            raise ValueError("quantitative ranking needs a scale and bounds for all inputs")
        docs = self.event.documents
        if any(not visible(self.event, d) or (d.synthetic and not self.synthetic) for d in docs):
            raise ValueError("late or synthetic starting document")
        passages = {f"{d.id}:{p}": text for d in docs if d.kind == "disclosure"
                    for p, text in d.paragraphs.items()}
        for name, item in self.inputs.items():
            if item.reference and not has_numbers(passages.get(item.reference, ""), item):
                raise ValueError(f"missing source or operand for {name}")
        if len({q.id for q in self.queries}) != len(self.queries):
            raise ValueError("duplicate query")
        for q in self.queries:
            if q.field not in self.inputs:
                raise ValueError("unknown financial driver")
            x = self.inputs[q.field]
            if not x.low <= q.split < x.high:
                raise ValueError("query split must separate two feasible outcomes")
        return self


class Reading(Schema):
    """A normalized extraction from a single passage of the selected document."""
    query_id: Key
    issuer: Nonempty
    period: Nonempty
    field: Nonempty
    unit: Nonempty
    document: Document
    paragraph: Nonempty
    quality: Literal["direct", "proxy", "missing"]
    bounds: Bounds | None = None

    @model_validator(mode="after")
    def sourced(self):
        if self.paragraph not in self.document.paragraphs:
            raise ValueError("missing cited paragraph")
        if self.quality == "direct" and (self.bounds is None or not has_numbers(
                self.document.paragraphs[self.paragraph], self.bounds)):
            raise ValueError("direct reading requires cited numeric bounds")
        return self


def sign(low: Decimal, high: Decimal) -> str:
    if low > 0:
        return "positive"
    if high < 0:
        return "negative"
    return "flat" if low == high == 0 else "unknown"


def interval(case: Case, inputs: dict[str, Input]) -> dict:
    # The three expressions are multi-affine. Extrema over an independent box are at vertices.
    assumed = sorted(k for k, b in inputs.items() if not b.reference)
    missing = sorted(set(VARIABLES[case.kind]) - set(inputs))
    if missing:
        return {"low": None, "high": None, "direction": "unknown", "assumed": assumed, "missing": missing}
    vertices = product(*[(b.low, b.high) if b.low != b.high else (b.low,) for b in inputs.values()])
    with localcontext() as ctx:
        ctx.prec = 64
        values = [effect(case.kind, dict(zip(inputs, v))) for v in vertices]
    low, high = min(values), max(values)
    return {"low": str(low), "high": str(high), "direction": sign(low, high),
            "assumed": assumed, "missing": []}


def perturb(case: Case, field: str) -> dict:
    """Endpoint sensitivity; any reported threshold is conditional on other midpoints."""
    x = {k: (b.low + b.high) / 2 for k, b in case.inputs.items()}
    b = case.inputs[field]
    lo, hi = (effect(case.kind, x | {field: v}) for v in (b.low, b.high))
    slope = effect(case.kind, x | {field: Decimal(1)}) - effect(case.kind, x | {field: Decimal(0)})
    root = None if not slope else b.low - lo / slope
    return {"at_low": str(lo), "at_high": str(hi), "sensitivity": str(abs(hi - lo)),
            "flips": lo * hi < 0, "threshold_at_midpoints": None if root is None else str(root),
            "unit": case.unit(field)}


def information(prior: float, q: Query) -> float:
    """Binary mutual information in bits, conditional on a usable observation."""
    def entropy(p):
        return -sum(x * math.log2(x) for x in (p, 1 - p) if x > 0)

    a, b = q.high_if_positive, q.high_if_negative
    if a == b:
        return 0.0
    return max(0., entropy(prior * a + (1 - prior) * b) - prior * entropy(a) - (1 - prior) * entropy(b))


def digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def plan(case: Case) -> dict:
    target, up, down, formula, threshold = MECHANISMS[case.kind]
    before = interval(case, case.inputs)
    with localcontext() as ctx:
        ctx.prec = 64
        sensitivity = {} if before["missing"] else {k: perturb(case, k) for k in case.inputs}
    ranks = []
    for q in case.queries:
        gain = information(case.prior_positive, q)
        material = float(min(Decimal(1), Decimal(sensitivity[q.field]["sensitivity"]) / case.scale))
        utility = gain * material * q.availability / (q.cost + 1e-12)
        ranks.append({"id": q.id, "question": q.question, "field": q.field, "bits": gain,
                      "materiality": material, "utility": utility, "cost": q.cost,
                      "eligible": q.cost <= case.budget and utility > 0})
    ranks.sort(key=lambda r: (-r["utility"], r["id"]))
    chosen = next((r["id"] for r in ranks if r["eligible"]), None)
    if before["direction"] != "unknown" and not before["assumed"]:
        chosen = None
    return {"case_sha256": digest(case.model_dump(mode="json")), "target": target, "positive": up,
            "negative": down, "formula": formula, "symbolic_threshold": threshold, "before": before,
            "sensitivity": sensitivity, "ranking": ranks, "selected": chosen}


def update(case: Case, sealed: dict, reading: Reading | None) -> dict:
    if sealed != plan(case):
        raise ValueError("case or plan changed after selection")
    q = next((q for q in case.queries if q.id == sealed["selected"]), None)
    prior = case.prior_positive
    result = {"plan_sha256": digest(sealed), "after": sealed["before"], "p_positive": prior,
              "spent": q.cost if q else 0., "reference": None}
    if not q:
        if reading:
            raise ValueError("no query authorized by plan")
        return result | {"status": "missing_inputs" if sealed["before"]["missing"] else "no_query"}
    if not reading:
        return result | {"status": "missing"}
    if reading.query_id != q.id:
        raise ValueError("reading from unselected query")
    d = reading.document
    if not visible(case.event, d):
        return result | {"status": "after_cutoff"}
    if (reading.issuer, reading.period, reading.field, reading.unit) != (
            case.event.research_target, case.period, q.field, case.unit(q.field)):
        return result | {"status": "incomparable"}
    if d.kind != "disclosure" or (d.synthetic and not case.synthetic) or any(
            old.id == d.id or old.source == d.source for old in case.event.documents):
        return result | {"status": "ineligible_source"}
    ref = f"{d.id}:{reading.paragraph}"
    result["reference"] = ref
    if reading.quality != "direct":
        return result | {"status": reading.quality}
    x, b = case.inputs[q.field], reading.bounds
    if x.reference and (b.low < x.low or b.high > x.high):
        return result | {"status": "source_conflict"}
    inputs = case.inputs | {q.field: Input(low=b.low, high=b.high, reference=ref)}
    result["after"] = interval(case, inputs)
    if b.low <= q.split < b.high:
        return result | {"status": "straddles_split"}
    a, c = q.high_if_positive, q.high_if_negative
    if b.high <= q.split:
        a, c = 1 - a, 1 - c
    mass = prior * a + (1 - prior) * c
    if not mass:
        return result | {"status": "unmodelled_observation"}
    return result | {"status": "updated", "p_positive": prior * a / mass}


def card(case: Case, sealed: dict, result: dict) -> dict[str, str]:
    """Seven-field draft suitable for the economic-generation studies."""
    if result["plan_sha256"] != digest(sealed):
        raise ValueError("result and plan differ")
    r = result["after"]
    assumptions = "、".join(r["assumed"])
    qualifier = "合成案例。" if case.synthetic else ""
    if assumptions:
        qualifier += f"{assumptions} 為情境假設，方向僅在此範圍內成立。"
    direction = {"positive": "增加", "negative": "減少", "flat": "持平", "unknown": "方向未定"}[r["direction"]]
    test = next((q.question for q in case.queries if q.id == sealed["selected"]), "沒有可執行的額外查核")
    target = f"{case.event.research_target} 在{case.period}的{sealed['target']}"
    financial = f"{sealed['formula']} 的範圍為 {r['low']} 至 {r['high']} {case.currency}。"
    if r["missing"]:
        gaps = "、".join(VARIABLES[case.kind][k] for k in r["missing"])
        financial = f"{sealed['formula']}。仍缺{gaps}，無法量化。"
        test = f"先核對{gaps}，區分已公告安排與實際執行。"
    return {"mechanism": f"{qualifier}若{sealed['positive']}，{target}將增加。",
            "condition": f"反方主張{sealed['negative']}。固定其餘條件，{sealed['symbolic_threshold']}。",
            "prediction": f"{target}與基準相比，{direction}。增量下界大於零才支持增加。",
            "invalidation": "增量上界小於零則支持相反方向。若區間跨零或缺直接證據，保留判斷。",
            "financial_effect": financial,
            "baseline": case.baseline, "public_check": f"{test}（{result['status']}，{result['reference'] or '無新引文'}）"}
