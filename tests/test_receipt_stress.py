"""A shortlist is a conditional claim, even when only one rule survives."""

from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from test_receipt_inquiry import EVENT, REPORT, P, body, respond
from test_unified import Model

from research_app import receipt_challenge as old
from research_app import receipt_discrimination as active
from research_app import receipt_inquiry as live
from research_app import receipt_stress as stress
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def read(question, amount):
    return live.Reading(key=question["key"], source="條款確認", amount=amount)


def singleton(**options):
    s = old.Request(context=P, settings=options)
    q = stress.inspect(REPORT, s)["next"]
    s.replies.append(read(q, q["predictions"]["K1"]))
    return s, stress.inspect(REPORT, s)


def test_group_sizes_or_equal_bits_are_insufficient():
    def split(s):
        return stress.partition(active.Probe(((1,),), tuple(s)), range(4))

    assert split("1212") == split("8383")
    assert split("1212") != split("1221")


def test_only_compare_like_units_for_crossing():
    rows = ((1, 2), (3, 1))
    assert stress.variety(rows, ["元", "元"])[1] == 1
    assert stress.variety(rows, ["元", "件"])[1] == 0
    assert stress.variety(((1, 1), (2, 1)), ["元", "元"])[1] == 0


@pytest.mark.parametrize("rate", [100, 70])
@pytest.mark.parametrize("weights", [[1, 1], [4, 3], [12, 2]])
def test_swap_keeps_cost_partition_and_information(rate, weights):
    s = old.Request(context=P, settings={"weights": weights, "answer_pct": rate})
    q = stress.inspect(REPORT, s)["next"]
    initial = old.inspect(REPORT, s)["next"]
    assert q["design"]["changed"] and q["rows"] != initial["rows"]
    assert q["design"]["separates"] > 0
    for k in ("cost", "immediate_bits", "expected_bits", "expected_cost", "net_bits"):
        assert q[k] == initial[k]
    assert [(b["keep"], b["probability"]) for b in q["branches"]] == [
        (b["keep"], b["probability"]) for b in initial["branches"]
    ]
    assert all(
        q["predictions"][k] == b["amount"] for b in q["branches"] for k in b["keep"]
    )


@pytest.mark.parametrize(
    ("value", "status", "keep"),
    [
        ("11", "contradiction", []),
        ("13.0000", "consistent", ["K1"]),
        ("12.999999", "contradiction", []),
        (None, "missing", ["K1"]),
    ],
)
def test_check_counts_once_and_outsiders_never_win(value, status, keep):
    s, r = singleton()
    assert not r["conditional_weights"] and "probabilities" not in r
    q = r["challenge"]["next"]
    assert q["predictions"] == {"K1": "13", "X3": "11", "X4": "12"}
    s.challenge = read(q, value)
    result = stress.inspect(REPORT, s)
    assert result["challenge"]["reply"]["status"] == status
    assert result["active"] == keep and result["challenge"]["next"] is None
    assert result["spent"] == 3 and result["remaining"] == result["attempts_left"] == 0
    if value == "11":
        assert list(result["compatible_alternatives"]) == ["X3"]
        assert result["status"] == "conflict"
    if value is None:
        assert result["compatible_alternatives"] == r["compatible_alternatives"]


def test_no_explicit_outsider_still_permits_a_distinct_check():
    h = body(batches=[{"id": "a", "rows": [{"A": "2", "B": "1"}] * 2}])
    respond(h, "6")
    before = h.model_dump()
    s = old.Request(context=h)
    result = stress.inspect(REPORT, s)
    audit = result["challenge"]
    assert not audit["matches"] and audit["next"]
    assert audit["next"]["rows"] != h.batches[0].rows
    s.challenge = read(audit["next"], "0")
    assert stress.inspect(REPORT, s)["status"] == "conflict"
    assert h.model_dump() == before
    s.context.readings[0].source = "更正來源"
    with pytest.raises(EarningsError):
        stress.inspect(REPORT, s)


