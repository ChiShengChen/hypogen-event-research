"""Verify a single full-budget bill, the stepwise fallback and repair handoff."""

from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_receipt_inquiry import EVENT, REPORT, P, body, respond
from test_unified import Model

from research_app import receipt_challenge as old
from research_app import receipt_free_rebuild as free
from research_app import receipt_probe as probe
from research_app import receipt_stress as stress
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def reply(q, amount):
    return probe.live.Reading(key=q["key"], amount=amount, source="本機紀錄")


def submitted(amount="9", context=P):
    b = old.Request(context=context)
    q = probe.inspect(REPORT, b)["next"]
    b.replies.append(reply(q, amount))
    return b


def test_exact_partition_and_visible_cost():
    b = old.Request(context=P, settings={"weights": [1, 3], "answer_pct": 80})
    r = probe.inspect(REPORT, b)
    q = r["next"]
    assert r["joint"] and q["design"]["mode"] == "joint"
    assert q["design"]["separates"] == q["design"]["alternatives"] > 0
    assert q["predictions"] == {"K1": "24", "K2": "15"}
    assert [x["probability"] for x in q["branches"]] == [0.25, 0.75]
    assert q["cost"] == q["expected_cost"] == len(q["rows"]) == 3
    assert q["net_bits"] == pytest.approx(0.8 * probe.active.entropy((1, 3)) - 0.15)
    assert q == probe.inspect(REPORT, b)["next"]
    for k, v in q["predictions"].items():
        b.replies = [reply(q, v)]
        after = probe.inspect(REPORT, b)
        assert after["active"] == [k] and after["challenge"]["next"] is None
        assert after["spent"] == 3 and not after["remaining"] and not after["next"]


@pytest.mark.parametrize(
    "settings",
    [
        {"budget": 2},
        {"budget": 4},
        {"max_rows": 2},
        {"answer_pct": 0},
        {"price_millibits": 400},
        {"weights": [1000, 1]},
    ],
)
def test_exact_fallback_when_wrong_budget_or_insufficient_value(settings):
    b = old.Request(context=P, settings=settings)
    assert probe.inspect(REPORT, b) == stress.inspect(REPORT, b) | {"joint": False}


def test_no_split_or_only_one_surviving_candidate_uses_legacy_policy():
    p = deepcopy(P)
    p["rules"][1]["formula"] = "SUM(B)+SUM(A)"
    s = old.Request(context=p)
    r = probe.inspect(REPORT, s)
    assert not r["joint"] and r["status"] == "indistinguishable"
    h = body()
    respond(h, "0.3")
    s = old.Request(context=h)
    assert probe.inspect(REPORT, s) == stress.inspect(REPORT, s) | {"joint": False}


def test_missing_amount_consumes_budget_and_cannot_be_reused():
    b = submitted(None)
    r = probe.inspect(REPORT, b)
    assert r["status"] == "budget" and len(r["active"]) == 2 and r["spent"] == 3
    with pytest.raises(EarningsError):
        probe.rebuild(REPORT, probe.Joint(**b.model_dump(), design="joint"))
    b.replies.append(b.replies[0])
    with pytest.raises(EarningsError):
        probe.inspect(REPORT, b)


def test_changing_mode_context_or_budget_invalidates_reply():
    b = submitted()
    with pytest.raises(EarningsError):
        stress.inspect(REPORT, b)
    with pytest.raises(EarningsError):
        probe.inspect(REPORT | {"horizon": "下一期"}, b)
    with pytest.raises(ValidationError):
        probe.Joint(**b.model_dump(), design="joint", followup=b.replies[0])
    b.settings.budget = 2
    with pytest.raises(EarningsError):
        probe.inspect(REPORT, b)


def test_history_not_repeated_or_sent_to_adapter():
    rows = probe.inspect(REPORT, old.Request(context=P))["next"]["rows"]
    h = body(batches=[{"id": "a", "rows": rows[::-1]}])
    respond(h, None)
    s = old.Request(context=h)
    assert probe.inspect(REPORT, s)["next"]["rows"] != rows
    b = probe.Joint(**submitted("0", h).model_dump(), design="joint")
    assert probe.rebuild(REPORT, b)["observed"] == ["0"]
    model = Model()
    with pytest.raises(EarningsError):
        free.generate(
            REPORT, free.Generate(session=b, share_hypothetical_answers=True), model
        )
    assert not model.calls


def test_api_joint_rebuild_and_consent_preserve_revision(tmp_path):
    db = Store(tmp_path / "bills")
    rid = db.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    root = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    model = Model({"formulas": ["SUM(MIN(A,B))"]})
    url = root + "/receipts/"
    with TestClient(create_app(db, model)) as client:
        before = client.get(root).json()
        payload = {"context": P}
        q = client.post(url + "probe", json=payload).json()["next"]
        payload["replies"] = [reply(q, "9").model_dump()]
        final = client.post(url + "probe", json=payload).json()
        assert final["joint"] and final["status"] == "conflict" and final["spent"] == 3
        assert client.post(url + "rebuild", json=payload).status_code == 422
        payload["design"] = "joint"
        r = client.post(url + "rebuild", json=payload).json()
        assert r["observed"] == ["9"] and not r["remaining"] and not r["next"]
        assert "SUM(MIN(A,B))" in [x["formula"] for x in r["suggestions"].values()]
        result = client.post(
            url + "rebuild/check",
            json={"session": payload, "formulas": ["SUM(MIN(A,B))", "SUM(A+B)"]},
        ).json()
        assert [x["fits"] for x in result["candidates"]] == [True, False]
        args = {"session": payload, "share_hypothetical_answers": False}
        assert client.post(url + "rebuild/generate", json=args).status_code == 422
        assert not model.calls
        args["share_hypothetical_answers"] = True
        assert client.post(url + "rebuild/generate", json=args).json()["candidates"][0][
            "fits"
        ]
        assert len(model.calls) == 1 and "本機紀錄" not in str(model.calls)
        assert client.get(root).json() == before
