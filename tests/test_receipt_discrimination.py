"""Two-step objective, transcript binding, negative controls and delivery boundary."""

from copy import deepcopy
from itertools import product

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_receipt_inquiry import EVENT, REPORT, P, body, respond
from test_unified import Model

from research_app import receipt_challenge as guard
from research_app import receipt_discrimination as active
from research_app import receipt_inquiry as live
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def answer(s, value, key=None):
    s.replies.append(
        live.Reading(
            key=key or active.plan(REPORT, s)["next"]["key"],
            amount=value,
            source="假設計算",
        )
    )
    return active.plan(REPORT, s)


def test_look_ahead_trades_off_rows_and_number_of_contacts():
    a = active.Probe(((1,),), tuple("0122"))
    b = active.Probe(((2,),), tuple("0001"))
    c = active.Probe(((1,), (2,)), tuple("0123"))
    worlds = (0, 1, 2, 3)
    rank = active.policy([a, b, c], (1, 1, 1, 1), active.Settings())
    assert rank(worlds, 3, 1)[0].probe == c
    best = rank(worlds, 3, 2)[0]
    assert (
        best.probe == a
        and best.effort == 1.5
        and best.immediate == 1.5
        and best.bits == 2
    )
    assert best.net == pytest.approx(1.925)
    assert rank((2, 3), 2, 1, a)[0].probe == b
    assert rank(worlds, 1, 2)[0].bits == 1.5
    assert not rank((0,), 3, 1)
    weighted = active.policy([a, b, c], (4, 4, 1, 1), active.Settings())
    assert weighted(worlds, 3, 2)[0].effort == pytest.approx(1.2)


def exhaustive(bank, worlds, weight, rate, price, budget, left):
    if not left or len(worlds) < 2:
        return 0
    value = 0

    def mass(group):
        return sum(weight[i] for i in group)

    def h(group):
        return active.entropy([weight[i] for i in group])

    for t in bank:
        cost = len(t.rows)
        if cost > budget:
            continue
        rest = [x for x in bank if x != t]

        def after(group, rest=rest, cost=cost):
            return exhaustive(rest, group, weight, rate, price, budget - cost, left - 1)

        success = 0
        for amount in {t.outputs[i] for i in worlds}:
            group = tuple(i for i in worlds if t.outputs[i] == amount)
            success += (
                mass(group) / mass(worlds) * (h(worlds) - h(group) + after(group))
            )
        value = max(value, rate * success + (1 - rate) * after(worlds) - price * cost)
    return value


def test_partition_compression_matches_complete_tree_search():
    worlds = (0, 1, 2, 3)
    weights = (2, 5, 1, 3)
    for cols in product(("0101", "0110", "0122", "0123", "1111"), repeat=3):
        bank = tuple(
            active.Probe(rows, tuple(col))
            for rows, col in zip((((1,),), ((2,),), ((1,), (2,))), cols, strict=True)
        )
        for pct, price, budget in ((35, 40, 2), (70, 150, 3), (100, 1000, 3)):
            cfg = active.Settings(answer_pct=pct, price_millibits=price)
            rank = active.policy(bank, weights, cfg)
            actual = max([0] + [p.net for p in rank(worlds, budget, 2)])
            expected = exhaustive(
                bank, worlds, weights, pct / 100, price / 1000, budget, 2
            )
            assert actual == pytest.approx(expected)


def test_missing_spends_its_budget_and_blocks_repeat():
    s = active.Session(context=P, settings={"answer_pct": 50, "weights": [3, 1]})
    data = active.plan(REPORT, s)
    assert data["probabilities"] == {"K1": 0.75, "K2": 0.25}
    q = data["next"]
    assert q["expected_bits"] == pytest.approx(0.75 * data["entropy_bits"])
    assert q["expected_cost"] == 1.5
    assert q["rows"] == [{"A": "1", "B": "1"}]
    assert q["predictions"] == {"K1": "2", "K2": "1"}
    assert [x["probability"] for x in q["branches"]] == [0.75, 0.25]
    after = answer(s, None)
    assert after["next"]["rows"] != q["rows"] and after["active"] == data["active"]
    assert after["spent"] == 1 and after["remaining"] == 2
    assert answer(s, None)["status"] == "budget"


@pytest.mark.parametrize(
    ("amount", "state", "keep"),
    [
        ("2.000", "singleton", ["K1"]),
        ("1", "singleton", ["K2"]),
        ("1.000001", "conflict", []),
        ("0", "conflict", []),
    ],
)
def test_exact_amounts_and_terminal_decisions(amount, state, keep):
    s = active.Session(context=P)
    result = answer(s, amount)
    assert (
        result["active"] == keep
        and result["status"] == state
        and result["next"] is None
    )
    assert result["entropy_bits"] == (0 if keep else None)
    with pytest.raises(EarningsError):
        answer(s, amount, s.replies[0].key)


@pytest.mark.parametrize(
    "cfg",
    [
        {"answer_pct": 0},
        {"price_millibits": 1000},
        {"price_millibits": 500, "weights": [100, 1]},
    ],
)
def test_stop_before_low_value_questions(cfg):
    result = active.plan(REPORT, active.Session(context=P, settings=cfg))
    assert (
        result["status"] == "low_value" and not result["next"] and result["spent"] == 0
    )
    assert all(c["net_bits"] <= 0 for c in result["best_by_cost"])


