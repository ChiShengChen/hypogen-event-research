"""Append-only, point-in-time follow-up of a frozen analyst note. No provider calls."""

import json
from datetime import UTC, date, datetime
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AwareDatetime, Field, model_validator

from . import analyst_note, memo_workflow
from .earnings import EarningsError, operating_numbers
from .revision_memo import fingerprint
from .schema import Amount, Currency, EarningsPlan, Schema
from .store import encode

Mode = Literal["live", "historical_replay"]
View = Literal["live", "historical_replay", "example"]
Metric = Literal[
    "revenue",
    "gross_margin_pct",
    "gross_profit",
    "net_income",
    "operating_income",
    "net_bookings",
    "diluted_eps",
]
PERCENT = "gross_margin_pct"
RELEASE = "analyst_release_v1"
CHECK = "analyst_check_v1"
LABELS = {
    "revenue": "營收",
    PERCENT: "毛利率",
    "gross_profit": "毛利",
    "net_income": "淨利",
    "operating_income": "營業利益",
    "net_bookings": "淨新增訂單",
    "diluted_eps": "稀釋 EPS",
    "basic_eps": "基本 EPS",
}


def now():
    return datetime.now(UTC)


def stamp(value):
    return datetime.fromisoformat(value)


def decimal_text(value):
    return format(value, "f") if isinstance(value, Decimal) else value


def scaled(metric, amount, factor):
    return (
        amount if metric in {PERCENT, "diluted_eps", "basic_eps"} else amount * factor
    )


class Actual(Schema):
    revenue: Annotated[Amount, Field(gt=0)]
    gross_margin_pct: Annotated[Amount, Field(le=100)] | None = None
    gross_profit: Amount | None = None
    net_income: Amount | None = None
    operating_income: Amount | None = None
    net_bookings: Amount | None = None
    diluted_eps: Amount | None = None
    basic_eps: Amount | None = None


class Guidance(Schema):
    period_end: date
    revenue: tuple[Amount, Amount]
    gross_margin_pct: tuple[Amount, Amount]

    @model_validator(mode="after")
    def check_interval(self):
        if (
            not 0 < self.revenue[0] <= self.revenue[1]
            or not self.gross_margin_pct[0] <= self.gross_margin_pct[1] <= 100
        ):
            raise ValueError("指引上下界或百分比無效。")
        return self


class Release(Schema):
    """Structured company-table transcription. Scale applies only to monetary totals."""

    issuer: str = Field(min_length=1, max_length=180)
    period_end: date
    currency: Currency
    basis: Literal["US_GAAP", "IFRS", "adjusted"]
    duration: Literal["quarter"]
    scope: Literal["consolidated"]
    scale: Literal["units", "millions"]
    source_url: str = Field(min_length=10, max_length=2048)
    locator: str = Field(min_length=3, max_length=360)
    published_at: AwareDatetime
    obtained_at: AwareDatetime
    actual: Actual
    guidance: Guidance | None = None

    @property
    def factor(self):
        return 10**6 if self.scale == "millions" else 1

    @model_validator(mode="after")
    def validate_release(self):
        url = urlsplit(self.source_url)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or url.password is not None
            or any(c.isspace() or ord(c) < 32 or c == "\\" for c in self.source_url)
        ):
            raise ValueError("請提供公司或監管機構的 HTTPS 公告網址。")
        if (
            self.published_at.date() < self.period_end
            or self.obtained_at < self.published_at
        ):
            raise ValueError("請核對財季、公告和取得時間。")
        if self.guidance and (
            not 70 <= (self.guidance.period_end - self.period_end).days <= 110
            or self.guidance.period_end <= self.published_at.date()
        ):
            raise ValueError("下一季指引須指向公告當時尚未結束的下一個財季。")
        a = self.actual
        # Allow one decimal place of margin rounding and one unit of source-table rounding.
        if (
            a.gross_profit is not None
            and a.gross_margin_pct is not None
            and abs(a.gross_profit - a.revenue * a.gross_margin_pct / 100)
            > a.revenue * Decimal(".0005") + 1
        ):
            raise ValueError("毛利、營收與毛利率無法對帳，請查核單位。")
        return self

    def values(self):
        return {
            k: scaled(k, x, self.factor)
            for k, x in self.actual.model_dump(exclude_none=True).items()
        }


class Signal(Schema):
    angle: int = Field(ge=1, le=3, strict=True)
    period_end: date
    metric: Metric
    op: Literal["gt", "lt"]
    threshold: Amount
    implication: Literal["challenge", "support"]


