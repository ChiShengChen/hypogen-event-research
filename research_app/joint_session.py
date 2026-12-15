"""Map frozen V12 cards and saved tree branches into a versioned joint decision."""

from datetime import date, datetime, time, timezone
import hashlib
import json
from typing import Annotated

from pydantic import Field

from .hypothesis_shortlist import build_shortlist, _visible_evidence
from .hypothesis_tree import branch_path
from .joint import MAX_ACTIVE, Plan, Observation, Optimizer, overlap
from .joint_cards import card_quality, has_contrast, initial_plan
from .schema import Schema

VERSION = 1
Token = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Start(Schema):
    token: Token
    plan: Plan


class Regenerate(Schema):
    token: Token


class Record(Schema):
    token: Token
    observation: Observation


class Conflict(Exception):
    pass


def candidates(report, nodes):
    shortlist = build_shortlist(report)
    out = []
    seed = {}
    rejected = list(shortlist["excluded"])
    for card in shortlist["candidates"]:
        c = {**card, "quality": card_quality(card), "ancestor": None}
        if not has_contrast(c):
            rejected.append(dict(id=c["id"], reason="missing_contrast"))
            continue
        out.append(c)
        for path in c["source_paths"]:
            if path.startswith("/stance_cases/"):
                seed[f"scenario:{c['stance']}:{path.rsplit('/',1)[-1]}"] = c["id"]
    eligible = _visible_evidence(report)
    for node in nodes:
        if node.get("kind") != "hypothesis" or node["id"].startswith("scenario:"):
            continue
        path = branch_path(nodes, node["id"])
        allowed = set(eligible)
        cutoff = datetime.fromisoformat(report["as_of"])
        for ancestor in path[:-1]:
            for item in ancestor.get("inputs", []):
                available = item.get("available_on")
                if (
                    item.get("status") == "usable"
                    and item.get("kind") in ("file", "news")
                    and available
                    and item.get("text")
                    and cutoff.utcoffset() is not None
                    and datetime.combine(
                        date.fromisoformat(available),
                        time.max.replace(microsecond=0),
                        timezone.utc,
                    )
                    <= cutoff
                ):
                    allowed.add(item["id"])
        case = node["case"]
        refs = case["evidence_ids"]
        if (
            not refs
            or not set(refs) <= allowed
            or case["prediction"] == case["falsifier"]
        ):
            rejected.append(
                dict(id=node["id"], reason="invalid_branch_evidence_or_contrast")
            )
            continue
        parent = next((p["id"] for p in reversed(path[:-1]) if p.get("case")), None)
        c = dict(
            id=node["id"],
            source_field="branch",
            ancestor=seed.get(parent, parent),
            stance=node.get("stance_code") or node.get("stance") or "unknown",
            target=report["target"],
            horizon=report["horizon"],
            title=case["title"],
            mechanism=case["mechanism"],
            condition="、".join(case["conditions"]),
            financial_effect=case["financial_metric"]
            + " · "
            + case["scale_basis_or_gap"],
            prediction=case["prediction"],
            invalidation=case["falsifier"],
            baseline=case["baseline"],
            public_check=" · ".join(
                case[k]
                for k in (
                    "public_source",
                    "observation_period",
                    "public_metric",
                    "review_by",
                )
            ),
            evidence_ids=refs,
            assumption_ids=[],
        )
        out.append({**c, "quality": card_quality(c)})
    return out, rejected


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def evaluate(report, nodes, history=None, action=None, at=None):
    """Pure replay for GET. Only the API wrapper appends new snapshots to SQLite."""
    cards, rejected = candidates(report, nodes)
    history = history or {}
    revision = history.get("version", 0)
    identity = [
        VERSION,
        report["report_id"],
        report["revision"],
        revision,
        digest(cards),
    ]
    if action is not None and action.token != digest(identity):
        raise Conflict("報告分支或決策已更新，請重新載入後再操作")
    if isinstance(action, Start):
        if not action.plan.instruments:
            raise ValueError("請至少啟用一張假說")
        plan = action.plan
        observations = []
        session = revision + 1
    elif history:
        plan = Plan.model_validate(history["plan"])
        observations = [Observation.model_validate(x) for x in history["observations"]]
        session = history["session"]
    else:
        plan = initial_plan(cards)
        observations = []
        session = 1
    adaptive = report.get("adapter", {}).get("prompt_version") == 16
    model = Optimizer(plan, cards, prefer_disagreement=adaptive)
    state = model.state(observations)
    if isinstance(action, Record):
        obs = action.observation
        if state["action"] != "ask":
            raise ValueError("本輪已停止，不再收取查核成本")
        if obs.id != state["next_id"]:
            raise ValueError("僅能提交本輪建議查核的假說")
        observations.append(obs)
        state = model.state(observations)
    if action is not None:
        revision += 1
        identity[3] = revision
    config = plan.model_dump(mode="json")
    payload = dict(
        version=revision,
        session=session,
        algorithm_version=VERSION,
        plan=config,
        observations=[o.model_dump() for o in observations],
        recorded_at=at if action is not None else history.get("recorded_at"),
    )
    active = set(model.ids)
    if adaptive:
        rejected_ids = {o.id for o in observations if o.outcome == "contradict"}
        state["can_regenerate"] = (bool(cards) and rejected_ids == {c["id"] for c in cards}
                                   and state["reason"] == "exhausted")
    links = []
    for i, a in enumerate(model.cards):
        for b in model.cards[i + 1 :]:
            share = overlap(a, b)
            if share:
                links.append(dict(left=a["id"], right=b["id"], overlap=share))
    return payload, dict(
        report_id=report["report_id"],
        revision=report["revision"],
        as_of=report["as_of"],
        token=digest(identity),
        cards=cards,
        rejected=rejected,
        overlaps=links,
        inactive=[c["id"] for c in cards if c["id"] not in active],
        max_active=MAX_ACTIVE,
        **payload,
        **state,
    )


