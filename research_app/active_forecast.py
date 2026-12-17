"""Optional financial checks, isolated from free-form discovery and stance review."""

import re
from datetime import date, datetime, timezone
from decimal import Decimal as D
from decimal import localcontext
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .economic_inputs import PeerPool, Sensitivity
from .earnings import EarningsError
from .earnings_baseline import KEY, fmt, scenario_gap, statement
from .enrichment import digest
from .forecast_translation import bridge, view
from .schema import Amount, Nonempty, Schema
from .sec_quarters import Snapshot

DRIVERS = {
    "revenue": ("營收", "營收年增率", "同一季損益表營收，排除只看訂單或出貨的替代值"),
    "gross_margin": ("毛利率", "毛利率年差", "同一季毛利除以營收，分開查售價、成本及產品組合"),
    "opex": ("營業費用", "營業費用年差", "同一季毛利減營業利益，另查一次性支出"),
}
NOTICE = "單季合併 US GAAP，金額為美元。只延續查到的一項年變化，固定去年同期股數、其他稅後損益及假設稅率 21%。公司層級的試算無法證實個別訂單或產品機制。"
NEXT = {"Q1": "Q2", "Q2": "Q3"}


class Request(Schema):
    snapshot: Snapshot
    purpose: Literal["historical_replay", "live"] = "historical_replay"
    card_id: Nonempty | None = None
    period_end: date | None = None
    strategy: Literal["v22", "v23", "v24", "v27"] = "v22"
    adoption: Literal["full", "half", "adaptive"] = "full"
    followup: Literal["expected", "stable"] = "expected"
    pool: PeerPool | None = None
    sensitivity: Sensitivity | None = None
    budget: Annotated[int, Field(strict=True, ge=0, le=4)] = Field(
        default_factory=lambda data: {"v23": 4, "v24": 2, "v27": 2}.get(data.get("strategy"), 1)
    )
    material_eps: Annotated[Amount, Field(ge=0)] = D("0.01")
    cost_eps: Annotated[Amount, Field(ge=0)] = D(0)

    @model_validator(mode="after")
    def validate_budget(self):
        if self.strategy != "v27" and self.adoption != "full":
            raise ValueError("證據採信模式只適用於 V27")
        if self.strategy != "v27" and self.followup != "expected":
            raise ValueError("穩健追加查證只適用於 V27")
        if self.strategy == "v22" and (self.budget > 1 or self.material_eps != D(".01")):
            raise ValueError("多步預算與 EPS 判斷幅度只適用於 V23、V24 或 V27")
        if self.strategy not in ("v24", "v27") and (self.pool or self.sensitivity):
            raise ValueError("產業樣本與年度估值敏感度只適用於 V24 或 V27")
        if self.pool and any(p.snapshot.cik == self.snapshot.cik or p.snapshot.issuer == self.snapshot.issuer
                             for p in self.pool.peers):
            raise ValueError("參考樣本不可包含研究公司")
        if self.sensitivity and not self.period_end:
            raise ValueError("估值試算須指定預測季度期末")
        return self


def unique(rows):
    matches = list(rows)
    return matches[0] if len(matches) == 1 else None


def prior(rows, event):
    return unique(q for q in rows if q.fp == event.fp and 350 <= (event.end - q.end).days <= 380)


def following(rows, event):
    return unique(q for q in rows if q.fp == NEXT.get(event.fp) and 75 <= (q.end - event.end).days <= 110)


def baseline(q):
    op = q.operating_income
    return dict(
        revenue=q.revenue,
        gross_margin=q.gross / q.revenue,
        opex=q.gross - op,
        diluted_shares=q.shares,
        tax_rate=D(".21"),
        other_after_tax=q.net - D(".79") * op,
    )


def observe(q, driver):
    if driver == "revenue":
        return q.revenue
    if driver == "gross_margin":
        return q.gross / q.revenue
    if driver == "opex":
        return q.gross - q.operating_income
    raise ValueError(driver)


