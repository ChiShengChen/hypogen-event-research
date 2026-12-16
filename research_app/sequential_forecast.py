"""Optional V23 follow-ups. The policy sees history and pays before reading each event signal."""

from dataclasses import dataclass
from decimal import Decimal as D
from itertools import combinations

from . import active_forecast as v
from .earnings_baseline import fmt, statement
from .forecast_translation import bridge
from .sec_quarters import Quarter

DRIVERS = {
    **v.DRIVERS,
    "tax_rate": ("有效稅率", "有效稅率年差", "同一份單季申報的所得稅費用除以正的稅前利益"),
}
NOTICE = (
    "US GAAP 合併單季，美元。只延續已查項目的年變化，股數固定。查到可用稅率前假設邊際稅率 21%。"
    "歷史壓力測試未涵蓋所有未來情境，合併獲利無法單獨證明產品機制。"
)
REASONS = {
    "history": "可用歷史不足三組，保留已完成試算。",
    "cost": "沒有預期誤差改善高於查證成本的剩餘項目。",
    "stable": "其餘項目的歷史變化組合均未改變本次 EPS 判斷。",
    "budget": "已達查證次數上限。",
    "complete": "所有候選項目均已查過。",
}


def direction(eps, target, band):
    change = D(eps) - D(target)
    return "above" if change > band else "below" if change < -band else "within"


def tax_rate(q):
    if q.pretax is None or q.pretax <= 0 or q.income_tax is None:
        return None
    return q.income_tax / q.pretax if 0 <= q.income_tax <= q.pretax else None


def signal(event, previous, driver):
    """Only called for a paid action or for a completed historical season."""
    get = tax_rate if driver == "tax_rate" else lambda q: v.observe(q, driver)
    new, old = get(event), get(previous)
    if new is None or old is None:
        return None, {}
    change = new / old - 1 if driver == "revenue" else new - old
    return change, dict(current=fmt(new), previous=fmt(old), change=fmt(change))


def model(base, changes):
    """Shock the same anchor once. A tax update preserves the non-operating and attribution residuals."""
    inputs = v.baseline(base)
    for driver, change in changes.items():
        if driver == "revenue":
            inputs[driver] *= 1 + change
        elif driver != "tax_rate":
            inputs[driver] += change
    if inputs["gross_margin"] > 1 or inputs["opex"] < 0 or inputs["revenue"] <= 0:
        return None
    if "tax_rate" in changes:
        t0 = tax_rate(base)
        if t0 is None:
            return None
        t1 = t0 + changes["tax_rate"]
        op = inputs["revenue"] * inputs["gross_margin"] - inputs["opex"]
        nonoperating = base.pretax - base.operating_income
        if not 0 <= t1 <= 1 or op + nonoperating <= 0:
            return None
        inputs["tax_rate"] = t1
        inputs["other_after_tax"] = base.net - (base.pretax - base.income_tax) + nonoperating * (1 - t1)
    return inputs


def eps(inputs):
    return D(statement(inputs)["eps"])


@dataclass
class Season:
    base: Quarter
    target: Quarter
    changes: dict
    scales: dict


def scaled(changes, prior_revenue):
    return {k: x / prior_revenue if k == "opex" else x for k, x in changes.items()}


def seasons(history, fp):
    for event, old, base, target in v.training(history, fp):
        changes = {}
        for driver in DRIVERS:
            delta, _ = signal(event, old, driver)
            if delta is not None:
                changes[driver] = delta
        yield Season(base, target, changes, scaled(changes, old.revenue))


def weights(samples, observed):
    """Similar observed YoY changes carry more weight. Missing comparisons are excluded."""
    scales = {}
    for k in observed:
        values = [abs(s.scales[k]) for s in samples if k in s.scales]
        scales[k] = max(D(".01"), sum(values, D(0)) / max(1, len(values)))
    for s in samples:
        if observed.keys() <= s.scales.keys():
            distance = sum((abs(x - s.scales[k]) / scales[k] for k, x in observed.items()), D(0))
            yield s, 1 / (1 + distance)


def reconsider(samples, base, old_revenue, changes, remaining, cost, target, band):
    """No event object here. An action changes history-based risk conditional on revealed metrics."""
    gains = {k: [] for k in remaining}
    current = eps(model(base, changes))
    bounds = [current]
    for s, weight in weights(samples, scaled(changes, old_revenue)):
        before = model(s.base, {k: s.changes[k] for k in changes})
        available = [k for k in remaining if k in s.changes]
        for size in range(1, len(available) + 1):
            for subset in combinations(available, size):
                extra = {k: s.changes[k] for k in subset}
                stress = model(base, changes | extra)
                if stress is not None:
                    bounds.append(eps(stress))
                if size == 1 and before and stress:
                    after = model(s.base, {k: s.changes[k] for k in changes} | extra)
                    if after is not None:
                        gain = abs(eps(before) - s.target.eps) - abs(eps(after) - s.target.eps)
                        gains[subset[0]].append((weight, gain))
    ranking, insufficient = [], {}
    for k, values in gains.items():
        if len(values) < 3:
            insufficient[k] = len(values)
            continue
        gain = sum(w * g for w, g in values) / sum(w for w, g in values)
        ranking.append(
            dict(
                driver=k,
                label=DRIVERS[k][1],
                check=DRIVERS[k][2],
                support=len(values),
                gain_eps=fmt(gain),
                cost_eps=fmt(cost),
                net_eps=fmt(gain - cost),
            )
        )
    ranking.sort(key=lambda r: D(r["net_eps"]), reverse=True)
    verdicts = {direction(x, target, band) for x in bounds}
    return ranking, dict(
        low=fmt(min(bounds)),
        high=fmt(max(bounds)),
        can_flip=len(verdicts) > 1,
        scenarios=len(bounds) - 1,
        insufficient=insufficient,
    )


