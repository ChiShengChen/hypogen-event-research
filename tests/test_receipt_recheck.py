"""No counterfactual displaces a known receipt or silently buys an answer."""

from hashlib import sha256
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_unified import Model

from research.hypogen2.recheck import score, trial
from research.hypogen2.recheck.trial import HERE, d, old
from research_app import receipt_recheck as app
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def reading(q, amount):
    return app.live.Reading(key=q["key"], source="獨立回覆來源", amount=amount)


def scenario(i=4, value="47", attempts=2):
    q, c = old.inputs()[i - 1]
    report, req = old.setup(d.original.Trial(c, q), 0)
    session = app.probe.Joint(design="joint", **req.model_dump())
    session.settings.attempts = attempts
    first = app.plan(report, session)["next"]
    session.replies.append(reading(first, value))
    return report, session


def test_existing_bill_ties_do_not_prove_uniqueness():
    report, s = scenario()
    before = app.probe.inspect(report, s)
    result = app.plan(report, s)
    check = result.pop("recheck")
    assert result == before and before["spent"] == 3
    assert check == app.inspect(report, app.Request(session=s))
    assert check["verdict"] == "ambiguous" and check["trigger"] == "collision"
    assert check["observed"] == ["47"] and check["proposals"] == []
    assert check["next"] is None and check["can_request"] and not check["extra_spent"]
    ex = check["example"]
    assert "key" not in ex and ex["predictions"] == {
        "original": "4",
        "alternative": "3",
    }
    assert ex["cost"] == 2 and ex["net_bits"] == pytest.approx(0.9)
    assert ex["rows"] == [{"A": "1", "B": "2", "C": "1"}] * 2
    assert app.probe.inspect(report, s) == before


@pytest.mark.parametrize(
    ("amount", "status", "n"),
    [
        ("3", "contradicted", 1),
        ("4", "consistent", 1),
        (None, "missing", 0),
        ("99999.125", "contradicted", 0),
    ],
)
def test_optional_one_turn_and_exact_replay(amount, status, n):
    report, s = scenario()
    r = app.Request(session=s, extra_points=3)
    q = app.inspect(report, r)["next"]
    r.reading = reading(q, amount)
    out = app.inspect(report, r)
    assert out["verdict"] == status and out["next"] is None and not out["can_request"]
    assert (
        out["spent"],
        out["extra_spent"],
        out["extra_remaining"],
        out["attempts_left"],
    ) == (5, 2, 1, 0)
    assert out["observed"] == (["47"] if amount is None else ["47", amount])
    assert len(out["proposals"]) == n
    if n:
        formula = out["proposals"][0]["formula"]
        assert formula == (q["alternative"] if amount == "3" else out["formula"])
        assert out["surviving_alternatives"] == int(amount == "3")
    assert len(s.replies) == 1 and s.replies[0].amount == "47"


def test_attempts_points_stale_keys_and_integer_bounds():
    report, s = scenario()
    assert app.inspect(report, app.Request(session=s, extra_points=1))["next"] is None
    _, short = scenario(attempts=1)
    assert (
        app.inspect(report, app.Request(session=short, extra_points=3))["next"] is None
    )
    for n in (-1, 4, True, "2"):
        with pytest.raises(ValidationError):
            app.Request(session=s, extra_points=n)
    r = app.Request(session=s, extra_points=3)
    q = app.inspect(report, r)["next"]
    r.reading = reading(q, "3")
    for changes in (
        {"extra_points": 0},
        {"extra_points": 2},
        {"force_search": True},
        {"session": short},
    ):
        with pytest.raises(EarningsError):
            app.inspect(report, r.model_copy(update=changes))
    with pytest.raises(EarningsError):
        app.inspect(report | {"horizon": "下期"}, r)
    r.reading = reading(q, "-1")
    with pytest.raises(EarningsError):
        app.inspect(report, r)