class Register(Schema):
    mode: Mode
    signals: list[Signal] = Field(min_length=1, max_length=8)


class Import(Schema):
    mode: Mode
    release: Release


def snapshot(store, rid, v, note_id):
    record = memo_workflow.load(store, rid, v, note_id, kind="analyst_note")
    memo = record["memo"]
    if not memo["scenarios"] or not any(
        x["scenario"] == "基準" for x in memo["scenarios"]
    ):
        raise EarningsError(
            "這份稿件沒有可重算的基準情境，請先建立帶有盈利計畫的研報。"
        )
    report = store.revision(rid, v)
    replay = analyst_note.build(report, analyst_note.Request(focus="earnings"))
    cols = (
        "period",
        "scenario",
        "currency",
        "basis",
        "revenue",
        "margin",
        "income",
        "eps",
        "change",
    )

    def rows(m):
        return [tuple(s[k] for k in cols) for s in m["scenarios"]]

    if (
        memo["as_of"] != report["as_of"]
        or memo["issuer"] != report["target"]
        or rows(memo) != rows(replay)
    ):
        raise EarningsError("原報告與凍結研報的數字不符，已停止核算。")
    plan = EarningsPlan.model_validate(report["earnings"]["inputs"])
    return record, report, plan


def bucket(issuer, plan, mode):
    return fingerprint([issuer.casefold().strip(), plan.currency, plan.basis, mode])


def ensure_match(release, issuer, plan):
    if release.issuer.casefold() != issuer.strip().casefold() or (
        release.currency,
        release.basis,
    ) != (plan.currency, plan.basis):
        raise EarningsError("發行人、幣別或會計基礎與原研報不符。")


def targets(report):
    return {
        q["period_end"]: q["scenarios"]
        for q in report["earnings"]["quarters"]
        if "base" in q["scenarios"]
    }


def anchor(record, mode):
    cutoff = stamp(record["memo"]["as_of"])
    return max(cutoff, stamp(record["created_at"])) if mode == "live" else cutoff


def entries(db, kind, key):
    return db.execute(
        """SELECT action_key, recorded_at, payload FROM earnings_log
    WHERE kind=? AND substr(action_key,1,64)=? ORDER BY rowid""",
        (kind, key),
    ).fetchall()


def applicable(item, periods):
    return item.period_end.isoformat() in periods or (
        item.guidance is not None and item.guidance.period_end.isoformat() in periods
    )


def insert(store, rid, v, note_id, body):
    """One immutable observation per issuer/period/mode, one signal batch per frozen note/mode."""
    record, report, plan = snapshot(store, rid, v, note_id)
    start = anchor(record, body.mode)
    periods = targets(report)
    issuer = record["memo"]["issuer"]
    group = bucket(issuer, plan, body.mode)
    check_id = fingerprint([note_id, body.mode])
    if isinstance(body, Import):
        item = body.release
        ensure_match(item, issuer, plan)
        if not applicable(item, periods) or item.published_at <= start:
            raise EarningsError("公告須晚於原稿，財季須有本版基準情境。")
        kind, key = RELEASE, group + ":" + item.period_end.isoformat()
        payload = item.model_dump(mode="json")
    else:
        if any(
            s.angle > len(record["memo"]["angles"])
            or s.period_end.isoformat() not in periods
            for s in body.signals
        ):
            raise EarningsError("反證條件必須指定原稿中的假說和財季。")
        if len(
            {(s.angle, s.period_end, s.metric, s.op, s.threshold) for s in body.signals}
        ) != len(body.signals):
            raise EarningsError("同一條件不可重複登記。")
        kind, key = CHECK, check_id
        payload = body.model_dump(mode="json")
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        clock = now()
        releases = entries(db, RELEASE, group)
        existing = releases if kind == RELEASE else entries(db, CHECK, key)
        for old, at, raw in existing:
            if old == key:
                if json.loads(raw) != payload:
                    raise EarningsError("已有不同內容的同季公告或反證條件，不可覆寫。")
                return {"id": key, "recorded_at": at, "created": False}
        if kind == RELEASE:
            if item.obtained_at > clock:
                raise EarningsError("尚未取得的財報不可匯入。")
        else:
            if any(json.loads(raw)["period_end"] in periods for _, _, raw in releases):
                raise EarningsError("已匯入觀測結果，不可事後登記反證條件。")
            if body.mode == "live" and any(
                s.period_end <= clock.date() for s in body.signals
            ):
                raise EarningsError("實際追蹤的條件必須在財季結束前登記。")
        db.execute(
            "INSERT INTO earnings_log VALUES(?,?,?,?,?,?)",
            (rid, v, kind, key, clock.isoformat(), encode(payload)),
        )
    return {"id": key, "recorded_at": clock.isoformat(), "created": True}