def apply_signal(inputs, event, previous, drivers):
    """An observation is one metric, not one document or API call."""
    model = inputs.copy()
    signals = {}
    for driver in drivers:
        new, old = observe(event, driver), observe(previous, driver)
        change = new / old - 1 if driver == "revenue" else new - old
        model[driver] = inputs[driver] * (1 + change) if driver == "revenue" else inputs[driver] + change
        signals[driver] = dict(current=fmt(new), previous=fmt(old), change=fmt(change))
    if model["gross_margin"] > 1 or model["opex"] < 0 or model["revenue"] <= 0:
        return inputs.copy(), signals, "沿用年變化會超出財報可用範圍，退回同期基準。"
    return model, signals, None


def training(rows, fp):
    """Rows exclude the event. A backtest feature must have been public before its own label."""
    for event in rows:
        if event.fp != fp or event.filed.year < 2019:
            continue
        old = prior(rows, event)
        target = following(rows, event)
        base = following(rows, old) if old else None
        if not (base and target and old.filed < base.filed < event.filed < target.filed):
            continue
        if not 350 <= (target.end - base.end).days <= 380:
            continue
        yield event, old, base, target


def policy(history, fp, cost):
    """Empirical reduction in next-quarter absolute EPS error. No current-quarter values."""
    gains = {k: D(0) for k in DRIVERS}
    trace = []
    for event, previous, base, target in training(history, fp):
        inputs = baseline(base)
        error = abs(D(statement(inputs)["eps"]) - target.eps)
        offsets = {}
        for driver in DRIVERS:
            revised, _, _ = apply_signal(inputs, event, previous, [driver])
            delta = error - abs(D(statement(revised)["eps"]) - target.eps)
            gains[driver] += delta
            offsets[driver] = fmt(delta)
        trace.append(dict(event=event.end.isoformat(), outcome=target.end.isoformat(), gains=offsets))
    if len(trace) < 3:
        return [], trace
    estimates = []
    for k, total in gains.items():
        gain = total / len(trace)
        estimates.append(
            dict(
                driver=k,
                label=DRIVERS[k][1],
                check=DRIVERS[k][2],
                gain_eps=fmt(gain),
                cost_eps=fmt(cost),
                net_eps=fmt(gain - cost),
            )
        )
    estimates.sort(key=lambda x: D(x["net_eps"]), reverse=True)
    return estimates, trace


def visible(request, as_of):
    book = request.snapshot
    now = datetime.now(timezone.utc)
    if book.captured_at > now or as_of > now:
        raise EarningsError("快照或研究截點晚於現在")
    if request.purpose == "live" and book.captured_at > as_of:
        raise EarningsError("正式試算須使用截點前取得的快照。事後下載僅供歷史回放。")
    return sorted((q for q in book.quarters if q.published <= as_of), key=lambda q: q.end)


def context(rows, as_of, period_end):
    if not rows or rows[-1].fp not in NEXT:
        raise EarningsError("缺可用的第一或第二財季 10-Q。第三季後須另查年報。")
    event = rows[-1]
    history = [q for q in rows[:-1] if q.filed < event.filed]
    previous = prior(history, event)
    base = following(history, previous) if previous else None
    if not base or previous.filed >= base.filed:
        raise EarningsError("缺少可唯一對應的去年同期與其下一季 10-Q")
    cutoff = as_of.astimezone(timezone.utc).date()
    if period_end is not None:
        if not (
            cutoff <= period_end
            and 75 <= (period_end - event.end).days <= 110
            and 350 <= (period_end - base.end).days <= 380
        ):
            raise EarningsError("指定期末與預估財季不相符")
    elif (cutoff - event.end).days >= 75:
        raise EarningsError("快照可能過期，請明確指定尚未結束的下一季期末")
    return event, previous, base, history


