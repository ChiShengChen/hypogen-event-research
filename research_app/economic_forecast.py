"""V24. Revenue-first forecasts with disjoint partial pooling, sequential checks and deferral."""

from dataclasses import dataclass
from decimal import Decimal as D

from . import active_forecast as v
from . import sequential_forecast as seq
from .earnings import EarningsError
from .earnings_baseline import fmt, thresholds
from .enrichment import digest
from .sec_quarters import Quarter

LEVELS = ("other", "industry", "issuer")
NOTICE = (
    "US GAAP 單季合併，美元。先查營收，以費用彈性估算營業費用，再由費用查證取代推估。"
    "固定稀釋股數，採用可用稅率前假設邊際稅率 21%。歷史誤差範圍沒有保證覆蓋率。"
    "暫不判方向仍保留試算，不代表持平。"
)
REASONS = {
    **seq.REASONS,
    "stable": "歷史誤差範圍內的 EPS 判斷一致，停止追加查證。",
    "history": "剩餘項目缺乏可比較的歷史資料。",
    "cost": "剩餘查證的預期誤差改善未超過逐項成本。",
}


@dataclass
class Sample:
    issuer: str
    industry: str
    event: Quarter
    season: seq.Season
    beta: D = D(".5")

    @property
    def scales(self):
        return self.season.scales

    def level(self, issuer, industry):
        return "issuer" if self.issuer == issuer else "industry" if self.industry == industry else "other"

    def regression(self):
        op = v.observe(self.season.base, "opex")
        if op <= 0:
            return None

        def clip(x):
            return min(D(1), max(D(-1), x))

        return clip(self.season.changes["revenue"]), clip(v.observe(self.season.target, "opex") / op - 1)


def posterior(data, *, slope=False):
    """Normal working model, known variance. Each disjoint level updates the preceding prior once."""
    mu, variance, noise, between = (
        (D(".5"), D(".25"), D(".0625"), D(".09")) if slope else (D(0), D(".0004"), D(".0016"), D(".0004"))
    )
    audit = {}
    for i, level in enumerate(LEVELS):
        xx, xy, n = data[level]
        if i:
            variance += between
        prior = noise / variance
        mu = (prior * mu + xy) / (prior + xx)
        variance = noise / (prior + xx)
        audit[level] = dict(n=n, mean=fmt(mu), sd=fmt(variance.sqrt()))
    return (max(D(0), min(D(1), mu)) if slope else mu), audit


def estimate(samples, issuer, industry, cutoff=None):
    accum = {k: [D(0), D(0), 0] for k in LEVELS}
    for s, x, y in samples:
        if cutoff and s.season.target.filed >= cutoff:
            continue
        stats = accum[s.level(issuer, industry)]
        stats[0] += x * x
        stats[1] += x * y
        stats[2] += 1
    return posterior(accum, slope=True)


def training_set(request, as_of, event, history):
    """No access to the target issuer's event-quarter numbers. Peers stop before the event."""
    pool = request.pool
    industry = pool.industry if pool else "unassigned"
    books = [(request.snapshot, industry, history)]
    sources = []
    for peer in sorted(pool.peers if pool else [], key=lambda p: p.snapshot.cik):
        book = peer.snapshot
        rows = [
            q
            for q in v.visible(request.model_copy(update={"snapshot": book}), as_of)
            if q.filed < event.filed and q.end < event.end
        ]
        books.append((book, peer.industry, rows))
        sources.append(
            dict(
                issuer=book.issuer,
                industry=peer.industry,
                cik=book.cik,
                captured_at=book.captured_at.isoformat(),
                sha256=book.sha256,
                used_quarters=digest([q.model_dump(mode="json") for q in rows]),
            )
        )
    samples = []
    for book, group, rows in books:
        for current, old, base, target in v.training(rows, event.fp):
            if (event.end - current.end).days < 270:
                continue
            changes = {}
            for k in seq.DRIVERS:
                x, _ = seq.signal(current, old, k)
                if x is not None:
                    changes[k] = x
            season = seq.Season(base, target, changes, seq.scaled(changes, old.revenue))
            samples.append(Sample(book.issuer, group, current, season))
    regression = [(s, *pair) for s in samples if (pair := s.regression()) is not None]
    for s in samples:
        s.beta, _ = estimate(regression, s.issuer, s.industry, s.event.filed)
    beta, levels = estimate(regression, request.snapshot.issuer, industry)
    return samples, dict(industry=industry, peers=sources, levels=levels, beta=fmt(beta)), beta


