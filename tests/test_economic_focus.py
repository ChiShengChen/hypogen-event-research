"""Regressions for first-pass economic specification and one-card research sessions."""

import asyncio

import pytest
from fastapi.testclient import TestClient
from test_unified import (
    ABSTAIN,
    CONTEXT,
    FIRST,
    Model,
    check,
    configuration,
    post,
    proposal,
)
from test_unified import report as report  # noqa: PLC0414

from research_app import economic_focus as focus
from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server

LOCAL = {
    "target": CONTEXT["issuer"],
    "event_text": CONTEXT["event"],
    "horizon": CONTEXT["period"],
    "evidence": ["private"],
    "hypotheses": ["private"],
    "world_memory": {"notes": "private"},
}
SPEC = dict(
    FIRST,
    population="所有加班路線",
    window="本季增班後",
    measure="搭乘總人次",
    denominator="實際行駛班次含空車",
    impact="班均乘客拉高單班票收",
)
del SPEC["metric"]


def test_focus_preserves_one_scope_and_one_window():
    model = Model(proposal(SPEC))
    pool = focus.generate(LOCAL, model, focus.Generate())
    assert model.calls == [(focus.PROMPT, CONTEXT)]
    assert pool["ready"] and pool["calls"] == 1 and pool["suggestion"]["id"] == "C1"
    plan = pool["candidates"][0]["plan"]
    assert (
        plan["metric"]
        == "（搭乘總人次）÷（實際行駛班次含空車）相對基準的差額（觀測減基準）"
    )
    assert plan["baseline"] == "限所有加班路線，本季增班後。" + FIRST["baseline"]
    assert pool["focus"]["specification"]["impact"] == SPEC["impact"]
    single = focus.compile_answer(
        LOCAL, proposal(dict(SPEC, denominator=None, baseline="去年同期總搭乘人次"))
    )
    assert single.proposal.metric.startswith("搭乘總人次相對基準")


@pytest.mark.parametrize(
    "answer",
    [
        ABSTAIN,
        {},
        AdapterError("private"),
        proposal(FIRST),
        *[
            proposal(SPEC | change)
            for change in [
                {"denominator": ""},
                {"denominator": SPEC["measure"]},
                {"denominator": None, "unit": "百分點"},
                {"baseline": "未定"},
                {"population": "N/A"},
                {"window": "---"},
                {"impact": "獲利增加3333萬元"},
                {"clue": "未見這段引文"},
                {"measure": "增加328戶"},
                {"alternative_metric": SPEC["measure"]},
                {"note": "extra"},
            ]
        ],
    ],
)
def test_rejection_has_no_hidden_retry_or_unsafe_suggestion(answer):
    model = Model(answer)
    pool = focus.generate(LOCAL, model, focus.Generate())
    assert (
        not pool["ready"]
        and not pool["candidates"]
        and pool["suggestion"]["id"] is None
    )
    assert not pool["focus"]["specification"] and pool["focus"]["reason"]
    assert "private" not in str(pool) and pool["calls"] == len(model.calls) == 1


def test_zero_call_stop():
    for adapter, delta in [
        (Fixture(), {}),
        (Model(), {"target": "未知"}),
        (Model(), {"horizon": ""}),
        (Model(), {"event_text": "  "}),
    ]:
        pool = focus.generate(LOCAL | delta, adapter, focus.Generate())
        assert not pool["ready"] and pool["calls"] == 0


def test_focus_uses_existing_registration_and_observation(report):
    db, _, path = report
    model = Model(proposal(SPEC))
    with TestClient(create_app(db, model)) as api:
        for extra in [{"key": "target"}, {"proposal": SPEC}, {"max_calls": 2}]:
            assert api.post(path + "/focus", json=extra).status_code == 422
        assert not model.calls
        pool = post(api, path + "/focus", {})
        assert api.get(path).json()["pools"] == [pool]
        config = configuration(pool)
        config.update(settings=config["settings"][:1], size=1)
        assert post(api, path + "/preview", config)["state"]["next_id"] == "C1"
        assert not api.get(path).json()["sessions"]
        registered = post(api, path + "/start", config)
        observe = path + "/" + registered["key"] + "/observe"
        assert api.post(observe, json=check()).is_error
        result = post(
            api, observe, check(metric=pool["candidates"][0]["plan"]["metric"])
        )
        assert result["state"]["posterior"]["C1"] == pytest.approx(0.9)
        assert result["state"]["reason"] == "exhausted"
        assert api.get(path + "/calibration").json()["status"] == "insufficient"
        assert len(model.calls) == 1


def test_focus_mcp_retry(report):
    db, rid, _ = report
    model = Model(proposal(SPEC))
    server = create_server(db, model)

    async def call():
        args = {"report_id": rid, "revision": 1, "request_id": "focus-retry-once"}
        _, first = await server.call_tool("unified_focus", args)
        _, again = await server.call_tool("unified_focus", args)
        assert first == again and first["mode"] == "focus" and first["ready"]

    asyncio.run(call())
    assert len(model.calls) == 1


