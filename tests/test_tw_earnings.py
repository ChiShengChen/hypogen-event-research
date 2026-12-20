"""Point-in-time and budget checks for real Taiwan revenue replays."""

import math
from itertools import combinations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.hypogen2.tw_earnings import followup, replay, score
from research_app import tw_earnings as model
from research_app.api import create_app
from research_app.store import Store
from research_app.tw_workbench import custom, example


@pytest.fixture
def packet():
    return example("2330", "input")


def test_locks_and_joins_reproduce():
    assert replay.freeze(*replay.archive()) == replay.read("predictions.json")
    assert score.evaluate() == replay.read("results.json")
    assert followup.evaluate() == replay.read("replication.json")


def test_exact_equal_cost_control():
    data = followup.evaluate()
    stats = data["summary"]
    rows = data["records"]
    n = stats["latest_extra"]

    def error(r, name):
        return 100 * abs(r["forecast_m"][name] / r["actual_m"] - 1)

    # Enumerate each possible placement of the same count of extra reads.
    trials = [
        sum(error(r, "both" if j in picked else "second") for j, r in enumerate(rows))
        / len(rows)
        for picked in combinations(range(len(rows)), n)
    ]
    actual = sum(error(r, "latest_auto") for r in rows) / len(rows)
    control = stats["policies"]["latest_random_extra"]
    assert stats["policies"]["latest_auto"]["reads"] == control["reads"] == 17
    assert sum(trials) / len(trials) == pytest.approx(control["mape"], abs=0.00005)
    assert len(trials) == 792 and sum(v <= actual + 1e-10 for v in trials) == 105


def test_unread_month_and_future_cannot_move_the_answer():
    events, years = replay.archive()
    code = "2454"

    def run():
        brief = replay.prepare(years, code, "2025Q3", events[code])
        return replay.trace(years, code, brief, 1)

    draft, checked = run()
    assert draft["next_month"] == "2025-07"
    months = years[code, 2025].monthly
    for j in range(7, 12):
        months[j] *= 2
    assert run() == [draft, checked]
    months[6] *= 3
    changed = run()
    assert changed[0] == draft and changed[1]["lead"] != checked["lead"]


def test_only_requested_data_crosses_the_boundary(monkeypatch):
    events, years = replay.archive()
    code = "2408"
    brief = replay.prepare(years, code, "2025Q3", events[code])
    expected = brief.query_dates.index(
        model.forecast(model.Request(brief=brief))["next_month"]
    )
    calls = []
    old = replay.amount

    def spy(data, firm, i):
        calls.append((firm, i))
        return old(data, firm, i)

    monkeypatch.setattr(replay, "amount", spy)
    stages = replay.trace(years, code, brief)
    assert len(stages) == 2 and calls == [(code, brief.first + expected)]
    assert stages[-1]["outside"] == ["2025-08"]
    assert stages[-1]["candidate_count"] == 2 * stages[0]["candidate_count"]
    assert stages[-1]["identification"] == "unresolved"


@pytest.mark.parametrize(
    "problem",
    [
        "history",
        "gap",
        "event",
        "currency",
        "last",
        "duplicate",
        "late",
        "early",
        "injection",
        "untrusted",
        "negative",
        "answer",
        "unit",
    ],
)
def test_invalid_packets_rejected(packet, problem):
    b = packet["brief"]
    obs = {
        "month": "2025-07",
        "sales_m": 300000,
        "source": "https://example.org/m",
        "available": "2025-08-12",
    }
    packet["observations"] = [obs]
    if problem == "history":
        b["history"]["2025-07"] = b["history"].pop("2021-01")
    elif problem == "gap":
        b["history"].pop("2022-12")
    elif problem == "event":
        b["event"]["published"] = "2025-10-06"
    elif problem == "currency":
        b["event"]["guide"].pop("fx")
    elif problem == "last":
        obs["month"] = "2025-09"
        obs["available"] = "2025-10-10"
    elif problem == "duplicate":
        packet["observations"].append(obs)
    elif problem == "late":
        obs["available"] = "2025-09-21"
    elif problem == "early":
        obs["available"] = "2025-07-30"
    elif problem == "injection":
        obs["source"] = "javascript:alert(1)"
    elif problem == "untrusted":
        b["event"]["source"] = "https://bank.example@malicious.tld/1"
    elif problem == "negative":
        obs["sales_m"] = -1
    elif problem == "answer":
        b["actual_m"] = 989920
    elif problem == "unit":
        b["event"]["reported_previous_m"] /= 1000
    with pytest.raises(ValidationError):
        model.Request.model_validate(packet)