def predict(request, as_of, *, reference=None):
    """Select before observing. Version 22 keeps its single-read contract."""
    with localcontext() as ctx:
        ctx.prec = 60
        book = request.snapshot
        event, previous, base, history = context(visible(request, as_of), as_of, request.period_end)
        if request.strategy in ("v24", "v27"):
            from .economic_forecast import run
            return run(request, as_of, event, previous, base, history, reference)
        ranking, trace = policy(history, event.fp, request.cost_eps)
        if request.strategy == "v23":
            from .sequential_forecast import run
            return run(request, as_of, event, previous, base, history, ranking, trace, reference)
        chosen = None
        stop = None
        if not ranking:
            stop = "可比歷史少於三組，無法估計查證價值。"
        elif not request.budget:
            stop = "查證預算為零。"
        elif D(ranking[0]["net_eps"]) <= 0:
            stop = "過去的平均誤差改善未超過查證成本。"
        else:
            chosen = ranking[0]["driver"]
        inputs = baseline(base)
        revised, signals, invalid = apply_signal(inputs, event, previous, [chosen] if chosen else [])
        rows = bridge(statement(inputs), statement(revised))
        target = NEXT[event.fp]
        selected = DRIVERS[chosen][1] if chosen else None
        result = dict(
            version=22,
            issuer=book.issuer,
            entity=book.entity,
            cik=book.cik,
            as_of=as_of.isoformat(),
            purpose=request.purpose,
            quarter=target,
            period_end=request.period_end.isoformat() if request.period_end else None,
            basis="US_GAAP",
            scope="consolidated",
            duration="quarter",
            currency="USD",
            ranking=ranking,
            history=trace,
            observed=signals,
            selected=chosen,
            queries=len(signals),
            stop=invalid or stop,
            notice=NOTICE,
            rows=rows,
            inputs={k: fmt(v) for k, v in inputs.items()},
            sources={
                k: book.source(q) for k, q in (("event", event), ("previous", previous), ("baseline", base))
            },
            training_sources=[book.source(q) for q in history],
            captured_at=book.captured_at.isoformat(),
            snapshot_sha256=book.sha256,
        )
        if chosen:
            result["question"] = (
                f"{book.issuer} {event.end} 的{selected}若延續到下一財季 {target}，稀釋 EPS 會差多少？"
            )
            result["falsifier"] = f"若下季{selected}反向或消失，撤回延續假設。另核對成本、稅率與股數。"
        return result


def countercheck(result):
    """Operating income is unchanged on the line Δ gross profit = Δ operating expenses."""
    if not result["selected"] or (result["version"] == 22 and result["stop"]):
        return None
    rows = result["rows"]
    if result["selected"] == "opex":
        metric, other, label = "gross_profit", "opex", "毛利"
    else:
        metric, other, label = "opex", "gross_profit", "營業費用"
    delta = D(rows[other]["delta"])
    level = D(rows[metric]["baseline"]) + delta
    if level < 0 and metric == "opex":
        return dict(metric=metric, question="預估毛利已低於原營業利益。即使費用降至零也無法回到基準。")
    return dict(
        metric=metric,
        level=fmt(level),
        delta=fmt(delta),
        question=f"固定試算中的另一項，{label}若為 {level:,f} 美元，營業利益就會回到基準。"
        "實際毛利年增額是否大於營業費用年增額？",
    )


def preview(report, request):
    book = request.snapshot
    if report["target"].strip().casefold() not in {book.issuer.casefold(), book.entity.casefold()}:
        raise EarningsError("須以相同的 SEC 代號或公司全名為研究標的")
    data = view(report)
    card = None
    if request.card_id:
        card = next((c for c in data["cards"] if c["id"] == request.card_id), None)
        if not card:
            raise EarningsError("找不到原題")
    reference = None
    if request.strategy in ("v23", "v24", "v27") and request.period_end:
        key = dict(issuer=book.issuer, period_end=request.period_end.isoformat(), duration="quarter",
                   basis="US_GAAP", scope="consolidated", currency="USD")
        matches = [b["references"]["consensus"]["eps"] for b in data.get("baselines", [])
                   if all(b["key"].get(k) == key[k] for k in ("issuer", *KEY))
                   and b["references"].get("consensus", {}).get("eps")]
        reference = unique(matches)
        if len(matches) > 1:
            raise EarningsError("多份同口徑的共識未能唯一比對，請先確認")
    result = predict(request, datetime.fromisoformat(report["as_of"]), reference=reference)
    if request.strategy in ("v24", "v27"):
        from .economic_forecast import review
        review(result, book)
    result["countercheck"] = countercheck(result)
    result.update(report_id=report.get("report_id"), revision=report.get("revision"))
    if card:
        result["original"] = {k: card.get(k) for k in ("id", "question", "scope", "status", "falsifier")}
        result["mechanism_check"] = gaps(card)
    result["eps_gap"] = None
    if result["period_end"] and not result.get("share_basis", {}).get("review") and (
        request.strategy not in ("v24", "v27") or result["queries"]
    ):
        result["eps_gap"] = scenario_gap(data.get("baselines", []), result, result["rows"])
    result["fingerprint"] = digest(result)
    return result