def public_rows(store, record, plan, mode, cutoff):
    memo = record["memo"]
    group = bucket(memo["issuer"], plan, mode)
    if mode == "example":
        if (
            memo["issuer"] != "ASML"
            or stamp(memo["as_of"]) != stamp("2024-10-15T23:59:59Z")
            or plan.currency != "EUR"
            or plan.basis != "US_GAAP"
        ):
            raise EarningsError("雙季示範僅適用於 ASML 2024 Q3 歷史案例。")
        data = json.loads(
            Path(__file__)
            .with_name("examples")
            .joinpath("coverage/asml.json")
            .read_text(encoding="utf8")
        )
        raw_rows = [(None, None, encode(r)) for r in data]
        custom = []
    else:
        with store.connection() as db:
            db.execute("BEGIN")
            raw_rows = entries(db, RELEASE, group)
            custom = entries(db, CHECK, fingerprint([record["memo_id"], mode]))
    start = anchor(record, mode)
    visible = {}
    for _, at, raw in raw_rows:
        release = Release.model_validate_json(raw)
        ensure_match(release, memo["issuer"], plan)
        available = (
            max(release.obtained_at, stamp(at))
            if mode == "live"
            else release.obtained_at
        )
        if release.published_at > start and available <= cutoff:
            visible[release.period_end.isoformat()] = (release, available)
    registered = []
    for _, at, raw in custom:
        if mode != "live" or stamp(at) <= cutoff:
            registered.extend(
                (s, at) for s in Register.model_validate_json(raw).signals
            )
    return visible, registered


def booking_signals(record, report, plan, periods):
    """Only a literal order-rebound leg, never a verdict on the full causal explanation."""
    memo = record["memo"]
    matching = [
        m
        for m in memo["metrics"]
        if "淨新增訂單" in m["label"]
        and "季變化" in m["label"]
        and m["unit"] == "%"
        and Decimal(m["number"]) < 0
    ]
    if len(matching) != 1:
        return []
    metric = matching[0]
    refs = {s["id"] for s in memo["sources"] if s["tag"] in metric["refs"]}
    rows = [
        r
        for r in report["disclosed_calculations"]
        if r["label"] == metric["label"]
        and r["formula"] == metric["formula"]
        and set(r["evidence_ids"]) == refs
    ]
    if len(rows) != 1:
        return []
    first = rows[0]["operands"][0]
    value, unit = analyst_note.canonical(Decimal(first["value"]), first["unit"])
    if unit != plan.currency.lower():
        return []
    return [
        (
            Signal(
                angle=i,
                period_end=min(periods),
                metric="net_bookings",
                op="gt",
                threshold=value,
                implication="challenge",
            ),
            None,
        )
        for i, a in enumerate(memo["angles"], 1)
        if "新訂單回升" in a["falsifier"]
        and refs
        and set(a["refs"]).intersection(metric["refs"])
    ]


def evaluate_signals(memo, signals, releases):
    result = []
    for i, angle in enumerate(memo["angles"], 1):
        checks = []
        for s, at in signals:
            if i != s.angle:
                continue
            source = releases.get(s.period_end.isoformat())
            value = source[0].values().get(s.metric) if source else None
            triggered = (
                None
                if value is None
                else (value > s.threshold if s.op == "gt" else value < s.threshold)
            )
            checks.append(
                {
                    **s.model_dump(mode="json"),
                    "registered_at": at,
                    "actual": decimal_text(value),
                    "triggered": triggered,
                    "origin": "registered" if at else "from_note",
                }
            )
        result.append(
            {
                **{
                    k: angle[k]
                    for k in ("title", "thesis", "falsifier", "question", "refs")
                },
                "checks": checks,
                "decision": "needs_review",
            }
        )
    return result


def amounts(raw):
    return {
        key: Decimal(raw[name]) * factor
        for key, name, factor in (
            ("revenue", "revenue", 1),
            (PERCENT, "gross_margin", 100),
            ("gross_profit", "gross_profit", 1),
            ("operating_income", "operating_income", 1),
            ("net_income", "net_income", 1),
            ("diluted_eps", "eps", 1),
        )
    }