def model(base, changes, beta):
    if "revenue" in changes and "opex" not in changes:
        delta = v.observe(base, "opex") * beta * changes["revenue"]
        changes = changes | {"opex": delta}
    return seq.model(base, changes)


def scale(q):
    return q.revenue / q.shares


def historical(samples, industry, issuer, observed, actions, base, cost):
    """Simulate only the chosen subset, using the slope available before each historical answer."""
    stats = {k: {level: [D(0), D(0), 0] for level in LEVELS} for k in actions}
    errors = {k: [] for k in LEVELS}
    for s, weight in seq.weights(samples, observed):
        season = s.season
        tier = s.level(issuer, industry)
        changes = {k: season.changes[k] for k in observed}
        before = model(season.base, changes, s.beta)
        if before is None:
            continue
        error = abs(seq.eps(before) - season.target.eps)
        errors[tier].append((error / scale(season.base), weight))
        for k in actions:
            if k not in season.changes:
                continue
            after = model(season.base, changes | {k: season.changes[k]}, s.beta)
            if after is None:
                continue
            delta = (error - abs(seq.eps(after) - season.target.eps)) / scale(season.base)
            bucket = stats[k][tier]
            bucket[0] += weight
            bucket[1] += weight * max(D("-.1"), min(D(".1"), delta))
            bucket[2] += 1
    ranking = []
    for k, levels in stats.items():
        n = sum(x[2] for x in levels.values())
        if n < 3 and k != "revenue":
            continue
        gain, audit = posterior(levels)
        gain *= scale(base)
        ranking.append(
            dict(
                driver=k,
                label=seq.DRIVERS[k][1],
                check=seq.DRIVERS[k][2],
                support=n,
                gain_eps=fmt(gain),
                net_eps=fmt(gain - cost),
                cost_eps=fmt(cost),
                levels=audit,
            )
        )
    ranking.sort(key=lambda r: D(r["net_eps"]), reverse=True)
    return ranking, errors


def interval(errors, base, eps):
    """Weighted 80th percentile of historical absolute EPS errors normalized by sales per share."""
    support = sum(map(len, errors.values()))
    if support < 4:
        return None
    distribution = []
    for level in LEVELS:
        values = errors[level]
        if not values:
            continue
        total = sum(w for _, w in values)
        local = total / (total + 4) if distribution else D(1)
        distribution = [(x, (1 - local) * w) for x, w in distribution] + [
            (x, local * w / total) for x, w in values
        ]
    cumulative = D(0)
    for residual, w in sorted(distribution):
        cumulative += w
        if cumulative >= D(".8"):
            radius = residual * scale(base)
            return dict(
                low=fmt(eps - radius),
                high=fmt(eps + radius),
                nominal="0.8",
                support=support,
                levels={k: len(vs) for k, vs in errors.items()},
            )


def verdict(bounds, target, band):
    if not bounds:
        return "defer"
    low, high = (seq.direction(bounds[k], target, band) for k in ("low", "high"))
    return low if low == high else "defer"


