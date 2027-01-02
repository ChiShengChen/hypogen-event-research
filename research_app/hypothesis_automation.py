"""Run a bounded fanout and follow up independently on each accepted scenario."""

import json
import logging
from datetime import datetime, timezone
from time import time

from pydantic import Field, ValidationError

from .adapters import AdapterError
from .auto_intake import PublicDomain
from .followup_search import explain_empty, search_followup
from .hypothesis_tree import TreeQuestion, branch_path, selected_context
from .schema import Schema
from .store import MissingReport, encode


logger = logging.getLogger(__name__)
# The lease is renewed between calls and exceeds the default model call timeouts.
LEASE_SECONDS = 300
# Each round adds up to eight model calls, or twelve when follow-ups also search.
MAX_ROUNDS = 3
DEFAULT_QUESTION = "依所選節點的研究目標，展開機制各異且可用公開資料區分的多立場劇本。"


class AutomationRequest(Schema):
    request_id: str = Field(pattern=r"^[A-Za-z0-9_-]{12,80}$")
    parent_id: str = Field(min_length=1, max_length=80)
    rounds: int = Field(default=1, ge=0, le=MAX_ROUNDS, strict=True)
    question: str = Field(default="", max_length=2400)
    # Naming domains is what permits a search; without them follow-ups use the saved evidence only.
    public_domains: list[PublicDomain] = Field(default_factory=list, max_length=8)


class AutomationConflict(Exception):
    pass


class LeaseEnded(Exception):
    pass


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def row_state(row):
    lease_until, payload = row
    state = json.loads(payload)
    if state["status"] == "running" and lease_until <= time():
        state.update(status="interrupted", error="執行服務中斷。已完成的劇本和逐輪紀錄已保存。")
    return state


def latest_row(db, report_id, revision):
    return db.execute(
        "SELECT lease_until, payload FROM hypothesis_automation_runs WHERE report_id = ? AND revision = ? "
        "ORDER BY sequence DESC LIMIT 1", (report_id, revision)
    ).fetchone()


def get_run(store, report_id, revision, run_id=None):
    store.revision(report_id, revision)
    with store.connection() as db:
        if run_id is None:
            row = latest_row(db, report_id, revision)
        else:
            row = db.execute(
                "SELECT lease_until, payload FROM hypothesis_automation_runs "
                "WHERE report_id = ? AND revision = ? AND run_id = ?", (report_id, revision, run_id)
            ).fetchone()
            if row is None:
                raise MissingReport("找不到此版本的自動追問紀錄")
    return row_state(row) if row else None


def start_run(store, report_id, revision, query, adapter):
    report = store.revision(report_id, revision)
    try:
        branch_path(store._hypothesis_nodes(report), query.parent_id)
    except KeyError as exc:
        raise MissingReport("此版本找不到指定的假說節點") from exc
    if not all(callable(getattr(adapter, name, None)) for name in ("branch_hypotheses", "suggest_question")):
        raise AdapterError("自動展開與追問需要 Codex CLI 或模型 API 模式")

    settings = query.model_dump(exclude={"request_id"})
    settings["public_domains"] = sorted({domain.lower() for domain in query.public_domains})
    if not settings["public_domains"]:
        del settings["public_domains"]
    elif not callable(getattr(adapter, "search", None)):
        raise AdapterError("追問時搜尋公開資料需要 Codex CLI 模式")
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT lease_until, payload FROM hypothesis_automation_runs "
            "WHERE report_id = ? AND revision = ? AND run_id = ?", (report_id, revision, query.request_id)
        ).fetchone()
        if existing:
            state = row_state(existing)
            if state["settings"] != settings:
                raise AutomationConflict("此請求編號已用於不同的自動追問設定。")
            return state, False
        latest = latest_row(db, report_id, revision)
        if latest and row_state(latest)["status"] == "running":
            raise AutomationConflict("此報告版本已有自動追問正在執行。")
        now = timestamp()
        state = {
            "run_id": query.request_id, "report_id": report_id, "revision": revision, "settings": settings,
            "status": "running", "started_at": now, "updated_at": now, "fanout_id": None,
            "gaps": [], "branches": [],
        }
        db.execute(
            "INSERT INTO hypothesis_automation_runs (report_id, revision, run_id, lease_until, payload) "
            "VALUES (?, ?, ?, ?, ?)",
            (report_id, revision, query.request_id, time() + LEASE_SECONDS, encode(state))
        )
    return state, True