# The evidence question is unconstrained. These are its downstream, accounting-specific checks.
CHECKS = {
    "equipment": (
        "淨資本化折讓",
        "扣除保量與配套成本後，已啟用設備的折讓按剩餘折舊期分攤，本期折舊少多少？",
        "採購附註、固定資產增加額、可使用日、耐用年限及折舊",
    ),
    "attach_rate": (
        "新增配套率",
        "扣掉原已含在整機價格的配件後，每台驗收系統額外付費的數量是多少？",
        "配套規格、認列系統數、獨立付費率與淨價",
    ),
    "inventory": (
        "未補回缺口",
        "扣除可動用庫存、合格到貨與季內補交後，仍有多少需求無法認列？",
        "分廠庫存、日耗量、到貨與驗收時間",
    ),
    "price": (
        "實現淨價",
        "同品項扣除折讓與補貼後的單位淨價，較原合約改變多少？",
        "產品營收、折讓附註及同品項認列量",
    ),
    "timing": (
        "淨跨期量",
        "已出貨但尚未驗收的數量，扣除季內追回後還有多少跨期？",
        "驗收條款、合約負債及期後認列",
    ),
    "volume": (
        "新增認列量",
        "扣除取消、替代舊單和重複計算後，當季淨新增認列量有多少？",
        "分單、客戶驗收、舊批次撤銷及同品項淨價",
    ),
    "margin": (
        "可比毛利率",
        "排除一次性項目並固定產品組合後，毛利率與同口徑基準差幾個百分點？",
        "同期間營收、銷貨成本與產品組合",
    ),
    "cost": (
        "未轉嫁成本",
        "扣除客戶承擔及可資本化的部分後，當期增加多少費用？",
        "成本附註、轉嫁條款及費用入帳期間",
    ),
    "other": (
        "增量營業利益",
        "相對無事件基準，額外毛利能否支付當期新增營業費用？",
        "分部營收、銷貨成本與營業費用",
    ),
}


# Prefer an explicit accounting question over incidental words in a longer mechanism.
# These rules suggest where to look. They never impose a label on the original question.
SPECIFIC = [
    (
        r"費率|單次.{0,8}費|一次性.{0,8}費|one.time expense",
        "經常性費用",
        "扣除單次項目後，與前期相比，費用率上升是費用增加還是營收分母縮小？",
        "同口徑費用、單次調整明細與同期營收",
    ),
    (
        r"重列|移出|分拆|deconsolidat|restat",
        "可比基期",
        "保持其餘交易不變，扣除移出業務並還原內部沖銷，前期營業利益需重列多少？",
        "原報表、重列調節表、移出業務營益與合併沖銷",
    ),
    (
        r"營業現金流|購建付現|自由現金流|free cash flow",
        "自由現金流變動",
        "同期間營業現金流的增加額，是否足以支付新增現金資本支出？",
        "現金流量表的營業現金流與購置固定資產付現，排除非現金交易",
    ),
    (
        r"月付|年付|月費|訂閱|付費合約|subscription|subscriber",
        "每戶淨增收入",
        "同一帳戶群每月新認列收入，扣掉流失的舊方案收入與折讓，淨增加多少？",
        "生效月份、續約戶數、新舊方案重疊戶數、淨價、遞延收入與取消率",
    ),
    (
        r"新機庫存|零售量|通路庫存|sell.through|channel inventory",
        "通路庫存變動",
        "同區同款批發進貨減去終端零售，再調整退貨與調撥，是否能解釋通路庫存變動？",
        "同款期初與期末庫存、批發量、零售量、退貨與調撥",
    ),
    (
        r"汰換|舊機|改買|改用競品|replacement cycle",
        "替代與遞延量",
        "少買的數量中，多少轉向其他選項，多少只延到下一期？",
        "同期新舊品成交、品牌市占、取消訂單與後續補購",
    ),
    (
        r"產線|增開.{0,8}線|運力|稼動率|utilization",
        "可獲利的新增利用量",
        "扣除上游供應限制及客戶驗收時間後，新增認列毛利與可省費用能否覆蓋閒置成本？",
        "合格可用產能、實際利用量、驗收、單位貢獻與可避免成本",
    ),
    (
        r"每件收入|單位收入|平均售價|組合效應|price.mix",
        "同類淨價與組合",
        "按前期各類銷量權重重算本期單位收入，與實際均價的差額有多少來自組合？",
        "各品類兩期的銷量及扣除附加費後的淨收入",
    ),
]