@pytest.mark.parametrize(
    "field", ["impact", "upper_reason", "measure", "alternative_metric"]
)
def test_unmatched_numbers_flagged_without_returning_rejected_prose(field):
    model = Model(proposal(SPEC | {field: "private 未核數 ３３３３元，重複 3333元"}))
    result = focus.generate(LOCAL, model, focus.Generate())
    assert not result["ready"] and not result["candidates"]
    assert result["focus"]["unmatched"] == [
        {"field": "metric" if field == "measure" else field, "values": ["3333元"]}
    ]
    assert "private" not in str(result)
    assert len(model.calls) == 1


def test_no_diagnostic_for_supported_number_or_abstention():
    report = LOCAL | {"event_text": LOCAL["event_text"] + "基準票款3333元。"}
    for answer in [proposal(SPEC | {"impact": "對照票款3333元"}), ABSTAIN]:
        result = focus.generate(report, Model(answer), focus.Generate())
        assert result["ready"] == (answer != ABSTAIN)
        assert result["focus"]["unmatched"] == []


def test_direct_first_explicitly_retains_good_primary_and_abstention():
    config = focus.Generate(direct_first=True)
    for answer in (proposal(FIRST), ABSTAIN):
        model = Model(answer)
        pool = focus.generate(LOCAL, model, config)
        assert pool["calls"] == len(model.calls) == 1
        assert pool["ready"] == (answer != ABSTAIN)
        assert pool["focus"]["direct_first"] and pool["mode"] == "focus"
        assert pool["focus"]["specification"] is None
        if pool["ready"]:
            assert (
                "已保留首稿" in pool["focus"]["reason"] == pool["suggestion"]["reason"]
            )
            assert (
                pool["candidates"][0]["route"] == "direct"
                and pool["suggestion"]["id"] == "C1"
            )
    assert focus.generate(LOCAL | {"target": "N/A"}, Model(), config)["calls"] == 0


def test_repeat_only_if_invalid_never_sends_prior():
    for answer in (proposal(SPEC), {}, ABSTAIN):
        model = Model(proposal(FIRST | {"metric": "增加98888元"}), answer)
        pool = focus.generate(LOCAL, model, focus.Generate(direct_first=True))
        assert pool["calls"] == pool["max_calls"] == len(model.calls) == 2
        assert model.calls[-1] == (focus.PROMPT, CONTEXT)
        assert [a["route"] for a in pool["attempts"]] == ["direct", "focus"]
        assert pool["ready"] == (answer == proposal(SPEC))
        assert bool(pool["suggestion"]["id"]) == pool["ready"]


def test_calendar_replay_preserves_unsupported_quantities_and_unchanged_snapshot():
    event = LOCAL | {
        "horizon": "2025年第1季",
        "event_text": LOCAL["event_text"] + "載客人次年增。",
    }
    value = SPEC | {"window": "2025Q1逐日", "baseline": "2024Q1同路線每班載客數"}

    def run(fields, calendar=True):
        return focus.generate(
            event, Model(proposal(fields)), focus.Generate(), calendar=calendar
        )

    assert not run(value, False)["ready"]
    r = run(value)
    assert r["ready"] and r["calls"] == 1
    assert r["focus"]["specification"]["window"] == value["window"]
    assert [change["after"] for change in r["focus"]["edits"]] == [
        "2025年第1季",
        "去年同季",
    ]
    assert r["candidates"][0]["plan"]["baseline"].endswith(
        "2025年第1季逐日。去年同季同路線每班載客數"
    )
    for delta in (
        {"measure": "增加9876人"},
        {"baseline": "2024Q4同路線班均"},
        {"clue": "引文在原文中不存在"},
    ):
        assert not run(value | delta)["ready"]


def test_direct_first_http_and_mcp(report):
    db, rid, path = report
    model = Model({}, proposal(SPEC), proposal(FIRST))
    with TestClient(create_app(db, model)) as api:
        for invalid in (1, "true", None):
            assert (
                api.post(path + "/focus", json={"direct_first": invalid}).status_code
                == 422
            )
        pool = post(api, path + "/focus", {"direct_first": True})
        assert pool["calls"] == 2 and pool["ready"]
        config = configuration(pool)
        config.update(settings=config["settings"][:1], size=1)
        assert post(api, path + "/preview", config)["state"]["next_id"] == "C1"
    server = create_server(db, model)

    async def call():
        args = {
            "report_id": rid,
            "revision": 1,
            "request_id": "focus-direct-retry",
            "direct_first": True,
        }
        _, result = await server.call_tool("unified_focus", args)
        assert result["focus"]["direct_first"] and result["calls"] == 1
        assert result["candidates"][0]["route"] == "direct"

    asyncio.run(call())
    assert len(model.calls) == 3
