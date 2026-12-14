"""Convert complete sets to Hypogen scenario records and lock the ex-ante tests before settlement."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from pydantic import ValidationError, model_validator

from research import counterfactual as cf
from research import stance_playbook as sp
from research import statement_generation as gen
from research_app.research import company_key
from research_app.scenario_research import ScenarioCase, StanceCases, verify_stance_cases
from research_app.schema import Nonempty, Schema

ZONE = {"bull": "above", "base": "within", "bear": "below"}
DIRECTION = {"bull": "up", "base": "flat", "bear": "down", "wait": "unknown"}


class Actual(Schema):
    """Single fiscal Q4, consolidated GAAP. Monetary fields in USD millions except USD per diluted share."""

    id: Nonempty
    issuer: Nonempty
    target: Nonempty
    period_end: date
    reported: date
    source: Nonempty
    revenue_m: Decimal | None
    gross_profit_m: Decimal | None
    op_income_m: Decimal | None
    eps: Decimal | None

    @model_validator(mode="after")
    def dates(self):
        if self.reported < self.period_end:
            raise ValueError("publication before period end")
        return self


def check_pair(paths):
    if len(paths) != 2:
        return False, False, 0.0
    a, b = paths
    distinct = (
        a.driver != b.driver
        and company_key(a.condition) != company_key(b.condition)
        and company_key(a.mechanism) != company_key(b.mechanism)
    )
    opposite = (a.p_high - 50) * (b.p_high - 50) < 0
    # Equal priors within this pair only. The values are model elicitation, not observed frequencies.
    info = cf.information(
        0.5, SimpleNamespace(high_if_positive=a.p_high / 100, high_if_negative=b.p_high / 100)
    )
    return distinct, opposite, info


def conditions(c):
    return {
        "bull": f"營收 > {c.high_m}",
        "base": f"{c.low_m} ≤ 營收 ≤ {c.high_m}",
        "bear": f"營收 < {c.low_m}",
        "wait": "待發布後再判斷",
    }


def _scenario(c, stance, axis, path):
    comparison = c.axes()[axis]
    line = comparison if path.p_high > 50 else comparison.replace(" > ", " ≤ ")
    inverse = comparison.replace(" > ", " ≤ ") if path.p_high > 50 else comparison
    if axis == "bridge":
        line, inverse = (t.replace(" ≤ ", " < ") for t in (line, inverse))
    if path.p_high == 50:
        line, inverse = "無明確方向", "不以此項判定方向"
    premise = conditions(c)[stance]
    fail = {
        "bull": f"營收 ≤ {c.high_m}",
        "base": f"營收低於 {c.low_m} 或高於 {c.high_m}",
        "bear": f"營收 ≥ {c.low_m}",
        "wait": "觀望不計營收命中",
    }[stance]
    metric = "合併營收（百萬美元）"
    return ScenarioCase(
        title=path.driver + " · " + premise,
        driver=path.driver,
        conditions=[path.condition],
        mechanism=path.mechanism,
        financial_metric=metric,
        direction=DIRECTION[stance],
        scale_basis_or_gap="條件推論，未歸因單一驅動的金額。混淆因素：" + path.confound,
        baseline=f"第三季指引 {c.low_m}–{c.high_m} 百萬美元，僅作比較",
        public_metric=metric + "、" + comparison,
        public_source=f"{c.issuer} 第四季合併財報。{path.follow_up}",
        observation_period=c.target,
        review_by=c.deadline,
        prediction=f"{premise}。次要檢驗：{line}",
        falsifier=f"{fail}。次要檢驗反向條件：{inverse}。只核對可觀察預測，缺值保留未決。",
        evidence_ids=[path.citation],
    )


def lock(c: gen.Snapshot, raw: dict, *, branch_type=gen.Branch, drivers=gen.DRIVERS) -> dict:
    """Reject, never pad. Preserve each original path index so votes always refer to the submitted set."""
    try:
        f = gen.Forecast.model_validate(raw.get("forecast"))
        probs = [getattr(f, name) / 100 for name in sp.ZONES]
    except ValidationError:
        probs = None
    evidence = [{"id": key, "kind": "disclosure", "synthetic": False} for key in c.evidence]
    report = {"as_of": c.cutoff.isoformat(), "horizon": c.deadline.isoformat()}
    buckets, summary, seen = [], {}, set()
    for stance in gen.STANCES:
        rejected, paths, cases = [], [], []
        try:
            group = branch_type.model_validate(raw.get(stance))
        except ValidationError:
            group = gen.Branch(axis="operating_income", paths=[], gap="未通過格式檢查")
            rejected.append("invalid_branch")
        for index, p in enumerate(group.paths):
            src = c.evidence.get(p.citation)
            reason = None
            if group.axis not in c.axes():
                reason = "missing_reference"
            elif p.driver not in drivers:
                reason = "unknown_driver"
            elif src is None or len(p.quote) < 6 or p.quote not in src.text:
                reason = "unverified_quote"
            elif not company_key(p.condition) or not company_key(p.mechanism):
                reason = "empty_text"
            elif company_key(p.mechanism) in seen:
                reason = "duplicate_mechanism"
            if reason:
                rejected.append(f"{index}:{reason}")
                continue
            seen.add(company_key(p.mechanism))
            paths.append(p)
            cases.append(_scenario(c, stance, group.axis, p))
        distinct, opposite, bits = check_pair(paths)
        summary[stance] = {
            "axis": group.axis,
            "paths": [p.model_dump() for p in paths],
            "errors": rejected,
            "raw_count": len(group.paths),
            "distinct": distinct,
            "opposite": opposite,
            "separable": distinct and opposite,
            "bits": bits,
            "gap": group.gap,
        }
        buckets.append(StanceCases(stance=stance, cases=cases, evidence_gap=group.gap or None))
    approved = verify_stance_cases(SimpleNamespace(stance_cases=buckets), report, evidence, company_key)
    if any(len(x["cases"]) != len(summary[x["stance"]]["paths"]) for x in approved):
        raise ValueError("V12 and statement checks disagree")
    return {
        "snapshot_hash": cf.digest(c.model_dump(mode="json")),
        "forecast": probs,
        "groups": summary,
        "stance_cases": approved,
    }


def signals(c, actual):
    values = {"operating_income": actual.op_income_m, "eps": actual.eps}
    if c.margin_reference is not None:
        values["gross_margin"] = (
            actual.gross_profit_m - c.margin_reference * actual.revenue_m
            if actual.gross_profit_m is not None and actual.revenue_m is not None and actual.revenue_m > 0
            else None
        )
    tests = {k: None if v is None else v > 0 for k, v in values.items()}
    if "bridge" in c.axes():
        bridge = c.bridge_terms(actual)
        tests["bridge"] = bridge["higher"] if bridge else None
    return tests


def resolve(c: gen.Snapshot, frozen: dict, actual: Actual | None, now: date) -> dict:
    """Select the observable-compatible path, never assert the driver caused the observation."""
    if frozen["snapshot_hash"] != cf.digest(c.model_dump(mode="json")) or now < c.cutoff:
        raise ValueError("invalid snapshot or replay date")
    if actual and (actual.id, actual.issuer, actual.target) != (c.id, c.issuer, c.target):
        raise ValueError("event, issuer or period mismatch")
    if actual is None or actual.reported > now:
        return {"status": "pending" if now <= c.deadline else "not_reported"}
    if actual.period_end <= c.cutoff:
        raise ValueError("target quarter must follow the cutoff")
    if actual.reported > c.deadline:
        return {"status": "late"}
    rev = actual.revenue_m
    if rev is None:
        return {"status": "missing_revenue"}
    area = "below" if rev < c.low_m else "above" if rev > c.high_m else "within"
    stance = next(k for k, v in ZONE.items() if v == area)
    group = frozen["groups"][stance]
    flags = signals(c, actual)
    test = flags.get(group["axis"])
    driver = None
    if group["separable"] and test is not None:
        driver = next(p["driver"] for p in group["paths"] if (p["p_high"] > 50) == test)
    probs = frozen["forecast"]
    maxima = [z for z, p in zip(sp.ZONES, probs) if p == max(probs)] if probs else []
    return {
        "status": "resolved",
        "area": area,
        "stance": stance,
        "secondary": flags,
        "compatible_driver": driver,
        "selected_axis": group["axis"] if group["paths"] else None,
        "rps": sp.rps(probs, area) if probs else 1.0,
        "valid_probabilities": probs is not None,
        "top_credit": 1 / len(maxima) if area in maxima else 0.0,
        "uniform": sp.rps((1 / 3, 1 / 3, 1 / 3), area),
        "within": sp.rps((0, 1, 0), area),
        "actual": actual.model_dump(mode="json"),
    }


def from_companyfacts(c, facts, fiscal_end: date, now: date, cik: int) -> Actual | None:
    """Optional XBRL replay on a known fiscal Q4 end. Reject wrong CIKs and mismatched filing vintages."""
    if int(facts["cik"]) != cik or not c.cutoff < fiscal_end <= c.deadline:
        raise ValueError("unexpected CIK or period")
    values, anchor = {}, None
    for name, metric in (
        ("revenue_m", "revenue"),
        ("gross_profit_m", "gross_profit"),
        ("op_income_m", "operating_income"),
        ("eps", "eps_diluted"),
    ):
        obs = [
            o
            for o in sp.observations(facts, metric, fiscal_end, "quarter")
            if o.filed <= now and o.end == fiscal_end
        ]
        if metric == "eps_diluted":
            # EPS is non-additive: never subtract nine-month EPS from annual EPS.
            obs = [o for o in obs if o.how == "direct"]
        if name == "revenue_m":
            status, anchor = sp.first_after(obs, c.cutoff)
            if status != "reported":
                return None
        item = next((o for o in obs if (o.accn, o.filed) == (anchor.accn, anchor.filed)), None)
        values[name] = (
            None if item is None else Decimal(str(item.value)) / (1 if metric == "eps_diluted" else 1_000_000)
        )
    return Actual(
        id=c.id,
        issuer=c.issuer,
        target=c.target,
        period_end=fiscal_end,
        reported=anchor.filed,
        source=f"SEC CIK {cik}, accession {anchor.accn}",
        **values,
    )
