"""V26 issuer-level persistence estimates. Never infer a product mechanism from a 10-Q."""

from datetime import UTC, date, datetime
from decimal import Decimal as D
from decimal import localcontext
from typing import Literal

from . import active_forecast as active
from .earnings import EarningsError
from .earnings_baseline import fmt, statement
from .economic_forecast import share_review
from .enrichment import digest
from .historical_estimates import NOTICE, summarize
from .schema import Schema
from .sec_quarters import Quarter, Snapshot

PARENTS = {"revenue": [], "gross_margin": ["revenue"], "opex": []}
SEC_NOTICE = (
    "只檢驗合併營收、毛利率與費用的年變化方向是否延續。毛利率以營收延續為前提，費用獨立。"
    "以下美元試算不能證明轉單、降價或其他產品機制。" + NOTICE
)


class FilingInput(Schema):
    kind: Literal["sec"]
    snapshot: Snapshot
    period_end: date | None = None
    purpose: Literal["historical_replay", "live"] = "historical_replay"


def changes(event, old):
    return {
        k: (active.observe(event, k) - active.observe(old, k)) / (1 if k == "gross_margin" else old.revenue)
        for k in PARENTS
    }


def persistence(signals, realized):
    return {k: (signals[k] * realized[k] > 0 if signals[k] else None) for k in PARENTS}


def pairs(history):
    for fp in active.NEXT:
        for event, old, base, target in active.training(history, fp):
            signals, realized = changes(event, old), changes(target, base)
            yield (
                (event, old, base, target),
                persistence(signals, realized),
                {k: realized[k] / signals[k] for k in PARENTS if signals[k] * realized[k] > 0},
            )


def scenarios(inputs, prior, amounts):
    """Three operating states times two independent expense states, with fixed shares and tax."""
    sales, margin, expense = (D(str(prior[k])) for k in PARENTS)
    branches = []
    for enabled, mass in [
        ([], 1 - sales),
        (["revenue"], sales * (1 - margin)),
        (["revenue", "gross_margin"], sales * margin),
    ]:
        for tail, weight in [([], 1 - expense), (["opex"], expense)]:
            selected = enabled + tail
            data = inputs.copy()
            for k in selected:
                data[k] += amounts[k]
            if data["revenue"] <= 0 or data["gross_margin"] > 1 or data["opex"] < 0:
                raise EarningsError("歷史增量會使營收、毛利率或營業費用超出會計範圍")
            branches.append((mass * weight, selected, statement(data)))
    branches.sort(key=lambda b: D(b[2]["eps"]))
    cumulative, median = D(0), None
    for weight, _, row in branches:
        cumulative += weight
        if cumulative >= D(".5") and median is None:
            median = row["eps"]
    average = {k: fmt(sum(w * D(r[k]) for w, _, r in branches)) for k in branches[0][2]}
    return dict(
        expected_eps=average["eps"],
        median_eps=median,
        expected=average,
        baseline=statement(inputs),
        scenarios=[dict(enabled=ks, probability=fmt(w), rows=r) for w, ks, r in branches],
    )


def project(inputs, nodes):
    prior = {k: n["prior"] for k, n in nodes.items()}
    amounts = {k: D(n["effects"][k]["p50"]) for k, n in nodes.items()}
    return scenarios(inputs, prior, amounts)


def sensitivity(rows, inputs, forecast):
    """Drop a completed comparison, not a filing shared with other comparisons."""
    trials = []
    center = D(forecast["median_eps"])
    for index, (key, _, _) in enumerate(rows):
        nodes, gaps = summarize(PARENTS, {k: [k] for k in PARENTS}, rows[:index] + rows[index + 1 :])
        row = {"omitted": key, "gaps": gaps, "median_eps": None, "change": None}
        if not gaps:
            try:
                point = project(inputs, nodes)["median_eps"]
                row.update(median_eps=point, change=fmt(D(point) - center))
            except EarningsError as exc:
                gaps.append(str(exc))
        trials.append(row)
    valid = [r for r in trials if r["median_eps"] is not None]
    values = [D(r["median_eps"]) for r in valid]
    worst = max(valid, key=lambda r: abs(D(r["change"])), default=None)
    return {
        "n": len(valid),
        "unavailable": len(rows) - len(valid),
        "low": fmt(min(values)) if valid else None,
        "high": fmt(max(values)) if valid else None,
        "max_move": fmt(abs(D(worst["change"]))) if worst else None,
        "most_influential": worst["omitted"] if worst else None,
        "trials": trials,
    }


def estimate(req, cutoff, *, stress=False):
    with localcontext() as ctx:
        ctx.prec = 60
        return _estimate(req, cutoff, stress)