def acquire(req, base, prior_revenue, samples, fit, beta, read, target):
    """One mandatory revenue read for any positive budget. Marginal cost applies to follow-ups."""
    changes, observed, steps = {}, {}, []
    inputs = v.baseline(base)
    cost = req.cost_eps
    band = req.material_eps
    candidates = ["revenue"]
    first, _ = historical(samples, fit["industry"], req.snapshot.issuer, {}, candidates, base, cost)
    ranking = first
    bounds = None
    decision = "defer"
    while True:
        if not candidates:
            reason = "complete"
            break
        if len(steps) >= req.budget:
            reason = "budget"
            break
        if decision != "defer":
            reason = "stable"
            break
        if not ranking:
            reason = "history"
            break
        if steps and D(ranking[0]["net_eps"]) <= 0:
            reason = "cost"
            break
        chosen = ranking[0]
        k = chosen["driver"]
        before = seq.eps(inputs)
        delta, value = read(k)
        updated = model(base, changes | {k: delta}, beta) if delta is not None else None
        if updated is not None:
            changes[k] = delta
            inputs = updated
        else:
            value = {**value, "failure": "缺同季可比稅率" if delta is None else "外推超出可用範圍"}
        observed[k] = value
        after = seq.eps(inputs)
        candidates = [d for d in seq.DRIVERS if d not in observed]
        selected = ranking
        ranking, errors = historical(
            samples,
            fit["industry"],
            req.snapshot.issuer,
            seq.scaled(changes, prior_revenue),
            candidates,
            base,
            cost,
        )
        bounds = interval(errors, base, after) if changes else None
        decision = verdict(bounds, target, band)
        steps.append(
            dict(
                number=len(steps) + 1,
                driver=k,
                label=chosen["label"],
                question=chosen["check"],
                value=value,
                applied=updated is not None,
                ranking=selected,
                interval=bounds,
                before=fmt(before),
                after=fmt(after),
                delta=fmt(after - before),
                verdict=decision,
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
        ranking=first,
        total_cost_eps=fmt(len(steps) * cost),
        target_eps=fmt(target),
        band_eps=fmt(band),
        budget=req.budget,
        cost_eps=fmt(cost),
        verdict=decision,
        interval=bounds,
        point_verdict=seq.direction(seq.eps(inputs), target, band) if changes else None,
        deferred_reason=None
        if decision != "defer"
        else "未取得可用數字"
        if not changes
        else "歷史配對不足四組"
        if not bounds
        else "誤差範圍跨越判斷門檻",
    )


def valuation(spec, period_end, inputs, point, bounds, reference):
    """Change one quarter's net income once within an explicitly specified annual scenario."""
    if not reference or not period_end:
        return dict(status="no_consensus", notice="須指定下季期末並有唯一同口徑共識，未計算估值。")
    if not spec:
        return dict(status="no_assumptions", notice="未提供包含季度共識的年度 EPS、年股數及本益比假設。")
    if not 0 <= (spec.fiscal_year_end - period_end).days <= 280:
        raise EarningsError("估值年度與預測季度不一致")
    values = {"point": point}
    if bounds:
        values.update({k: D(bounds[k]) for k in ("low", "high")})
    estimates = {}
    for scenario, eps in values.items():
        income = (eps - D(reference["mid"])) * inputs["diluted_shares"]
        change = income / spec.annual_shares
        new = spec.annual_eps + change
        estimates[scenario] = dict(
            quarter_eps=fmt(eps),
            income_change=fmt(income),
            annual_change=fmt(change),
            annual_eps=fmt(new),
            status="scenario" if new > 0 else "nonpositive_eps",
            values=[
                dict(pe=fmt(m), value=fmt(m * new), delta=fmt(m * change)) for m in sorted(spec.multiples)
            ]
            if new > 0
            else [],
        )
    return dict(
        status="conditional",
        inputs=spec.model_dump(mode="json"),
        scenarios=estimates,
        notice="假設年度 EPS 已包含本季共識，僅替換這一季的淨利差，其他季度固定。本益比為使用者假設。",
    )


def run(request, as_of, event, previous, base, history, reference):
    samples, fit, beta = training_set(request, as_of, event, history)
    target = D(reference["mid"]) if reference else seq.eps(v.baseline(base))
    def read(k):
        return seq.signal(event, previous, k)

    adaptive = request.strategy == "v27"
    if adaptive:
        from . import adaptive_forecast
        from .adaptive_routing import Replay

        replay = Replay(samples, request.snapshot.issuer, fit["industry"], event.filed)
        inputs, audit = adaptive_forecast.acquire(
            request, base, previous.revenue, replay, beta, read, target,
            tax_anchor=seq.tax_rate(previous) is not None and seq.tax_rate(base) is not None,
        )
    else:
        inputs, audit = acquire(request, base, previous.revenue, samples, fit, beta, read, target)
    trace = [
        dict(
            issuer=s.issuer,
            event=s.event.end.isoformat(),
            outcome=s.season.target.end.isoformat(),
            filed=s.season.target.filed.isoformat(),
            accession=s.season.target.accession,
        )
        for s in samples
    ]
    result = seq.package(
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
        version=27 if adaptive else 24,
        notice=adaptive_forecast.NOTICE if adaptive else NOTICE,
    )
    if audit.get("adoption"):
        from .evidence_update import NOTICE as update_notice
        result["notice"] += update_notice
    point = seq.eps(inputs)
    applied = audit["applied"]
    fit["expense_source"] = (
        "observed_yoy" if "opex" in applied else "elasticity" if "revenue" in applied else "prior_year"
    )
    if adaptive and applied:
        fit["expense_source"] = "routed"
    fit["expense_delta"] = result["rows"]["opex"]["delta"]
    result["elasticity"] = fit
    result["sensitivity"] = (
        valuation(request.sensitivity, request.period_end, inputs, point, audit["interval"], reference)
        if applied
        else dict(status="no_evidence", notice="未取得當季數字，略過估值。")
    )
    result["thresholds"] = thresholds(inputs, point, {"mid": fmt(target)}) if applied and reference else {}
    if applied:
        source = "同季共識中點" if reference else "去年同期模型"
        result["question"] = (
            f"{request.snapshot.issuer} 下季毛利增加能否抵銷費用變動，讓稀釋 EPS 超過{source} {fmt(target)} 美元？"
        )
        after_tax = 1 - inputs["tax_rate"]
        if after_tax:
            flip = inputs["opex"] + (point - target) * inputs["diluted_shares"] / after_tax
            margin = inputs["gross_margin"] + (target - point) * inputs["diluted_shares"] / (
                after_tax * inputs["revenue"]
            )
            result["flip"] = dict(
                opex=fmt(flip) if flip >= 0 else None,
                gross_margin=fmt(margin) if margin <= 1 else None,
                target_eps=fmt(target),
            )
            result["falsifier"] = (
                f"固定其他科目，營業費用超過 {fmt(flip)} 美元時，EPS 低於{source}。"
                if flip >= 0
                else "即使費用歸零也無法達到比較目標，須再查毛利與稅後業外。"
            )
        else:
            result["falsifier"] = "本情境稅率為 100%，先核對稅率及業外調整。"
    return result


def outcome(forecast, target, residuals):
    info = seq.outcome(forecast, target, residuals)
    if forecast["version"] == 27:
        from .adaptive_forecast import resolve_nodes
        info["continuation"] = resolve_nodes(forecast, residuals)
    bounds = forecast["interval"]
    if forecast["verdict"] == "defer":
        info["verdict_hit"] = None
    info["inside_interval"] = D(bounds["low"]) <= target.eps <= D(bounds["high"]) if bounds else None
    info["vs_target"] = fmt(target.eps - D(forecast["target_eps"]))
    return info


def share_review(quarter_shares, anchor_shares, net_income):
    """Post-score comparability check. A changed share count does not identify its cause."""
    ratio = quarter_shares / anchor_shares
    flag = not D(".8") <= ratio <= D("1.25")
    return dict(
        review=flag,
        ratio=fmt(ratio),
        event_shares=fmt(quarter_shares),
        base_shares=fmt(anchor_shares),
        at_event_shares=fmt(net_income / quarter_shares) if flag else None,
    )


def review(result, book):
    """Presentation gate added after scoring. Leave the sealed V24 model and its costs unchanged."""
    if result.get("version") not in (24, 27) or not result.get("rows"):
        return
    event = next(q for q in book.quarters if q.end.isoformat() == result["sources"]["event"]["period_end"])
    check = share_review(
        event.shares, D(result["inputs"]["diluted_shares"]), D(result["rows"]["net_income"]["revised"])
    )
    result["share_basis"] = check
    if not check["review"]:
        return
    warning = (
        "當季與基期稀釋股數相差過大，請核對拆併股、增減資及股數口徑。保留原始試算，暫不判方向或換算估值。"
    )
    result.update(
        verdict="defer",
        deferred_reason=warning,
        thresholds={},
        sensitivity={"status": "share_review", "notice": warning},
        question="以同一股數口徑重算後，每股獲利的變化是否仍然成立？",
        falsifier="比較當季與基期的稀釋加權平均股數，再核對每股換算。",
    )
    result.pop("flip", None)
