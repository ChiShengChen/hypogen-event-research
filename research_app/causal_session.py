"""Append-only V25 registrations, direct mechanism observations and independent EPS outcomes."""

import json
from datetime import UTC, datetime

from pydantic import Field, ValidationError, model_validator

from . import active_forecast as active
from . import causal_graph as graph
from . import causal_model as model
from .causal_bridge import accounting
from .earnings import EarningsError
from .enrichment import digest
from .schema import Schema


class Stale(EarningsError):
    pass


class Update(Schema):
    version: int = Field(strict=True, ge=0)
    finding: model.Finding | None = None
    actual: model.Actual | None = None

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.finding is None) == (self.actual is None):
            raise ValueError("一次只登記一項觀測或財報實績")
        return self


class Lookup(Schema):
    node_id: graph.NodeID | None = None
    budget: int = Field(strict=True, ge=0, le=1)


def anchors(store, rid, rev):
    """Use the no-event inputs, never an observed outcome or the already adjusted forecast."""
    options = []
    for key, row in active.records(store, rid, rev).items():
        f = row["forecast"]
        if not f.get("period_end") or f.get("share_basis", {}).get("review"):
            continue
        identity = {k: f[k] for k in ("issuer", "period_end", "basis", "currency", "duration", "scope")}
        try:
            b = model.Baseline(
                key=dict(metric="eps", **identity), source=f"V{f['version']} 基準 {key}", **f["inputs"]
            )
        except ValidationError:
            continue
        options.append({"active_id": key, "purpose": f["purpose"], "baseline": b.model_dump(mode="json")})
    return options


def checked(store, rid, rev, plan):
    report = store.revision(rid, rev)
    card = graph.original(report, plan.card_id)
    if digest(card) != plan.original_sha256:
        raise EarningsError("原題與版次不符，請重新載入")
    allowed = graph.eligible(report, card)
    if any(set(n.evidence_ids) - allowed.keys() for n in plan.graph.nodes):
        raise EarningsError("節點只能參照原題在截點前可見的引文")
    if plan.active_id:
        entry = next((v for v in anchors(store, rid, rev) if v["active_id"] == plan.active_id), None)
        if not entry or model.Baseline(**entry["baseline"]) != plan.baseline.model_copy(
            update={"product": None}
        ):
            raise EarningsError("連結基準與原始財報登記不符")
        if plan.purpose == "live" and entry["purpose"] != "live":
            raise EarningsError("歷史回放的基準不可用於正式登記")
    if plan.purpose == "live":
        now = datetime.now(UTC)
        if plan.baseline.key.period_end <= now.date() or datetime.fromisoformat(report["as_of"]) > now:
            raise EarningsError("正式登記須在季末前，且原稿截止時間不可晚於現在")
    return card


def records(store, rid, rev):
    store.revision(rid, rev)
    with store.connection() as db:
        rows = db.execute(
            "SELECT action_key,kind,recorded_at,payload FROM earnings_log WHERE report_id=? AND revision=? "
            "AND kind IN ('v25_plan','v25_update') ORDER BY rowid",
            (rid, rev),
        ).fetchall()
    result = {}
    for key, kind, at, raw in rows:
        data = json.loads(raw)
        if kind == "v25_plan":
            result[key] = dict(
                id=key,
                recorded_at=at,
                version=0,
                events=[],
                current=data["frozen"],
                actual=None,
                score=None,
                score_at_resolution=None,
                **data,
            )
            continue
        entry = result[data["id"]]
        event = data["event"]
        entry["version"] += 1
        entry["events"].append(dict(recorded_at=at, **event))
        entry["current"] = data["current"]
        entry["score"] = data["score"]
        if event.get("actual"):
            entry["actual"] = event["actual"]
            entry["score_at_resolution"] = data["score"]
    return result


def view(store, rid, rev):
    return {
        "version": 25,
        "notice": graph.NOTICE,
        "drafts": graph.drafts(store.revision(rid, rev)),
        "anchors": anchors(store, rid, rev),
        "accounting": [row for f in active.records(store, rid, rev).values() if (row := accounting(f))],
        "records": list(records(store, rid, rev).values()),
        "live_lookup": store.event(rid).search_mode == "live",
    }


def register(store, rid, rev, plan):
    card = checked(store, rid, rev, plan)
    raw = plan.model_dump(mode="json")
    key = digest([25, rid, rev, raw])
    payload = {"plan": raw, "question": card["question"], "frozen": model.evaluate(plan)}
    store._earnings_action(rid, rev, "v25_plan", key, payload, datetime.now(UTC))
    return records(store, rid, rev)[key]