def _estimate(req, cutoff, stress):
    book = req.snapshot
    visible = active.visible(req, cutoff)
    event, old, base, history = active.context(visible, cutoff, req.period_end)
    signals = changes(event, old)
    scale = {k: D(1) if k == "gross_margin" else base.revenue for k in PARENTS}
    full = {k: signals[k] * scale[k] for k in PARENTS}
    training, rows = [], []
    for (e, prev, b, t), states, ratios in pairs(history):
        key = e.end.isoformat()
        delta = {k: {k: full[k] * ratio} for k, ratio in ratios.items()}
        rows.append((key, states, delta))
        training.append(
            dict(
                case_id=key,
                previous=prev.end.isoformat(),
                baseline=b.end.isoformat(),
                outcome=t.end.isoformat(),
                states=states,
                effects={k: fmt(v[k]) for k, v in delta.items()},
            )
        )
    nodes, gaps = summarize(PARENTS, {k: [k] for k in PARENTS}, rows)
    for k in PARENTS:
        if not signals[k]:
            gaps.append(f"{active.DRIVERS[k][0]} 本季無年變化，無方向可延續")
    check = share_review(event.shares, base.shares, base.net)
    if check["review"]:
        gaps.append("與基準的稀釋股數差距過大，待核對拆併股及股數口徑")
    inputs = active.baseline(base)
    result = dict(
        kind="sec",
        issuer=book.issuer,
        cik=book.cik,
        quarter=active.NEXT[event.fp],
        as_of=cutoff.isoformat(),
        purpose=req.purpose,
        anchor=base.model_dump(mode="json"),
        directions={k: (val > 0) - (val < 0) for k, val in signals.items()},
        period_end=req.period_end.isoformat() if req.period_end else None,
        event=event.end.isoformat(),
        previous=old.end.isoformat(),
        baseline=base.end.isoformat(),
        captured_at=book.captured_at.isoformat(),
        snapshot_sha256=book.sha256,
        visible_sha256=digest([q.model_dump(mode="json") for q in visible]),
        sources={q.end.isoformat(): book.source(q) for q in visible},
        inputs={k: fmt(v) for k, v in inputs.items()},
        share_basis=check,
        signals={k: fmt(val) for k, val in signals.items()},
        full_change={k: fmt(val) for k, val in full.items()},
        n_cases=len(rows),
        training=training,
        nodes=nodes,
        gaps=gaps,
        notice=SEC_NOTICE,
        forecast=None,
    )
    if not gaps:
        try:
            result["forecast"] = project(inputs, nodes)
        except EarningsError as exc:
            gaps.append(str(exc))
    if stress and result["forecast"]:
        result["sensitivity"] = sensitivity(rows, inputs, result["forecast"])
    return result


def preview(report, req):
    if report["target"].strip().casefold() not in {
        req.snapshot.issuer.casefold(),
        req.snapshot.entity.casefold(),
    }:
        raise EarningsError("須以相同的 SEC 代號或公司全名為研究標的")
    return estimate(req, datetime.fromisoformat(report["as_of"]), stress=True)


def matches(result, target):
    return (
        target.fp == result["quarter"]
        and 75 <= (target.end - date.fromisoformat(result["event"])).days <= 110
        and 350 <= (target.end - date.fromisoformat(result["baseline"])).days <= 380
        and target.published > datetime.fromisoformat(result["as_of"])
        and (not result["period_end"] or target.end.isoformat() == result["period_end"])
    )


def score(result, target):
    """Evaluate only observable conditional events. EPS never supplies a node label."""
    if not matches(result, target):
        raise EarningsError("須使用同一基準對應的下一季申報")
    with localcontext() as ctx:
        ctx.prec = 60
        realized = changes(target, Quarter.model_validate(result["anchor"]))
        states = persistence(result["directions"], realized)
        nodes = {}
        for k, parents in PARENTS.items():
            prior = result["nodes"][k]["prior"]
            eligible = all(states[p] is True for p in parents) and states[k] is not None
            brier = None
            if eligible and prior is not None:
                brier = fmt((D(str(prior)) - int(states[k])) ** 2)
            nodes[k] = dict(eligible=eligible, continued=states[k], brier=brier)
        errors = (
            {k: fmt(abs(D(result["forecast"][k]) - target.eps)) for k in ("median_eps", "expected_eps")}
            if result["forecast"]
            else {}
        )
        return dict(eps=fmt(target.eps), errors=errors, nodes=nodes)


def resolve(result, snapshot, recorded_at):
    if (snapshot.issuer, snapshot.cik) != (result["issuer"], result["cik"]):
        raise EarningsError("實績公司與原始申報不符")
    if snapshot.captured_at > datetime.now(UTC):
        raise EarningsError("快照取得時間晚於現在")
    target = active.unique(
        q for q in snapshot.quarters if q.published <= snapshot.captured_at and matches(result, q)
    )
    if not target:
        raise EarningsError("尚無唯一匹配的下季申報")
    if result["purpose"] == "live" and target.filed <= recorded_at.astimezone(UTC).date():
        raise EarningsError("須在實績公告日前登記")
    return dict(
        **score(result, target),
        source=snapshot.source(target),
        filing=target.model_dump(mode="json"),
        captured_at=snapshot.captured_at.isoformat(),
        snapshot_sha256=snapshot.sha256,
    )