def test_forecast_is_archive_free(packet, monkeypatch):
    packet["brief"]["event"]["news"] = "通路庫存去化速度放緩。"

    def disallow(*args):
        raise AssertionError("archive reached from forecast")

    monkeypatch.setattr(replay, "read", disallow)
    card = custom(model.Request.model_validate(packet))
    assert card["reasoning"]["signals"][0]["code"] == "channel"
    assert card["guide_m"] == pytest.approx([922200, 957000])
    assert "review" not in card


def test_adaptive_order_and_stop():
    active = example("2454", "draft")
    latest = example("2454", "draft", "latest")
    assert active["next_month"] == "2025-07" and latest["next_month"] == "2025-08"
    assert latest["lead"] == active["lead"]
    assert example("2330", "one")["next_month"] == "2025-07"
    assert example("2330", "auto")["stop"] == "budget"
    assert example("2303", "one")["stop"] == "low_gain"
    assert example("2408", "one")["stop"] == "no_opposition"


def test_published_amounts_and_witnesses_are_consistent():
    for r in replay.read("predictions.json")["cases"]:
        for stage in r["reports"]:
            n = len(stage["observations"])
            for k in ("lead", "rival", "counterexample"):
                path = stage[k]
                if not path:
                    continue
                assert math.isclose(
                    path["total_m"], sum(path["months_m"]), abs_tol=0.002
                )
                for obs in stage["observations"]:
                    assert (
                        path["months_m"][int(obs["month"][-2:]) - 7] == obs["sales_m"]
                    )
                if k != "lead":
                    assert path["direction"] * stage["lead"]["direction"] < 0
            assert len(stage["gains_m"]) == 2 - n
            assert stage["next_month"] not in [
                o["month"] for o in stage["observations"]
            ]


def test_ledger_balances_and_advance_only_after_evidence():
    data = replay.read("predictions.json")
    stats = score.evaluate()["panel"]
    assert stats["policies"]["active"]["reads"] == 48
    assert stats["policies"]["auto"]["reads"] == 48 + stats["extra"]
    assert stats["policies"]["random_extra"]["reads"] == 48 + stats["extra"]
    for r in data["panel"] + data["cases"]:
        f = r["forecast_m"]
        assert (
            f["active"] == f["first" if r["month"] == min(r["gains_m"]) else "second"]
        )
        assert f["auto"] == f["both" if r["extra"] else "active"]
        if not r["outside"]:
            assert f["active"] == f["no_expand"]


def test_join_rejects_wrong_issuer_and_scale(monkeypatch):
    orig = score.read
    for field, wrong in (
        ("issuer", "另一家"),
        ("scale", "units"),
        ("period_end", "2025-06-30"),
    ):

        def changed(name, key=field, bad=wrong):
            payload = orig(name)
            if name == "outcomes.json":
                payload[0]["release"][key] = bad
            return payload

        monkeypatch.setattr(score, "read", changed)
        with pytest.raises(ValueError):
            score.evaluate()


def test_workbench_route_separation(tmp_path):
    with TestClient(create_app(Store(tmp_path / "test"))) as client:
        assert "/workbench/tw-earnings" in client.get("/").text
        assert "台股營收查證" in client.get("/workbench/tw-earnings").text
        path = "/earnings/tw/example/2330"
        for stage in ("draft", "one", "auto"):
            response = client.get(path, params={"stage": stage})
            assert response.status_code == 200
            assert "review" not in response.json()
            assert "989920" not in response.text
        assert client.get(path + "?stage=review").json()["review"]["actual_m"] == 989920
        assert client.get(path + "?stage=unknown").status_code == 422
        assert client.get("/earnings/tw/example/0000").status_code == 404
        packet = client.get(path + "?stage=input").json()
        assert (
            client.post("/earnings/tw/forecast", json=packet).json()["lead"]
            == example("2330")["lead"]
        )
        packet["brief"]["actual_m"] = 99
        assert client.post("/earnings/tw/forecast", json=packet).status_code == 422