def acquire(base, old_revenue, samples, first, read, *, budget, cost, target, band):
    """Bounded policy with a single reader. Failed probes consume budget and preserve prior evidence."""
    changes, observed, steps = {}, {}, []
    inputs = v.baseline(base)
    ranking, stress = first, None
    while True:
        remaining = [k for k in DRIVERS if k not in observed]
        if not remaining or len(steps) == budget:
            reason = "budget" if remaining else "complete"
            ranking, stress = [], None
            break
        if steps:
            ranking, stress = reconsider(samples, base, old_revenue, changes, remaining, cost, target, band)
        if not ranking:
            reason = "history"
            break
        if stress and not stress["can_flip"]:
            reason = "stable"
            break
        if D(ranking[0]["net_eps"]) <= 0:
            reason = "cost"
            break
        k = ranking[0]["driver"]
        before = eps(inputs)
        delta, signal_data = read(k)
        next_inputs = model(base, changes | {k: delta}) if delta is not None else None
        failure = None
        if next_inputs is None:
            failure = "缺同季可比稅率" if delta is None else "外推超出可用範圍"
        else:
            changes[k] = delta
            inputs = next_inputs
        observed[k] = signal_data if not failure else dict(**signal_data, failure=failure)
        after = eps(inputs)
        steps.append(
            dict(
                number=len(steps) + 1,
                driver=k,
                label=DRIVERS[k][1],
                question=DRIVERS[k][2],
                value=observed[k],
                applied=failure is None,
                ranking=ranking,
                stress=stress,
                before=fmt(before),
                after=fmt(after),
                delta=fmt(after - before),
                verdict=direction(after, target, band),
            )
        )
    return inputs, dict(
        steps=steps,
        queries=len(steps),
        observed=observed,
        applied=list(changes),
        stop_code=reason,
        stop=REASONS[reason],
        remaining_ranking=ranking,
        remaining_stress=stress,
        total_cost_eps=fmt(len(steps) * cost),
        target_eps=fmt(target),
        band_eps=fmt(band),
        budget=budget,
        cost_eps=fmt(cost),
        verdict=direction(eps(inputs), target, band),
    )


def run(request, as_of, event, previous, base, history, ranking, trace, reference):
    baseline = v.baseline(base)
    target = D(reference["mid"]) if reference else eps(baseline)
    inputs, audit = acquire(
        base,
        previous.revenue,
        list(seasons(history, event.fp)),
        ranking,
        lambda k: signal(event, previous, k),
        budget=request.budget,
        cost=request.cost_eps,
        target=target,
        band=request.material_eps,
    )
    audit["ranking"] = ranking
    return package(
        request,
        as_of,
        event,
        previous,
        base,
        history,
        trace,
        reference,
        inputs,
        audit,
        version=23,
        notice=NOTICE,
    )


def package(
    request, as_of, event, previous, base, history, trace, reference, inputs, audit, *, version, notice
):
    book = request.snapshot
    baseline = v.baseline(base)
    target = D(audit["target_eps"])
    rows = bridge(statement(baseline), statement(inputs))
    result = dict(
        version=version,
        issuer=book.issuer,
        entity=book.entity,
        cik=book.cik,
        as_of=as_of.isoformat(),
        purpose=request.purpose,
        quarter=v.NEXT[event.fp],
        period_end=request.period_end.isoformat() if request.period_end else None,
        basis="US_GAAP",
        scope="consolidated",
        duration="quarter",
        currency="USD",
        selected=next(iter(audit["applied"]), None),
        history=trace,
        target_kind="consensus" if reference else "prior_year",
        notice=notice,
        rows=rows,
        inputs={k: fmt(x) for k, x in baseline.items()},
        revised_inputs={k: fmt(x) for k, x in inputs.items()},
        sources={
            k: book.source(q) for k, q in (("event", event), ("previous", previous), ("baseline", base))
        },
        training_sources=[book.source(q) for q in history],
        captured_at=book.captured_at.isoformat(),
        snapshot_sha256=book.sha256,
        **audit,
    )
    if "tax_rate" in audit["applied"]:
        result["base_tax_rate"] = fmt(tax_rate(base))
    if audit["applied"]:
        labels = "、".join(DRIVERS[k][1] for k in audit["applied"])
        result["question"] = f"{book.issuer} 若{labels}延續到下季，稀釋 EPS 能否超過 {fmt(target)} 美元？"
        result["falsifier"] = "逐項核對下季年變化與毛利、費用差額。若主要項目反向，撤回對應的延續假設。"
    return result


def outcome(forecast, target, residuals):
    """Resolve all applied signals plus the decision, against the original frozen comparator."""
    directions, tax = {}, {}
    for driver in forecast["applied"]:
        if driver == "tax_rate":
            rate = tax_rate(target)
            tax = {"actual_tax_rate": fmt(rate) if rate is not None else None}
            if rate is None:
                directions[driver] = "unavailable"
                continue
            expected = D(forecast["observed"][driver]["change"])
            actual = D(fmt(rate)) - D(forecast["base_tax_rate"])
        else:
            expected = D(forecast["rows"][driver]["delta"])
            actual = D(residuals[driver]["vs_baseline"])
        directions[driver] = (
            "unchanged" if not expected or not actual else "same" if expected * actual > 0 else "opposite"
        )
    actual = direction(target.eps, forecast["target_eps"], D(forecast["band_eps"]))
    return dict(
        **tax, driver_directions=directions, actual_verdict=actual, verdict_hit=actual == forecast["verdict"]
    )