def record(store, rid, rev, key):
    current = records(store, rid, rev).get(key)
    if not current:
        raise EarningsError("此版本查無該因果假說")
    return current


def update(store, rid, rev, key, body):
    entry = record(store, rid, rev, key)
    if body.version != entry["version"]:
        raise Stale("已加入其他查證，請先重新載入")
    plan = model.Plan.model_validate(entry["plan"])
    observation = body.actual or body.finding
    if entry.get("history"):
        history = entry["history"]
        quote = "".join(observation.quote.casefold().split())
        if any("".join(c["quote"].casefold().split()) == quote for c in history["inputs"]["cases"]):
            raise EarningsError("估計使用過的歷史引文不能再次當作本案查證")
        if observation.published_at <= datetime.fromisoformat(history["estimate"]["as_of"]):
            raise EarningsError("V26 本案查證只接受原稿截點後公開的資料")
    if plan.purpose == "live" and observation.published_at <= datetime.fromisoformat(entry["recorded_at"]):
        raise EarningsError("正式查證只接受登記後公開的新資料")
    if body.actual and entry["actual"]:
        raise EarningsError("實績已封存，不得覆寫")
    findings = [model.Finding.model_validate(e["finding"]) for e in entry["events"] if e.get("finding")]
    actual = body.actual or (model.Actual.model_validate(entry["actual"]) if entry["actual"] else None)
    if body.finding:
        findings.append(body.finding)
    if actual and any(
        "".join(f.quote.casefold().split()) == "".join(actual.quote.casefold().split()) for f in findings
    ):
        raise EarningsError("請為中間原因提供與最終 EPS 不同的原文證據")
    current = model.evaluate(plan, findings) if body.finding else entry["current"]
    score = model.score(plan, entry["frozen"], current, actual) if actual else None
    event = body.model_dump(mode="json", exclude_none=True)
    data = {"id": key, "event": event, "current": current, "score": score}
    # The unique action key makes concurrent writers on the same version mutually exclusive.
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        inserted = db.execute(
            "INSERT OR IGNORE INTO earnings_log VALUES (?,?,?,?,?,?)",
            (
                rid,
                rev,
                "v25_update",
                f"{key}:{body.version}",
                datetime.now(UTC).isoformat(),
                json.dumps(data, ensure_ascii=False, allow_nan=False),
            ),
        )
        if not inserted.rowcount:
            raise Stale("已加入其他查證，請先重新載入")
    return records(store, rid, rev)[key]


# Fixed public topics prevent the user's private estimates, quotes and custom graph leaking into web search.
TOPICS = {
    "fit": "同工作負載驗收 精度 延遲 產能",
    "cost": "遷移費用 維運成本 回收期",
    "price": "同規格採購淨價 折讓 保量承諾",
    "expense": "設備啟用日 折舊年限 資本支出",
    "migration": "客戶工作負載移轉 既有採購取消",
    "net": "舊產能再售 最低採購承諾 用量",
    "qualified": "第二來源認證 良率 可交產能",
    "allocation": "原廠取消 採購配額 客戶轉單",
    "recognition": "驗收入帳 出貨 金額 物流成本",
    "sell": "終端實銷與通路進貨差額",
    "stock": "經銷商期初期末庫存 補庫",
    "orders": "原廠出貨認列與訂單回補",
    "exposure": "受影響批次 合約義務",
    "recovery": "替代用途 補交 轉售",
    "retained": "補償 減值 不可回收成本",
    "rival": "對照客群 同業趨勢 季節性 替代解釋",
}


def lookup(store, rid, rev, key, body, adapter):
    entry = record(store, rid, rev, key)
    node = body.node_id or entry["current"]["next_check"]
    if not node or not body.budget:
        return {"status": "no_gap" if not node else "budget", "calls": 0, "sources": []}
    plan = model.Plan.model_validate(entry["plan"])
    if node not in plan.assumptions:
        raise EarningsError("無此節點")
    gap = active.gaps(graph.original(store.revision(rid, rev), plan.card_id))
    focus = TOPICS.get(node, gap["question"] + " 查核 " + gap["inputs"])
    return dict(node_id=node, **active.public_lookup(store, rid, adapter, focus, plan.card_id, 25))