def test_finite_grid_does_not_certify_equivalence():
    p = deepcopy(P)
    p["rules"][1]["formula"] = "SUM(A)+SUM(B)"
    result = active.plan(REPORT, active.Session(context=p))
    assert result["status"] == "indistinguishable" and not result["best_by_cost"]


@pytest.mark.parametrize(
    "cfg",
    [
        {"answer_pct": 101},
        {"max_rows": 0},
        {"attempts": 3},
        {"weights": [1, 0]},
        {"weights": [True, 1]},
        {"budget": 0},
        {"price_millibits": -1},
    ],
)
def test_reject_bad_settings(cfg):
    with pytest.raises(ValidationError):
        active.Session(context=P, settings=cfg)


def test_immutable_session_binding():
    s = active.Session(context=P)
    answer(s, None)
    answer(s, "3")
    with pytest.raises(EarningsError):
        active.plan(REPORT | {"horizon": "另一期間"}, s)
    for field, value in (("budget", 5), ("weights", [2, 1]), ("attempts", 1)):
        changed = s.model_copy(deep=True)
        setattr(changed.settings, field, value)
        with pytest.raises(EarningsError):
            active.plan(REPORT, changed)
    s.replies[0].source = "修正來源"
    with pytest.raises(EarningsError):
        active.plan(REPORT, s)
    with pytest.raises(EarningsError):
        active.plan(REPORT, active.Session(context=P, settings={"weights": [1, 1, 1]}))


def test_receipts_are_replayed_and_weights_renormalized():
    p = deepcopy(P)
    p["rules"].append({"label": "全期擇高", "formula": "MAX(SUM(A),SUM(B))"})
    history = body(proposal=p, batches=[{"id": "one", "rows": [{"A": "3", "B": "2"}]}])
    assert respond(history, "3")["active"] == ["K2", "K3"]
    original = history.model_dump()
    s = active.Session(context=history, settings={"weights": [1, 2, 3]})
    data = active.plan(REPORT, s)
    assert data["probabilities"] == {"K2": 0.4, "K3": 0.6}
    assert set(data["next"]["predictions"]) == {"K2", "K3"}
    assert answer(s, data["next"]["predictions"]["K3"])["active"] == ["K3"]
    assert history.model_dump() == original
    s.context.readings[0].amount = "5"
    with pytest.raises(EarningsError):
        active.plan(REPORT, s)


@pytest.mark.parametrize(
    ("value", "state", "fit"),
    [
        ("4", "consistent", ["K1"]),
        ("3", "contradiction", ["X1", "X2"]),
        (None, "missing", []),
    ],
)
def test_challenge_debits_spare_rows_and_never_promotes_an_outsider(value, state, fit):
    s = guard.Request(context=P)
    q = guard.inspect(REPORT, s)["next"]
    s.replies.append(live.Reading(key=q["key"], amount="2", source="測試條款"))
    before = guard.inspect(REPORT, s)
    check = before["challenge"]["next"]
    assert check["cost"] == 2 and check["predictions"] == {
        "K1": "4",
        "X1": "3",
        "X2": "3",
    }
    s.challenge = live.Reading(key=check["key"], source="覆核條款", amount=value)
    result = guard.inspect(REPORT, s)
    assert result["challenge"]["reply"]["status"] == state
    assert result["challenge"]["reply"]["fits"] == fit
    assert (
        result["spent"] == 3
        and not result["attempts_left"]
        and not result["challenge"]["next"]
    )
    assert result["active"] == ([] if state == "contradiction" else ["K1"])
    assert result["status"] == ("conflict" if state == "contradiction" else "singleton")
    s.replies[0].source = "改過依據"
    with pytest.raises(EarningsError):
        guard.inspect(REPORT, s)


def test_challenge_filters_on_historical_amounts_and_rejects_overdraw():
    h = body(
        batches=[{"id": "a", "rows": [{"A": "2", "B": "1"}, {"A": "2", "B": "1"}]}]
    )
    respond(h, "6")
    s = guard.Request(context=h)
    result = guard.inspect(REPORT, s)
    assert (
        result["challenge"]["observations"] == 1 and not result["challenge"]["matches"]
    )
    limited = guard.Request(context=P, settings={"budget": 1})
    key = guard.inspect(REPORT, limited)["next"]["key"]
    limited.replies.append(live.Reading(key=key, amount="2", source="一筆明細"))
    assert guard.inspect(REPORT, limited)["challenge"]["next"] is None
    limited.challenge = limited.replies[0]
    with pytest.raises(EarningsError):
        guard.inspect(REPORT, limited)


def test_no_adapter_or_persistence_and_no_caller_supplied_trace(tmp_path):
    db = Store(tmp_path / "db")
    rid = db.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2025-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    model = Model()
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    with TestClient(create_app(db, model)) as client:
        before = client.get(path).json()
        url = path + "/receipts/discriminate"
        data = {"context": P}
        q = client.post(url, json=data).json()["next"]
        assert client.post(url, json=data | {"trace": []}).status_code == 422
        data["replies"] = [{"key": q["key"], "source": "測試來源", "amount": "2"}]
        assert client.post(url, json=data).json()["active"] == ["K1"]
        assert (
            client.post(url, json=data | {"settings": {"budget": 4}}).status_code == 422
        )
        assert client.get(path).json() == before and not model.calls