def save_progress(store, state, nodes=()):
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        now = time()
        state["updated_at"] = timestamp()
        updated = db.execute(
            "UPDATE hypothesis_automation_runs SET lease_until = ?, payload = ? "
            "WHERE report_id = ? AND revision = ? AND run_id = ? AND lease_until > ?",
            (now + LEASE_SECONDS, encode(state), state["report_id"], state["revision"], state["run_id"], now)
        )
        if not updated.rowcount:
            raise LeaseEnded()
        if nodes:
            store._insert_hypothesis_nodes(db, state["report_id"], state["revision"], nodes)


def draft_branch(store, report, adapter, parent_id, mode, question, found=()):
    path = branch_path(store._hypothesis_nodes(report), parent_id)
    query = TreeQuestion(parent_id=parent_id, mode=mode, question=question)
    return store._draft_hypothesis_branch(report, path, query, adapter, found)


def follow_branch(store, report, adapter, state, branch, number):
    parent_id = branch["node_id"]
    step = {"round": number, "parent_id": parent_id, "status": "suggesting"}
    branch["steps"].append(step)
    save_progress(store, state)
    try:
        proposed = store.suggest_hypothesis_question(report["report_id"], report["revision"], parent_id, adapter)
        suggestion = proposed["suggestion"]
        step.update(suggestion=suggestion, citations=proposed["citations"])
        if suggestion["action"] != "ask":
            step["status"] = branch["status"] = suggestion["action"]
            save_progress(store, state)
            return

        found = []
        if domains := state["settings"].get("public_domains"):
            step["status"] = "searching"
            save_progress(store, state)
            context = selected_context(report, branch_path(store._hypothesis_nodes(report), parent_id))
            found, step["search"] = search_followup(adapter, report, suggestion, domains, context["evidence"])
            if not found:
                step["status"] = branch["status"] = "no_source"
                step["gaps"] = explain_empty(step["search"], suggestion)
                save_progress(store, state)
                return

        step["status"] = "answering"
        save_progress(store, state)
        group, *children = draft_branch(store, report, adapter, parent_id, "followup", suggestion["question"], found)
        if found:
            cited = {ref for item in children for ref in item["case"]["evidence_ids"]}
            step["search"]["cited_ids"] = [row["id"] for row in found if row["id"] in cited]
        step.update(group_id=group["id"], gaps=group["gaps"], hypothesis_ids=[item["id"] for item in children])
        if children:
            branch["node_id"] = step["continuation_id"] = children[0]["id"]
            step["status"] = "generated"
            if number == state["settings"]["rounds"]:
                branch["status"] = "limit"
        else:
            step["status"] = branch["status"] = "no_hypothesis"
        save_progress(store, state, [group, *children])
    except (AdapterError, ValidationError) as exc:
        step.update(status="error", error=str(exc) if isinstance(exc, AdapterError) else "模型回覆格式無效。")
        branch["status"] = "error"
        save_progress(store, state)


def execute_run(store, adapter, report_id, revision, run_id):
    state = get_run(store, report_id, revision, run_id)
    if state["status"] != "running":
        return
    try:
        report = store.revision(report_id, revision)
        settings = state["settings"]
        save_progress(store, state)
        group, *children = draft_branch(store, report, adapter, settings["parent_id"], "fanout",
                                        settings["question"] or DEFAULT_QUESTION)
        state.update(fanout_id=group["id"], gaps=group["gaps"], branches=[
            {"seed_id": child["id"], "node_id": child["id"], "title": child["title"], "stance": child["stance"],
             "status": "active" if settings["rounds"] else "limit", "steps": []}
            for child in children
        ])
        save_progress(store, state, [group, *children])
        for number in range(1, settings["rounds"] + 1):
            active = [branch for branch in state["branches"] if branch["status"] == "active"]
            if not active:
                break
            for branch in active:
                follow_branch(store, report, adapter, state, branch, number)
        state["status"] = "partial" if any(branch["status"] == "error" for branch in state["branches"]) else "completed"
        save_progress(store, state)
    except LeaseEnded:
        return
    except Exception as exc:
        if not isinstance(exc, (AdapterError, ValidationError)):
            logger.exception("Hypothesis automation failed for %s", run_id)
        # Publish failure from the last committed snapshot, since a failed write may have rolled nodes back.
        state = get_run(store, report_id, revision, run_id)
        state.update(status="failed", error=str(exc) if isinstance(exc, AdapterError) else "自動追問執行失敗。")
        try:
            save_progress(store, state)
        except LeaseEnded:
            return