def projection(plan, period, prior, source, available):
    """Use the issuer's two guidance midpoints, keeping the note's other operating assumptions."""
    guide = source.guidance
    revenue = sum(guide.revenue) * source.factor / 2
    margin = sum(guide.gross_margin_pct) / 200
    quarter = next(q for q in plan.quarters if q.period_end.isoformat() == period)
    profile = next(
        (p for p in plan.eps_assumptions if p.period_end.isoformat() == period), None
    )
    adjusted = quarter.model_copy(
        update={
            "segment_revenue": {"total": revenue},
            "gross_margin": margin,
            "opex": Decimal(prior["opex"]),
        }
    )
    revised = amounts(operating_numbers(adjusted, profile=profile))
    return {
        "source_period": source.period_end.isoformat(),
        "available_at": available.isoformat(),
        "revenue_range": [decimal_text(x * source.factor) for x in guide.revenue],
        "gross_margin_pct_range": [decimal_text(x) for x in guide.gross_margin_pct],
        "values": {k: decimal_text(x) for k, x in revised.items()},
    }


def attribution(forecast, actual):
    """Exact accounting identity including residuals from reported precision. No causal attribution."""
    if PERCENT not in actual:
        return None
    revenue = (actual["revenue"] - forecast["revenue"]) * forecast[PERCENT] / 100
    margin = actual["revenue"] * (actual[PERCENT] - forecast[PERCENT]) / 100
    result = {"sales_effect": revenue, "margin_effect": margin}
    if "gross_profit" in actual:
        gross = actual["gross_profit"] - forecast["gross_profit"]
        result.update(gross_error=gross, reported_residual=gross - revenue - margin)
        if "net_income" in actual:
            net = actual["net_income"] - forecast["net_income"]
            result.update(net_error=net, other_effect=net - gross)
    return {k: decimal_text(x) for k, x in result.items()}


def compare(scenarios, release, update):
    base = amounts(scenarios["base"]["revised"])
    original = [
        amounts(scenarios[k]["revised"])
        for k in ("bear", "base", "bull")
        if k in scenarios
    ]
    revised = {k: Decimal(x) for k, x in update["values"].items()} if update else {}
    actual = release.values() if release else {}
    metrics = []
    for key, prior in base.items():
        row = {
            "metric": key,
            "original": prior,
            "revised": revised.get(key),
            "actual": actual.get(key),
        }
        if len(original) == 3:
            row.update(
                low=min(x[key] for x in original), high=max(x[key] for x in original)
            )
        if key in revised:
            row["revision"] = revised[key] - prior
        if key in actual:
            value = actual[key]
            row["error"] = value - prior
            if len(original) == 3:
                row["position"] = (
                    "above"
                    if value > row["high"]
                    else "below"
                    if value < row["low"]
                    else "inside"
                )
            if key in revised:
                row["updated_error"] = value - revised[key]
                row["error_reduction"] = abs(value - prior) - abs(value - revised[key])
        metrics.append({k: decimal_text(x) for k, x in row.items()})
    bridge = attribution(base, actual)
    latest = attribution(revised, actual) if update else None
    return {"metrics": metrics, "attribution": bridge, "updated_attribution": latest}