def session_view(store, report_id, revision, action=None, version=None):
    report = store.revision(report_id, revision)
    with store.connection() as db:
        db.execute("BEGIN")
        records = db.execute(
            "SELECT version, recorded_at, session FROM joint_log WHERE report_id=? AND revision=? ORDER BY version",
            (report_id, revision),
        ).fetchall()
        latest = records[-1][0] if records else 0
        if version is not None and (version < 1 or version > latest):
            raise ValueError("找不到這一版決策")
        row = db.execute(
            "SELECT payload FROM joint_log WHERE report_id=? AND revision=? AND version=?",
            (report_id, revision, version or latest),
        ).fetchone()
        nodes = store._hypothesis_nodes(report, connection=db)
        n_saved = len(nodes)
    at = datetime.now(timezone.utc).isoformat()
    payload, result = evaluate(
        report, nodes, json.loads(row[0]) if row else None, action, at
    )
    if action is not None:
        with store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute(
                "SELECT COALESCE(MAX(version),0) FROM joint_log WHERE report_id=? AND revision=?",
                (report_id, revision),
            ).fetchone()[0]
            if (
                latest != current
                or len(store._hypothesis_nodes(report, connection=db)) != n_saved
            ):
                raise Conflict("其他操作已更新這份報告，請重新載入")
            db.execute(
                "INSERT INTO joint_log VALUES (?,?,?,?,?,?)",
                (
                    report_id,
                    revision,
                    payload["version"],
                    payload["session"],
                    at,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )
        records.append((payload["version"], at, payload["session"]))
    result["history"] = [
        dict(version=v, recorded_at=t, session=s) for v, t, s in records
    ]
    return result


def regenerate(store, report_id, revision, request, engine):
    """One explicit call after every eligible candidate has a negative record."""
    from .adapters import AdapterError, with_generation
    from .research import company_key, populate_hypotheses

    view = session_view(store, report_id, revision)
    if request.token != view["token"]:
        raise Conflict("決策已更新，請重新載入")
    if not view.get("can_regenerate"):
        raise ValueError("V16 必須逐一記錄所有合格候選的反證，才能重新生成")
    report = store.revision(report_id, revision)
    engine = with_generation(engine, "v16")
    if engine.identity != report["adapter"]:
        raise ValueError("請使用原報告的生成模型")

    # The original revision and joint history are immutable. Recheck under
    # the write lock so a concurrent plan or tree edit cannot publish stale work.
    def check(db):
        row = db.execute(
            "SELECT payload FROM joint_log WHERE report_id=? AND revision=? ORDER BY version DESC LIMIT 1",
            (report_id, revision),
        ).fetchone()
        nodes = store._hypothesis_nodes(report, connection=db)
        _, current = evaluate(report, nodes, json.loads(row[0]) if row else None)
        if request.token != current["token"]:
            raise Conflict("查核紀錄或分支已變動")
        if db.execute(
            "SELECT 1 FROM revisions WHERE report_id=? AND parent_revision=? "
            "AND json_extract(report, '$.regeneration.token')=?",
            (report_id, revision, request.token),
        ).fetchone():
            raise Conflict("這一輪已產生新版本")

    with store.connection() as db:
        check(db)
    rejected = [{k: c[k] for k in ("stance", "mechanism", "prediction", "invalidation")}
                for c in view["cards"]]
    engine.hypothesis_extension += (
        "\nThe rejected_proposals are previously declined hypotheses. Propose distinct mechanisms and "
        "predictions. Use them only as exclusions. They supply no new evidence."
    )
    # No user notes, future observations, new searches or extra model passes.
    child = dict(report)
    child["revision_kind"] = "regeneration"
    child.pop("perspective_questions", None)
    populate_hypotheses(store.event(report_id), child, engine, rejected=rejected)
    fresh = build_shortlist(child)["candidates"]
    previous = {k: {company_key(c[k]) for c in rejected} for k in ("mechanism", "prediction")}
    if (not {"bull", "bear"} <= {c["stance"] for c in fresh
                                 if c["source_field"] == "hypotheses" and has_contrast(c)}
            or any(company_key(c[k]) in values for c in fresh for k, values in previous.items())):
        raise AdapterError("新稿缺少可查核的多空假說或重複原有機制或預測，未建立版本")
    child["regeneration"] = {"token": request.token, "joint_version": view["version"],
                             "from_revision": revision, "excluded_ids": [c["id"] for c in view["cards"]]}
    new_revision = store.save_child(report_id, revision, child, check=check)
    return {"report_id": report_id, "revision": new_revision}