def gaps(card):
    label, question, inputs = next(
        (
            (label, q, source)
            for pattern, label, q, source in SPECIFIC
            if re.search(pattern, card["question"], re.I)
        ),
        CHECKS.get(card.get("driver"), CHECKS["other"]),
    )
    extra = card.get("supplement") or {}
    return dict(
        card_id=card["id"],
        variable=label,
        question=question,
        inputs=inputs,
        bridge=extra.get("bridge") or card.get("formula"),
        scope=card.get("scope"),
        period=card.get("period"),
        original=card["question"],
        discriminator=extra.get("discriminator") or card.get("public_check"),
        falsifier=extra.get("flip") or card.get("falsifier"),
        status="needs_evidence" if card["status"] == "needs_inputs" else "review",
        verification="未揭露時保留缺口。不得以整體 EPS 代替此機制的證據。",
    )


def priority(data):
    """Value of perfect information under a two-endpoint, equal-weight stress test.

    A wrong above/below call costs its absolute miss from the consensus midpoint.
    No rankings across currencies, companies, periods or product vs company models.
    """
    groups = []
    for b in data.get("baselines", []):
        for group in b.get("reverse_checks", []):
            candidates = []
            for c in group["checks"]:
                if c["status"] != "crosses":
                    continue
                target = D(group["target_eps"])
                below = target - D(c["eps_min"])
                above = D(c["eps_max"]) - target
                value = min(below, above) / 2
                if value > 0:
                    candidates.append(
                        {k: c[k] for k in ("driver", "question", "public_check", "falsifier")}
                        | dict(stress_value_eps=fmt(value))
                    )
            if candidates:
                candidates.sort(key=lambda c: D(c["stress_value_eps"]), reverse=True)
                groups.append(
                    dict(
                        key=b["key"],
                        product=group.get("product"),
                        candidates=candidates,
                        assumption="只改一項，兩端等權。錯判損失取距 EPS 共識中點的絕對差。未校準發生機率。",
                    )
                )
    return groups


def plan(report):
    data = view(report)
    return dict(
        version=22,
        checks=[gaps(c) for c in data["cards"] if c["status"] == "needs_inputs"],
        priorities=priority(data),
        notice=NOTICE,
    )