def build(store, rid, v, note_id, mode="live", as_of=None):
    record, report, plan = snapshot(store, rid, v, note_id)
    memo = record["memo"]
    start = anchor(record, mode)
    clock = now()
    cutoff = as_of or clock
    if cutoff.tzinfo is None or cutoff < start or cutoff > clock:
        raise EarningsError("追蹤截止時間須介於原稿可用時間與現在之間。")
    periods = targets(report)
    visible, registered = public_rows(store, record, plan, mode, cutoff)
    releases = {p: x for p, x in visible.items() if p in periods}
    signals = booking_signals(record, report, plan, periods) + registered
    rows = []
    cited = set(releases)
    with localcontext() as ctx:
        ctx.prec = 70
        for period, forecasts in sorted(periods.items()):
            actual, received = releases.get(period, (None, None))
            usable = []
            for key, (source, available) in visible.items():
                guide = source.guidance
                if not guide or guide.period_end.isoformat() != period:
                    continue
                # Date of receipt, not a backdated release date, gates a new forecast.
                if available.date() >= guide.period_end or (
                    actual and available >= actual.published_at
                ):
                    continue
                usable.append((key, source, available))
            update = None
            if len(usable) == 1:
                key, source, available = usable[0]
                update = projection(
                    plan, period, forecasts["base"]["revised"], source, available
                )
                cited.add(key)
            rows.append(
                {
                    "period_end": period,
                    "status": "reported"
                    if actual
                    else "revised"
                    if update
                    else "pending",
                    "update": update,
                    "ambiguous": len(usable) > 1,
                    "received_at": received.isoformat() if received else None,
                    **compare(forecasts, actual, update),
                }
            )
    sources = [
        {
            **visible[key][0].model_dump(mode="json", exclude_none=True),
            "available_at": visible[key][1].isoformat(),
        }
        for key in sorted(cited)
    ]
    counts = {
        "reported": sum(r["status"] == "reported" for r in rows),
        "updated": sum(bool(r["update"]) for r in rows),
        "paired": sum("updated_error" in r["metrics"][0] for r in rows),
    }
    # For a fixed historical cutoff the returned note is the original, never its subsequent signoffs.
    result = {
        "version": 1,
        "report_id": rid,
        "revision": v,
        "memo_id": note_id,
        "issuer": memo["issuer"],
        "mode": mode,
        "start": start.isoformat(),
        "cutoff": cutoff.isoformat(),
        "headline": memo["headline"],
        "currency": plan.currency,
        "basis": plan.basis,
        "periods": rows,
        "summary": counts,
        "angles": evaluate_signals(memo, signals, releases),
        "sources": sources,
        "note_sources": [
            {k: s[k] for k in ("tag", "source", "id")} for s in memo["sources"]
        ],
        "note_gaps": memo["gaps"],
        "registered": bool(registered),
    }
    return {**result, "snapshot_id": fingerprint(result)}


def issuer_notes(store, issuer, currency, basis, mode, until):
    """Only look up exact issuer matches. Never carry evidence or assumptions between notes."""
    with store.connection() as db:
        db.create_function(
            "issuer_name", 1, lambda s: (s or "").casefold().strip(), deterministic=True
        )
        rows = db.execute(
            """SELECT report_id,revision,action_key,recorded_at,payload FROM earnings_log
        WHERE kind='analyst_note' AND issuer_name(json_extract(payload,'$.issuer'))=?
        ORDER BY rowid DESC""",
            (issuer.strip().casefold(),),
        ).fetchall()
    notes = []
    for rid, v, key, at, raw in rows:
        memo = json.loads(raw)
        start = anchor({"memo": memo, "created_at": at}, mode)
        if start > until:
            continue
        if fingerprint(memo) != key:
            raise EarningsError("同公司原稿指紋不符，請先查核紀錄。")
        periods = [
            s["period"]
            for s in memo["scenarios"]
            if s["scenario"] == "基準"
            and (s["currency"], s["basis"]) == (currency, basis)
        ]
        if periods:
            notes.append(
                {
                    "report_id": rid,
                    "revision": v,
                    "memo_id": key,
                    "start": start.isoformat(),
                    "headline": memo["headline"],
                    "periods": periods,
                }
            )
    return sorted(notes, key=lambda r: stamp(r["start"]), reverse=True)


def related(store, rid, v, note_id, mode, as_of):
    record, _, plan = snapshot(store, rid, v, note_id)
    cutoff = as_of or now()
    if cutoff < anchor(record, mode) or cutoff > now():
        raise EarningsError("追蹤截止時間須介於原稿可用時間與現在之間。")
    notes = issuer_notes(
        store, record["memo"]["issuer"], plan.currency, plan.basis, mode, cutoff
    )
    return {"notes": notes[:50], "total": len(notes)}


def receive(store, body):
    """Route a local release notification to the latest compatible prior note without a caller-supplied ID."""
    item = body.release
    notes = issuer_notes(
        store, item.issuer, item.currency, item.basis, body.mode, item.published_at
    )
    eligible = [
        r
        for r in notes
        if stamp(r["start"]) < item.published_at and applicable(item, r["periods"])
    ]
    if not eligible:
        raise EarningsError("找不到公告前已存在、公司與財季口徑相同的研報。")
    latest = eligible[0]
    key = latest["report_id"], latest["revision"], latest["memo_id"]
    receipt = insert(store, *key, body)
    return {
        "receipt": receipt,
        "eligible_notes": len(eligible),
        "coverage": build(store, *key, body.mode),
    }