def test_no_witness_stops_unless_forced_and_budget_is_not_evidence(monkeypatch):
    report, s = scenario(1, "29")

    def fail(*args, **kwargs):
        raise AssertionError("unnecessary expansion")

    with monkeypatch.context() as m:
        m.setattr(app, "_search", fail)
        result = app.plan(report, s)["recheck"]
        assert not result["searched"] and result["verdict"] == "unverified"
        assert result["example"] is None
    assert (
        app.inspect(report, app.Request(session=s, force_search=True))["trigger"]
        == "manual"
    )
    for amount in (None, "0.000001"):
        _, s = scenario(1, amount)
        assert "recheck" not in app.plan(report, s)
        with pytest.raises(EarningsError):
            app.inspect(report, app.Request(session=s))


def test_read_only_http_no_trace_injection_or_model_calls(tmp_path):
    report, s = scenario()
    db = Store(tmp_path / "test")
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
    url = root + "/receipts/"
    with TestClient(create_app(db, model)) as client:
        before = client.get(root).json()
        b = {"context": s.context.model_dump()}
        q = client.post(url + "probe", json=b).json()["next"]
        b["replies"] = [reading(q, "47").model_dump()]
        x = client.post(url + "probe", json=b).json()
        assert x["recheck"]["verdict"] == "ambiguous"
        body = {"session": b | {"design": "joint"}, "extra_points": 2}
        v = client.post(url + "recheck", json=body)
        assert "獨立回覆來源" not in v.text
        q = v.json()["next"]
        assert q["rows"] == x["recheck"]["example"]["rows"]
        answer = reading(q, "3").model_dump()
        for unsafe in (
            {"rows": q["rows"]},
            {"trace": []},
            {"reading": answer | {"key": "0" * 64}},
            {"reading": answer, "extra_points": 0},
        ):
            assert client.post(url + "recheck", json=body | unsafe).status_code == 422
        out = client.post(url + "recheck", json=body | {"reading": answer}).json()
        assert out["proposals"][0]["formula"] == q["alternative"]
        assert not model.calls and client.get(root).json() == before


def test_archive_costs_controls_and_pairing():
    archive = d.read(HERE / "traces.json")
    results = d.read(HERE / "results.json")
    assert (
        sha256(Path(app.__file__).read_bytes()).hexdigest() == results["engine_sha256"]
    )
    for group, n, wrong, hit in (("development", 128, 26, 25), ("new", 64, 8, 5)):
        rows = [r for event in archive[group].values() for r in event.values()]
        assert len(rows) == n
        bad = [r for r in rows if r["state"] == "wrong"]
        assert len(bad) == wrong and all(r["paired"] and r["expanded"] for r in bad)
        assert sum(score.first(r, "designed") for r in bad) == hit
        assert all(score.first(r, "free") == score.first(r, "old") for r in rows)
        for r in bad:
            submitted = r["submission"]
            assert len(submitted["follow"]) == 1 + trial.DRAWS
            assert all(len(x["rows"]) == r["extra"] for x in submitted["follow"])
        assert results[group]["controls"]["retained"]["state"] == {"correct": n * 3}
    assert results["review"]["differences"] == {}
    assert results["review"]["control_approvals"] == [0, 0]


def test_two_remaining_fits_get_an_unpaid_counterexample_after_the_last_turn():
    q, c = old.inputs()[26]
    report, req = old.setup(d.original.Trial(c, q), 3)
    s = app.probe.Joint(design="joint", **req.model_dump())
    s.replies.append(reading(app.plan(report, s)["next"], "11"))
    body = app.Request(session=s, extra_points=2)
    body.reading = reading(app.inspect(report, body)["next"], "7")
    result = app.inspect(report, body)
    assert result["surviving_alternatives"] == 2
    assert result["attempts_left"] == 0 and result["next"] is None
    sample = app.induction.remaining_difference(s, result["proposals"])
    assert sample == {
        "rows": [{"A": "1", "B": "1", "C": "2"}, {"A": "2", "B": "2", "C": "1"}],
        "amounts": ["5", "4"],
    }
    assert result["spent"] == 5 and result["observed"] == ["11", "7"]
    assert app.induction.remaining_difference(s, result["proposals"][:1]) is None