def resolve(forecast, snapshot, *, registered_at=None):
    """Score a frozen scenario using exactly one subsequent, matching original filing."""
    if forecast["issuer"] != snapshot.issuer or forecast["cik"] != snapshot.cik:
        raise EarningsError("實績須屬於原公司")
    if snapshot.captured_at > datetime.now(timezone.utc):
        raise EarningsError("快照取得時間晚於現在")
    as_of = datetime.fromisoformat(forecast["as_of"])
    start = date.fromisoformat(forecast["sources"]["event"]["period_end"])
    base = date.fromisoformat(forecast["sources"]["baseline"]["period_end"])
    target = unique(
        q
        for q in snapshot.quarters
        if q.fp == forecast["quarter"]
        and 75 <= (q.end - start).days <= 110
        and 350 <= (q.end - base).days <= 380
        and q.published > as_of
        and q.published <= snapshot.captured_at
        and (not forecast["period_end"] or q.end.isoformat() == forecast["period_end"])
    )
    if not target:
        raise EarningsError("尚無唯一匹配的下季 10-Q，保留待核")
    if forecast["purpose"] == "live" and (
        registered_at is None or target.filed <= registered_at.astimezone(timezone.utc).date()
    ):
        raise EarningsError("須在實績公告日前完成正式登記")
    actual = dict(
        revenue=target.revenue,
        gross_margin=target.gross / target.revenue,
        gross_profit=target.gross,
        opex=target.gross - target.operating_income,
        operating_income=target.operating_income,
        net_income=target.net,
        eps=target.eps,
    )
    residuals = {}
    for k, a in actual.items():
        row = forecast["rows"][k]
        before, after = (a - D(row[t]) for t in ("baseline", "revised"))
        residuals[k] = dict(
            actual=fmt(a),
            vs_baseline=fmt(before),
            vs_revised=fmt(after),
            improvement=fmt(abs(before) - abs(after)),
        )
    operating_bridge = {
        key: residuals[key]["vs_baseline"] for key in ("gross_profit", "opex", "operating_income")
    }
    direction = None
    if forecast.get("version") in (23, 24, 27):
        if forecast["version"] in (24, 27):
            from .economic_forecast import outcome
        else:
            from .sequential_forecast import outcome
        extra = outcome(forecast, target, residuals)
        direction = extra["driver_directions"].get(forecast["selected"])
    else:
        extra = {}
    if forecast.get("version") not in (23, 24, 27) and forecast["selected"] and not forecast["stop"]:
        driver = forecast["selected"]
        expected, observed = D(forecast["rows"][driver]["delta"]), D(residuals[driver]["vs_baseline"])
        direction = (
            "unchanged"
            if not expected or not observed
            else ("same" if expected * observed > 0 else "opposite")
        )
    return dict(
        **extra,
        source=snapshot.source(target),
        snapshot_sha256=snapshot.sha256,
        operating_bridge=operating_bridge,
        driver_direction=direction,
        captured_at=snapshot.captured_at.isoformat(),
        residuals=residuals,
        mechanism="財報數字已核對，原假說機制須另查。",
    )


def records(store, report_id, revision):
    import json

    store.revision(report_id, revision)
    with store.connection() as db:
        rows = db.execute(
            "SELECT action_key, kind, recorded_at, payload FROM earnings_log WHERE report_id=? AND revision=? "
            "AND kind IN ('v22_forecast','v22_actual') ORDER BY rowid",
            (report_id, revision),
        ).fetchall()
    forecasts = {}
    for key, kind, at, payload in rows:
        if kind == "v22_forecast":
            forecasts[key] = dict(id=key, recorded_at=at, forecast=json.loads(payload))
        else:
            forecasts[key]["actual"] = json.loads(payload)
    return forecasts


def freeze(store, report_id, revision, request):
    prediction = preview(store.revision(report_id, revision), request)
    now = datetime.now(timezone.utc)
    if request.purpose == "live" and (not request.period_end or request.period_end <= now.date()):
        raise EarningsError("正式登記須指定尚未結束的財季期末")
    key = prediction["fingerprint"]
    return store._earnings_action(report_id, revision, "v22_forecast", key, prediction, now)


def settle(store, report_id, revision, key, snapshot):
    record = records(store, report_id, revision).get(key)
    if not record:
        raise EarningsError("無此版本的財報查證登記")
    actual = resolve(
        record["forecast"], snapshot, registered_at=datetime.fromisoformat(record["recorded_at"])
    )
    if record.get("actual"):
        if (
            record["actual"]["source"] != actual["source"]
            or record["actual"]["residuals"] != actual["residuals"]
            or record["actual"].get("actual_tax_rate") != actual.get("actual_tax_rate")
        ):
            raise EarningsError("實績已鎖定，不能以不同申報或數字覆寫")
        return record["actual"]
    store._earnings_action(report_id, revision, "v22_actual", key, actual, datetime.now(timezone.utc))
    return actual