@pytest.mark.parametrize("setting", [{"attempts": 1}, {"budget": 1}])
def test_no_debt_or_forged_approval(setting):
    s, r = singleton(**setting)
    assert r["challenge"]["next"] is None
    s.challenge = s.replies[0]
    with pytest.raises(EarningsError):
        stress.inspect(REPORT, s)


def test_no_duplicate_question_on_missing_answer_or_missing_receipt():
    h = body(batches=[{"id": "a", "rows": [{"A": "1.00", "B": "2"}]}])
    respond(h, None)
    s = old.Request(context=h)
    q = stress.inspect(REPORT, s)["next"]
    assert q["rows"] != [{"A": "1", "B": "2"}]
    s.replies.append(read(q, None))
    after = stress.inspect(REPORT, s)
    assert after["active"] == ["K1", "K2"] and after["spent"] == 1
    again = after["next"]
    assert again["rows"] not in (q["rows"], [{"A": "1", "B": "2"}])
    s.replies.append(read(again, None))
    result = stress.inspect(REPORT, s)
    assert result["status"] == "budget" and not result["attempts_left"]


def test_only_remaining_receipt_rules_get_weight():
    p = deepcopy(P)
    p["rules"].append({"label": "全批擇高", "formula": "MAX(SUM(A),SUM(B))"})
    h = body(proposal=p, batches=[{"id": "r", "rows": [{"A": "2", "B": "1"}]}])
    respond(h, "2")
    s = old.Request(context=h, settings={"weights": [100, 1, 3]})
    result = stress.inspect(REPORT, s)
    assert result["conditional_weights"] == {"K2": 0.25, "K3": 0.75}
    assert set(result["next"]["predictions"]) == {"K2", "K3"}
    s.settings.weights = [3, 4]
    with pytest.raises(EarningsError):
        stress.inspect(REPORT, s)


def test_reject_mode_switch_modified_event_and_changed_source():
    s, r = singleton()
    with pytest.raises(EarningsError):
        old.inspect(REPORT, s)
    with pytest.raises(EarningsError):
        stress.inspect(REPORT | {"horizon": "下一季"}, s)
    s.challenge = read(r["challenge"]["next"], "13")
    s.replies[0].source = "另一份文件"
    with pytest.raises(EarningsError):
        stress.inspect(REPORT, s)
    s.replies[0] = read(old.inspect(REPORT, old.Request(context=P))["next"], "2")
    with pytest.raises(EarningsError):
        stress.inspect(REPORT, s)


@pytest.mark.parametrize("settings", [{"answer_pct": 0}, {"price_millibits": 1000}])
def test_cannot_bypass_stop_threshold(settings):
    result = stress.inspect(REPORT, old.Request(context=P, settings=settings))
    assert (
        result["status"] == "low_value"
        and not result["next"]
        and not result["challenge"]
    )


def test_no_survivor_in_receipt_history():
    h = body()
    respond(h, "0")
    r = stress.inspect(REPORT, old.Request(context=h))
    assert (
        r["status"] == "conflict"
        and not r["active"]
        and not r["next"]
        and not r["challenge"]
    )


def test_stateless_route_and_legacy_replay_are_separate(tmp_path):
    store = Store(tmp_path / "receipts")
    rid = store.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    engine = Model()
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    url = path + "/receipts/stress"
    with TestClient(create_app(store, engine)) as client:
        before = client.get(path).json()
        payload = {"context": P}
        first = client.post(url, json=payload).json()
        assert first["next"]["design"]["changed"]
        assert client.post(url, json={**payload, "active": ["K1"]}).status_code == 422
        payload["replies"] = [read(first["next"], "3").model_dump()]
        assert (
            client.post(path + "/receipts/discriminate", json=payload).status_code
            == 422
        )
        second = client.post(url, json=payload).json()
        payload["challenge"] = read(second["challenge"]["next"], "11").model_dump()
        assert client.post(url, json=payload).json()["status"] == "conflict"
        assert (
            client.post(url, json={**payload, "settings": {"budget": 4}}).status_code
            == 422
        )
        assert client.get(path).json() == before and not engine.calls
