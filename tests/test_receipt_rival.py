"""The second interpretation never changes the original selection or consumes a reply."""

from fractions import Fraction

import pytest
from fastapi.testclient import TestClient
from test_receipt_inquiry import REPORT, P, body, respond
from test_unified import Model

from research.hypogen2.rival import trial
from research_app import receipt_anticipate as research
from research_app import receipt_rival as app
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def scenario(i, drop, value):
    q, c = trial.inputs()[i]
    report, request = trial.setup(trial.d.original.Trial(c, q), drop)
    s = app.probe.Joint(**request.model_dump(), design="joint")
    choice = app.probe.inspect(report, s)["next"]
    s.replies = [
        app.live.Reading(key=choice["key"], source="回覆來源僅供核對", amount=value)
    ]
    return report, s, choice


def test_exposure_frequency_and_collisions_are_separate():
    assert research.metrics([]) == (0, 0, 0, 0, 0)
    assert research.metrics([("0", 1), ("0", 2), ("0", 2), ("4", 2)]) == (
        3,
        4,
        2,
        Fraction(11, 6),
        Fraction(5, 2),
    )


def test_research_planner_isolated_from_previous_query_and_consumes_no_extra_rows():
    b = app.repair.old.Request(context=P)
    q = research.inspect(REPORT, b)["next"]
    assert q["design"]["objective"] == "recover"
    assert q["cost"] == 3 and q["design"]["slots"] <= q["design"]["separates"]
    b.replies.append(app.live.Reading(key=q["key"], source="確認", amount="99.01"))
    assert research.inspect(REPORT, b)["status"] == "conflict"
    with pytest.raises(EarningsError):
        app.probe.inspect(REPORT, b)
    s = research.Anticipated(**b.model_dump(), design="anticipate")
    assert research.rebuild(REPORT, s)["observed"] == ["99.01"]
    b.replies = []
    b.settings.budget = 2
    assert research.inspect(REPORT, b) == app.probe.inspect(REPORT, b) | {
        "anticipate": False
    }


def test_boundary_example_distinguishes_equal_price_without_another_reply():
    report, s, choice = scenario(9, 1, "10")
    before = app.probe.inspect(report, s)
    assert before["active"] == ["K2"]
    for expand in (False, True):
        r = app.inspect(report, s, expand=expand)
        assert r["pick"] == "K2" and r["observed"] == ["10"]
        assert r["spent"] == 3 and r["remaining"] == 0
        assert "GT(" in r["formula"] and "GE(" in r["rival"]["formula"]
        example = r["rival"]["example"]
        assert example["rows"] == [{"A": "1", "B": "1", "C": "1"}]
        assert example["predictions"] == {"original": "0", "other": "1"}
        assert example["rows"] != choice["rows"]
        assert "key" not in example and "reply" not in r
        assert ("existing" in r["rival"]["sources"]) != expand
    assert app.probe.inspect(report, s) == before


def test_optional_broader_search_keeps_original_and_a_real_witness():
    report, s, _ = scenario(0, 2, "25")
    small = app.inspect(report, s)
    broad = app.inspect(report, s, expand=True)
    assert small["rival"] is None and small["formula"] == broad["formula"]
    assert len(broad["rival"]["sources"]) >= 2
    assert len(set(broad["rival"]["example"]["predictions"].values())) == 2


@pytest.mark.parametrize("amount", [None, "99.01"])
def test_refuse_missing_or_conflicting_amounts(amount):
    report, s, _ = scenario(9, 1, amount)
    with pytest.raises(EarningsError):
        app.inspect(report, s)


def test_history_excludes_incompatible_candidates_and_used_witness():
    report, s, _ = scenario(9, 1, "10")
    example = app.inspect(report, s)["rival"]["example"]
    game = app.probe.Planner(report, s)
    known, used = app.repair._historical(report, s, game)
    other = app.probe.live.math.parse(
        "SUM(GE(A,B,A*C))", app.gen.columns(game.p.fields)
    )
    new = app.witness(game, used | {((1, 1, 1),)}, game.trees["K2"], other)
    assert new and new["rows"] != example["rows"]
    known.append((app.repair.old._values(example["rows"]), Fraction(0)))
    assert (
        app.select(
            game,
            known,
            used,
            "K2",
            [{"formula": other.render(), "sources": ["existing"]}],
        )
        is None
    )
    h = body()
    respond(h, "0.3")
    with pytest.raises(EarningsError):
        app.inspect(REPORT, app.probe.Joint(context=h, design="joint"))


def test_api_read_only_with_replayed_keys_and_strict_payload(tmp_path):
    report, s, _ = scenario(0, 2, "25")
    db = Store(tmp_path / "rival")
    rid = db.create(
        Event(
            event_text=report["event_text"],
            research_target=report["target"],
            research_horizon=report["horizon"],
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    model = Model()
    root = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    url = root + "/receipts/rival"
    with TestClient(create_app(db, model)) as client:
        before = client.get(root).json()
        issued = client.post(
            root + "/receipts/probe", json={"context": s.context.model_dump()}
        ).json()
        s.replies[0].key = issued["next"]["key"]
        data = s.model_dump()
        assert client.post(url, json=data).json()["rival"] is None
        resp = client.post(url + "?expand=true", json=data)
        assert resp.json() == app.inspect(db.revision(rid, 1), s, expand=True)
        assert "回覆來源僅供核對" not in resp.text
        for change in (
            {"replies": []},
            {"design": "anticipate"},
            {"followup": data["replies"][0]},
            {"trace": []},
            {"settings": {"budget": 2}},
        ):
            assert client.post(url, json=data | change).status_code == 422
        data["replies"][0]["key"] = "a" * 64
        assert client.post(url, json=data).status_code == 422
        assert client.get(root).json() == before and not model.calls