class Lookup(Schema):
    card_id: Nonempty | None = None
    budget: Annotated[int, Field(strict=True, ge=0, le=1)] = 1


def lookup(store, report_id, revision, request, adapter):
    """A separate, explicit current lookup. Never inject newer data into the original forecast."""
    report = store.revision(report_id, revision)
    checks = plan(report)["checks"]
    check = next((c for c in checks if not request.card_id or request.card_id == c["card_id"]), None)
    if not check or not request.budget:
        return dict(status="no_gap" if not check else "budget", calls=0, sources=[])
    focus = check["question"] + " 查核 " + check["inputs"]
    return public_lookup(store, report_id, adapter, focus, check["card_id"], 22)


def public_lookup(store, report_id, adapter, focus, card_id, version):
    """Only use server-controlled public lookup instructions."""
    from .discovery import collect
    from .schema import Event
    from .supply_cache import fetch

    event = store.event(report_id)
    if event.search_mode != "live" or not event.search_domains:
        return dict(status="disabled", calls=0, sources=[])
    if not callable(getattr(adapter, "search", None)):
        return dict(status="unavailable", calls=0, sources=[])
    # Only public original event text and fixed, driver-specific research instructions.
    # No private baselines, consensus, revision evidence, analyst text or prior predictions.
    domains = sorted(set(event.search_domains))
    now = datetime.now(timezone.utc)
    query = Event(
        event_text=event.event_text,
        research_target=event.research_target,
        research_horizon=event.research_horizon,
        search_domains=domains,
        as_of=now,
        search_mode="live",
    )
    key = digest(
        [
            version,
            adapter.identity,
            event.event_text,
            event.research_target,
            event.research_horizon,
            domains,
            focus,
        ]
    )

    def load():
        docs, audit = collect(query, adapter, supply_focus=focus, live_now=True)
        return docs, audit["rounds"][0]

    docs, meta = fetch(store, key, now, load, live_now=True)
    return dict(
        **meta,
        card_id=card_id,
        focus=focus,
        domains=domains,
        sources=[d.model_dump(mode="json") for d in docs],
        notice="這是另行取得的公開線索，未寫入原報告、預估或查證結果。",
    )


def configured(target, as_of):
    """Optional point-in-time directory, read before generation but never sent to a model."""
    import os
    from pathlib import Path

    strategy = os.getenv("RESEARCH_FORECAST_STRATEGY", "v22").strip()
    version = {"version": int(strategy[1:])} if strategy in ("v23", "v24", "v27") else {}
    root = os.getenv("RESEARCH_V22_SEC_DIR", "").strip()
    ticker = (target or "").strip().upper()
    if not root or not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,11}", ticker):
        return None
    try:
        path = Path(root) / f"{ticker}.json"
        if not path.is_file():
            return None
        if path.stat().st_size > 2_000_000:
            raise ValueError
        book = Snapshot.model_validate_json(path.read_bytes())
        if ticker != book.issuer:
            raise ValueError
        if strategy in ("v24", "v27"):
            pool = None
            prefix = f"RESEARCH_{strategy.upper()}_"
            root_pool = os.getenv(prefix + "POOL_DIR", "").strip()
            if root_pool:
                peer_file = Path(root_pool) / f"{ticker}.json"
                if peer_file.stat().st_size > 8_000_000:
                    raise ValueError
                pool = PeerPool.model_validate_json(peer_file.read_bytes())
            spec = Request(snapshot=book, purpose="live", strategy=strategy, pool=pool,
                           adoption=os.getenv(prefix + "ADOPTION", "full") if strategy == "v27" else "full",
                           followup=os.getenv(prefix + "FOLLOWUP", "expected") if strategy == "v27" else "expected",
                           budget=int(os.getenv(prefix + "BUDGET", "2")),
                           cost_eps=os.getenv(prefix + "COST_EPS", "0"),
                           material_eps=os.getenv(prefix + "MATERIAL_EPS", "0.01"))
        elif strategy == "v23":
            try:
                spec = Request(snapshot=book, purpose="live", strategy=strategy,
                               budget=int(os.getenv("RESEARCH_V23_BUDGET", "4")),
                               cost_eps=os.getenv("RESEARCH_V23_COST_EPS", "0"),
                               material_eps=os.getenv("RESEARCH_V23_MATERIAL_EPS", "0.01"))
            except ValueError:
                return {"version": 23, "stop": "請檢查 V23 次數、成本及 EPS 判斷幅度。"}
        elif strategy == "v22":
            spec = Request(snapshot=book, purpose="live")
        else:
            return {"stop": "RESEARCH_FORECAST_STRATEGY 僅支援 v22、v23、v24 或 v27。"}
        result = predict(spec, as_of)
        if strategy in ("v24", "v27"):
            from .economic_forecast import review
            review(result, book)
        result["countercheck"] = countercheck(result)
        return result
    except EarningsError as e:
        return {**version, "stop": str(e)}
    except (ValueError, OSError):
        if strategy in ("v24", "v27"):
            return {**version, "stop": f"請檢查 {strategy.upper()} 設定、公司與參考樣本快照。"}
        return {**version, "stop": "SEC 快照格式或代號不符，已保留原稿。"}


