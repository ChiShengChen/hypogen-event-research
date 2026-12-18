"""Compare the actual bounded generator, HTTP/MCP surfaces and the existing decision ledger."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from test_unified import (
    ABSTAIN,
    CONTEXT,
    EVENT,
    FIRST,
    Model,
    check,
    configuration,
    post,
    proposal,
)

from research_app import adaptive_selection as adaptive
from research_app import unified_pool
from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

LOCAL = {
    "event_text": EVENT,
    "target": CONTEXT["issuer"],
    "horizon": CONTEXT["period"],
    "hypotheses": ["不可外送"],
    "evidence": ["不可外送"],
    "world_memory": {"facts": ["不可外送"]},
}
GOOD = dict(
    FIRST,
    baseline="同路線去年同季所有班次的平均載客數",
    upper_reason="每班增加的旅客提高票款收入",
    lower_reason="班次分散需求，每班收入較低",
)
ALT = dict(GOOD, metric="每班票款收入的年增量", unit="元")
POOR = dict(FIRST, metric="流失率之差", baseline="未定", unit="百分點")
BAD = dict(FIRST, metric="每班增加9672人")


@pytest.fixture
def saved_report(tmp_path):
    db = Store(tmp_path / "adaptive.sqlite3")
    event = Event(
        event_text=EVENT,
        research_target=CONTEXT["issuer"],
        research_horizon=CONTEXT["period"],
        as_of="2025-01-01T00:00:00Z",
    )
    rid = db.create(event, Fixture())["report_id"]
    return db, rid, f"/reports/{rid}/revisions/1/forecast-translation/unified"


def run(*fields, **options):
    model = Model(
        *(proposal(x) if isinstance(x, dict) and "metric" in x else x for x in fields)
    )
    pool = adaptive.generate(LOCAL, model, adaptive.Generate(**options))
    assert pool["calls"] == len(model.calls) <= pool["max_calls"]
    assert "不可外送" not in json.dumps(model.calls, ensure_ascii=False)
    return pool, model.calls


def test_keep_good_draft_and_skip_impossible_gain():
    pool, calls = run(GOOD)
    assert len(calls) == 1 and calls[0] == (unified_pool.ROUTES["direct"], CONTEXT)
    assert pool["ready"] and pool["suggestion"]["id"] == "C1"
    assert [x["status"] for x in pool["adaptive"]["audits"][0]["checks"]] == [
        "pass"
    ] * 6
    assert run(POOR, max_calls=1)[0]["calls"] == 1
    assert run(POOR, call_cost=1)[0]["calls"] == 1
    assert run(POOR, beta=5)[0]["calls"] == 1


def test_replace_only_with_strict_paired_improvement():
    pool, calls = run(POOR, ALT)
    assert len(calls) == 2 and calls[1][0] == adaptive.FOLLOW
    assert set(calls[1][1]) == set(CONTEXT) | {"gaps", "prior"}
    assert calls[1][1]["prior"]["metric"] == POOR["metric"]
    assert pool["suggestion"]["id"] == "C2"
    assert pool["adaptive"]["action"] == "replace"
    d = pool["adaptive"]["decision"]
    assert d["lower_bound"] > d["threshold"] and d["improved"]
    assert pool["candidates"][0]["plan"]["metric"] == POOR["metric"]
    # An improvement on other fields cannot hide a previously passed field being lost.
    rows = lambda seq: [{"status": "pass" if x else "gap"} for x in seq]
    d = adaptive.compare(
        rows([1, 0, 0, 0, 0, 0]), rows([0, 1, 1, 1, 1, 1]), adaptive.Generate(beta=0.0)
    )
    assert d["regressed"] and d["lower_bound"] > d["threshold"] and not d["improved"]
    assert not adaptive.compare(
        rows([1, 0, 0, 0, 0, 0]),
        rows([1, 1, 1, 1, 0, 0]),
        adaptive.Generate(beta=0.0, replace_cost=0.5),
    )["improved"]


@pytest.mark.parametrize(
    "answer", [BAD, POOR, ABSTAIN, AdapterError("private error"), {}]
)
def test_challenger_failure_never_erases_primary(answer):
    pool, calls = run(POOR, answer)
    assert len(calls) == 2 and pool["suggestion"]["id"] == "C1"
    assert len(pool["candidates"]) == 1 and pool["adaptive"]["action"] == "keep"
    assert "private error" not in str(pool)


def test_recovery_search_user_and_stop_are_distinct():
    fixed, calls = run(BAD, GOOD)
    assert calls[1][1]["prior"] is None
    assert fixed["adaptive"]["action"] == "recover"
    assert fixed["candidates"][0]["route"] == "rethink"
    assert run(BAD, BAD)[0]["adaptive"]["action"] == "stop"
    abstained, calls = run(ABSTAIN)
    assert abstained["adaptive"]["action"] == "search"
    assert abstained["adaptive"]["next_question"] and len(calls) == 1
    for field in ["target", "event_text", "horizon"]:
        missing = adaptive.generate(LOCAL | {field: ""}, Model(), adaptive.Generate())
        assert missing["calls"] == 0 and missing["adaptive"]["action"] == "ask_user"
    assert adaptive.generate(LOCAL, Fixture(), adaptive.Generate())["calls"] == 0


def test_notices_for_membership_window_and_denominator():
    plan = dict(
        FIRST, metric="載客率年差", baseline="路線與去年同期相同", unit="百分點"
    )
    rows = adaptive.checks("每月結算，僅限企業聯賽。", plan)
    assert len(rows) == 6 and {r["name"] for r in rows if r["status"] == "gap"} >= {
        "適用母體",
        "影響期間",
        "分母與加總範圍",
    }


def test_singleton_settlement_and_old_mode_validation(saved_report):
    db, _, path = saved_report
    model = Model(proposal(GOOD))
    with TestClient(create_app(db, model)) as api:
        for x in [
            {"max_calls": True},
            {"max_calls": 3},
            {"call_cost": -0.1},
            {"beta": 6},
            {"replace_cost": 1.5},
            {"proposal": GOOD},
        ]:
            assert api.post(path + "/adaptive", json=x).status_code == 422
        assert not model.calls
        pool = post(api, path + "/adaptive", {})
        assert api.get(path).json()["pools"] == [pool]
        config = configuration(pool)
        config.update(settings=config["settings"][:1], size=1)
        p = post(api, path + "/preview", config)
        assert p["state"]["worlds"] == 2 and p["state"]["next_id"] == "C1"
        assert not api.get(path).json()["sessions"]
        start = post(api, path + "/start", config)
        obs = post(api, path + "/" + start["key"] + "/observe", check())
        assert obs["state"]["posterior"]["C1"] == pytest.approx(0.9)
        assert obs["state"]["reason"] == "exhausted"
        stats = api.get(path + "/calibration").json()
        assert stats["status"] == "insufficient" and stats["brier"] is None
        assert len(model.calls) == 1


def test_mcp_adaptive_retry_and_readonly_calibration(saved_report):
    db, rid, _ = saved_report
    model = Model(proposal(GOOD))
    server = create_server(db, model)

    async def flow():
        args = {"report_id": rid, "revision": 1}
        kw = dict(args, inputs={}, request_id="adaptive-retry")
        _, f = await server.call_tool("unified_adaptive", kw)
        _, s = await server.call_tool("unified_adaptive", kw)
        assert f == s and f["calls"] == 1
        _, diag = await server.call_tool("unified_calibration", args)
        assert diag["n"] == 0

    asyncio.run(flow())
    assert len(model.calls) == 1


@pytest.mark.parametrize(
    "field, placeholder",
    [
        ("target", "未具名"),
        ("target", "N/A"),
        ("target", "UNKNOWN"),
        ("horizon", "未知"),
        ("horizon", "---"),
    ],
)
def test_placeholder_never_calls_model(field, placeholder):
    model = Model()
    pool = adaptive.generate(LOCAL | {field: placeholder}, model, adaptive.Generate())
    assert pool["adaptive"]["action"] == "ask_user"
    assert not model.calls and not pool["ready"]
