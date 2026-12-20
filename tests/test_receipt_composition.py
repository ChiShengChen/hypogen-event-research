"""Admission, source isolation, replay protection and rank explanations."""

from fractions import Fraction
from itertools import islice

import pytest
from fastapi.testclient import TestClient
from test_receipt_inquiry import REPORT, P
from test_unified import Model

from research.hypogen2.composition import trial
from research_app import receipt_composition as comp
from research_app import receipt_induction as api
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store

TIER = "SUM(((A*C)+(POS((B-A))*D)))"


def example():
    tag, c = trial.inputs()[24]
    t = trial.d.original.Trial(c, tag)
    report, b = trial.setup(t, 0)
    data = api.Evidence(
        fields=b.context.fields,
        bills=[
            api.Bill(
                id="R1",
                rows=[
                    {"A": "2", "B": "2", "C": "5", "D": "2"},
                    {"A": "2", "B": "4", "C": "6", "D": "1"},
                ],
                amount="24",
            ),
            api.Bill(
                id="R2",
                rows=[
                    {"A": "4", "B": "3", "C": "5", "D": "4"},
                    {"A": "1", "B": "3", "C": "2", "D": "6"},
                    {"A": "2", "B": "5", "C": "3", "D": "1"},
                ],
                amount="43",
            ),
        ],
    )
    return report, b, data


def test_price_bands_without_reference_rules_or_constants():
    report, _, data = example()
    assert api.inspect(report, data)["state"] == "no_fit"
    result = api.inspect(report, data, compose=True)
    assert result == api.inspect(report, data, compose=True)
    assert result["proposals"][0]["formula"] == TIER
    assert "超過" in result["proposals"][0]["explanation"]
    assert result["proposals"][0]["amounts"] == ["24", "43"]
    assert result["ranking"]["additional"] > 0 and result["ranking"]["previous"] == []
    assert result["example"]["amounts"] == ["30", "26"]
    assert "分數相同" in result["ranking"]["reason"]
    data.bills.append(api.Bill(id="R3", rows=result["example"]["rows"], amount="30"))
    refined = api.inspect(report, data, compose=True)
    assert [x["formula"] for x in refined["proposals"]] == [TIER]
    assert refined["example"] is None


def test_condition_can_reuse_guard_variable_and_all_clauses_are_typed():
    _, _, data = example()
    cols = comp.gen.columns(data.fields)
    formulas = set()
    for t in comp.clauses(data.fields):
        assert t.unit == comp.gen.MONEY and t.level == "period"
        assert comp.m.parse(t.render(), cols) == t
        formulas.add(t.render())
    assert "SUM(GE(A,B,(A*C)))" in formulas
    assert "SUM(((MIN(A,B)*C)+(POS((A-B))*D)))" in formulas
    assert not any(any(x.isdigit() for x in f) for f in formulas)


def test_splicing_cannot_cross_unit_or_aggregation_boundaries():
    _, b, data = example()
    cols = comp.gen.columns(data.fields)
    refs = [comp.m.parse(x.formula, cols) for x in b.context.rules]
    found = set()
    for t in islice(comp.splice(refs), 200):
        assert comp.m.parse(t.render(), cols) == t
        found.add(t)
    assert found - set(refs)


def test_replay_is_strict_and_prior_still_available():
    report, b, _ = example()
    q = api.probe.inspect(report, b)["next"]
    b.replies.append(api.live.Reading(key=q["key"], source="本機結算憑證", amount="38"))
    s = api.probe.Joint(**b.model_dump(), design="joint")
    request = api.Recovery(session=s)
    before = api.inspect(report, request)
    result = api.inspect(report, request, compose=True)
    assert [x["formula"] for x in before["proposals"]] == result["ranking"]["previous"]
    assert result["proposals"][0]["formula"] == TIER
    assert "首選加分" in result["ranking"]["reason"]
    assert all(x["amounts"] == ["38"] for x in result["proposals"])
    assert api.probe.inspect(report, b)["spent"] == 3
    assert api.inspect(report, request) == before
    for amount in (None, q["predictions"]["K1"]):
        s.replies[0].amount = amount
        with pytest.raises(EarningsError):
            api.inspect(report, request, compose=True)
    s.replies[0].key = "0" * 64
    with pytest.raises(EarningsError):
        api.inspect(report, request, compose=True)


def test_long_ledger_cost_limit_and_no_numerical_fit():
    _, _, data = example()
    rows = [{k: Fraction(2) for k in "ABCD"} for _ in range(100)]
    out = comp.expand(data.fields, [(rows, Fraction(19999, 100))] * 12)
    assert out.capped and out.examined <= 64 and not out.rows
    assert out.previous + comp.KEEP >= len(out.rows)
    assert comp.order([{"same": 0}, {"same": 0}], {"same": 1}) == [0, 1]


def test_existing_contract_rejects_inconsistent_or_unbound_inputs():
    report, _, data = example()
    data.bills.append(data.bills[0].model_copy(update={"id": "R3", "amount": "25"}))
    for context in (report, REPORT):
        with pytest.raises(EarningsError):
            api.inspect(context, data, compose=True)


def test_missing_followup_never_becomes_evidence():
    b = api.repair.Request(context=P)
    q = api.repair.stress.inspect(REPORT, b)["next"]
    b.replies.append(api.live.Reading(key=q["key"], source="試算", amount="1"))
    follow = api.repair.inspect(REPORT, b)["next"]
    b.followup = api.live.Reading(key=follow["key"], source="未取得", amount=None)
    res = api.inspect(REPORT, api.Recovery(session=b), compose=True)
    assert res["proposals"] and all(x["amounts"] == ["1"] for x in res["proposals"])


def test_opt_in_api_preserves_revision_and_never_invokes_model(tmp_path):
    report, b, data = example()
    store = Store(tmp_path / "compose")
    rid = store.create(
        Event(
            event_text=report["event_text"],
            research_target=report["target"],
            research_horizon="本期",
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    root = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    model = Model()
    with TestClient(create_app(store, model)) as client:
        before = client.get(root).json()
        url = root + "/receipts/synthesize"
        opt = url + "?strategy=composition"
        assert client.post(url, json=data.model_dump()).json() == api.inspect(
            report, data
        )
        assert client.post(opt, json=data.model_dump()).json() == api.inspect(
            report, data, compose=True
        )
        assert (
            client.post(url + "?strategy=no", json=data.model_dump()).status_code == 422
        )
        q = client.post(root + "/receipts/probe", json=b.model_dump()).json()["next"]
        session = b.model_dump() | {
            "design": "joint",
            "replies": [{"key": q["key"], "source": "機密試算", "amount": "38"}],
        }
        res = client.post(opt, json={"session": session})
        assert (
            res.json()["proposals"][0]["formula"] == TIER and "機密試算" not in res.text
        )
        assert (
            client.post(opt, json={"session": session, "weights": {}}).status_code
            == 422
        )
        assert client.get(root).json() == before and not model.calls
