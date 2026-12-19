"""Failure-triggered repairs, no unearned confidence or additional receipt exposure."""

from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_receipt_inquiry import EVENT, REPORT, P, body, respond
from test_unified import Model

from research_app import receipt_free_rebuild as free
from research_app import receipt_rebuild as repair
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def reading(q, v):
    return repair.live.Reading(key=q["key"], amount=v, source="內部來源不應傳送")


def begin(value="1", **cfg):
    b = repair.Request(context=P, settings=cfg)
    q = repair.stress.inspect(REPORT, b)["next"]
    b.replies.append(reading(q, value))
    return b


@pytest.mark.parametrize("v", [None, "2", "3"])
def test_no_automatic_replacement(v):
    s = begin(v)
    assert repair.inspect(REPORT, s)["state"] == "not_triggered"
    with pytest.raises(EarningsError):
        free.check(REPORT, free.Manual(session=s, formulas=["SUM(A)"]))
    s.followup = s.replies[0]
    with pytest.raises(EarningsError):
        repair.inspect(REPORT, s)


@pytest.mark.parametrize(
    ("amount", "keep"), [("2", ["R1"]), ("6", ["R2"]), ("1", []), (None, ["R1", "R2"])]
)
def test_rebuild_and_recheck(amount, keep):
    s = begin()
    before = deepcopy(s.context)
    r = repair.inspect(REPORT, s)
    assert r["original_status"] == "conflict" and r["state"] == "review"
    assert r["examined"] <= repair.LIMIT and r["observed"] == ["1"]
    assert r["suggestions"]["R1"]["formula"] == "SUM(MIN(A,B))"
    assert r["next"]["predictions"] == {"R1": "2", "R2": "6"}
    s.followup = reading(r["next"], amount)
    after = repair.inspect(REPORT, s)
    assert after["reply"]["fits"] == keep and after["state"] == (
        "review" if keep else "rejected"
    )
    assert after["spent"] == 2 and after["attempts_left"] == 0 and not after["next"]
    assert s.context == before
    s.replies[0].source = "已更正回覆"
    with pytest.raises(EarningsError):
        repair.inspect(REPORT, s)


@pytest.mark.parametrize("cfg", [{"budget": 1}, {"attempts": 1}])
def test_budget_limits_also_apply_to_repair(cfg):
    s = begin(**cfg)
    assert not repair.inspect(REPORT, s)["next"]
    s.followup = s.replies[0]
    with pytest.raises(EarningsError):
        repair.inspect(REPORT, s)


def test_revalidate_all_observations_and_never_promote():
    s = begin()
    s.followup = reading(repair.inspect(REPORT, s)["next"], "2")
    x = free.check(REPORT, free.Manual(session=s, formulas=["SUM(A)", "SUM(MIN(A,B))"]))
    assert x["observed"] == ["1", "2"]
    assert [c["fits"] for c in x["candidates"]] == [False, True]
    assert x["candidates"][0]["amounts"] == ["1", "6"]
    assert "active" not in x


def test_reject_forged_or_stale_history():
    s = begin()
    with pytest.raises(EarningsError):
        repair.inspect(REPORT | {"horizon": "其他季度"}, s)
    with pytest.raises(ValidationError):
        repair.Request(**s.model_dump(), trace=[])
    s.replies[0].key = "0" * 64
    with pytest.raises(EarningsError):
        repair.inspect(REPORT, s)


def test_existing_challenge_consistency_is_enforced():
    s = begin("3")
    q = repair.stress.inspect(REPORT, s)["challenge"]["next"]
    s.challenge = reading(q, "11")
    r = repair.inspect(REPORT, s)
    assert r["observed"] == ["3", "11"] and not r["next"]
    assert "SUM((PEAK(A)+B))" not in [x["formula"] for x in r["suggestions"].values()]
    assert free.check(REPORT, free.Manual(session=s, formulas=["PEAK(A)+SUM(B)"]))[
        "candidates"
    ][0]["fits"]


def test_unfittable_amount_abstains():
    r = repair.inspect(REPORT, begin("999.999999"))
    assert r["state"] == "no_fit" and not r["suggestions"] and not r["next"]


def test_receipt_session_must_never_be_sent_to_model():
    h = body()
    respond(h, "0.1")
    s = repair.Request(context=h)
    assert repair.inspect(REPORT, s)["observed"] == ["0.1"]
    assert free.check(REPORT, free.Manual(session=s, formulas=["SUM(MIN(A,B))"]))[
        "candidates"
    ][0]["fits"]
    engine = Model()
    with pytest.raises(EarningsError):
        free.generate(
            REPORT, free.Generate(session=s, share_hypothetical_answers=True), engine
        )
    assert not engine.calls


@pytest.mark.parametrize("f", ["SUM(Z)", "MEAN(A)", "SUM(A)/SUM(B)", "SUM(A)-SUM(B)"])
def test_invalid_or_negative_alternatives_do_not_pass(f):
    r = free.check(REPORT, free.Manual(session=begin(), formulas=[f]))
    assert not r["candidates"][0]["fits"]


def test_no_implicit_share_and_filter_model_answers():
    engine = Model({"formulas": ["SUM(A)", "SUM(A+B)"]})
    s = begin()
    opts = free.Generate(session=s, share_hypothetical_answers=False)
    with pytest.raises(EarningsError):
        free.generate(REPORT, opts, engine)
    assert not engine.calls
    opts.share_hypothetical_answers = True
    r = free.generate(REPORT, opts, engine)
    assert len(engine.calls) == 1 and [x["fits"] for x in r["candidates"]] == [
        True,
        False,
    ]
    payload = engine.calls[0][1]
    assert set(payload) == {"event", "fields", "visible", "observations"}
    assert "內部來源" not in str(payload) and "key" not in str(payload)
    with pytest.raises(ValidationError):
        free.Generate(session=s, share_hypothetical_answers=1)


def test_api_replays_original_and_separates_approval(tmp_path):
    store = Store(tmp_path / "db")
    rid = store.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    engine = Model({"formulas": ["SUM(MIN(A,B))"]})
    root = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    url = root + "/receipts/rebuild"
    with TestClient(create_app(store, engine)) as client:
        before = client.get(root).json()
        payload = {"context": P}
        q = client.post(root + "/receipts/stress", json=payload).json()["next"]
        payload["replies"] = [reading(q, "1").model_dump()]
        assert client.post(url, json=payload).json()["next"]["cost"] == 1
        x = client.post(
            url + "/check", json={"session": payload, "formulas": ["SUM(A)"]}
        ).json()
        assert x["candidates"][0]["fits"] and not engine.calls
        assert (
            client.post(url + "/generate", json={"session": payload}).status_code == 422
        )
        res = client.post(
            url + "/generate",
            json={"session": payload, "share_hypothetical_answers": True},
        )
        assert res.json()["candidates"][0]["fits"] and len(engine.calls) == 1
        assert client.get(root).json() == before