def lines(result):
    if not result:
        return []
    out = ["", f"## V{result.get('version', 22)} 財報查證", "", result.get("question") or result["stop"]]
    if result.get("rows"):
        out.append(result["notice"])
        if result.get("version") in (24, 27):
            fit = result["elasticity"]
            out.append(f"費用彈性估計 {fit['beta']}，試算營業費用年差 {fit['expense_delta']} 美元。")
            if result.get("followup") == "stable":
                out.append("穩健追加查證。逐一移除公司或配對後，按最低淨改善選擇下一項。")
            if result.get("adoption"):
                mode = "依歷史表現" if result["adoption"] == "adaptive" else "固定一半"
                out.append(f"V27.5 追加採信方式為{mode}。")
            if route := result.get("routing"):
                weights = route["weights"]
                out.append(f"模型權重　費用彈性 {weights['elasticity']}、直接延續 {weights['carry']}、歷史 {weights['history']}。")
                out.extend(item["check"] for item in route["nodes"].values() if item["check"])
            if bounds := result["interval"]:
                out.append(f"歷史誤差範圍 {bounds['low']} 至 {bounds['high']} 美元。")
            decision = {"above":"高於目標","below":"低於目標","within":"在目標範圍內","defer":"暫不判方向"}
            out.append(decision[result["verdict"]] + "。" + (result["deferred_reason"] or ""))
        if result.get("version") in (23, 24, 27):
            out.append(f"比較目標 {result['target_eps']} 美元，判斷幅度 ±{result['band_eps']} 美元。")
            for step in result["steps"]:
                msg = step["value"].get("failure") or step["question"]
                out.append(f"- 第 {step['number']} 步　{step['label']}，EPS {step['before']} → {step['after']}。{msg}")
                if update := step.get("update"):
                    out.append(f"  全額 EPS {update['full_eps']}，採信比例 {update['alpha']}，每股調整 {step['delta']} 美元。")
                    for driver, node in (step.get("routing") or {}).get("nodes", {}).items():
                        if node.get("static_probability") is not None:
                            label = DRIVERS[driver][0] + ("（營收延續時）" if driver == "gross_margin" else "")
                            out.append(f"  {label}延續機率從 {node['static_probability']} 重估為 {node['probability']}。")
        for k, label in [
            ("revenue", "營收"),
            ("gross_profit", "毛利"),
            ("operating_income", "營業利益"),
            ("eps", "稀釋 EPS"),
        ]:
            row = result["rows"][k]
            out.append(f"- {label}　{row['baseline']} → {row['revised']}（差額 {row['delta']}）")
        if result.get("countercheck"):
            out.append(result["countercheck"]["question"])
        if result.get("falsifier"):
            out.append(result["falsifier"])
        if result.get("stop") and result.get("question"):
            out.append(result["stop"])
        out.extend(s["period_end"] + "　" + s["source"] for s in result["sources"].values())
    return [*out, ""]
